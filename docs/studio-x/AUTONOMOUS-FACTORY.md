# Autonomous Factory V1

This additive pilot accepts one idea and optional reference directory for an existing private Godot workspace. It does not change the original studio's collaboration policy or interactive sessions.

```sh
./studio create below-zero --title "Below Zero" --engine godot
./studio provision below-zero
./studio factory plan below-zero --idea "Side-view survival with hero abilities and waves" --assets /absolute/path/to/references
./studio factory status below-zero RUN_ID
./studio factory run below-zero RUN_ID --adapter /absolute/path/to/trusted-adapter
```

The plan command snapshots references and hashes them. Rights remain unverified. Supply only authorized references, never credentials. The factory stores inputs, claims, outputs and receipts under the private workspace's runs/factory-RUN_ID directory. Stages are design, asset_plan, vertical_slice, qa and package. A trusted adapter receives two positional arguments: absolute request JSON and output directory. It must return JSON on stdout with status succeeded or failed and an artifacts array of canonical relative output filenames. A successful result requires at least one regular artifact. Outputs and input snapshots are rechecked on status/resume. A run skips completed stages and stops on failed or interrupted claims. No automatic replay of ambiguous work. Inspect interrupted runs before starting a replacement; never run interactive Claude or another factory run against the same game concurrently. Current stage claim excludes duplicate execution of that stage only, not project-wide writers.

The process adapter uses the existing bounded runtime: timeout 1–300 seconds per stage, maximum 1 MB combined process output, restricted environment and temporary HOME. It is for trusted executables only, not a filesystem sandbox. No authenticated Claude adapter is bundled; no provider credentials, MCP tools, model spend, automated asset generation or Godot execution are enabled by this PR. Process receipts and artifact existence do not certify a playable game. Publishing remains disabled.

## Next implementation gates

1. Shared project-level lock with interactive launchers; cancellation and explicit interrupted-claim reconciliation.
2. Credential-scoped, isolated Claude Code adapter with explicit tool permissions and enforced budget; prove one live design stage.
3. Asset provider adapters and rights metadata; real Godot vertical slice and independent headless QA; bounded repair and retest.
4. Command Center one-brief intake and live status, then local candidate export. Human playtest and separate publication authorization.

Keep original upstream workflows unchanged. No private game data belongs in this public repo.
