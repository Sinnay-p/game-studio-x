"""Durable one-brief factory orchestration. Adapters are trusted, explicit callers.

No model calls, shell execution, spending, or game certification are implied by
planning or by adapter receipts. Private game data never enters the public fork.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import stat
from uuid import uuid4

from studio_x.execution import _sealed, _verify
from studio_x.workspaces import WorkspaceStore, _directory, _now, _publish, _read, _run_id

STAGES = ("design", "asset_plan", "vertical_slice", "qa", "package")
TASKS = (
    "Derive a scoped game brief, mechanics and acceptance criteria; story only if useful.",
    "Inventory supplied references, rights and gaps; plan consistent missing assets.",
    "Build a minimal playable Godot game and integrate available assets.",
    "Run engine checks and gameplay tests; record failures and bounded fixes.",
    "Produce a local candidate and evidence; never publish automatically.",
)
MAX_FILES = 1000
MAX_BYTES = 256 * 1024 * 1024


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else _legacy_digest(stream)


def _legacy_digest(stream):
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
    return digest.hexdigest()


def _regular(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise ValueError("Invalid artifact path")
    path = Path(relative)
    if path.is_absolute() or any(p in (".", "..") for p in relative.split("/")) or path.as_posix() != relative:
        raise ValueError("Artifact must be a canonical relative path")
    current = root
    for part in path.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("Linked artifacts are not supported")
    if not current.is_file() or not stat.S_ISREG(current.stat().st_mode) or current.stat().st_nlink != 1:
        raise ValueError("Missing or nonregular artifact: " + relative)
    return current


class Factory:
    def __init__(self, workspaces: WorkspaceStore):
        self.workspaces = workspaces

    def _folder(self, project_id, run_id):
        self.workspaces.get_project(project_id)
        return _directory(self.workspaces._project(project_id) / "runs" / ("factory-" + _run_id(run_id)))

    def plan(self, project_id, idea, assets=None, *, expected_assets=None, run_id=None):
        project = self.workspaces.get_project(project_id)
        if project["engine"] != "godot":
            raise ValueError("Factory v1 supports Godot only")
        if not isinstance(idea, str) or not idea.strip() or len(idea) > 16000 or "\0" in idea:
            raise ValueError("Provide a nonempty game idea of at most 16000 characters")
        run_id = uuid4().hex if run_id is None else _run_id(run_id)
        folder = self.workspaces._project(project_id) / "runs" / ("factory-" + run_id)
        folder.mkdir(mode=0o700)
        refs = folder / "references"
        refs.mkdir(mode=0o700)
        inventory = []
        total = 0
        try:
            if assets is not None:
                source = _directory(Path(assets))
                if folder.resolve().is_relative_to(source.resolve()):
                    raise ValueError("Reference directory cannot contain the run")
                for path in sorted(source.rglob("*")):
                    if path.is_symlink():
                        raise ValueError("Linked references are not supported")
                    if path.is_dir():
                        continue
                    relative = path.relative_to(source).as_posix()
                    path = _regular(source, relative)
                    size = path.stat().st_size
                    total += size
                    if len(inventory) >= MAX_FILES or total > MAX_BYTES:
                        raise ValueError("Reference inventory exceeds factory limits")
                    dest = refs / relative
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, dest)
                    inventory.append({"path": relative, "bytes": dest.stat().st_size,
                                      "sha256": _digest(dest), "rights": "unverified"})
            if expected_assets is not None and inventory != expected_assets:
                raise ValueError("Reference inventory differs from approved snapshot")
            record = _sealed({"schema_version": 1, "id": run_id, "project_id": project_id,
                              "engine": "godot", "idea": idea, "assets": inventory,
                              "execution": "not_started", "created_at": _now(),
                              "stages": [{"id": s, "task": t} for s, t in zip(STAGES, TASKS)]})
            _publish(folder / "plan.json", record)
            return record
        except BaseException:
            shutil.rmtree(folder)
            raise

    def _plan(self, project_id, run_id):
        folder = self._folder(project_id, run_id)
        plan = _read(folder / "plan.json")
        _verify(plan)
        if (plan.get("id"), plan.get("project_id"), plan.get("engine")) != (run_id, project_id, "godot"):
            raise ValueError("Factory plan identity mismatch")
        if plan.get("stages") != [{"id": s, "task": t} for s, t in zip(STAGES, TASKS)]:
            raise ValueError("Unsupported factory stage contract")
        for entry in plan["assets"]:
            path = _regular(_directory(folder / "references"), entry["path"])
            if path.stat().st_size != entry["bytes"] or _digest(path) != entry["sha256"]:
                raise ValueError("Reference snapshot changed")
        return folder, plan

    def status(self, project_id, run_id):
        folder, plan = self._plan(project_id, run_id)
        completed = []
        for stage in STAGES:
            phase = folder / stage
            if not phase.exists() and not phase.is_symlink():
                return self._status("planned" if not completed else "ready", completed, stage)
            _directory(phase)
            if not (phase / "claim.json").exists() and not (phase / "claim.json").is_symlink():
                return self._status("interrupted", completed, stage)
            claim = _read(phase / "claim.json")
            _verify(claim)
            if claim.get("plan_sha256") != plan["sha256"] or claim.get("stage") != stage:
                raise ValueError("Factory claim mismatch")
            receipt_path = phase / "receipt.json"
            if not receipt_path.exists() and not receipt_path.is_symlink():
                return self._status("interrupted", completed, stage)
            receipt = _read(receipt_path)
            _verify(receipt)
            if receipt.get("claim_sha256") != claim["sha256"]:
                raise ValueError("Factory receipt mismatch")
            for artifact in receipt["artifacts"]:
                path = _regular(_directory(phase / "output"), artifact["path"])
                if _digest(path) != artifact["sha256"] or path.stat().st_size != artifact["bytes"]:
                    raise ValueError("Checkpoint artifact changed")
            if receipt["status"] == "failed":
                return self._status("failed", completed, stage)
            if receipt["status"] != "succeeded" or not receipt["artifacts"]:
                raise ValueError("Invalid stage receipt")
            completed.append(stage)
        return self._status("adapter_stages_complete", completed, None)

    @staticmethod
    def _status(state, completed, next_stage):
        return {"state": state, "completed": completed, "next_stage": next_stage,
                "game_verified": False, "publication_authorized": False}

    def advance(self, project_id, run_id, adapter):
        """Invoke a caller-supplied trusted adapter once; never replay an unclear claim.

        Adapter receives (stage, request, output_directory), and returns a status
        and relative artifact paths. Success means evidence was recorded, not
        that a model ran or a playable game was verified.
        """
        folder, plan = self._plan(project_id, run_id)
        dispatch_path = folder / "ui-dispatch.json"
        if dispatch_path.exists() or dispatch_path.is_symlink():
            dispatch = _read(dispatch_path)
            if dispatch.get("kind") == "autonomous_test_drive":
                if (dispatch.get("plan_sha256") != plan["sha256"]
                        or getattr(adapter, "survival_test_drive", False) is not True
                        or getattr(adapter, "allow_repair", None) is not dispatch["settings"]["repair"]):
                    raise ValueError("Test drive requires its original survival QA and repair policy.")
        state = self.status(project_id, run_id)
        if state["state"] not in ("planned", "ready"):
            raise ValueError("Factory run cannot advance: " + state["state"])
        stage = state["next_stage"]
        phase = folder / stage
        phase.mkdir(mode=0o700)  # exclusive claim, including concurrent callers
        claim = _sealed({"schema_version": 1, "plan_sha256": plan["sha256"],
                         "stage": stage, "claimed_at": _now()})
        _publish(phase / "claim.json", claim)
        output = phase / "output"
        output.mkdir(mode=0o700)
        request = {"plan": plan, "task": TASKS[STAGES.index(stage)],
                   "references": str(folder / "references"),
                   "source": str(self.workspaces._project(project_id) / "source"),
                   "prior_outputs": {s: str(folder / s / "output") for s in state["completed"]},
                   "prior_artifacts": {s: [entry["path"] for entry in _read(
                       folder / s / "receipt.json")["artifacts"]] for s in state["completed"]}}
        result = adapter(stage, request, output)
        if not isinstance(result, dict) or result.get("status") not in ("succeeded", "failed"):
            raise ValueError("Invalid adapter outcome")
        names = result.get("artifacts")
        if not isinstance(names, list) or not all(isinstance(n, str) for n in names) or len(names) != len(set(names)) or len(names) > MAX_FILES:
            raise ValueError("Invalid artifact list")
        if result["status"] == "succeeded" and not names:
            raise ValueError("Success requires artifacts")
        artifacts = []
        total = 0
        for name in names:
            path = _regular(_directory(output), name)
            total += path.stat().st_size
            if total > MAX_BYTES:
                raise ValueError("Artifact byte limit exceeded")
            artifacts.append({"path": name, "bytes": path.stat().st_size, "sha256": _digest(path)})
        receipt = _sealed({"schema_version": 1, "claim_sha256": claim["sha256"],
                           "status": result["status"], "artifacts": artifacts, "finished_at": _now()})
        _publish(phase / "receipt.json", receipt)
        return self.status(project_id, run_id)

    def run(self, project_id, run_id, adapter):
        """Continue consecutive successful stages; stop at failure or ambiguity."""
        state = self.status(project_id, run_id)
        while state["state"] in ("planned", "ready"):
            state = self.advance(project_id, run_id, adapter)
        return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    def intake_options(command):
        command.add_argument("project_id")
        idea = command.add_mutually_exclusive_group(required=True)
        idea.add_argument("--idea")
        idea.add_argument("--idea-file", type=Path)
        command.add_argument("--assets", type=Path)

    def claude_options(command):
        command.add_argument("--claude", type=Path, required=True)
        command.add_argument("--budget-usd", type=float, required=True,
                             help="Estimated API budget per planning stage, not a billing guarantee")
        command.add_argument("--timeout", type=int, default=300)
        command.add_argument("--specialists", action="store_true",
                             help="Apply existing specialist domain profiles and add advisory QA to full builds")

    intake_options(commands.add_parser("plan"))
    prepare = commands.add_parser("prepare", help="Snapshot the inputs and run both Claude planning stages")
    intake_options(prepare)
    claude_options(prepare)
    design = commands.add_parser("design", help="Resume Claude planning for an existing run")
    design.add_argument("project_id")
    design.add_argument("run_id")
    claude_options(design)
    def build_options(command):
        claude_options(command)
        command.add_argument("--godot-image", required=True, help="Trusted local Docker image ID, sha256:...")
        command.add_argument("--docker-socket", type=Path, default=Path("/var/run/docker.sock"))
        command.add_argument("--qa-timeout", type=int, default=180)
        media = command.add_mutually_exclusive_group()
        media.add_argument("--asset-provider", type=Path, help="Explicit trusted local PNG/WAV generation executable")
        media.add_argument("--pixel-assets", action="store_true", help="Generate small AI-guided sprites and sound effects")
        media.add_argument("--comfy-workflow", type=Path, help="Trusted local ComfyUI API workflow JSON")
        command.add_argument("--comfy-port", type=int, default=8188)
        command.add_argument("--asset-timeout", type=int, default=300)
        command.add_argument("--reference-images", action="store_true",
                             help="Explicitly share verified PNG copies with the trusted asset provider")

    build = commands.add_parser("build", help="Run idea to local Godot source candidate")
    intake_options(build)
    build_options(build)
    resume = commands.add_parser("continue-build", help="Continue a previous build from verified checkpoints")
    resume.add_argument("project_id")
    resume.add_argument("run_id")
    build_options(resume)
    status = commands.add_parser("status")
    status.add_argument("project_id")
    status.add_argument("run_id")
    run = commands.add_parser("run")
    run.add_argument("project_id")
    run.add_argument("run_id")
    run.add_argument("--adapter", required=True, type=Path, help="Explicit trusted local executable")
    run.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    try:
        factory = Factory(WorkspaceStore(args.root))
        if args.command in ("prepare", "design", "build", "continue-build"):
            import os
            import sys
            from studio_x.claude_factory import ClaudePlanner, prepare_planning
            from studio_x.specialists import SpecialistProfiles, SpecialistReview, validate_specialist_resume
            profiles = SpecialistProfiles(Path(__file__).resolve().parents[1]) if args.specialists else None
            planner = ClaudePlanner(args.claude, os.environ.get("ANTHROPIC_API_KEY", ""),
                                    args.budget_usd, args.timeout, specialists=profiles)
            full_build = args.command in ("build", "continue-build")
            if full_build:
                from studio_x.godot_factory import GodotQA, FactoryBuild
                qa = GodotQA(args.godot_image, args.docker_socket, args.qa_timeout)
                qa.preflight()
                from studio_x.asset_factory import AssetProvider
                if args.reference_images and not (args.asset_provider or args.comfy_workflow):
                    raise ValueError("--reference-images requires a local asset provider or ComfyUI workflow")
                media_provider = (AssetProvider(args.asset_provider, args.asset_timeout,
                                                reference_images=args.reference_images)
                                  if args.asset_provider else None)
                if args.pixel_assets:
                    from studio_x.pixel_assets import PixelAssets
                    media_provider = PixelAssets(planner)
                if args.comfy_workflow:
                    from studio_x.comfy_assets import ComfyAssets
                    media_provider = ComfyAssets(args.comfy_workflow, port=args.comfy_port,
                                                 timeout=args.asset_timeout, reference_images=args.reference_images)
                adapter = FactoryBuild(planner, qa, media_provider,
                                       SpecialistReview(planner) if args.specialists else None)
            run_id = args.run_id if args.command in ("design", "continue-build") else factory.plan(
                args.project_id, args.idea if args.idea is not None else
                args.idea_file.read_text(encoding="utf-8"), args.assets)["id"]
            validate_specialist_resume(factory, args.project_id, run_id, profiles)
            if full_build and (args.asset_provider or args.pixel_assets or args.comfy_workflow):
                state = factory.status(args.project_id, run_id)
                if "asset_plan" in state["completed"]:
                    phase = factory._folder(args.project_id, run_id) / "asset_plan"
                    names = {entry["path"] for entry in _read(phase / "receipt.json")["artifacts"]}
                    if "generated-assets.json" not in names:
                        raise ValueError("This run already completed planning without media generation; start a new build")
                    if args.reference_images and "reference-images.json" not in names:
                        raise ValueError("Asset planning already completed without reference-image handoff; start a new build")
            print("Factory run: " + run_id, file=sys.stderr, flush=True)
            from studio_x.session import interactive_session_lock
            with interactive_session_lock(factory.workspaces, args.project_id):
                state = (factory.run(args.project_id, run_id, adapter) if full_build else
                         prepare_planning(factory, args.project_id, run_id, planner))
            result = {"run_id": run_id, **state}
        elif args.command == "plan":
            idea = args.idea if args.idea is not None else args.idea_file.read_text(encoding="utf-8")
            result = factory.plan(args.project_id, idea, args.assets)
        elif args.command == "status":
            result = factory.status(args.project_id, args.run_id)
        else:
            from studio_x.factory_adapter import TrustedAdapter
            from studio_x.session import interactive_session_lock
            with interactive_session_lock(factory.workspaces, args.project_id):
                result = factory.run(args.project_id, args.run_id, TrustedAdapter(args.adapter, args.timeout))
    except (ValueError, OSError) as exc:
        parser.exit(2, f"factory error: {exc}\n")
    print(json.dumps(result, indent=2))
    return 1 if result.get("state") in ("failed", "interrupted") else 0


if __name__ == "__main__":
    raise SystemExit(main())
