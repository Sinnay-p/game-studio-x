"""Immutable local evidence, exact-byte approvals and planned-run checkpoint journals.

These records are owner attestations, not authenticated identities or execution grants.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Any
from uuid import uuid4

from studio_x.workspaces import (
    WorkspaceStore, _directory, _label, _now, _publish, _read, _run_id,
)


def _filename(name: str) -> str:
    if (not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,199}", name)
            or name.endswith(".") or name.split(".")[0].lower() in
            {"con", "prn", "aux", "nul", *(f"{p}{i}" for p in ("com", "lpt") for i in range(1, 10))}):
        raise ValueError("Artifact must be a portable single filename")
    return name


def _digest(path: Path) -> tuple[str, int]:
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Expected regular, non-linked artifact")
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def _hash(record: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(record, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True).encode("utf-8")).hexdigest()


class EvidenceStore:
    """Manage evidence within an existing trusted-owner WorkspaceStore."""

    def __init__(self, workspaces: WorkspaceStore):
        self.workspaces = workspaces

    def _project(self, project_id: str) -> Path:
        self.workspaces.get_project(project_id)
        return self.workspaces._project(project_id)

    def _registry(self, project_id: str, *, create: bool = False) -> Path:
        return _directory(self._project(project_id) / "artifacts" / ".registry", create=create)

    def register(self, project_id: str, filename: str) -> dict[str, Any]:
        """Register bytes currently present in a project's artifacts directory."""
        name = _filename(filename)
        folder = self._project(project_id) / "artifacts"
        digest, size = _digest(folder / name)
        record = {"schema_version": 1, "id": uuid4().hex, "project_id": project_id,
                  "filename": name, "sha256": digest, "size": size, "created_at": _now()}
        _publish(self._registry(project_id, create=True) / f"{record['id']}.json", record)
        return record

    def verify_artifact(self, project_id: str, artifact_id: str) -> dict[str, Any]:
        """Rehash current bytes; a changed or missing artifact invalidates the record."""
        name = _run_id(artifact_id)
        record = _read(self._registry(project_id) / f"{name}.json")
        if record.get("id") != name or record.get("project_id") != project_id:
            raise ValueError("Artifact identity mismatch")
        filename = _filename(record.get("filename"))
        digest, size = _digest(self._project(project_id) / "artifacts" / filename)
        if record.get("sha256") != digest or record.get("size") != size:
            raise ValueError("Artifact bytes changed; register a new version")
        return record

    def approve(self, project_id: str, artifact_id: str, reviewer: str) -> dict[str, Any]:
        """Record a local review attestation for the verified artifact version."""
        reviewer = _label(reviewer, "reviewer")
        artifact = self.verify_artifact(project_id, artifact_id)
        record = {"schema_version": 1, "id": uuid4().hex, "project_id": project_id,
                  "artifact_id": artifact_id, "artifact_sha256": artifact["sha256"],
                  "artifact_record_sha256": _hash(artifact), "reviewer": reviewer,
                  "created_at": _now(), "scope": "artifact_review"}
        _publish(self._project(project_id) / "approvals" / f"{record['id']}.json", record)
        return record

    def verify_approval(self, project_id: str, approval_id: str) -> dict[str, Any]:
        """Verify project binding and current bytes; never authorize execution or release."""
        name = _run_id(approval_id)
        record = _read(self._project(project_id) / "approvals" / f"{name}.json")
        if (record.get("id") != name or record.get("project_id") != project_id
                or record.get("scope") != "artifact_review"):
            raise ValueError("Approval identity or scope mismatch")
        _label(record.get("reviewer"), "reviewer")
        artifact = self.verify_artifact(project_id, record.get("artifact_id"))
        if (record.get("artifact_sha256") != artifact["sha256"]
                or record.get("artifact_record_sha256") != _hash(artifact)):
            raise ValueError("Approval is not bound to current artifact version")
        return record

    def _journal(self, project_id: str, run_id: str, *, create: bool = False) -> Path:
        self.workspaces.get_run(project_id, run_id)
        return _directory(self._project(project_id) / "runs" / f"{run_id}.checkpoints",
                          create=create)

    def checkpoints(self, project_id: str, run_id: str) -> list[dict[str, Any]]:
        """Reopen committed checkpoints, rejecting gaps, identity and hash mismatches."""
        # Validate the run before treating a missing journal as empty.
        self.workspaces.get_run(project_id, run_id)
        try:
            folder = self._journal(project_id, run_id)
        except FileNotFoundError:
            return []
        records = []
        previous = None
        for seq, path in enumerate(sorted(folder.glob("*.json")), 1):
            record = _read(path)
            digest = record.get("sha256")
            body = {key: value for key, value in record.items() if key != "sha256"}
            if (path.name != f"{seq:08d}.json" or record.get("sequence") != seq
                    or record.get("project_id") != project_id or record.get("run_id") != run_id
                    or record.get("previous_sha256") != previous or digest != _hash(body)
                    or record.get("kind") != "planning_note"):
                raise ValueError("Invalid checkpoint chain")
            _label(record.get("note"), "note")
            records.append(record)
            previous = digest
        return records

    def checkpoint(self, project_id: str, run_id: str, expected_sequence: int,
                   note: str) -> dict[str, Any]:
        """Append a planning checkpoint using optimistic concurrency, never execute a task."""
        note = _label(note, "note")
        records = self.checkpoints(project_id, run_id)
        if type(expected_sequence) is not int or expected_sequence != len(records):
            raise ValueError("Stale checkpoint sequence; reopen the run")
        sequence = expected_sequence + 1
        if sequence > 99999999:
            raise ValueError("Checkpoint sequence limit reached")
        record = {"schema_version": 1, "project_id": project_id, "run_id": run_id,
                  "sequence": sequence, "kind": "planning_note", "note": note,
                  "previous_sha256": records[-1]["sha256"] if records else None,
                  "created_at": _now()}
        record["sha256"] = _hash(record)
        folder = self._journal(project_id, run_id, create=True)
        try:
            _publish(folder / f"{sequence:08d}.json", record)
        except FileExistsError as exc:
            raise ValueError("Concurrent checkpoint; reopen the run") from exc
        return record
