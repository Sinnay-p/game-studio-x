# M3 — bounded local process supervision

`studio_x.process_runtime.run_trusted_process` runs an explicitly trusted absolute executable and argument vector on a POSIX host. It does not interpret shell text. It enforces wall-clock timeout, combined stdout/stderr byte budget, caller cancellation, and process-group termination on a limit violation. Child environment is allowlisted (no inherited API tokens), HOME and TMPDIR are temporary, stdin is closed, and output is captured as bytes. Results distinguish success, nonzero exit, timeout, cancellation and output overflow; overflow discards captured output. The observed byte count is a lower bound when output is stopped early.

Example (trusted diagnostic only, from the control-plane checkout):

```sh
python - <<'PY'
import sys
from pathlib import Path
from studio_x.execution import ExecutionPolicy
from studio_x.process_runtime import run_trusted_process
result = run_trusted_process([sys.executable, "-I", "-c", "print('runtime ready')"],
                             Path.cwd(), ExecutionPolicy(timeout_seconds=5))
print(result)
PY
```

This is not a security sandbox. A child retains the operator's OS permissions, including filesystem and network access. A descendant that starts a new session can escape group termination; a background descendant that closes inherited pipes can outlive a normally completed command. The timeout bounds supervision after process creation and cleanup is best effort. Use only trusted commands. No arbitrary model-produced commands, hooks or real Claude invocations are wired to this interface. The temporary HOME is not a filesystem isolation boundary. Process startup errors propagate; durable execution receipts, cross-process cancellation, actual cost enforcement and an isolated live provider adapter remain follow-ups. No new dependencies.

CI exercises actual subprocesses, not only fixture outputs. The original framework and interactive handoff remain unchanged.
