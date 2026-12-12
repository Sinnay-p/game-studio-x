"""Bounded POSIX process supervision for explicitly trusted local commands.

Not an agent sandbox: the child still has the operator's OS permissions.
Never pass model-produced commands or untrusted executables to this interface.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import selectors
import signal
import subprocess
import tempfile
from threading import Event
import time
from typing import Sequence

from studio_x.execution import ExecutionPolicy


@dataclass(frozen=True)
class ProcessResult:
    """Observed process outcome; no claim of model execution or spend."""

    status: str
    exit_code: int | None
    stdout: bytes
    stderr: bytes
    observed_output_bytes: int
    elapsed_seconds: float


def _kill_group(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def run_trusted_process(argv: Sequence[str], cwd: Path, policy: ExecutionPolicy,
                        *, cancel: Event | None = None,
                        anthropic_api_key: str | None = None) -> ProcessResult:
    """Run a trusted explicit executable with wall-clock and combined output bounds.

    Uses a new POSIX session, an allowlisted environment and a temporary HOME.
    Cancellation and limit violations kill the process group. Output is discarded
    if it exceeds the budget. This is supervision, not filesystem/network isolation.
    """
    if os.name != "posix":
        raise ValueError("POSIX process groups are required")
    if anthropic_api_key is not None and (not isinstance(anthropic_api_key, str)
            or not anthropic_api_key.strip() or len(anthropic_api_key) > 4096
            or any(c in anthropic_api_key for c in ('\x00', '\r', '\n'))):
        raise ValueError("Invalid explicitly supplied API credential")
    if type(policy) is not ExecutionPolicy:
        raise ValueError("Expected execution policy")
    if (isinstance(argv, (str, bytes)) or not argv
            or any(not isinstance(arg, str) or "\0" in arg for arg in argv)
            or not Path(argv[0]).is_absolute()):
        raise ValueError("Expected an explicit absolute executable and argument vector")
    executable = Path(argv[0]).resolve(strict=True)
    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise ValueError("Expected executable file")
    directory = Path(cwd).resolve(strict=True)
    if not directory.is_dir():
        raise ValueError("Expected working directory")
    args = [str(executable), *argv[1:]]
    started = time.monotonic()
    if cancel is not None and cancel.is_set():
        return ProcessResult("cancelled", None, b"", b"", 0, time.monotonic() - started)
    deadline = started + policy.timeout_seconds
    buffers = {"stdout": bytearray(), "stderr": bytearray()}
    observed = 0
    stop = None
    with tempfile.TemporaryDirectory(prefix="studio-x-home-") as home:
        env = {"HOME": home, "PATH": os.defpath, "LANG": "C", "LC_ALL": "C",
               "TMPDIR": home}
        if anthropic_api_key is not None:
            env["ANTHROPIC_API_KEY"] = anthropic_api_key
        with subprocess.Popen(args, cwd=directory, env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              start_new_session=True, close_fds=True) as process:
            try:
                with selectors.DefaultSelector() as selector:
                    selector.register(process.stdout, selectors.EVENT_READ, "stdout")
                    selector.register(process.stderr, selectors.EVENT_READ, "stderr")
                    while True:
                        if cancel is not None and cancel.is_set():
                            stop = "cancelled"
                            break
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            stop = "timed_out"
                            break
                        if not selector.get_map():
                            if process.poll() is not None:
                                break
                            time.sleep(min(0.05, remaining))
                            continue
                        for key, _ in selector.select(min(0.05, remaining)):
                            # Read at most one byte beyond the total output budget.
                            chunk = os.read(key.fd, min(65536, policy.max_output_bytes - observed + 1))
                            if not chunk:
                                selector.unregister(key.fileobj)
                                continue
                            observed += len(chunk)
                            if observed > policy.max_output_bytes:
                                stop = "output_limit"
                                break
                            buffers[key.data].extend(chunk)
                        if stop is not None:
                            break
            finally:
                # Do not reap the leader before terminating on a limit violation;
                # descendants may still hold the capture pipes open.
                if stop is not None or process.returncode is None:
                    _kill_group(process)
                process.wait(timeout=3)
            code = process.returncode
    if stop == "output_limit":
        buffers = {"stdout": bytearray(), "stderr": bytearray()}
    return ProcessResult(stop or ("succeeded" if code == 0 else "failed"), code,
                         bytes(buffers["stdout"]), bytes(buffers["stderr"]), observed,
                         time.monotonic() - started)
