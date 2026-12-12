"""Explicit trusted local adapter protocol; not a sandbox or live Claude integration."""
import json
from pathlib import Path

from studio_x.execution import ExecutionPolicy
from studio_x.process_runtime import run_trusted_process
from studio_x.workspaces import _publish


class TrustedAdapter:
    def __init__(self, executable: Path, timeout: int = 300):
        if not executable.is_absolute():
            raise ValueError("Adapter must be an absolute executable path")
        self.executable = executable.resolve(strict=True)
        self.policy = ExecutionPolicy(timeout_seconds=timeout, max_output_bytes=1000000)

    def __call__(self, stage, request, output):
        path = output.parent / "adapter-request.json"
        _publish(path, {"schema_version": 1, "stage": stage, **request})
        result = run_trusted_process(
            [str(self.executable), str(path), str(output)],
            Path(request["source"]), self.policy,
        )
        _publish(output.parent / "process.json", {
            "schema_version": 1, "status": result.status,
            "exit_code": result.exit_code, "elapsed_seconds": result.elapsed_seconds,
            "observed_output_bytes": result.observed_output_bytes,
        })
        if result.status != "succeeded":
            return {"status": "failed", "artifacts": []}
        # stdout is a strict JSON result, not a command or a source of authority.
        try:
            return json.loads(result.stdout)
        except (UnicodeError, ValueError):
            return {"status": "failed", "artifacts": []}
