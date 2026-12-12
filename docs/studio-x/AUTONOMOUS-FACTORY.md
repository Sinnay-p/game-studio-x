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

The process adapter uses the existing bounded runtime: timeout 1–300 seconds per stage, maximum 1 MB combined process output, restricted environment and temporary HOME. It is for trusted executables only, not a filesystem sandbox. The generic process adapter does not enable credentials or live Claude on its own. A separate opt-in Claude planning pilot below handles two text-only stages. No MCP tools, automated asset generation or Godot execution are enabled. Process receipts and artifact existence do not certify a playable game. Publishing remains disabled.

## Claude Code planning pilot

Install a trusted native Claude Code executable supporting the documented `--bare`, `--tools`, `--max-budget-usd` and `--no-session-persistence` flags. See https://code.claude.com/docs/en/cli-reference. Use a dedicated API key with a provider-side spending limit; configure it in your local environment (never commit it or include it in the command line). The ordinary interactive subscription session is not reused.

```sh
./studio factory prepare below-zero --idea-file /path/to/idea.md \
  --assets /path/to/references --claude "$(command -v claude)" --budget-usd 0.50
./studio factory status below-zero RUN_ID
./studio factory design below-zero RUN_ID --claude "$(command -v claude)" --budget-usd 0.50
```

`prepare` snapshots inputs and runs design then asset_plan without user prompts. It prints the run ID before calling Claude, and stops before vertical_slice. `design` resumes successful checkpoints, not failed/ambiguous claims. The per-stage estimated budget flag is required (0.01–10 USD); at most two new planning calls per prepare/design invocation. Claude's client-side estimate may exceed the cap or differ from the actual invoice; only a provider-side account limit can constrain real billing. The model receives the idea, file names, hashes, rights flags and previous brief, not actual asset pixels or source files. Only share authorized input with the provider. The prompt is passed as one local process argument, so other privileged local processes may observe it. Use a trusted local machine.

Claude is launched with a disposable HOME and working directory, no discovered project hooks or skills, no tools, no MCP, no Chrome, and no session persistence. Only the explicitly supplied Anthropic API key crosses the environment allowlist. Managed configuration and the trusted executable remain outside this control plane's guarantees; this is NOT an OS security sandbox. Raw provider stdout/stderr and the API key are not persisted. The validated text artifacts and process/estimated-cost receipt are stored in the private run. Invalid, missing, over-budget or unsuccessful results fail closed. No claim of live model execution until a real local run has been observed; CI uses fixture responses and real credential-isolation subprocess tests.

## Next implementation gates

1. Shared project-level lock with interactive launchers; cancellation and explicit interrupted-claim reconciliation.
2. Verify one live planning run and provider-side cost policy; add OS-isolated write-capable Claude adapter with controlled tool permissions, then prove a real game build. The current planning pilot intentionally cannot write game code.
3. Asset provider adapters and rights metadata; real Godot vertical slice and independent headless QA; bounded repair and retest.
4. Command Center one-brief intake and live status, then local candidate export. Human playtest and separate publication authorization.

Keep original upstream workflows unchanged. No private game data belongs in this public repo.
