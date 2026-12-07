"""Opt-in dispatch of a prepared session to macOS Terminal, never arbitrary shell input."""
from __future__ import annotations

import shlex
from subprocess import run as _run_osascript
import sys
from pathlib import Path

from studio_x.execution import _sealed, _verify
from studio_x.session_history import SessionHistory
from studio_x.workspaces import _directory, _now, _publish, _read

_SCRIPT = """on run argv
    set launchCommand to item 1 of argv
    tell application id "com.apple.Terminal"
        activate
        do script launchCommand
    end tell
end run"""


class TerminalLaunch:
    """Record dispatch separately from observed Claude launch and exit."""

    def __init__(self, history: SessionHistory, *, enabled: bool = False):
        self.history = history
        self.enabled = enabled

    @property
    def available(self) -> bool:
        return self.enabled and sys.platform == "darwin"

    def _folder(self, project_id: str, *, create=False) -> Path:
        store = self.history.store
        store.get_project(project_id)
        return _directory(store._project(project_id) / "terminal-dispatch", create=create)

    @staticmethod
    def _check(record: dict, plan: dict) -> None:
        _verify(record)
        if (record.get("project_id"), record.get("handoff_id"), record.get("handoff_sha256")) != (
                plan["project_id"], plan["id"], plan["sha256"]):
            raise ValueError("Terminal dispatch identity mismatch")

    def get(self, project_id: str, handoff_id: str) -> dict:
        plan = self.history.handoff.read_record(project_id, handoff_id)
        try:
            path = _directory(self._folder(project_id) / handoff_id)
        except FileNotFoundError:
            return {"state": "not_requested"}
        claim = _read(path / "claim.json")
        self._check(claim, plan)
        result = {"state": "dispatch_unconfirmed", "requested_at": claim["requested_at"]}
        try:
            receipt = _read(path / "receipt.json")
        except FileNotFoundError:
            return result
        self._check(receipt, plan)
        if receipt.get("claim_sha256") != claim["sha256"]:
            raise ValueError("Terminal dispatch receipt mismatch")
        return {**result, "state": "terminal_requested", "dispatched_at": receipt["dispatched_at"]}

    def request(self, project_id: str, handoff_id: str) -> dict:
        """Open one Terminal command; only the terminal launcher may claim execution."""
        if not self.available:
            raise ValueError("Native Terminal launch is disabled or unsupported on this host")
        if self.history.get(project_id, handoff_id)["state"] != "prepared":
            raise ValueError("Session already claimed; inspect history")
        plan = self.history.handoff.get(project_id, handoff_id)
        launcher = self.history.handoff.provisioner.checkout / "studio"
        if not launcher.is_file():
            raise ValueError("Studio launcher unavailable")
        inner = "STUDIO_ROOT=" + shlex.quote(str(self.history.store.root)) + " exec " + shlex.join(
            [str(launcher), "launch", project_id, handoff_id])
        command = shlex.join(["/bin/sh", "-c", inner])
        path = _directory(self._folder(project_id, create=True) / handoff_id, create=True)
        binding = {"schema_version": 1, "project_id": project_id, "handoff_id": handoff_id,
                   "handoff_sha256": plan["sha256"]}
        claim = _sealed({**binding, "requested_at": _now()})
        _publish(path / "claim.json", claim)
        # A timeout may still have opened Terminal. Do not retry automatically.
        _run_osascript(["/usr/bin/osascript", "-e", _SCRIPT, command], check=True,
                       capture_output=True, timeout=10)
        _publish(path / "receipt.json", _sealed({**binding, "claim_sha256": claim["sha256"],
                                                "dispatched_at": _now()}))
        return self.get(project_id, handoff_id)
