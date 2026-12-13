# Studio X — run and continue a game

Status: interactive operator pilot. The control plane provisions the original Claude Code Game Studios framework and prepares a verified initial handoff. The terminal launcher can start or resume Claude interactively. The opt-in local Command Center also supports the guided creative and separately authorized production workflow. Unattended tasks, live model spend enforcement and completed-game certification are not supported.

## First playable UAT agent handoff

**Status:** the guided creative-to-production browser workflow is implemented for operator-led validation, not live-runtime verified. The next action is G0 trusted-engine fixtures and the first real creative/build run, not speculative platform development. See [state.md](../../state.md) for verified evidence and [first-game roadmap](FIRST-GAME-ROADMAP.md) for scope and acceptance. Use a private local checkout/workspace on macOS or Linux; the agent can execute approved local commands but cannot infer permission to spend money, access Docker, install software, share assets, or launch untrusted game code.

### A. Resume safely and preflight

Check current GitHub main, open PRs and active branches before choosing work. Do not overwrite local edits or another agent's workspace. Fetch and fast-forward only a clean main; use a full clone. Run the following in the repository root as the local non-root operator:

```sh
git status --short
git branch --show-current
git rev-parse HEAD
git fetch origin
# Only with a clean main and no concurrent work:
git pull --ff-only origin main
id -u
command -v uv
command -v docker
command -v claude
docker info
claude --version
./studio setup
./studio test
```

The operator must supply or approve the following, rather than the agent downloading arbitrary images or changing host permissions:

- A trusted local Docker daemon reachable by the non-root POSIX operator, with the private workspace mount accessible. Docker access is privileged. Do not mount the socket or host HOME into game containers.
- An already installed, trusted Godot 4 **editor** image with /bin/sh, coreutils and /usr/local/bin/godot. Use its content ID, not a mutable tag; no automatic image pulls. Review image provenance and architecture compatibility with the actual Mac/Linux host. An installed desktop Godot editor alone does not satisfy this gate.
- For live model calls only: trusted native Claude Code executable supporting the documented restricted CLI flags, dedicated ANTHROPIC_API_KEY configured privately by the owner, and an explicitly authorized per-call and overall budget/provider-side spending limit. Never print the key, store it in config or pass it as a command argument. The existing text-only provider does not reuse an ordinary interactive subscription session.
- A private absolute workspace outside Git checkouts, original game idea, authorized base references (optional), and the effective configuration JSON without secrets. Do not silently interpret an asset filename as rights clearance. Start without extra asset providers; enable a trusted optional provider only when needed and separately authorized.

If a prerequisite is unavailable, mark the step blocked; do not replace Docker with direct host execution or run a paid session to work around it. Record the missing item, owner and next action.

### Autonomous test drive (fixed scope)

For a first small exercise, use the same local setup command and fixture gate in the guided browser section below. Create a private Godot project, set Execution settings to Autonomous and choose the startup repair preference. Save settings, read the Survival Arena brief and maximum six-call estimated budget, complete applicable upstream approvals, and explicitly authorize Start Autonomous Test Drive. Do not select or upload external assets for this preset. Manual and Guided remain available as preferred workflows.

The test drive runs the existing factory stages, local pixel/audio provider, startup QA and the isolated survival_v1 observer with seed 42. A mismatched or missing observation stops before packaging; the optional one-repair policy applies only to diagnosed startup faults. Review the actual receipt-bound observation and source candidate, then do a safe human playtest. Do not interpret a matching trace as gameplay certification, commercial rights or an exported executable. Desktop export is not implemented. Ordinary CLI continuation cannot downgrade the test-drive QA policy; reconcile any interrupted claim before considering a separately authorized new attempt. No live result is claimed until this is run on the trusted local environment.

### Preferred guided browser workflow

With the operator's approved private configuration, trusted installed editor image, Docker socket and budget, start the UI using a fresh evidence directory whose parent exists outside Git checkouts:

