"""Observed interactive launch lifecycle, not model/task completion evidence."""
from __future__ import annotations

from pathlib import Path
import subprocess
from typing import Any

from studio_x.claude_handoff import ClaudeHandoff
from studio_x.execution import _sealed, _verify
from studio_x.workspaces import _directory, _now, _publish, _read


class SessionHistory:
    """Track one explicit launch per prepared handoff; never launch from HTTP."""

    def __init__(self, handoff: ClaudeHandoff):
        self.handoff = handoff
        self.store = handoff.workspaces

    def _folder(self, project_id: str, *, create=False) -> Path:
        self.store.get_project(project_id)
        return _directory(self.store._project(project_id) / "session-history", create=create)

    @staticmethod
    def _bound(record: dict, plan: dict) -> None:
        _verify(record)
        if (record.get("project_id"), record.get("handoff_id"),
                record.get("handoff_sha256"), record.get("session_id")) != (
                plan["project_id"], plan["id"], plan["sha256"], plan["session_id"]):
            raise ValueError("Session record identity mismatch")

    def get(self, project_id: str, handoff_id: str) -> dict[str, Any]:
        """Read history even after authorized game edits; never revalidate for launch here."""
        plan = self.handoff.read_record(project_id, handoff_id)
        view = {"handoff_id": handoff_id, "project_id": project_id,
                "handoff_sha256": plan["sha256"], "session_id": plan["session_id"],
                "skill": plan["skill"], "created_at": plan["created_at"], "state": "prepared"}
        try:
            path = _directory(self._folder(project_id) / handoff_id)
        except FileNotFoundError:
            return view
        try:
            claim = _read(path / "claim.json")
        except FileNotFoundError:
            if (path / "exit.json").exists() or (path / "exit.json").is_symlink():
                raise ValueError("Session exit without launch claim")
            return view
        self._bound(claim, plan)
        view.update(state="launch_claimed", claimed_at=claim["claimed_at"])
        try:
            receipt = _read(path / "exit.json")
        except FileNotFoundError:
            return view
        self._bound(receipt, plan)
        if receipt.get("claim_sha256") != claim["sha256"] or type(receipt.get("exit_code")) is not int:
            raise ValueError("Invalid session exit receipt")
        view.update(state="exited", exit_code=receipt["exit_code"], finished_at=receipt["finished_at"])
        return view

    def list(self, project_id: str) -> list[dict[str, Any]]:
        self.store.get_project(project_id)
        try:
            folder = self.handoff._folder(project_id)
        except FileNotFoundError:
            return []
        rows = [self.get(project_id, path.stem) for path in folder.glob("*.json")]
        return sorted(rows, key=lambda row: (row["created_at"], row["handoff_id"]), reverse=True)

    def launch(self, project_id: str, handoff_id: str) -> dict[str, Any]:
        """Launch exact verified argv with inherited terminal, for trusted local caller only."""
        view = self.get(project_id, handoff_id)
        if view["state"] != "prepared":
            raise FileExistsError("Session already claimed; inspect history or resume explicitly")
        plan = self.handoff.get(project_id, handoff_id)
        path = _directory(self._folder(project_id, create=True) / handoff_id, create=True)
        binding = {"schema_version": 1, "project_id": project_id, "handoff_id": handoff_id,
                   "handoff_sha256": plan["sha256"], "session_id": plan["session_id"]}
        claim = _sealed({**binding, "claimed_at": _now()})
        _publish(path / "claim.json", claim)
        # Startup failure or supervisor interruption leaves an unresolved claim.
        # A recorded exit is a process outcome only, not a successful game task.
        code = subprocess.call(plan["argv"], cwd=Path(plan["cwd"]))
        _publish(path / "exit.json", _sealed({**binding, "claim_sha256": claim["sha256"],
                                             "exit_code": code, "finished_at": _now()}))
        return self.get(project_id, handoff_id)
