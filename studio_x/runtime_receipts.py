"""Durable receipts for one fixed, trusted local diagnostic.

Not a model provider, arbitrary-command launcher, or OS sandbox.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import json
from pathlib import Path
import subprocess
import sys
from typing import Any
from uuid import uuid4

from studio_x.execution import ExecutionPolicy, _sealed, _verify
from studio_x.process_runtime import run_trusted_process
from studio_x.workspaces import WorkspaceStore, _directory, _now, _publish, _read, _run_id

_MODE = "local_diagnostic"
_PROGRAM = "print('studio-x runtime ready')"


def _argv() -> list[str]:
    return [str(Path(sys.executable).resolve(strict=True)), "-I", "-S", "-c", _PROGRAM]


class _Cancellation:
    """Poll the persisted cancellation request, including from another process."""

    def __init__(self, path: Path, request: dict[str, Any]):
        self.path = path
        self.request = request

    def is_set(self) -> bool:
        try:
            record = _read(self.path)
        except FileNotFoundError:
            return False
        _verify(record)
        if record.get("request_sha256") != self.request["sha256"]:
            raise ValueError("Cancellation request mismatch")
        return True


class DiagnosticRuntime:
    """Plan, claim, cancel, execute and reopen a fixed local diagnostic."""

    def __init__(self, workspaces: WorkspaceStore):
        self.workspaces = workspaces

    def _folder(self, project_id: str, run_id: str, *, create=False) -> Path:
        self.workspaces.get_run(project_id, run_id)
        return _directory(self.workspaces._project(project_id) / "runs" / f"{run_id}.diagnostics",
                          create=create)

    def _path(self, project_id: str, run_id: str, request_id: str) -> Path:
        return _directory(self._folder(project_id, run_id) / _run_id(request_id))

    def plan(self, project_id: str, run_id: str, policy: ExecutionPolicy) -> dict[str, Any]:
        """Persist the exact fixed command, working directory and policy."""
        if type(policy) is not ExecutionPolicy:
            raise ValueError("Expected execution policy")
        folder = self._folder(project_id, run_id, create=True)
        request_id = uuid4().hex
        path = folder / request_id
        path.mkdir(mode=0o700)
        record = _sealed({"schema_version": 1, "id": request_id, "project_id": project_id,
                          "run_id": run_id, "mode": _MODE, "argv": _argv(),
                          "cwd": str(self.workspaces._project(project_id) / "source"),
                          "policy": {"timeout_seconds": policy.timeout_seconds,
                                     "max_output_bytes": policy.max_output_bytes},
                          "created_at": _now()})
        _publish(path / "request.json", record)
        return record

    def _request(self, project_id: str, run_id: str, request_id: str) -> dict[str, Any]:
        record = _read(self._path(project_id, run_id, request_id) / "request.json")
        _verify(record)
        if (record.get("project_id"), record.get("run_id"), record.get("id"), record.get("mode")) != (
                project_id, run_id, request_id, _MODE):
            raise ValueError("Diagnostic request identity mismatch")
        if record.get("cwd") != str(self.workspaces._project(project_id) / "source"):
            raise ValueError("Diagnostic working directory mismatch")
        argv = record.get("argv")
        if (not isinstance(argv, list) or len(argv) != 5
                or not isinstance(argv[0], str) or not Path(argv[0]).is_absolute()
                or argv[1:] != ["-I", "-S", "-c", _PROGRAM]):
            raise ValueError("Unexpected diagnostic command")
        self._policy(record)
        return record

    @staticmethod
    def _policy(record: dict[str, Any]) -> ExecutionPolicy:
        policy = record.get("policy")
        if not isinstance(policy, dict):
            raise ValueError("Invalid diagnostic policy")
        return ExecutionPolicy(policy.get("timeout_seconds"), policy.get("max_output_bytes"))

    def claim(self, project_id: str, run_id: str, request_id: str) -> dict[str, Any]:
        """Create an exclusive, persistent claim; never retry implicitly."""
        request = self._request(project_id, run_id, request_id)
        claim = _sealed({"schema_version": 1, "request_sha256": request["sha256"],
                         "claimed_at": _now()})
        _publish(self._path(project_id, run_id, request_id) / "claim.json", claim)
        return claim

    @staticmethod
    def _claim(path: Path, request: dict[str, Any]) -> dict[str, Any]:
        claim = _read(path / "claim.json")
        _verify(claim)
        if claim.get("request_sha256") != request["sha256"]:
            raise ValueError("Diagnostic claim mismatch")
        return claim

    def cancel(self, project_id: str, run_id: str, request_id: str) -> dict[str, Any]:
        """Persist an idempotent cancellation request, not a guarantee of termination."""
        request = self._request(project_id, run_id, request_id)
        path = self._path(project_id, run_id, request_id)
        if (path / "receipt.json").exists() or (path / "receipt.json").is_symlink():
            raise ValueError("Diagnostic already terminal")
        marker = path / "cancel.json"
        record = _sealed({"schema_version": 1, "request_sha256": request["sha256"],
                          "requested_at": _now()})
        try:
            _publish(marker, record)
        except FileExistsError:
            _Cancellation(marker, request).is_set()
            record = _read(marker)
        return record

    def execute(self, project_id: str, run_id: str, request_id: str) -> dict[str, Any]:
        """Run the fixed diagnostic once and persist observed binary output."""
        request = self._request(project_id, run_id, request_id)
        if request["argv"] != _argv():
            raise ValueError("Interpreter changed; create a new diagnostic request")
        path = self._path(project_id, run_id, request_id)
        claim = self.claim(project_id, run_id, request_id)
        # Unexpected supervisor or startup errors intentionally leave a claim
        # without receipt. A caller must inspect; no implicit replay.
        result = run_trusted_process(request["argv"], Path(request["cwd"]),
                                     self._policy(request),
                                     cancel=_Cancellation(path / "cancel.json", request))
        receipt = _sealed({"schema_version": 1, "mode": _MODE, "project_id": project_id,
                           "run_id": run_id, "request_id": request_id,
                           "request_sha256": request["sha256"], "claim_sha256": claim["sha256"],
                           "status": result.status, "exit_code": result.exit_code,
                           "stdout_b64": base64.b64encode(result.stdout).decode("ascii"),
                           "stderr_b64": base64.b64encode(result.stderr).decode("ascii"),
                           "observed_output_bytes": result.observed_output_bytes,
                           "elapsed_seconds": result.elapsed_seconds,
                           "model_invoked": False, "finished_at": _now()})
        _publish(path / "receipt.json", receipt)
        return receipt

    def _receipt(self, path: Path, request: dict[str, Any]) -> dict[str, Any]:
        claim = self._claim(path, request)
        record = _read(path / "receipt.json")
        _verify(record)
        if (record.get("project_id"), record.get("run_id"), record.get("request_id"),
                record.get("request_sha256"), record.get("claim_sha256"), record.get("mode")) != (
                request["project_id"], request["run_id"], request["id"],
                request["sha256"], claim["sha256"], _MODE):
            raise ValueError("Diagnostic receipt identity mismatch")
        if record.get("model_invoked") is not False:
            raise ValueError("Invalid diagnostic mode")
        status = record.get("status")
        if status not in {"succeeded", "failed", "cancelled", "timed_out", "output_limit"}:
            raise ValueError("Invalid diagnostic status")
        try:
            output = sum(len(base64.b64decode(record[key], validate=True))
                         for key in ("stdout_b64", "stderr_b64"))
        except (TypeError, KeyError, ValueError, binascii.Error) as exc:
            raise ValueError("Invalid diagnostic output") from exc
        limit = self._policy(request).max_output_bytes
        observed = record.get("observed_output_bytes")
        if (type(observed) is not int or observed < output or output > limit
                or (status == "output_limit" and (output != 0 or observed <= limit))
                or (status != "output_limit" and observed != output)):
            raise ValueError("Invalid diagnostic output accounting")
        code = record.get("exit_code")
        if ((status == "succeeded" and code != 0)
                or (status == "failed" and (type(code) is not int or code == 0))
                or (code is None and status != "cancelled")):
            raise ValueError("Invalid diagnostic exit code")
        return record

    def inspect(self, project_id: str, run_id: str, request_id: str) -> dict[str, Any]:
        """Report observed persistent state without starting or replaying anything."""
        request = self._request(project_id, run_id, request_id)
        path = self._path(project_id, run_id, request_id)
        if (path / "receipt.json").exists() or (path / "receipt.json").is_symlink():
            return {"state": "terminal", "receipt": self._receipt(path, request)}
        claimed = (path / "claim.json").exists() or (path / "claim.json").is_symlink()
        if claimed:
            self._claim(path, request)
        cancelled = _Cancellation(path / "cancel.json", request).is_set()
        if cancelled:
            return {"state": "cancel_requested", "claimed": claimed}
        return {"state": "claimed_without_receipt" if claimed else "planned"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("plan", "execute", "inspect", "cancel"):
        sub = commands.add_parser(command)
        sub.add_argument("project_id")
        sub.add_argument("run_id")
        if command == "plan":
            sub.add_argument("--timeout-seconds", type=int, default=30)
            sub.add_argument("--max-output-bytes", type=int, default=65536)
        else:
            sub.add_argument("request_id")
    args = parser.parse_args()
    try:
        runtime = DiagnosticRuntime(WorkspaceStore(args.root))
        if args.command == "plan":
            result = runtime.plan(args.project_id, args.run_id,
                                  ExecutionPolicy(args.timeout_seconds, args.max_output_bytes))
        else:
            result = getattr(runtime, args.command)(args.project_id, args.run_id, args.request_id)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"diagnostic error: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