```sh
export STUDIO_ROOT="$HOME/studio-x-private"
GODOT_IMAGE_ID=$(docker image inspect --format '{{.Id}}' YOUR_TRUSTED_IMAGE)
DOCKER_SOCKET=/var/run/docker.sock
# On Docker Desktop, use $HOME/.docker/run/docker.sock if needed.
./studio ui --factory-build --factory-godot-image "$GODOT_IMAGE_ID" \
  --factory-docker-socket "$DOCKER_SOCKET" \
  --factory-budget-usd APPROVED_PER_CALL_USD \
  --creative-config /absolute/private/config.json \
  --creative-fixture-output "$HOME/studio-x-uat/fixtures-001"
```

Open http://127.0.0.1:8765 and check Environment readiness. The explicit startup fixture option runs the three G0 cases below, with no paid model calls. If the expectations do not match, creative/approved production remains disabled; inspect the retained evidence. Image preflight alone does not pass G0.

1. Create a private Godot project, open **Creative sessions**, enter the idea and optional authorized base assets, and click **Save creative brief**.
2. Open that saved brief; inspect the actual configuration, reference inventory and estimated per-call and four-call budget. With explicit owner approval, click **Start Creative Session**. Refresh to see the recorded result; do not replay an incomplete claim.
3. Review the options, recommendation, critique and receipts. Obtain the exact human concept decision; approve, pivot or stop. A blocked review cannot be approved.
4. Click **Prepare build plan**. Verify the exact selected concept and unchanged references. Preparation does not spend money or authorize production.
5. Complete all applicable upstream approvals and obtain separate owner authorization for the production provider, budget and reference usage. Click **Start Production** on the approved session. The checkbox records operator attestation, not automatic upstream approval verification. The existing worker uses the exact prepared plan and opens its build progress page. The default browser build permits up to six additional Claude calls; with creative, up to ten estimated per-call budgets across both phases, excluding separate local provider costs. This is not a hard aggregate billing cap.
6. Monitor completed stage receipts and inspect any failure/unknown outcome. Download a source ZIP only if its receipt and archive integrity checks pass. No automatic replay, publication or browser resume. If a run stops, refresh its Build Progress page. **Checkpoint recovery** shows the exact status command and offers a conditional `continue-build` template only at a verified checkpoint with a next unclaimed stage. A failed/interrupted claim or dispatch without a completed checkpoint needs inspection, not replay. Continue with the actual gameplay/visual validation and desktop export described in D.

Sections B–D provide CLI alternatives and evidence checks. Do not execute both paths for the same attempt, reuse a fixture output directory, or create a duplicate production plan. Preserve the exact IDs and reconcile interrupted calls before any separately authorized continuation.

### B. G0 — live Godot fixture validation (no model calls; CLI alternative)

After the owner selects the trusted already-installed image and socket, set these placeholders to actual local values. Choose a new evidence directory whose parent exists outside the public checkout.

```sh
export STUDIO_ROOT="$HOME/studio-x-private"
GODOT_IMAGE_ID=$(docker image inspect --format '{{.Id}}' YOUR_TRUSTED_IMAGE)
DOCKER_SOCKET=/var/run/docker.sock
# If Docker Desktop uses the user socket, set DOCKER_SOCKET to:
# $HOME/.docker/run/docker.sock
EVIDENCE_DIR="$HOME/studio-x-uat/fixtures-001"
uv run --locked python -m tests_live_studio_x.survival_fixture \
  --godot-image "$GODOT_IMAGE_ID" --docker-socket "$DOCKER_SOCKET" \
  --output "$EVIDENCE_DIR"
```

