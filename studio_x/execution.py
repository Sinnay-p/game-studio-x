"""Durable execution protocol pilot. Only inert fixture data is accepted."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from studio_x.evidence import _hash
from studio_x.workspaces import (
    WorkspaceStore, _directory, _label, _now, _publish, _read, _run_id,
)


@dataclass(frozen=True)
class ExecutionPolicy:
    """Declared future timeout and enforced fixture output limit; no external spend."""

    timeout_seconds: int = 30
    max_output_bytes: int = 65536

    def __post_init__(self):
        if type(self.timeout_seconds) is not int or not 1 <= self.timeout_seconds <= 300:
            raise ValueError("Timeout must be an integer from 1 to 300 seconds")
        if type(self.max_output_bytes) is not int or not 1 <= self.max_output_bytes <= 1000000:
            raise ValueError("Output budget must be an integer from 1 to 1000000 bytes")


@dataclass(frozen=True)
class FixtureProvider:
    """Inert text fixture, not a callable or a real model provider."""

    output: str

    def __post_init__(self):
        if type(self.output) is not str:
            raise ValueError("Fixture output must be text")


def _sealed(record: dict[str, Any]) -> dict[str, Any]:
    return {**record, "sha256": _hash(record)}


def _verify(record: dict[str, Any]) -> None:
    if record.get("sha256") != _hash({k: v for k, v in record.items() if k != "sha256"}):
        raise ValueError("Execution record digest mismatch")


class ExecutionStore:
    """Persist plans and exclusive execution claims inside the owning run."""

    def __init__(self, workspaces: WorkspaceStore):
        self.workspaces = workspaces

    def _folder(self, project_id: str, run_id: str, *, create=False) -> Path:
        self.workspaces.get_run(project_id, run_id)
        return _directory(self.workspaces._project(project_id) / "runs" / f"{run_id}.execution",
                          create=create)

    def _request_dir(self, project_id: str, run_id: str, request_id: str) -> Path:
        return _directory(self._folder(project_id, run_id) / _run_id(request_id))

    def plan(self, project_id: str, run_id: str, task: str,
             policy: ExecutionPolicy) -> dict[str, Any]:
        """Record a fixture-only plan, with zero tool grants and zero external budget."""
        task = _label(task, "task")
        if type(policy) is not ExecutionPolicy:
            raise ValueError("Expected execution policy")
        folder = self._folder(project_id, run_id, create=True)
        request_id = uuid4().hex
        path = folder / request_id
        path.mkdir(mode=0o700)
        record = _sealed({"schema_version": 1, "id": request_id, "project_id": project_id,
                          "run_id": run_id, "task": task, "mode": "fixture",
                          "policy": {"timeout_seconds": policy.timeout_seconds,
                                     "max_output_bytes": policy.max_output_bytes,
                                     "external_spend": 0, "allowed_tools": []},
                          "created_at": _now()})
        _publish(path / "request.json", record)
        return record

    def _request(self, project_id: str, run_id: str, request_id: str) -> dict[str, Any]:
        record = _read(self._request_dir(project_id, run_id, request_id) / "request.json")
        _verify(record)
        if (record.get("id"), record.get("project_id"), record.get("run_id"), record.get("mode")) != (
                request_id, project_id, run_id, "fixture"):
            raise ValueError("Execution request identity or mode mismatch")
        _label(record.get("task"), "task")
        policy = record.get("policy")
        if not isinstance(policy, dict) or policy.get("external_spend") != 0 or policy.get("allowed_tools") != []:
            raise ValueError("Invalid fixture policy")
        ExecutionPolicy(policy.get("timeout_seconds"), policy.get("max_output_bytes"))
        return record

    def claim(self, project_id: str, run_id: str, request_id: str) -> dict[str, Any]:
        """Reserve the request once; a claim without receipt is never silently replayed."""
        request = self._request(project_id, run_id, request_id)
        claim = _sealed({"schema_version": 1, "request_sha256": request["sha256"],
                         "claimed_at": _now()})
        _publish(self._request_dir(project_id, run_id, request_id) / "claim.json", claim)
        return claim

    def _claim(self, project_id: str, run_id: str, request_id: str, request: dict) -> dict:
        claim = _read(self._request_dir(project_id, run_id, request_id) / "claim.json")
        _verify(claim)
        if claim.get("request_sha256") != request["sha256"]:
            raise ValueError("Claim does not match request")
        return claim

    def execute_fixture(self, project_id: str, run_id: str, request_id: str,
                        provider: FixtureProvider) -> dict[str, Any]:
        """Publish a single fixture receipt. No subprocess, tool call, or network access."""
        if type(provider) is not FixtureProvider:
            raise ValueError("Only inert fixture provider is supported")
        request = self._request(project_id, run_id, request_id)
        claim = self.claim(project_id, run_id, request_id)
        output = provider.output.encode("utf-8")
        fits = len(output) <= request["policy"]["max_output_bytes"]
        result = {"schema_version": 1, "project_id": project_id, "run_id": run_id,
                  "request_id": request_id, "request_sha256": request["sha256"],
                  "claim_sha256": claim["sha256"], "mode": "fixture",
                  "external_spend": 0, "finished_at": _now(),
                  "status": "fixture_succeeded" if fits else "fixture_failed"}
        if fits:
            result["output"] = provider.output
        else:
            result["reason"] = "output_limit"
        receipt = _sealed(result)
        _publish(self._request_dir(project_id, run_id, request_id) / "receipt.json", receipt)
        return receipt

    def get_receipt(self, project_id: str, run_id: str, request_id: str) -> dict[str, Any]:
        """Verify request, claim and terminal receipt before returning a result."""
        request = self._request(project_id, run_id, request_id)
        claim = self._claim(project_id, run_id, request_id, request)
        record = _read(self._request_dir(project_id, run_id, request_id) / "receipt.json")
        _verify(record)
        if (record.get("project_id"), record.get("run_id"), record.get("request_id"),
                record.get("request_sha256"), record.get("claim_sha256"), record.get("mode")) != (
                project_id, run_id, request_id, request["sha256"], claim["sha256"], "fixture"):
            raise ValueError("Receipt identity mismatch")
        if record.get("external_spend") != 0:
            raise ValueError("Invalid fixture spend")
        if record.get("status") == "fixture_succeeded":
            output = record.get("output")
            if not isinstance(output, str) or len(output.encode("utf-8")) > request["policy"]["max_output_bytes"]:
                raise ValueError("Invalid fixture output")
        elif record.get("status") != "fixture_failed" or record.get("reason") != "output_limit" or "output" in record:
            raise ValueError("Invalid fixture receipt status")
        return record

    def inspect(self, project_id: str, run_id: str, request_id: str) -> dict[str, Any]:
        """Report persisted state without performing any execution or recovery."""
        request = self._request(project_id, run_id, request_id)
        folder = self._request_dir(project_id, run_id, request_id)
        if (folder / "receipt.json").exists() or (folder / "receipt.json").is_symlink():
            return {"state": "terminal", "receipt": self.get_receipt(project_id, run_id, request_id)}
        if (folder / "claim.json").exists() or (folder / "claim.json").is_symlink():
            self._claim(project_id, run_id, request_id, request)
            return {"state": "claimed_without_receipt"}
        return {"state": "planned"}
