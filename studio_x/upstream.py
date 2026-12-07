"""Materialize the pinned public upstream template, not local checkout state.

Trusted local owner operation; no hooks, agents, package installers or game code run.
"""
from __future__ import annotations

import hashlib
import io
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tarfile
import tempfile
from typing import Any

from studio_x.workspaces import WorkspaceStore, _now, _publish, _read

UPSTREAM_REVISION = "abc0de79d6ceb0b5d7aa693945849b3937afbe6a"
_ROOTS = (".claude", ".gitattributes", ".gitignore", ".worktreeinclude",
          "CHANGELOG.md", "CLAUDE.md", "CONTRIBUTING.md", "LICENSE",
          "README.md", "SECURITY.md", "UPGRADING.md", "design", "docs",
          "production", "project.yaml", "src", "studio-tests")


def _safe_path(name: str) -> PurePosixPath:
    parts = name.split("/")
    if (not name or any(p in ("", ".", "..", ".git") for p in parts)
            or any("\\" in p or ":" in p for p in parts) or parts[0] not in _ROOTS):
        raise ValueError(f"Unexpected upstream path: {name}")
    return PurePosixPath(name)


def _blob_hash(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()


def _file_record(data: bytes, executable: bool) -> dict[str, Any]:
    return {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data),
            "executable": executable}


class UpstreamProvisioner:
    """Create and verify clean upstream snapshots in empty game source directories."""

    def __init__(self, workspaces: WorkspaceStore, checkout: Path):
        self.workspaces = workspaces
        self.checkout = Path(checkout).resolve(strict=True)

    def _git(self, *args: str) -> bytes:
        # Never invoke a shell or read working-tree source files.
        result = subprocess.run(["git", "-C", str(self.checkout), *args],
                                capture_output=True, check=True, timeout=60)
        return result.stdout

    def _expected(self) -> dict[str, tuple[str, str]]:
        if self._git("rev-parse", UPSTREAM_REVISION + "^{commit}").decode().strip() != UPSTREAM_REVISION:
            raise ValueError("Pinned upstream commit unavailable")
        raw = self._git("ls-tree", "-r", "-z", UPSTREAM_REVISION, "--", *_ROOTS)
        entries = {}
        for entry in raw.split(b"\0"):
            if not entry:
                continue
            metadata, path = entry.split(b"\t", 1)
            mode, kind, oid = metadata.decode("ascii").split()
            name = path.decode("utf-8")
            _safe_path(name)
            if kind != "blob" or mode not in ("100644", "100755") or name in entries:
                raise ValueError(f"Unsupported upstream entry: {name}")
            entries[name] = (mode, oid)
        required = {"CLAUDE.md", "project.yaml", "LICENSE", ".claude/settings.json",
                    ".claude/skills/brainstorm/SKILL.md", ".claude/agents/creative-director.md"}
        if not required.issubset(entries):
            raise ValueError("Incomplete pinned upstream tree")
        return entries

    def _extract(self, stage: Path, expected: dict[str, tuple[str, str]]) -> dict[str, dict]:
        archive = self._git("archive", "--format=tar", UPSTREAM_REVISION, "--", *_ROOTS)
        records = {}
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tar:
            for member in tar:
                name = member.name.rstrip("/") if member.isdir() else member.name
                relative = _safe_path(name)
                target = stage.joinpath(*relative.parts)
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                if not member.isfile() or name not in expected or name in records:
                    raise ValueError(f"Unexpected archive member: {name}")
                handle = tar.extractfile(member)
                if handle is None:
                    raise ValueError(f"Missing archive bytes: {name}")
                with handle:
                    data = handle.read()
                mode, oid = expected[name]
                if _blob_hash(data) != oid:
                    raise ValueError(f"Archive differs from pinned Git blob: {name}")
                executable = mode == "100755"
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as output:
                    output.write(data)
                target.chmod(0o700 if executable else 0o600)
                records[name] = _file_record(data, executable)
        if records.keys() != expected.keys():
            raise ValueError("Archive inventory differs from pinned Git tree")
        return dict(sorted(records.items()))

    def provision(self, project_id: str) -> dict[str, Any]:
        """Provision once; refuse to overwrite any existing owner data."""
        self.workspaces.get_project(project_id)
        project = self.workspaces._project(project_id)
        source = project / "source"
        if any(source.iterdir()):
            raise ValueError("Source directory must be empty")
        expected = self._expected()
        # Exclusive claim guards concurrent provisioning. Interrupted claims are
        # deliberately not replayed; owner inspection is required.
        _publish(project / "upstream.claim.json",
                 {"schema_version": 1, "project_id": project_id,
                  "revision": UPSTREAM_REVISION, "created_at": _now()})
        stage = Path(tempfile.mkdtemp(prefix=".upstream-", dir=project))
        try:
            files = self._extract(stage, expected)
            if source.is_symlink() or not source.is_dir() or any(source.iterdir()):
                raise ValueError("Source directory changed during provisioning")
            os.replace(stage, source)
            receipt = {"schema_version": 1, "project_id": project_id,
                       "revision": UPSTREAM_REVISION, "files": files, "created_at": _now()}
            _publish(project / "upstream.json", receipt)
            return receipt
        finally:
            if stage.exists():
                shutil.rmtree(stage)

    def verify(self, project_id: str) -> dict[str, Any]:
        """Verify clean initial snapshot against both receipt and original Git blobs."""
        self.workspaces.get_project(project_id)
        project = self.workspaces._project(project_id)
        receipt = _read(project / "upstream.json")
        if receipt.get("project_id") != project_id or receipt.get("revision") != UPSTREAM_REVISION:
            raise ValueError("Upstream receipt identity mismatch")
        expected = self._expected()
        source = project / "source"
        records = {}
        for path in source.rglob("*"):
            name = path.relative_to(source).as_posix()
            _safe_path(name)
            if path.is_symlink():
                raise ValueError(f"Symlink in source: {name}")
            if path.is_dir():
                continue
            if not path.is_file() or name not in expected or path.stat().st_nlink != 1:
                raise ValueError(f"Unexpected source entry: {name}")
            data = path.read_bytes()
            mode, oid = expected[name]
            executable = bool(path.stat().st_mode & 0o100)
            if _blob_hash(data) != oid or executable != (mode == "100755"):
                raise ValueError(f"Source differs from pinned Git blob: {name}")
            records[name] = _file_record(data, executable)
        if records.keys() != expected.keys() or records != receipt.get("files"):
            raise ValueError("Source inventory or receipt mismatch")
        return receipt
