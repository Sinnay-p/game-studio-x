# M3 — bounded execution protocol (first slice)

The control plane now has a fixture-only request / claim / receipt interface. A request records the project, run, task, policy, mode and digest. An exclusive claim prevents automatic duplicate execution. The terminal receipt binds both request and claim digests. Reopening reports planned, claimed_without_receipt or terminal. Interrupted claims remain unresolved until explicitly reconciled; there is no automatic replay.

```python
from studio_x.workspaces import WorkspaceStore
from studio_x.execution import ExecutionStore, ExecutionPolicy, FixtureProvider
from pathlib import Path

workspaces = WorkspaceStore(Path.home() / "studio-x-private")
store = ExecutionStore(workspaces)
run = workspaces.create_run("alpha", "prototype")
request = store.plan("alpha", run["id"], "draft brief", ExecutionPolicy())
receipt = store.execute_fixture("alpha", run["id"], request["id"], FixtureProvider("example"))
```

Fixture output is inert supplied text, never a subprocess, callback, model or tool. Output byte budget is enforced before publishing output; the timeout is a validated declaration only, not a runtime timeout implementation. External spend is zero and tools are empty. Fixture success is not a real agent result or a completed game. The existing run remains planned.

Before enabling real execution: provision disposable upstream game scaffolds, explicit owner authorization bound to exact inputs and capability manifest, OS-enforced isolation (filesystem, environment, process tree, network), real timeout/cancellation and bounded streaming output, provider-specific budget enforcement, credential handling, actual receipts and interruption reconciliation. No unrestricted shell or host credentials. No real Claude Code execution is claimed. Hashes detect accidental changes, not malicious local owners. No private code or assets are copied. Rollback: revert additive code, retain private records.
