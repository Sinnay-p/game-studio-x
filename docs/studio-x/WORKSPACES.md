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