Require exit 0 and retain all three actual candidate manifests, logs and receipts: positive -> trace_matches, movement_disabled -> trace_mismatch with movement failure only, missing_action -> instrumentation_missing. Verify the retained image ID, harness digest, manifest digest, seed and process outcome; inspect cleanup errors. See [fixture contract](AUTONOMOUS-FACTORY.md#explicit-engine-fixture-check). A passing fixture validates this controller/image pairing, not the generated game. If it fails, diagnose the actual engine or environment error, fix only the reproduced blocker, and rerun into a new evidence directory. Never weaken the test or claim a pass from synthetic output.

### C. G2/G3 — real creative session and exact human decision (CLI alternative)

Only after G0 is satisfied and the owner explicitly approves sending the specified inputs and spending the budget, create or reuse an existing private Godot project. The following illustrates a new run; skip create if the project already exists. Replace uppercase placeholders with the actual owner-selected values, and use the exact returned IDs. Omit --assets if none are supplied. Do not use the example name as an approved game title.

```sh
./studio create first-game --title "First game prototype" --engine godot
./studio factory plan first-game --idea-file /private/idea.md --assets /private/authorized-references
# Capture the returned plan id as RUN_ID.
uv run --locked python -m studio_x.creative_session --root "$STUDIO_ROOT" \
  run first-game RUN_ID --config /private/config.json \
  --claude "$(command -v claude)" --budget-usd APPROVED_PER_CALL_USD --authorize-provider
uv run --locked python -m studio_x.creative_session --root "$STUDIO_ROOT" status first-game RUN_ID
```

The runner makes two to four calls, with at most one automatic revision. Review the actual options, tradeoffs, consolidated critique and receipts with the owner. Stop for a human approve/pivot/stop decision. If blocked at the round limit, do not approve through a blocker. If failed/interrupted, inspect and reconcile provider charges; do not replay. An extra human-requested revision after a nonblocking review is not exposed by this one-shot CLI. Decide only on the exact returned reviewed session digest and owner-selected option:

```sh
uv run --locked python -m studio_x.creative_session --root "$STUDIO_ROOT" \
  decide first-game RUN_ID --session-sha256 REVIEWED_SESSION_SHA \
  --decision approve --option-id OWNER_SELECTED_OPTION
# Use the NEW approved session digest returned by decide.
uv run --locked python -m studio_x.creative_session --root "$STUDIO_ROOT" \
  handoff first-game RUN_ID --session-sha256 APPROVED_SESSION_SHA
```

Capture the new factory plan ID as BUILD_RUN_ID. Verify the selected (not merely recommended) concept, original idea and identical reference inventory. Handoff does not call a model or authorize production. The combined brief must fit the current plan limit. A second CLI handoff creates another plan; keep the first appropriate plan rather than duplicating it. Browser handoff is stable for the exact approved session.

### D. First playable — existing factory, not new infrastructure

Before the build, obtain explicit production/budget authorization and satisfy the effective upstream mandatory approvals. For the smallest prototype use one hero, movement, attack, waves, damage, defeat/restart and readable feedback; placeholders only when approved. Cut scope before adding systems. Use **Start Production** on the prepared approved browser session, or use the following CLI alternative. Continue the **new** handoff plan rather than calling build with the original idea and losing the approved selection. For a previously dispatched run, first reconcile the worker and any provider charges, verify completed checkpoint receipts and ensure no active process. A ready checkpoint can continue at its next unclaimed stage with separately authorized budget; a failed/interrupted stage cannot be replayed. Keep the original checkout and provider options. For the default browser factory, add `--specialists --pixel-assets` to the following CLI command; for a browser ComfyUI run use `--specialists --comfy-workflow ORIGINAL_PATH --comfy-port ORIGINAL_PORT` and `--reference-images` only if originally configured and still authorized. The Build Progress page shows the exact run identity and conditional template:

```sh
./studio factory continue-build first-game BUILD_RUN_ID \
  --claude "$(command -v claude)" --budget-usd APPROVED_PER_CALL_USD \
  --godot-image "$GODOT_IMAGE_ID" --docker-socket "$DOCKER_SOCKET"
./studio factory status first-game BUILD_RUN_ID
```

The default CLI build allows up to four additional model calls (design, asset plan, source, possible repair). With creative planning that means up to eight calls across the two phases, excluding optional modes; per-call estimates are not a hard aggregate invoice cap. Use a separately enforced provider-side limit. Keep the same checkout/options on resume. The current pipeline generates and packages a source project; default QA is startup smoke only. It does not enforce the survival observer contract or prove fun, actual gameplay, export, rights or visual quality. Do not describe the ZIP as an executable.

Inspect the exact selected initial or repaired manifest and run the existing [survival observer](AUTONOMOUS-FACTORY.md#survival-observer-pilot-f2) against that candidate in the approved isolation boundary. If the generated candidate lacks the required instrumentation, record this as missing instrumentation, not a gameplay verdict. Add only the minimal tested generation/observer integration required by the actual first candidate. Do not execute generated scripts directly on a valuable host. Obtain actual safe playtest observations and owner feedback, then fix real defects and integrate the minimum authorized asset kit. Complete the minimal isolated desktop export and launch check before claiming a first private UAT candidate. The native export path is not yet implemented; do not invent an executable or its command.

### E. Evidence and handoff checkpoint

For each real run retain private: checkout SHA, project/run IDs, effective config digest, owner decisions and budget authorization, fixture/image/harness/candidate identities, actual receipts and costs where available, raw logs, game source, screenshots only if observed, observed gameplay issues, rights inventory and export/launch evidence when available. Distinguish not run, blocked, failed, implemented, verified and human accepted. Share only redacted summaries and safe digests back to the public control-plane repo.

When a step requires human input or cannot execute in the available environment, report the exact next command and prerequisite, then stop. Update [state.md](../../state.md) with the verified status and next action. Do not add general automation to avoid asking for a real approval or hide a missing runtime. A second game, monetization, store submission and general platform enhancements are deferred until the first private playable is observed.

## Quick start with uv (recommended)

Install uv from https://docs.astral.sh/uv/getting-started/installation/ and Claude Code separately. From a full clone of this repository:

```sh
./studio setup
./studio ui
```

Open http://127.0.0.1:8765. The launcher defaults to `$HOME/studio-x-private`; override with `export STUDIO_ROOT=/your/private/path`. No venv activation is needed. The UI prepares interactive sessions; the following terminal shortcuts can launch them directly:

```sh
./studio create below-zero --title "Below Zero" --engine godot
./studio provision below-zero
./studio start below-zero
# Enter /start in Claude Code.
./studio resume below-zero
./studio test
./studio help
```

The start/resume commands are explicit interactive operator actions, not autonomous execution. Install/authenticate Claude Code first; review permissions and original workflow gates. A new start requires an unchanged upstream snapshot. After edits use resume. These commands do not launch a playable game build.

### Command reference

Run from the control-plane checkout (or call the script by its absolute path).

| Command | Purpose |
| --- | --- |
| `./studio setup` | Install the locked uv environment. |
| `./studio ui` | Start the local browser UI at http://127.0.0.1:8765. |
| `./studio ui --native-terminal` | Opt in to opening prepared Claude sessions in macOS Terminal from the local UI. |
| `./studio ui --port 8766` | Start on an alternative local port. |
| `./studio list` | List registered games. |
| `./studio create ID --title "Game title" --engine godot` | Create a private game workspace; engines: godot, unity, unreal, web. |
| `./studio provision ID` | Copy the verified original studio into an empty game source directory. Run once. |
| `./studio prepare ID SKILL --arguments "Your concept"` | Prepare a manual initial session, without launching Claude. Arguments are optional. |
| `./studio start ID` | Start interactive Claude Code with the original /start prompt displayed. |
| `./studio start ID brainstorm --arguments "Your concept"` | Launch an initial interactive session and display the selected original skill prompt. Enter it in Claude. |
| `./studio launch ID HANDOFF_ID` | Launch an exact prepared session once from an interactive terminal; initial exit is recorded. |
| `./studio resume ID` | Continue the most recent Claude session for this game, including after edits. |
| `./studio resume ID --handoff HANDOFF_ID` | Continue the exact registered session selected in the Command Center, including after edits. |
| `./studio test` | Run regression tests; Docker integration tests require the test image configuration described below. |
| `./studio catalogue` | Print the original agent and skill catalogue as JSON. |
| `./studio help` | Show the launcher commands. |

Use `ID` as a placeholder for your game's project ID. Start and resume require an interactive terminal and an installed, authenticated Claude Code CLI. The browser prepares an exact tracked launch command and displays persistent session history. On macOS, explicitly opt in with `./studio ui --native-terminal` to open a prepared session in Terminal; Claude still runs interactively there. The opt-in guided browser workflow can produce a source candidate; it does not launch an exported playable game. Stop the browser server with Ctrl+C; game data is retained. For a different workspace, set an absolute private `STUDIO_ROOT` before invoking the launcher. Python 3.12 is the local default, and the locked environment supports Python 3.10+.

## 1. Manual prerequisites (macOS or Linux)

- Git, Python 3.10+ and a local filesystem supporting hard links and atomic directory replacement.
- Claude Code installed and authenticated with your own account. See https://code.claude.com/docs/en/overview and https://code.claude.com/docs/en/cli-reference. Check `claude --version` and `claude --help` for the flags below. Install Godot/Unity/Unreal or Node.js as required by the original studio's setup workflow.
- Use an external private workspace root, never inside this public checkout. Review the upstream hook and permission settings before trusting the project. Claude Code runs as your OS user; the control plane is not an OS sandbox. Do not use valuable credentials, unrestricted MCP, or production secrets in a pilot.

```sh
git clone https://github.com/Sinnay-p/game-studio-x.git
cd game-studio-x
git switch main
git pull --ff-only
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-studio-x.txt
python -m unittest discover -s tests_studio_x -v
export STUDIO_ROOT="$HOME/studio-x-private"
```

A full clone is required (pinned upstream history).

## 2. Create and provision a new game

Run these from the control-plane checkout, not from the game directory:

```sh
python -m studio_x.workspaces --root "$STUDIO_ROOT" create below-zero --title "Below Zero" --engine godot
python -m studio_x.claude_handoff --root "$STUDIO_ROOT" provision below-zero > /tmp/studio-provision.json
python -m studio_x.claude_handoff --root "$STUDIO_ROOT" prepare below-zero start
```

The last command prints JSON with a `command`, `initial_prompt`, `session_id` and handoff ID. Review the command, run it manually in your terminal, and type `/start` inside Claude. It uses the original project's settings and skills. No skill arguments are passed through a shell. The command opts out of browser integration and uses strict MCP configuration. Managed settings may still apply; review Claude's effective permissions. Do not use bypass permissions. The selected engine is registry intent until configured through the original studio.

For example, to start with a concept instead of onboarding, prepare a different new handoff on an unchanged, freshly provisioned workspace:

```sh
python -m studio_x.claude_handoff --root "$STUDIO_ROOT" prepare below-zero brainstorm --arguments "persistent city survival simulation"
```

Type the displayed `initial_prompt` into the interactive session.

## 3. Continue the game

Use the original studio workflow inside Claude. Start with `/start` or `/brainstorm`, follow the actual recommended next step, use `/prototype` for a playable experiment, and `/next-step` to discover the next gate. In studio mode the original `/design-system`, `/create-stories`, `/dev-story`, `/team-qa` and other skills coordinate the original agents. Keep human decisions and approvals in that workflow; do not assume a skipped question is approval.

Once you edit the game, do not reprovision or use clean-snapshot verification as a requirement for continuing. Resume the same Claude session from its game directory:

```sh
cd "$STUDIO_ROOT/projects/below-zero/source"
claude --permission-mode default --setting-sources project --no-chrome --strict-mcp-config --continue
```

For a registered session, select it in Session history and use the exact `./studio resume ID --handoff HANDOFF_ID` command. It resolves the stored Claude session UUID and invokes `--resume SESSION_ID` instead of `--continue`. Only resume an existing session after checking its previous process has stopped. Never use a session from another game. Review the current project configuration and changes before proceeding. If a skill requires Git, initialize a separate **private** Git repository in this game directory after the initial handoff; do not add a public remote or publish game data. Original workflow artifacts and session history live in the game and Claude Code respectively; Studio X does not yet ingest actual session transcripts or receipts automatically.

## 4. Manage more games

From the control-plane checkout:

```sh
python -m studio_x.workspaces --root "$STUDIO_ROOT" list
python -m studio_x.workspaces --root "$STUDIO_ROOT" show below-zero
python -m studio_x.workspaces --root "$STUDIO_ROOT" create second-game --title "Second Game" --engine web
python -m studio_x.claude_handoff --root "$STUDIO_ROOT" provision second-game > /tmp/studio-second.json
python -m studio_x.claude_handoff --root "$STUDIO_ROOT" prepare second-game start
```

Keep each game in its own terminal/session and never copy private game assets to the public framework repo. Initial handoffs are deliberately rejected after the snapshot changes; continuing a real project uses the original interactive Claude workflow, not another clean handoff.

## 5. Continue developing Studio X itself

Read ROADMAP.md, WORKSPACES.md, EXECUTION.md and UPSTREAM.md in this directory. The next control-plane milestone is an isolated, credential-scoped live provider adapter with actual timeout, cancellation, budget and receipt evidence. Do not treat fixture results or handoff records as executed agent work. The local Command Center pilot is available; automated native builds are not implemented yet.

## 6. Verify the local process runtime

See [PROCESS-RUNTIME.md](PROCESS-RUNTIME.md) for a trusted diagnostic command and current supervision limits. This is not yet a live-agent launcher.

## 7. Run a recorded local diagnostic

See [RUNTIME-RECEIPTS.md](RUNTIME-RECEIPTS.md) for the plan, execute, inspect and cancel CLI workflow. It runs a fixed local process and persists observed results, not a real agent session.

## 8. Run the original studio helper in an offline container

See [CONTAINER-RUNTIME.md](CONTAINER-RUNTIME.md) for Docker setup and the verified upstream project-state observation. It is not a Claude model run.

## 9. Use the local Command Center

See [COMMAND-CENTER.md](COMMAND-CENTER.md) for the browser-based operator pilot. Start it with `./studio ui` (or `python -m studio_x.command_center --root "$STUDIO_ROOT"` in a manually activated environment) and open http://127.0.0.1:8765. The UI prepares Claude sessions; it does not launch them.

To view original agent activity, select a session in the Command Center's Session history. Activity updates automatically; use **Pause activity updates** or the manual refresh link when needed. See [Command Center](COMMAND-CENTER.md) for scope and log limitations.

## View a Claude conversation locally (optional)

Start `./studio ui --native-terminal --conversation-viewer` on macOS, or `./studio ui --conversation-viewer` for manual terminal handoff. Select a prepared session in Session history, then choose **View conversation**. Recent text updates automatically while the page is visible. Use **Pause conversation updates** or **Refresh conversation** as needed. This is read-only and does not send prompts or grant permissions. See [COMMAND-CENTER.md](COMMAND-CENTER.md) for privacy, limits and compatibility.

## Interactive session concurrency

`./studio start`, `./studio launch`, and both forms of `./studio resume` acquire a non-blocking OS advisory lock for the selected game before preparing or launching Claude. A second cooperating Studio X launcher for that game is rejected; different games can run independently. The lock is held for the lifetime of the launcher while Claude is running and released when the launcher exits. The persistent `interactive.lock` file is not a running-state indicator and should not be removed. This protection applies to local POSIX filesystems (macOS/Linux) and cooperating launcher processes only. Direct/manual Claude commands bypass it; an abruptly killed launcher may leave a child process alive. Check Terminal before resuming after a crash. It does not provide sandboxing or verified live-process telemetry.
