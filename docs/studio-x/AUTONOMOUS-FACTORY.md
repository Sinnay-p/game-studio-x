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

## Private creative session (opt-in)

Use an existing, unstarted factory plan. Prepare a private JSON file with the effective creative configuration (no credentials or secrets). The local CLI uses the existing workspace root and factory run ID.

```sh
uv run --locked python -m studio_x.creative_session --root /absolute/private/workspace run PROJECT_ID RUN_ID --config /private/config.json --claude "$(command -v claude)" --budget-usd 0.50 --authorize-provider
uv run --locked python -m studio_x.creative_session --root /absolute/private/workspace status PROJECT_ID RUN_ID
uv run --locked python -m studio_x.creative_session --root /absolute/private/workspace decide PROJECT_ID RUN_ID --session-sha256 REVIEWED_SESSION_SHA --decision approve --option-id OPTION_ID
uv run --locked python -m studio_x.creative_session --root /absolute/private/workspace handoff PROJECT_ID RUN_ID --session-sha256 APPROVED_SESSION_SHA
```

These are explicit local operator commands, not automatic production. Authorization sends idea, reference metadata (not image bytes), and configuration to the trusted Claude provider. Each call has an estimated budget; at most four calls (proposal, review, optional revision and second review), so a 0.50 USD per-call estimate allows up to 2 USD estimated total; this is not an invoice cap. Use a provider-side spending limit. The runner stops at a human choice or the review-round limit. Status exposes provider receipts and the exact reviewed session digest. Approval selects a concept only; pivot and stop are also available. A failed/interrupted session stays claimed and requires manual reconciliation before starting a new plan; no automatic replay or retry. A further human-requested revision after a nonblocking review is not exposed by this one-shot CLI. The handoff command uses the approved session digest returned by decide (not the earlier reviewed digest), creates a new ordinary unstarted factory plan with the selected option, original idea, creative configuration and source-session identity, and requires the copied reference inventory to match exactly. It does not call a provider or start a build. Each explicit handoff creates a new plan; keep the returned run ID for the existing factory commands. Combined brief must fit the existing 16,000-character plan limit; no silent truncation. Existing factory commands are unchanged; production authorization, mandatory upstream gates and trusted Godot runtime preflight remain separate. No gameplay or rights verification is implied.

