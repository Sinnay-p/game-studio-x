"""Prepare an operator-controlled Claude Code handoff; never launch a process."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
from typing import Any
from uuid import uuid4

from studio_x.metadata import validate_catalogue
from studio_x.upstream import UpstreamProvisioner
from studio_x.workspaces import WorkspaceStore, _directory, _now, _publish, _read, _run_id
from studio_x.evidence import _hash


class ClaudeHandoff:
    """Bind the initial interactive session to a verified original skill."""

    def __init__(self, provisioner: UpstreamProvisioner):
        self.provisioner = provisioner
        self.workspaces = provisioner.workspaces

    def _folder(self, project_id: str, *, create=False) -> Path:
        self.workspaces.get_project(project_id)
        return _directory(self.workspaces._project(project_id) / "handoffs", create=create)

    def _plan(self, project_id: str, skill: str, arguments: str) -> dict[str, Any]:
        if not isinstance(skill, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", skill):
            raise ValueError("Expected an original skill name without slash")
        if (not isinstance(arguments, str) or len(arguments) > 4000
                or any(ord(char) < 32 or ord(char) == 127 for char in arguments)):
            raise ValueError("Expected a single-line skill argument of at most 4000 characters")
        snapshot = self.provisioner.verify(project_id)
        source = self.workspaces._project(project_id) / "source"
        entries = validate_catalogue(source)["entries"]
        entry = next((e for e in entries if e["id"] == "skill:" + skill), None)
        if entry is None:
            raise ValueError("Unknown upstream skill")
        return {"project_id": project_id, "cwd": str(source), "skill": skill,
                "skill_sha256": entry["sha256"], "snapshot_sha256": _hash(snapshot),
                "revision": snapshot["revision"],
                "initial_prompt": "/" + skill + (" " + arguments.strip() if arguments.strip() else ""),
                "arguments": arguments.strip()}

    @staticmethod
    def _argv(session_id: str) -> list[str]:
        return ["claude", "--permission-mode", "default", "--setting-sources",
                "project", "--no-chrome", "--strict-mcp-config", "--session-id", session_id]

    def prepare(self, project_id: str, skill: str, arguments: str = "") -> dict[str, Any]:
        """Persist a manual handoff and a shell-quoted command, not execution authority."""
        plan = self._plan(project_id, skill, arguments)
        session_id = str(uuid4())
        argv = self._argv(session_id)
        record = {"schema_version": 1, "id": uuid4().hex, **plan,
                  "session_id": session_id, "argv": argv,
                  "command": "cd " + shlex.quote(plan["cwd"]) + " && " + shlex.join(argv),
                  "status": "operator_handoff_only", "created_at": _now()}
        record["sha256"] = _hash(record)
        _publish(self._folder(project_id, create=True) / f"{record['id']}.json", record)
        return record

    def read_record(self, project_id: str, handoff_id: str) -> dict[str, Any]:
        """Read immutable handoff metadata without requiring an unchanged game."""
        name = _run_id(handoff_id)
        record = _read(self._folder(project_id) / f"{name}.json")
        if (record.get("sha256") != _hash({k: v for k, v in record.items() if k != "sha256"})
                or record.get("id") != name or record.get("project_id") != project_id
                or record.get("status") != "operator_handoff_only"):
            raise ValueError("Invalid handoff record")
        from uuid import UUID
        try:
            session_id = str(UUID(record["session_id"]))
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise ValueError("Invalid session identity") from exc
        cwd = str(self.workspaces._project(project_id) / "source")
        argv = self._argv(session_id)
        if (record.get("cwd") != cwd or record.get("argv") != argv
                or record.get("session_id") != session_id
                or record.get("command") != "cd " + shlex.quote(cwd) + " && " + shlex.join(argv)):
            raise ValueError("Invalid handoff command")
        return record

    def get(self, project_id: str, handoff_id: str) -> dict[str, Any]:
        """Revalidate original snapshot before launching a prepared session."""
        record = self.read_record(project_id, handoff_id)
        plan = self._plan(project_id, record.get("skill"), record.get("arguments"))
        if any(record.get(k) != v for k, v in plan.items()):
            raise ValueError("Handoff snapshot mismatch")
        return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--checkout", type=Path, default=Path.cwd())
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("provision", "verify", "prepare", "show"):
        sub = commands.add_parser(name)
        sub.add_argument("project_id")
        if name == "prepare":
            sub.add_argument("skill")
            sub.add_argument("--arguments", default="")
        elif name == "show":
            sub.add_argument("handoff_id")
    args = parser.parse_args()
    try:
        provisioner = UpstreamProvisioner(WorkspaceStore(args.root), args.checkout)
        if args.command == "provision":
            result = provisioner.provision(args.project_id)
        elif args.command == "verify":
            result = provisioner.verify(args.project_id)
        else:
            handoff = ClaudeHandoff(provisioner)
            result = (handoff.prepare(args.project_id, args.skill, args.arguments)
                      if args.command == "prepare" else handoff.get(args.project_id, args.handoff_id))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"handoff error: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
