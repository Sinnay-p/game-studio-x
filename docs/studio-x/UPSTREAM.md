# M3 — provision original upstream studio workspaces

The control plane uses the existing public Claude Code Game Studios 1.3.0 commit (abc0de79d6ceb0b5d7aa693945849b3937afbe6a). It copies a pinned Git snapshot into each empty game source directory, preserving original agents, skills, hooks, scripts, configuration, templates, engine references, documentation and license. No agent prompts are reimplemented. Git metadata, GitHub workflows, Studio X control-plane code and local checkout overrides are excluded.

```python
from pathlib import Path
from studio_x.workspaces import WorkspaceStore
from studio_x.upstream import UpstreamProvisioner

store = WorkspaceStore(Path.home() / "studio-x-private")
store.create_project("alpha", "Alpha", "godot")
provisioner = UpstreamProvisioner(store, Path("/path/to/game-studio-x"))
receipt = provisioner.provision("alpha")
provisioner.verify("alpha")
```

Requires Git, a trusted checkout containing the pinned commit (not a shallow clone lacking it), and a local POSIX filesystem supporting atomic directory replacement. The archive is verified against pinned Git blob IDs and file modes; a separate receipt records SHA-256 per file. No local settings or untracked data are copied. Source must be empty. An exclusive provisioning claim prevents duplicate provisioning; an interrupted claim requires manual inspection rather than automatic destructive repair. Verification is a clean-initial-snapshot check, not an assertion that later authorized game edits are wrong.

The workspace has not yet been initialized as a Git project, configured for its selected engine, or launched through Claude Code. Original collaboration and configuration rules remain untouched. Real execution requires an isolated runtime and an explicit authorization model. The provisioning API assumes a trusted owner and is not a security sandbox against concurrent hostile filesystem changes. CI checks the actual upstream inventory using full Git history.