The guided Command Center exposes the same creative session and approval APIs. Its per-game Autonomous preference exposes the fixed Survival Arena preset only after G0 and explicit production/budget authorization. The private dispatch binds the exact preset, settings revision and repair policy. The existing factory adapter requires an exact-candidate survival observation before packaging and rejects mismatched or missing instrumentation. Generic adapters cannot continue that test-drive run with a weaker QA policy. The settings do not grant publication, automatic retries or desktop export. With explicit startup configuration and all three existing Godot fixtures matching, the owner can save a private brief, authorize creative execution, choose a nonblocked concept, prepare the stable browser handoff plan, and separately authorize **Start Production**. The production form binds the exact approved session, prepared plan ID and digest, reference usage and configured provider budget; its confirmation is operator attestation that applicable upstream approvals were completed. The existing single worker holds the project lock and writes a durable dispatch before execution. No new plan is created during dispatch. A previously dispatched or ambiguous attempt cannot be restarted from this form. Use the [guided UAT runbook](RUN-GUIDE.md#first-playable-uat-agent-handoff) and reconcile evidence before any CLI checkpoint continuation. Build Progress exposes the exact status command and a conditional CLI continuation template only when verified completed stage receipts exist and the next stage is unclaimed. The template requires the original configuration and separately authorized remaining budget; it is guidance, not a browser dispatch. Failed, interrupted, or unconfirmed initial dispatches require inspection and do not offer a continuation command. Source packaging is not gameplay certification or desktop export.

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

Alternatively pass `--asset-provider /absolute/path/to/trusted-executable` (optionally `--asset-timeout 300`). The explicitly configured executable receives two arguments: a JSON request path containing the asset plan, base-asset metadata and limits; and an empty media directory. It must output a JSON object `{"files":["hero.png","hit.wav"]}` to stdout. Only flat portable lowercase PNG/WAV filenames are accepted, up to 24 assets, 8 MiB each and 32 MiB total. PNG headers, dimensions, chunk checksums and container completeness, and WAV parameters/data length are checked; actual media decoding/import remains part of Godot QA. Reference pixels are not provided by default. Add the explicit flag described below to enable verified PNG handoff. The child does not inherit API credentials. Use only a trusted local executable, such as a wrapper around a separately configured local generation service. It is not an OS sandbox, and external cost limits are not enforced by Studio X. No bundled cloud image/audio integration is claimed.

Both options register generated files and digests in the asset-plan stage receipt. The builder receives their exact paths under assets/generated and reuses the same media during repair. Base assets remain separate under assets/base. Completed asset-plan stages are never replayed to regenerate media; a previously completed plan without generation cannot be retrofitted by adding either option on resume. Failed or ambiguous generation stops the run. Without either option, the previous build behavior remains unchanged.

## Reference-aware and local ComfyUI assets (experimental)

Add `--reference-images` to an external `--asset-provider` build to share copies of the verified PNG references with that trusted executable. The version-2 request includes `reference_images` with relative staged paths, original names, sizes and hashes. The provider receives only a temporary PNG subset (up to 12 images, 24 MiB total, max dimensions 2048); no arbitrary source files or credentials. The factory records the handoff manifest in the asset-plan receipt. Without the flag the original metadata-only provider contract is unchanged. The trusted executable is not a security sandbox.

For a real local image generation service, use an operator-owned ComfyUI API-format workflow:

```sh
./studio factory build below-zero --idea-file ./game-idea.md \
  --assets ./base-assets --claude "$(command -v claude)" \
  --budget-usd 0.50 --godot-image "$GODOT_IMAGE_ID" \
  --comfy-workflow ./art-workflow-api.json --reference-images
```

Install and configure ComfyUI separately, including the desired model and any required nodes. Export a reviewed API-format workflow, set the positive CLIPTextEncode text input to `$STUDIO_PROMPT`, every SaveImage filename_prefix to `$STUDIO_PREFIX`, and for image conditioning set a LoadImage image input to `$STUDIO_REFERENCE`. Use a real image-conditioned workflow (LoadImage must feed its conditioning path); the controller validates placeholder placement, not creative effectiveness. Optional SaveImage node titles of the form `Studio Asset: hero` give generated files a semantic prefix. The model cannot select or edit nodes. For text-only generation omit the reference flag and reference placeholder.

The adapter communicates only with the local ComfyUI HTTP endpoint at 127.0.0.1 (default port 8188, configurable with `--comfy-port`). With reference sharing it uploads the first PNG from the deterministic reference inventory, records which image was used, injects the existing asset plan into the prompt, submits one workflow, polls history, and downloads only matching SaveImage PNG outputs in the unique run folder. Uses the same media integrity validation and immutable registry as other providers. Set `--asset-timeout` (up to 300 seconds); a timeout or unknown submission outcome fails closed and is not automatically replayed. It does not cancel potentially running server work, delete server history, or clean up uploaded images/output files from ComfyUI. Use a dedicated local instance and manage its retention. Local installed nodes and the operator-selected graph are trusted; nodes may have their own network or billing behavior, which the controller does not sandbox or limit. No live ComfyUI integration has been verified here.

ComfyUI API reference: https://github.com/Comfy-Org/docs/blob/main/development/comfyui-server/comms_routes.mdx

This pilot supports one reference image per ComfyUI workflow, PNG output, and a single operator-configured graph. It does not yet automatically derive per-asset workflows, animate characters, infer visual consistency, or generate high-fidelity audio. Rights remain unverified.

## Specialist-led factory (experimental)

Add `--specialists` to `prepare`, `design`, `build`, or `continue-build` to apply the existing upstream specialist domain profiles. The factory uses a fixed stage-to-role map: game-designer for design, art-director for asset planning and pixel synthesis, godot-specialist for source generation and repair, and qa-lead for a separate source/evidence review after successful startup QA.

The controller reads only the named domain sections from the trusted control-plane checkout's `.claude/agents/*.md` files, snapshots their hashes and records the source path and section names in each provider receipt. It does not import interactive collaboration instructions, tools, hooks, memory or delegation permissions, and it does not spawn native Claude Code subagents. The same restricted text-only Claude transport and deterministic artifact validators remain in force. A changed/missing profile or different specialist mode on resume is rejected for completed stages; keep the same checkout and flag until the run is complete.

The QA specialist receives a bounded source subset, design brief and exact successful startup receipt, including the corrected candidate when repair was selected. It records `qa/output/specialist-review.md` and `specialist-review.json`. Omissions and truncated brief are explicit. This is advisory source analysis, not a gameplay test or release verdict. Review generation failure stops a specialist-enabled build; findings themselves do not imply a failed or passed gameplay test. The additional review makes at most one extra model call (six total including pixel synthesis and one repair). The existing per-call estimated budget is not a hard aggregate billing cap. Without the flag, normal factory behavior is unchanged.

## Character animation assets (experimental)

The existing `--pixel-assets` mode (also the default pixel provider in the browser factory) now supports optional animated characters in the same model call, with no new credential, approval prompt or budgeted call. The original sprites/sounds response remains accepted. For appropriate 2D actors the provider can return up to four characters, each with a shared palette, fixed 1–32 pixel frame dimensions, up to six named clips and up to eight frames per clip. Each character has an idle clip and at least one clip with different frames. Clip timing is 1–24 FPS with an explicit loop flag. A combined 40,000 unscaled character pixel limit keeps model output and rendering bounded.

Trusted Python renders a transparent PNG atlas per character at 4x nearest-neighbor scale: one row per clip, one column per frame, transparent padding. The asset-plan receipt binds the sheet and `character-animations.json` (frame size, names, exact atlas regions, speed and loop settings). The Godot builder validates the manifest against registered media and derives native `SpriteFrames` resources under `assets/generated/<character>-frames.tres`. Model-authored source receives these exact resource paths and clip names and is instructed to use AnimatedSprite2D, nearest-neighbor filtering and relevant gameplay states. Repair reconstructs the same resources from the original asset snapshot rather than regenerating animation artwork.

This is low-fidelity model-guided pixel animation, not automatic animation of supplied reference images or a skeletal animation system. Idle/run/attack/hit/death/ultimate are supported clip names when relevant; the model selects the clips, and actual gameplay wiring and visual quality still require observation. The existing external and ComfyUI providers remain unchanged. The controller does not claim that animation plays correctly merely because a resource was generated. Unit tests cover atlas pixels and dimensions, malformed inputs, name collisions, receipt binding and resource generation/reuse. Live Godot import and visual/gameplay validation remain separate.

## Next implementation gates

1. Interactive session locking is implemented for cooperating launchers; add shared factory/project-level locking where needed, cancellation and explicit interrupted-claim reconciliation.
2. Verify one live planning run and provider-side cost policy; add OS-isolated write-capable Claude adapter with controlled tool permissions, then prove a real game build. The restricted Claude transport now also supports returning inert source bundles to a host-side validator. Claude itself cannot write or execute game code.
3. Verify the full build and repair path against real Claude and a trusted Godot image; verify local ComfyUI with a real image-conditioned workflow, add multi-asset semantic scheduling, high-fidelity animation/audio providers, rights review, gameplay tests and native export.
4. Command Center one-brief intake and live status, then local candidate export. Human playtest and separate publication authorization.

Keep original upstream workflows unchanged. No private game data belongs in this public repo.


## Survival gameplay validation contract (first slice)

`studio_x.gameplay_contract.assess_survival_trace(trace)` evaluates a strict version-1 trace for the initial side-view survival scenario. The input is a seed (unsigned 32-bit integer) and seven ordered samples: initial, movement, combat, progression, damage, defeat, restart. Each sample has a monotonically increasing tick, finite horizontal position and HP, integer wave and kill counts, and playing/defeated/victorious state. The evaluator checks baseline, movement, combat kills, wave advancement, damage while alive, defeat, reset to the initial state, and monotonic progression until restart. The exact thresholds and schema live in the module; they are first-game defaults, not universal gameplay quality criteria.

A matching supplied trace is **not** verified gameplay. This slice deliberately has no engine execution or claim of real input observation. The next slice must collect actual samples through a controller-owned bounded Godot harness in the existing offline isolation boundary, bind the observations to the exact candidate and seed, and distinguish missing/incompatible instrumentation from genuine test failure. Generated scripts and their self-reported counters are untrusted; do not use model-authored success markers as certification. Existing game builds and packaging behavior are unchanged until the runtime gate is implemented and validated.

## Survival observer pilot (F2)

The controller exposes an explicit Python API, separate from the default factory smoke, repair and packaging stages. With an already installed trusted Godot image content ID, a non-root POSIX operator can select a manifest-bearing vertical slice directory (or explicitly select the repaired candidate directory) and a fresh private output directory:

```python
from pathlib import Path
from studio_x.godot_factory import GodotQA

qa = GodotQA(image_id)  # operator-selected trusted local sha256 image ID
qa.preflight()
receipt = qa.observe_survival(
    {"prior_outputs": {"vertical_slice": str(candidate_dir)}},
    Path(new_empty_private_output_dir),
    seed=42,
)
```

The survival-v1 scene contract requires the entry scene `res://main.tscn`, InputMap actions `move_right`, `attack` and `restart`, exactly one scene-owned Node2D in group `studio_x_player` with numeric `hp`, and integer `wave` / `kills` plus string `state` (playing, defeated or victorious) properties on the current scene. Keep the player observable through defeat. Restart may replace the scene. The controller reads the player's actual global position and these scene properties; it injects input events rather than calling game-authored movement, combat or restart methods.

The fixed observer is mounted read-only outside the project, uses a requested unsigned 32-bit seed, fixed 60 FPS and bounded phase windows (30/600/1800/600/1800/120 steps). The same offline Docker isolation inspection, cleanup, process timeout and output limits apply as in startup QA. Candidate bytes are verified after staging against the manifest; the receipt binds the manifest digest, harness digest, image ID and requested seed. The logs and observation receipt distinguish `trace_matches`, `trace_mismatch`, `instrumentation_missing` and `observation_failed`. A process that cannot be created, inspected or cleaned up fails with an exception rather than inventing a receipt.

This is an advisory runtime-observation pilot, not an adversarial attestation: the game shares the engine process, can alter counters or forge output, and can override its RNG. A matching trace does **not** certify gameplay, deterministic replay, balance, visual quality or publication readiness. The public factory's default generation and packaging path does not require the pilot's scene contract. Validate the harness with a trusted, isolated Godot fixture (positive and negative input/state scenarios) before wiring it into automatic QA; the Python CI uses synthetic process output and a fake Docker transport, not real Godot execution.

### Explicit engine fixture check

The repository includes three independently authored, intentionally tiny public fixtures: a positive input-driven state loop, the same loop with movement disabled, and a project missing the required movement action. They do not emit observer success markers and are not a production game or evidence of game quality.

With a trusted, already installed Godot 4 image and a non-root POSIX operator, run from the repository root:

```sh
uv run --locked python -m tests_live_studio_x.survival_fixture \
  --godot-image "$GODOT_IMAGE_ID" --output /absolute/path/to/new-evidence-directory
```

The command preflights the local image (no pull), then runs the real controller through its existing inspected offline isolation boundary. Supply `--docker-socket` when needed. The output directory must not already exist. The suite retains each candidate manifest, raw logs and receipt, and returns nonzero if the positive trace does not match, if disabled movement does not produce a movement mismatch, or if missing input is not classified as missing instrumentation. Infrastructure exceptions fail the invocation and leave already written evidence intact. Run again only in a new directory. Regular CI tests fixture construction and result handling without launching Godot; running this explicit command is still required to prove compatibility with the chosen engine image. No private game, paid provider, credentials or automatic packaging is involved.
