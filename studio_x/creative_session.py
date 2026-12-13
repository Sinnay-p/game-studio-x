"""Private, one-shot creative session using the existing Factory plan and lock.

A claim is never replayed, even after an interrupted or invalid provider
response. Inspect the retained provider receipts and reconcile possible spend
before explicitly starting a new factory plan. Concept approval is not
production authorization. Local records are not authenticated signatures.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path

from studio_x.autonomous import Factory
from studio_x.creative_contract import advance, session_status
from studio_x.creative_director import propose, review, revise, start_creative_session
from studio_x.evidence import _hash
from studio_x.execution import _sealed, _verify
from studio_x.session import interactive_session_lock
from studio_x.workspaces import WorkspaceStore, _directory, _publish, _read

_ACTIONS = {"proposal_required": "creative_proposal", "review_required": "creative_review",
            "revision_required": "creative_revision"}
_MAX_CALLS = 4


def _snapshot(plan, config):
    return {"idea": plan["idea"], "references": plan["assets"], "configuration": config}


def _record(path, data):
    _publish(path, _sealed({"schema_version": 1, **data}))


def _optional(path):
    if not path.exists() and not path.is_symlink():
        return None
    record = _read(path)
    _verify(record)
    return record


def _view(state, draft, providers, phase=None):
    status = session_status(state) if state is not None else {}
    return {**status, "phase": phase or status["phase"],
            "session_sha256": state["session_sha256"] if state else None,
            "draft": draft, "provider_receipts": providers,
            "production_authorized": False, "publication_authorized": False}


def _load(factory, project_id, run_id):
    folder, plan = factory._plan(project_id, run_id)
    path = folder / "creative"
    if not path.exists() and not path.is_symlink():
        return path, None, _view(None, None, [], "not_started")
    _directory(path)
    claim = _optional(path / "claim.json")
    if claim is None:
        return path, None, _view(None, None, [], "reconciliation_required")
    if claim.get("plan_sha256") != plan["sha256"]:
        raise ValueError("Creative plan changed")
    state = start_creative_session(_snapshot(plan, claim["configuration"]))
    draft = None
    providers = []
    for index in range(_MAX_CALLS):
        stage = _ACTIONS.get(session_status(state)["phase"])
        if stage is None:
            break
        observed = _optional(path / f"provider-{index}.json")
        if observed is not None:
            if observed.get("stage") != stage or observed.get("session_sha256") != state["session_sha256"]:
                raise ValueError("Creative attempt mismatch")
            providers.append(observed["provider"])
        record = _optional(path / f"step-{index}.json")
        if record is None:
            return path, state, _view(state, draft, providers, "reconciliation_required")
        result = record["result"]
        receipt = result["receipt"]
        next_state = result["state"]
        if (observed is None or not isinstance(observed["provider"], dict)
                or receipt.get("kind") != stage
                or receipt.get("session_sha256") != state["session_sha256"]
                or receipt.get("provider") != {**observed["provider"], "status": "succeeded"}
                or receipt.get("production_authorized") is not False
                or receipt.get("publication_authorized") is not False
                or len(next_state["events"]) != len(state["events"]) + 1):
            raise ValueError("Creative step receipt mismatch")
        event = next_state["events"][-1]
        if advance(state, event) != next_state:
            raise ValueError("Creative transition mismatch")
        status = session_status(next_state)
        if stage == "creative_review":
            if event["type"] != "review" or _hash(receipt) != event["receipt_sha256"]:
                raise ValueError("Creative review mismatch")
        else:
            expected_type = "proposal" if stage == "creative_proposal" else "revision"
            if event["type"] != expected_type:
                raise ValueError("Creative draft transition mismatch")
            draft = result["draft"]
        if _hash(draft) != status["draft_sha256"] or receipt.get("draft_sha256") != status["draft_sha256"]:
            raise ValueError("Creative draft mismatch")
        state = next_state
    if session_status(state)["phase"] in _ACTIONS:
        return path, state, _view(state, draft, providers, "reconciliation_required")
    decision = _optional(path / "decision.json")
    if decision is not None:
        if decision.get("session_sha256") != state["session_sha256"]:
            raise ValueError("Creative decision mismatch")
        event = decision["event"]
        if event.get("type") not in ("approve", "pivot", "stop"):
            raise ValueError("Invalid local creative decision")
        state = advance(state, event)
    return path, state, _view(state, draft, providers)


def creative_status(factory, project_id, run_id):
    """Read the exact private result; interrupted calls require reconciliation."""
    return _load(factory, project_id, run_id)[2]


class _RecordingPlanner:
    """Retain provider metadata even when the subsequent response validation fails."""

    def __init__(self, planner, path, index, state):
        self.planner = planner
        self.specialists = planner.specialists
        self.budget = planner.budget
        self.path = path / f"provider-{index}.json"
        self.session_sha256 = state["session_sha256"]

    def complete(self, stage, prompt, **kwargs):
        text, receipt = self.planner.complete(stage, prompt, **kwargs)
        _record(self.path, {"stage": stage, "session_sha256": self.session_sha256,
                            "provider": receipt})
        return text, receipt


def _claim_creative(factory, project_id, run_id, config, planner, *, authorized=False,
                    expected_plan_sha256=None):
    """Claim exactly once while the caller owns the project lock."""
    if authorized is not True:
        raise ValueError("Explicit creative provider authorization required")
    budget = planner.budget
    if type(budget) not in (int, float) or not math.isfinite(budget) or not 0.01 <= budget <= 10:
        raise ValueError("Invalid per-call estimated budget")
    folder, plan = factory._plan(project_id, run_id)
    if expected_plan_sha256 is not None and plan["sha256"] != expected_plan_sha256:
        raise ValueError("Creative plan changed")
    dispatch = folder / "ui-dispatch.json"
    if (factory.status(project_id, run_id)["state"] != "planned"
            or dispatch.exists() or dispatch.is_symlink()):
        raise ValueError("Creative run requires an unstarted factory plan")
    snapshot = _snapshot(plan, config)
    state = start_creative_session(snapshot)
    path = folder / "creative"
    # Existing immutable claim (complete or interrupted) is never replayed.
    if path.exists() or path.is_symlink():
        raise ValueError("Creative session already exists; inspect and reconcile")
    path.mkdir(mode=0o700)
    _record(path / "claim.json", {"plan_sha256": plan["sha256"],
                                  "configuration": config, "estimated_budget_usd": budget,
                                  "maximum_calls": _MAX_CALLS})
    return path, snapshot, state


def _execute_claimed_creative(factory, project_id, run_id, planner, claim):
    """Execute the fresh claim once; never reconstruct it for automatic replay."""
    path, snapshot, state = claim
    draft = None
    for index in range(_MAX_CALLS):
        phase = session_status(state)["phase"]
        if phase not in _ACTIONS:
            break
        recording = _RecordingPlanner(planner, path, index, state)
        if phase == "proposal_required":
            result = propose(state, snapshot, recording, authorized=True)
        elif phase == "review_required":
            result = review(state, snapshot, draft, recording, authorized=True)
        else:
            result = revise(state, snapshot, draft, recording, authorized=True)
        _record(path / f"step-{index}.json", {"result": result})
        state = result["state"]
        draft = result.get("draft", draft)
    return creative_status(factory, project_id, run_id)


def run_creative(factory, project_id, run_id, config, planner, *, authorized=False):
    """Run at most four explicitly authorized calls; stop for a human decision."""
    with interactive_session_lock(factory.workspaces, project_id):
        claim = _claim_creative(factory, project_id, run_id, config, planner,
                                authorized=authorized)
        return _execute_claimed_creative(factory, project_id, run_id, planner, claim)


def decide_creative(factory, project_id, run_id, *, expected_session_sha256,
                    decision, option_id=None):
    """Record an explicit concept choice, pivot or stop; never authorize production."""
    with interactive_session_lock(factory.workspaces, project_id):
        path, state, status = _load(factory, project_id, run_id)
        if (status["phase"] not in ("awaiting_decision", "round_limit_reached")
                or status["session_sha256"] != expected_session_sha256):
            raise ValueError("Creative decision requires the exact current reviewed session")
        if decision == "approve":
            event = {"type": decision, "draft_sha256": status["draft_sha256"],
                     "option_id": option_id}
        elif decision in ("pivot", "stop") and option_id is None:
            event = {"type": decision}
        else:
            raise ValueError("Choose approve, pivot or stop")
        advance(state, event)
        _record(path / "decision.json", {"session_sha256": expected_session_sha256, "event": event})
        return creative_status(factory, project_id, run_id)


def _approved_handoff(factory, project_id, run_id, expected_session_sha256):
    _, _, status = _load(factory, project_id, run_id)
    if (status["phase"] != "approved"
            or status["session_sha256"] != expected_session_sha256):
        raise ValueError("Handoff requires the exact approved creative session")
    folder, source = factory._plan(project_id, run_id)
    selected = next(option for option in status["draft"]["options"]
                    if option["id"] == status["selected_option"])
    claim = _read(folder / "creative" / "claim.json")
    _verify(claim)
    brief = {"original_idea": source["idea"], "approved_concept": selected,
             "creative_configuration": claim["configuration"],
             "source_run_id": run_id, "source_session_sha256": expected_session_sha256}
    idea = ("Prototype only the selected concept. Preserve its core mechanic and scope; "
            "material creative changes require human approval.\n"
            + json.dumps(brief, ensure_ascii=False, sort_keys=True))
    return folder, source, idea


def _prepared_plan(factory, project_id, run_id, session_sha256, source, idea):
    # A stable browser handoff identity prevents duplicate plans across form replay
    # and server restart. Any existing partial/mismatched record fails closed.
    build_id = _hash({"kind": "approved_browser_plan_v1", "project_id": project_id,
                      "source_run_id": run_id, "session_sha256": session_sha256})[:32]
    path = factory.workspaces._project(project_id) / "runs" / ("factory-" + build_id)
    if not path.exists() and not path.is_symlink():
        return build_id, None
    _, plan = factory._plan(project_id, build_id)
    if plan["idea"] != idea or plan["assets"] != source["assets"]:
        raise ValueError("Prepared build plan does not match approved creative session")
    return build_id, plan


def prepared_creative_plan(factory, project_id, run_id, *, expected_session_sha256):
    """Read the exact browser-prepared plan, if present, without creating it."""
    _, source, idea = _approved_handoff(factory, project_id, run_id, expected_session_sha256)
    return _prepared_plan(factory, project_id, run_id, expected_session_sha256, source, idea)[1]


def handoff_creative(factory, project_id, run_id, *, expected_session_sha256,
                     reuse_existing=False):
    """Prepare a plan for the approved option; never authorize or execute production.

    CLI handoffs still create a fresh plan by default. The browser uses a
    stable identity and returns the same validated plan on repeat requests.
    """
    with interactive_session_lock(factory.workspaces, project_id):
        folder, source, idea = _approved_handoff(factory, project_id, run_id, expected_session_sha256)
        build_id, plan = (None, None)
        if reuse_existing:
            build_id, plan = _prepared_plan(factory, project_id, run_id, expected_session_sha256,
                                            source, idea)
        if plan is None:
            plan = factory.plan(project_id, idea, assets=folder / "references",
                                expected_assets=source["assets"], run_id=build_id)
        return {"plan": plan, "source_session_sha256": expected_session_sha256,
                "production_authorized": False, "publication_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Run proposal, critique and at most one revision")
    status = commands.add_parser("status", help="Read private creative evidence")
    decide = commands.add_parser("decide", help="Record a concept decision, not a production grant")
    handoff = commands.add_parser("handoff", help="Plan the exact selected concept without building")
    for command in (run, status, decide, handoff):
        command.add_argument("project_id")
        command.add_argument("run_id")
    run.add_argument("--config", type=Path, required=True, help="Effective creative configuration JSON")
    run.add_argument("--claude", type=Path, required=True)
    run.add_argument("--budget-usd", type=float, required=True,
                     help="Estimated per-call budget; up to four calls, not a billing guarantee")
    run.add_argument("--authorize-provider", action="store_true",
                     help="Authorize sending idea, reference metadata and config to Claude")
    decide.add_argument("--session-sha256", required=True)
    handoff.add_argument("--session-sha256", required=True)
    decide.add_argument("--decision", choices=("approve", "pivot", "stop"), required=True)
    decide.add_argument("--option-id")
    args = parser.parse_args()
    try:
        factory = Factory(WorkspaceStore(args.root))
        if args.command == "run":
            if not args.authorize_provider:
                raise ValueError("Explicit provider authorization required")
            from studio_x.claude_factory import ClaudePlanner
            from studio_x.specialists import CreativeProfiles
            planner = ClaudePlanner(args.claude, os.environ.get("ANTHROPIC_API_KEY", ""),
                                    args.budget_usd,
                                    specialists=CreativeProfiles(Path(__file__).resolve().parents[1]))
            config = json.loads(args.config.read_text(encoding="utf-8"))
            result = run_creative(factory, args.project_id, args.run_id, config, planner,
                                  authorized=True)
        elif args.command == "decide":
            result = decide_creative(factory, args.project_id, args.run_id,
                                     expected_session_sha256=args.session_sha256,
                                     decision=args.decision, option_id=args.option_id)
        elif args.command == "handoff":
            result = handoff_creative(factory, args.project_id, args.run_id,
                                      expected_session_sha256=args.session_sha256)
        else:
            result = creative_status(factory, args.project_id, args.run_id)
    except (ValueError, OSError) as exc:
        parser.exit(2, f"creative session error: {exc}\n")
    print(json.dumps(result, indent=2))
    return 1 if result.get("phase") == "reconciliation_required" else 0


if __name__ == "__main__":
    raise SystemExit(main())
