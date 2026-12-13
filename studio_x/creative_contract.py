"""Pure G2a creative decision contract, independent of providers and storage.

Digests bind references and detect accidental history changes. They are not
authenticated approvals, artifact verification, or grants to run production.
Callers must retain the trusted session digest and verify referenced bytes.
"""
from __future__ import annotations

from copy import deepcopy
import re
from typing import Any

from studio_x.evidence import _hash

MAX_REVIEW_ROUNDS = 2
_TERMINAL = {"approved", "pivoted", "stopped"}
_INPUTS = {"idea_sha256", "references_sha256", "configuration_sha256"}
_EVENT_FIELDS = {
    "proposal": {"type", "draft_sha256", "option_ids", "recommended"},
    "review": {"type", "draft_sha256", "receipt_sha256", "findings"},
    "revision": {"type", "previous_draft_sha256", "draft_sha256", "option_ids", "recommended"},
    "request_revision": {"type", "draft_sha256"},
    "approve": {"type", "draft_sha256", "option_id"},
    "pivot": {"type"},
    "stop": {"type"},
}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _digest(value: Any) -> None:
    _require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None,
             "Expected lowercase SHA-256 digest")


def _identifier(value: Any) -> bool:
    return isinstance(value, str) and bool(value) and value == value.strip()


def _fields(value: Any, expected: set[str]) -> None:
    _require(isinstance(value, dict) and set(value) == expected, "Invalid record fields")


def _initial() -> dict[str, Any]:
    return {"phase": "proposal_required", "draft_sha256": None, "option_ids": [],
            "recommended": None, "review_rounds": 0, "review_receipt_sha256": None,
            "findings": [], "selected_option": None}


def _apply(status: dict[str, Any], event: dict[str, Any], drafts: set[str]) -> None:
    _require(isinstance(event, dict) and isinstance(event.get("type"), str),
             "Invalid creative event")
    kind = event["type"]
    _require(kind in _EVENT_FIELDS, "Unknown creative event")
    _fields(event, _EVENT_FIELDS[kind])
    phase = status["phase"]
    _require(phase not in _TERMINAL, "Creative session is terminal")

    if kind in {"pivot", "stop"}:
        status["phase"] = "pivoted" if kind == "pivot" else "stopped"
        return

    if kind in {"proposal", "revision"}:
        if kind == "proposal":
            _require(phase == "proposal_required", "Proposal already exists")
        else:
            _require(phase == "revision_required", "Revision is not currently allowed")
            _require(event["previous_draft_sha256"] == status["draft_sha256"],
                     "Revision must reference current draft")
        draft = event["draft_sha256"]
        _digest(draft)
        _require(draft not in drafts, "Draft must have a new digest")
        options = event["option_ids"]
        _require(isinstance(options, list) and len(options) >= 2
                 and all(_identifier(option) for option in options),
                 "At least two valid options are required")
        _require(len(set(options)) == len(options), "Option IDs must be unique")
        _require(isinstance(event["recommended"], str) and event["recommended"] in options,
                 "Recommendation must reference an option")
        drafts.add(draft)
        status.update(phase="review_required", draft_sha256=draft, option_ids=list(options),
                      recommended=event["recommended"], review_receipt_sha256=None, findings=[])
        return

    _require(event["draft_sha256"] == status["draft_sha256"] and status["draft_sha256"] is not None,
             "Event must reference current draft")

    if kind == "review":
        _require(phase == "review_required" and status["review_rounds"] < MAX_REVIEW_ROUNDS,
                 "Review is not currently allowed")
        _digest(event["receipt_sha256"])
        findings = event["findings"]
        _require(isinstance(findings, list), "Findings must be a list")
        seen = set()
        for finding in findings:
            _fields(finding, {"id", "blocking", "evidence"})
            _require(_identifier(finding["id"]) and finding["id"] not in seen,
                     "Finding IDs must be valid and unique")
            _require(type(finding["blocking"]) is bool, "Blocking must be boolean")
            _require(isinstance(finding["evidence"], str) and bool(finding["evidence"].strip()),
                     "Finding evidence is required")
            seen.add(finding["id"])
        status["review_rounds"] += 1
        status["review_receipt_sha256"] = event["receipt_sha256"]
        status["findings"] = deepcopy(findings)
        if any(finding["blocking"] for finding in findings):
            status["phase"] = ("round_limit_reached" if status["review_rounds"] == MAX_REVIEW_ROUNDS
                               else "revision_required")
        else:
            status["phase"] = "awaiting_decision"
    elif kind == "request_revision":
        _require(phase == "awaiting_decision" and status["review_rounds"] < MAX_REVIEW_ROUNDS,
                 "No further review round is available")
        status["phase"] = "revision_required"
    elif kind == "approve":
        _require(phase == "awaiting_decision", "Approval requires a nonblocking current review")
        _require(isinstance(event["option_id"], str) and event["option_id"] in status["option_ids"],
                 "Approval must select a current option")
        status.update(phase="approved", selected_option=event["option_id"])


def _record(inputs: dict[str, Any], events: list[dict[str, Any]]) -> dict[str, Any]:
    record = {"schema_version": 1, "inputs": deepcopy(inputs), "events": deepcopy(events)}
    return {**record, "session_sha256": _hash(record)}


def _replay(state: dict[str, Any]) -> tuple[dict[str, Any], set[str]]:
    _fields(state, {"schema_version", "inputs", "events", "session_sha256"})
    _require(type(state["schema_version"]) is int and state["schema_version"] == 1,
             "Unsupported creative contract version")
    _fields(state["inputs"], _INPUTS)
    for value in state["inputs"].values():
        _digest(value)
    _digest(state["session_sha256"])
    events = state["events"]
    _require(isinstance(events, list) and len(events) <= 6, "Invalid creative history")
    status = _initial()
    drafts: set[str] = set()
    for event in events:
        _apply(status, event, drafts)
    payload = {key: state[key] for key in ("schema_version", "inputs", "events")}
    _require(_hash(payload) == state["session_sha256"], "Creative history digest mismatch")
    return status, drafts


def start_session(*, idea_sha256: str, references_sha256: str,
                  configuration_sha256: str) -> dict[str, Any]:
    """Start an empty session bound to the exact authorized input snapshot."""
    inputs = {"idea_sha256": idea_sha256, "references_sha256": references_sha256,
              "configuration_sha256": configuration_sha256}
    for value in inputs.values():
        _digest(value)
    return _record(inputs, [])


def session_status(state: dict[str, Any]) -> dict[str, Any]:
    """Validate and replay a session, returning a detached current status."""
    status, _ = _replay(state)
    return status


def advance(state: dict[str, Any], event: dict[str, Any]) -> dict[str, Any]:
    """Return a new session after validating one transition; never mutate inputs."""
    status, drafts = _replay(state)
    _apply(status, event, drafts)
    return _record(state["inputs"], [*state["events"], event])
