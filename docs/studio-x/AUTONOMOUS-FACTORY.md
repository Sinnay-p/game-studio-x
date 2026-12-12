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

The process adapter uses the existing bounded runtime: timeout 1–300 seconds per stage, maximum 1 MB combined process output, restricted environment and temporary HOME. It is for trusted executables only, not a filesystem sandbox. The generic process adapter does not enable credentials or live Claude on its own. A separate opt-in Claude planning pilot below handles two text-only stages. No MCP tools are enabled; optional asset generation is described below. The optional full build below runs Godot only in an explicitly selected offline container. Process receipts and artifact existence do not certify a playable game. Publishing remains disabled.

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

## Full Godot factory build (experimental)

Provision a trusted local Godot 4 editor image containing /bin/sh, coreutils and the Godot editor binary at /usr/local/bin/godot. Use a non-root macOS/Linux operator and a trusted local Docker daemon. The image must already exist locally; Studio X never pulls it. Get its content ID using `docker image inspect --format '{{.Id}}' YOUR_TRUSTED_IMAGE`. If Docker Desktop uses a different Unix socket, pass `--docker-socket "$HOME/.docker/run/docker.sock"`. The CLI preflights the image before incurring model spend.

```sh
./studio factory build below-zero --idea-file /path/to/idea.md \
  --assets /path/to/references --claude "$(command -v claude)" \
  --budget-usd 0.50 --godot-image "$GODOT_IMAGE_ID"

./studio factory continue-build below-zero RUN_ID \
  --claude "$(command -v claude)" --budget-usd 0.50 \
  --godot-image "$GODOT_IMAGE_ID"
```

The build runs design, asset_plan, vertical_slice, qa and package consecutively. Claude returns a text-only JSON source bundle (not commands or patches); the controller validates relative filenames, source types, counts, byte limits, entry scene and collisions before writing to a private per-run candidate directory. It copies PNG/JPEG/WebP/WAV/OGG references from the verified snapshot; nonportable names are deterministically mapped to portable paths. Only metadata and planning text reach Claude, not media pixels. Optional model-guided PNG/WAV generation or a trusted external provider is available below. Asset rights remain unverified.

QA runs import and 120 engine iterations inside a fresh, offline, non-root Docker container with read-only root and input mount, ephemeral writable tmpfs, dropped capabilities, no-new-privileges, PID/CPU/memory/time/output bounds, and verified container configuration and removal. No generated game code runs directly on the host. A zero exit code alone is insufficient: require an engine banner and completion marker and reject recognized engine/script errors. This is a startup smoke check, not an adversarial security proof or gameplay/balance/visual test. See https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html.

For a confirmed completed engine error, the factory can request **one** replacement source bundle using bounded engine logs and previous source, then retest in a fresh container. Infrastructure failures, timeouts, output overflow or unsupported repair input fail closed; no unlimited retries. Preserve the initial source, original failure, repaired source and retest receipts. Packaging binds the ZIP to the precise tested manifest; if repaired, only the successfully retested source is packaged. Maximum four new model calls per full run by default (design, asset plan, initial source and one repair), or five with --pixel-assets; the per-call estimated budget is not a hard aggregate billing cap. On interruption, resume only verified completed stages; an ambiguous claim requires reconciliation rather than automatic replay.

A successful run produces `runs/factory-RUN_ID/package/output/game-candidate.zip` and `candidate.json` in the private project. This is a Godot **source project**, not an exported executable or a certified playable commercial game. Do not execute generated code on a valuable host without reviewing it. Human playtesting, native export, rights review and publication approval remain separate. No live Claude or Godot execution has been verified in this implementation environment.

## Automatic asset generation (experimental)

Add `--pixel-assets` to the full build command to generate small transparent PNG sprites and short WAV sound effects from the existing asset plan. Claude returns a bounded JSON pixel grid/palette and tone specification; trusted Python code renders actual media locally. No generated code is executed. This is intentionally a low-fidelity pixel-art/sound-effect mode, not a diffusion image model, a music model, or a full sprite-animation pipeline. It makes one additional Claude call with the same per-call estimated budget. Asset rights remain unverified.

Alternatively pass `--asset-provider /absolute/path/to/trusted-executable` (optionally `--asset-timeout 300`). The explicitly configured executable receives two arguments: a JSON request path containing the asset plan, base-asset metadata and limits; and an empty media directory. It must output a JSON object `{"files":["hero.png","hit.wav"]}` to stdout. Only flat portable lowercase PNG/WAV filenames are accepted, up to 24 assets, 8 MiB each and 32 MiB total. PNG headers, dimensions, chunk checksums and container completeness, and WAV parameters/data length are checked; actual media decoding/import remains part of Godot QA. No reference pixels are provided to this adapter in v1. The child does not inherit API credentials. Use only a trusted local executable, such as a wrapper around a separately configured local generation service. It is not an OS sandbox, and external cost limits are not enforced by Studio X. No bundled cloud image/audio integration is claimed.

Both options register generated files and digests in the asset-plan stage receipt. The builder receives their exact paths under assets/generated and reuses the same media during repair. Base assets remain separate under assets/base. Completed asset-plan stages are never replayed to regenerate media; a previously completed plan without generation cannot be retrofitted by adding either option on resume. Failed or ambiguous generation stops the run. Without either option, the previous build behavior remains unchanged.

## Next implementation gates

1. Shared project-level lock with interactive launchers; cancellation and explicit interrupted-claim reconciliation.
2. Verify one live planning run and provider-side cost policy; add OS-isolated write-capable Claude adapter with controlled tool permissions, then prove a real game build. The restricted Claude transport now also supports returning inert source bundles to a host-side validator. Claude itself cannot write or execute game code.
3. Verify the full build and repair path against real Claude and a trusted Godot image; add high-fidelity image/audio and reference-image provider adapters, rights review, gameplay tests and native export.
4. Command Center one-brief intake and live status, then local candidate export. Human playtest and separate publication authorization.

Keep original upstream workflows unchanged. No private game data belongs in this public repo.
