# M2 — private local workspaces (first slice)

The public control-plane code stores game data outside Git checkouts. Choose a private root whose parent already exists. The local store is a trusted-owner filesystem API, not a sandbox against malicious concurrent filesystem changes or arbitrary engine code. It rejects Git checkout roots (including worktree markers), path traversal and symlinked managed directories/records; use separate OS permissions for untrusted users or execution in later milestones.

```sh
python3 -m studio_x.workspaces --root "$HOME/studio-x-private" create alpha --title "Alpha" --engine godot
python3 -m studio_x.workspaces --root "$HOME/studio-x-private" create beta --title "Beta" --engine web
python3 -m studio_x.workspaces --root "$HOME/studio-x-private" list
python3 -m studio_x.workspaces --root "$HOME/studio-x-private" run-create alpha prototype
python3 -m studio_x.workspaces --root "$HOME/studio-x-private" run-list alpha
```

Each project contains project.json and separate source/, artifacts/, approvals/ and runs/ directories. Its engine field is intent only; upstream project.yaml remains the authority once a game workspace is scaffolded. No upstream config resolver is duplicated. Run IDs are generated, bound to their project, and records are immutable in this slice. Status planned never means executed. Record publication uses same-directory temporary files and an exclusive hard link; use a local filesystem supporting hard links. Incomplete project initialization fails closed and needs manual inspection; no automatic deletion or repair. No model, network, game scaffold, or artifact approval occurs yet.

M2 remaining: approved artifact registration and hashes, append-only execution checkpoints and recovery semantics, actual per-game upstream scaffold/config compatibility, stronger isolation tests before agent execution. Keep private games and secrets outside the public fork. Rollback: revert the additive changes; private workspace records are not deleted.

## Evidence and planning recovery

`EvidenceStore(WorkspaceStore(root))` registers single-file artifacts already present in the owning project's artifacts directory. `register` records SHA-256 and size; `verify_artifact` rehashes the bytes; `approve` records an explicit local reviewer attestation; `verify_approval` rechecks the exact artifact record and current bytes. Changed bytes require a new artifact and approval. A reviewer label is not authenticated identity or permission to execute, spend or publish.

`checkpoint(project_id, run_id, expected_sequence, note)` appends an immutable planning note with a predecessor digest. `checkpoints` reloads the committed history and rejects gaps or mismatches. Reopen after stale sequence errors. Temporary files left by interruption are ignored. The hash chain detects accidental edits, not a malicious owner able to rewrite or truncate the entire journal. Run state remains planned; actual execution receipts and resume semantics belong to M3.

This API is for trusted local users, not a hostile-process sandbox. It does not snapshot bytes into immutable storage; verify at use and isolate any future executable input. Single portable filenames only, no symbolic or hard-linked artifact files. No provider or game execution. CLI exposure and per-game upstream scaffold compatibility remain follow-up work.
