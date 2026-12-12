"""Explicit, interactive local Claude sessions for a trusted game owner."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import os
import stat
from pathlib import Path
import shutil
import subprocess
import sys

from studio_x.claude_handoff import ClaudeHandoff
from studio_x.upstream import UpstreamProvisioner
from studio_x.session_history import SessionHistory
from studio_x.workspaces import WorkspaceStore, _directory, _read


def resume_command(store: WorkspaceStore, project_id: str) -> tuple[Path, list[str]]:
    """Resume in a provisioned game directory, including after legitimate edits."""
    store.get_project(project_id)
    project = store._project(project_id)
    receipt = _read(project / "upstream.json")
    if receipt.get("project_id") != project_id:
        raise ValueError("Provisioning receipt belongs to a different project")
    return project / "source", [
        "claude", "--permission-mode", "default", "--setting-sources",
        "project", "--no-chrome", "--strict-mcp-config", "--continue",
    ]


def resume_selected_command(handoff: ClaudeHandoff, project_id: str,
                            handoff_id: str) -> tuple[Path, list[str]]:
    """Resume exactly the registered Claude session, even after legitimate game edits."""
    plan = handoff.read_record(project_id, handoff_id)
    cwd, argv = resume_command(handoff.workspaces, project_id)
    _directory(cwd)
    return cwd, [*argv[:-1], "--resume", plan["session_id"]]


@contextmanager
def interactive_session_lock(store: WorkspaceStore, project_id: str):
    """Exclude cooperating interactive launchers in the same private game."""
    if os.name != "posix":
        raise ValueError("Interactive session locking requires a POSIX host")
    import fcntl

    store.get_project(project_id)
    path = store._project(project_id) / "interactive.lock"
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("Expected a regular, non-linked interactive lock file")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("This game already has an interactive session held by Studio X") from exc
        yield
    finally:
        os.close(fd)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--checkout", type=Path, default=Path.cwd())
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("start")
    start.add_argument("project_id")
    start.add_argument("skill", nargs="?", default="start")
    start.add_argument("--arguments", default="")
    launch = commands.add_parser("launch")
    launch.add_argument("project_id")
    launch.add_argument("handoff_id")
    resume = commands.add_parser("resume")
    resume.add_argument("project_id")
    resume.add_argument("--handoff", help="Resume the exact registered handoff, not the latest session")
    args = parser.parse_args()
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        parser.exit(2, "Use an interactive terminal; unattended execution is not enabled.\n")
    if not shutil.which("claude"):
        parser.exit(2, "Claude Code is required. Install and authenticate it first.\n")
    try:
        store = WorkspaceStore(args.root)
        with interactive_session_lock(store, args.project_id):
            if args.command in ("start", "launch"):
                handoff = ClaudeHandoff(UpstreamProvisioner(store, args.checkout))
                plan = (handoff.prepare(args.project_id, args.skill, args.arguments)
                        if args.command == "start" else handoff.get(args.project_id, args.handoff_id))
                print("Enter this original skill prompt after Claude opens:\n" +
                      plan["initial_prompt"], flush=True)
                print(f"Starting interactive Claude in {plan['cwd']}. Review its permission prompts.",
                      flush=True)
                result = SessionHistory(handoff).launch(args.project_id, plan["id"])
                return result["exit_code"]
            if args.handoff is not None:
                handoff = ClaudeHandoff(UpstreamProvisioner(store, args.checkout))
                cwd, argv = resume_selected_command(handoff, args.project_id, args.handoff)
            else:
                cwd, argv = resume_command(store, args.project_id)
            print(f"Starting interactive Claude in {cwd}. Review its permission prompts.", flush=True)
            return subprocess.call(argv, cwd=cwd)
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"session error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
