"""Local multi-game registry; planning records only, never executes game code."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import tempfile
from typing import Any
from uuid import uuid4

ENGINES = ("godot", "unity", "unreal", "web")
_RESERVED = {"con", "prn", "aux", "nul"} | {
    f"{prefix}{i}" for prefix in ("com", "lpt") for i in range(1, 10)
}


def _project_id(value: str) -> str:
    if (not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", value)
            or value in _RESERVED):
        raise ValueError("Invalid project ID; use lowercase letters, digits and hyphens")
    return value


def _run_id(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{32}", value):
        raise ValueError("Invalid run ID")
    return value


def _label(value: str, field: str) -> str:
    if (not isinstance(value, str) or not value.strip() or len(value) > 160
            or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        raise ValueError(f"Invalid {field}")
    return value.strip()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _directory(path: Path, *, create: bool = False) -> Path:
    if path.is_symlink():
        raise ValueError(f"Symlinked directory: {path}")
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
    if not path.is_dir():
        if path.exists():
            raise ValueError(f"Expected directory: {path}")
        raise FileNotFoundError(path)
    return path


def _outside_git(path: Path) -> None:
    for ancestor in (path, *path.parents):
        marker = ancestor / ".git"
        if marker.exists() or marker.is_symlink():
            raise ValueError("Workspace root must be outside Git checkouts")


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError(f"Expected regular record: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid record: {path}") from exc
    if not isinstance(value, dict) or type(value.get("schema_version")) is not int or value["schema_version"] != 1:
        raise ValueError(f"Unsupported record schema: {path}")
    return value


def _publish(path: Path, record: dict[str, Any]) -> None:
    """Atomically publish a complete immutable record, without replacing an existing one."""
    fd, name = tempfile.mkstemp(prefix=".pending-", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(record, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


class WorkspaceStore:
    """Operate on an explicit private root; no implicit checkout or model execution."""

    def __init__(self, root: Path):
        requested = Path(root).expanduser()
        if requested.is_symlink():
            raise ValueError("Workspace root cannot be a symlink")
        self.root = requested.resolve()
        _outside_git(self.root)

    def _projects(self, *, create: bool = False) -> Path:
        _outside_git(self.root)
        _directory(self.root, create=create)
        return _directory(self.root / "projects", create=create)

    def _project(self, project_id: str) -> Path:
        name = _project_id(project_id)
        return _directory(self._projects() / name)

    def create_project(self, project_id: str, title: str, engine: str) -> dict[str, Any]:
        """Reserve a unique project and initialize its isolated directory layout."""
        name = _project_id(project_id)
        title = _label(title, "title")
        if engine not in ENGINES:
            raise ValueError(f"Unsupported engine: {engine}")
        path = self._projects(create=True) / name
        path.mkdir(mode=0o700)  # Exclusive reservation, including against symlinks.
        for child in ("source", "artifacts", "runs", "approvals"):
            (path / child).mkdir(mode=0o700)
        record = {"schema_version": 1, "id": name, "title": title,
                  "engine": engine, "created_at": _now()}
        _publish(path / "project.json", record)
        return record

    def get_project(self, project_id: str) -> dict[str, Any]:
        """Read a project and validate its identity and required directories."""
        path = self._project(project_id)
        record = _read(path / "project.json")
        if record.get("id") != project_id or record.get("engine") not in ENGINES:
            raise ValueError(f"Invalid project identity or engine: {path}")
        _label(record.get("title"), "title")
        _label(record.get("created_at"), "created_at")
        for child in ("source", "artifacts", "runs", "approvals"):
            _directory(path / child)
        return record

    def list_projects(self) -> list[dict[str, Any]]:
        """List projects in deterministic ID order, without creating any files."""
        try:
            path = self._projects()
        except FileNotFoundError:
            return []
        return [self.get_project(entry.name) for entry in sorted(path.iterdir())]

    def _runs(self, project_id: str) -> Path:
        self.get_project(project_id)
        return _directory(self._project(project_id) / "runs")

    def create_run(self, project_id: str, task: str) -> dict[str, Any]:
        """Persist a planned run; it is not proof of any execution or approval."""
        task = _label(task, "task")
        directory = self._runs(project_id)
        run_id = uuid4().hex
        record = {"schema_version": 1, "id": run_id, "project_id": project_id,
                  "task": task, "status": "planned", "created_at": _now()}
        _publish(directory / f"{run_id}.json", record)
        return record

    def get_run(self, project_id: str, run_id: str) -> dict[str, Any]:
        """Read a run only from its owning project."""
        name = _run_id(run_id)
        record = _read(self._runs(project_id) / f"{name}.json")
        if (record.get("id") != name or record.get("project_id") != project_id
                or record.get("status") != "planned"):
            raise ValueError("Invalid run identity or status")
        _label(record.get("task"), "task")
        _label(record.get("created_at"), "created_at")
        return record

    def list_runs(self, project_id: str) -> list[dict[str, Any]]:
        """List committed run records; interrupted temporary writes are not runs."""
        directory = self._runs(project_id)
        return [self.get_run(project_id, path.stem) for path in sorted(directory.glob("*.json"))]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create")
    create.add_argument("project_id")
    create.add_argument("--title", required=True)
    create.add_argument("--engine", required=True, choices=ENGINES)
    commands.add_parser("list")
    for command in ("show", "run-list", "run-create", "run-show"):
        item = commands.add_parser(command)
        item.add_argument("project_id")
        if command == "run-create":
            item.add_argument("task")
        elif command == "run-show":
            item.add_argument("run_id")
    args = parser.parse_args()
    try:
        store = WorkspaceStore(args.root)
        if args.command == "create":
            result = store.create_project(args.project_id, args.title, args.engine)
        elif args.command == "list":
            result = store.list_projects()
        elif args.command == "show":
            result = store.get_project(args.project_id)
        elif args.command == "run-create":
            result = store.create_run(args.project_id, args.task)
        elif args.command == "run-show":
            result = store.get_run(args.project_id, args.run_id)
        else:
            result = store.list_runs(args.project_id)
    except (ValueError, OSError) as exc:
        parser.exit(2, f"workspace error: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
