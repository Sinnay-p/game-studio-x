# Command Center — local UI pilot

The Command Center is an early M5 operator UI built on the M1–M3 APIs. It does not duplicate the original agent hierarchy. It creates private game workspaces, provisions the verified original studio, lists original skills, prepares a manual Claude Code launch command and shows how to continue a session. By default it does not launch Claude, run a playable game, deploy, or enable autonomous execution. The optional local factory workflow is described below.

## Start

From the control-plane checkout (full clone, Python 3.10+ and requirements installed):

```sh
export STUDIO_ROOT="$HOME/studio-x-private"
./studio setup
./studio ui
```

Open http://127.0.0.1:8765 in a browser. Use Create a game, Provision original studio, then Prepare Claude session. Copy the generated terminal command and skill prompt; Claude Code must be installed and authenticated. After changing files, resume the existing game session instead of preparing a clean-snapshot handoff again. Keep the server running in its terminal; Ctrl+C stops it. Use `./studio ui --port 8766` if the default is occupied.

The pilot is bound to loopback only, uses POST plus a per-process CSRF token for mutations, checks Host and Origin, escapes dynamic HTML and has no external assets or dependencies beyond the existing Python requirements. It is intended for a trusted local owner; it is not an authenticated multi-user server. Do not expose it through a proxy, tunnel or LAN. Automatic execution is disabled by default; credentials are never entered through the browser. Game data and prompts remain in the private workspace, not the public fork.

The current tests exercise the real HTTP workflow and original framework provisioning. No browser-level visual or accessibility certification yet. Remaining work: live provider/engine validation, verified checkpoint continuation in the browser, gameplay and export acceptance; no live cancellation is claimed.

## First-playable readiness

The home page and each Godot project now show factory prerequisites and the next setup action. Starting with incomplete `--factory-build` configuration keeps the local UI available; the factory remains disabled until a successful restart with valid configuration. Checks distinguish accepted configuration and image preflight from real provider authentication, Godot fixture observations and gameplay. No provider or Docker execution occurs on page refresh. The existing direct build remains experimental; it does not yet include the separate creative session, concept approval or handoff. For the first playable, use the guided creative route below and the [first playable UAT runbook](RUN-GUIDE.md#first-playable-uat-agent-handoff).

## Creative sessions in the browser

Godot project pages include **Creative sessions**, even without a configured paid provider. Save a private game idea and optional authorized base assets with **Save creative brief**. The browser snapshots the references in an unstarted Factory plan; it does not call Claude, grant production authorization, or start a build. Open the saved brief to recover its exact plan ID. To enable **Start Creative Session**, explicitly start the local UI with trusted factory configuration, a private effective configuration JSON file (no secrets), and a fresh private fixture evidence directory:

```sh
./studio ui --factory-build --factory-godot-image "$GODOT_IMAGE_ID" \
  --factory-budget-usd APPROVED_PER_CALL_USD --creative-config /private/config.json \
  --creative-fixture-output /private/new-evidence-dir
```

This explicit startup runs the existing three Godot fixtures using the configured trusted image and socket. All expectations must match to enable creative execution; a failed check leaves the UI available and creative execution disabled. Choose a new evidence directory on each opted-in startup. The UI shows the per-call and four-call estimated total budget (not a billing cap), configuration, and input-sharing notice. Only an explicit POST authorizes the exact plan. The existing single worker owns the project lock, records the immutable claim before dispatch, and never replays an interrupted attempt. Refresh the session to see recorded results; an inactive incomplete claim requires manual reconciliation. No production authorization follows.

The list opens recorded private creative sessions, shows the exact draft, recommended/selected concepts, current review findings and estimated provider receipts. Choose an option explicitly to approve a nonblocking current review, or pivot/stop. A blocked review cannot be approved. The server validates the exact session digest and project, and records the decision using the existing creative session API. No provider calls or production are started. After approval, **Prepare build plan** creates or reopens one exact private browser handoff plan, with the original idea, selected concept and unchanged references. Replay or restart does not create another browser plan; CLI handoffs keep their explicit new-plan behavior. An incomplete or mismatched plan must be inspected rather than overwritten. With the successful startup fixture gate and configured factory, the approved session shows **Start Production** for its exact prepared plan. The operator must complete applicable upstream approvals and separately confirm the displayed production provider, reference usage and budget. This is operator attestation, not automatic verification of upstream artifacts or a publication grant. The server verifies both the approved-session digest and prepared-plan digest under the project lock, writes a one-shot dispatch record, and starts the existing worker using that plan ID. It redirects to the build progress page; no second plan or legacy direct-build dispatch is used. Already dispatched, interrupted or executed plans cannot be restarted from this form. Inspect retained evidence before separately authorized CLI checkpoint continuation; there is no automatic replay or browser resume yet.

## Browser form troubleshooting

If a previous version shows `Cross-origin actions are not permitted` for a local form, update the checkout, stop the old server with Ctrl+C, restart `./studio ui`, and reload the page to obtain a fresh form token. Use a single loopback address throughout the session (`http://127.0.0.1:8765` or `http://localhost:8765`), without a proxy or tunnel. The same-origin referrer policy preserves native form Origin metadata while suppressing cross-origin referrers. Host, Origin, fetch-site and CSRF checks remain enforced.

## Tracked sessions

After preparing a session in the browser, copy the tracked `./studio launch ID HANDOFF_ID` command shown on the page into your terminal. It rechecks the clean initial snapshot and claims that exact handoff once before launching interactive Claude. Reload the page to see the durable claim or observed exit code. `./studio start ID` also records its initial launch. An unresolved claim may represent an active process, a startup failure, or interruption; it is not automatically replayed. Resume explicitly in the owning workspace after checking your terminal. The manual fallback and resume commands do not track process outcomes. No transcripts, model spend, or task success are inferred. This is not a browser-side process launcher or an unattended sandbox.

## Open Claude directly from the browser (macOS, opt-in)

Start with `./studio ui --native-terminal`. Prepare an initial session as usual, then click **Open Claude in Terminal**. macOS may ask permission for the calling application to control Terminal; grant it only if you intend to use this feature. The fixed, quoted `./studio launch` command opens in a new Terminal window and rechecks the handoff before starting Claude. Enter the displayed original skill prompt and review Claude's interactive permission prompts. The browser does not capture terminal input/output or bypass Claude permissions. A successful dispatch means Terminal accepted the request, not that Claude started. Refresh to see tracked launch/exit history. If dispatch is unconfirmed or Claude fails to open, inspect Terminal first; the one-shot UI dispatch is never automatically repeated. The manual tracked command remains available. Default UI startup leaves native dispatch disabled. Linux and Windows retain manual handoff only. Actual macOS automation requires local validation.

## Agent activity

Select a prepared session from Session history to see automatically refreshed recent invocation and completion records from the original studio's `production/session-logs/agent-audit.log`. The reader is read-only and matches the exact Claude session ID in the owning workspace. It works after game edits and server restarts, including resumed sessions if Claude retains the same ID. It reads at most the last 128 KiB and displays at most 100 matching complete records. Timestamps are the upstream local timestamps (no offset is present). Symlinks and non-regular or hard-linked logs are rejected; malformed records and partial writes are ignored. Missing logs or disabled hooks do not imply inactivity. This is not a live transcript, active-agent counter, authenticated ledger, or task success verdict. The activity panel polls every three seconds after the previous response, only while visible and not paused. Pause or resume updates with the panel button; the manual refresh link remains available. Failed requests retain the last observation and display a retry notice. Other forms and their unsaved input are not reloaded. Polling reads only a fixed same-origin JSON endpoint; no hook changes, no model invocation. POSIX hosts only.

## Claude conversation viewer (opt-in)

Run `./studio ui --conversation-viewer` (combine with `--native-terminal` on macOS if desired). Select a session from Session history, click **View conversation**, then follow the automatically refreshed conversation page. The feature is off by default; restart without the flag to disable it. Claude Code documents local JSONL sessions under `~/.claude/projects/` and supports `CLAUDE_CONFIG_DIR` (see https://code.claude.com/docs/en/how-claude-code-works and https://code.claude.com/docs/en/settings). The viewer uses the configuration directory in the server's environment, a conservative path encoding, and the known handoff UUID; it never scans other projects or accepts a transcript path over HTTP. It requires each displayed record to match the exact session ID and working directory. Alternate transcript layouts, long paths, changed directories, and future JSONL formats may not be supported. No live authenticated Claude run has been verified yet.

Reads at most the last 256 KiB, shows up to 40 recent text records and at most 4,000 characters per record, skips incomplete/malformed records, sidechains, metadata, compact summaries, user tool-result turns, and non-text blocks. It does not expose structured tool inputs/results or thinking blocks. Plain conversation text can still contain secrets or copied tool output; this is not a redaction tool. Only enable on a trusted local machine; do not expose the server on a network or share its browser page. No content is sent to any external service, copied into Studio X records, or written back to Claude. The conversation page polls every three seconds after the previous response, only while visible and not paused. Pause/resume and manual refresh are available. On failure it retains the last observation and shows a retry notice. The JSON endpoint enforces the same opt-in, session scope and origin restrictions as the HTML view. Live agent audit polling remains separate. It does not send messages, approve actions, or show complete subagent transcripts.

## Resume the exact selected session

Select a record from Session history and copy the **Resume selected session** command. `./studio resume ID --handoff HANDOFF_ID` resolves the recorded session UUID within the owning project, then invokes Claude with `--resume` rather than `--continue`. It works after legitimate edits without re-provisioning. Only use it once a Claude session exists and its previous process has stopped; the viewer does not detect concurrent processes. Existing `./studio resume ID` still resumes the latest session in the game directory. Resuming remains interactive in your terminal, not browser-side input or approval handling, and resume outcomes are not recorded by Studio X.

Studio X interactive launch commands now use an advisory per-game lock to reject concurrent cooperating launchers. Different games are independent. If a launch reports an existing interactive session, inspect the existing terminal rather than starting another. The lock is not an authoritative process monitor, and manually invoked Claude commands are outside its scope. See the run guide for crash and filesystem limitations.


## Autonomous factory progress and legacy direct build (experimental, opt-in)

Start a local Command Center with an explicitly configured Godot image, Claude Code executable and estimated per-call budget. Set a dedicated ANTHROPIC_API_KEY in the local environment, not in the browser. The trusted Godot image must already exist locally; see [AUTONOMOUS-FACTORY.md](AUTONOMOUS-FACTORY.md) for engine requirements.

```sh
./studio ui --factory-build --factory-godot-image "$GODOT_IMAGE_ID" --factory-budget-usd 0.50
```

On macOS Docker Desktop, pass `--factory-docker-socket "$HOME/.docker/run/docker.sock"` if necessary. Optionally select `--factory-comfy-workflow ./art-workflow-api.json` and `--factory-reference-images` to replace the default low-fidelity pixel/audio provider with a separately configured local ComfyUI workflow. The default uses the four specialist role profiles, pixel sprites/audio, offline startup smoke QA and one bounded repair. Up to six Claude calls per build, with an estimated per-call budget, not an aggregate billing guarantee.

For the legacy experimental route only (not the first-playable guided flow), create a Godot game in the existing UI, then open **Open autonomous factory** (original studio provisioning is not required for this isolated source-candidate workflow). Enter an idea, optionally select up to 24 PNG/JPEG/WebP/WAV/OGG files, and explicitly confirm model use and reference permission. Files are limited to 8 MiB each and 32 MiB combined, with flat distinct names; browser uploads are copied into a private immutable reference snapshot. No arbitrary local filesystem path, credential, tool permission or executable can be supplied from the browser. The default planner receives the idea and metadata, not media pixels; the explicitly configured ComfyUI reference option can upload a PNG to the local service.

Both build routes return the exact run page immediately after dispatch. The guided route reuses the already prepared approved plan. A durable dispatch with no active worker or outcome is labeled unknown, not an unstarted build. One server worker at a time; per-game advisory locking is shared with cooperating CLI factory and interactive launchers. The progress page polls receipts every three seconds while visible; pause/resume and manual refresh are available. Active means a worker in this server, not a provider-side process guarantee. It shows verified completed stages and never promotes an interrupted claim to success. An inactive run remains in history (latest 30 per game). A verified source ZIP is downloadable only for its owning project, after receipt and archive integrity checks; source ZIP is not an executable and does not authorize publication. A worker failure or uncertain outcome requires inspection of the private evidence; the UI does not automatically retry, cancel, or resume. The existing CLI remains available for checkpoint continuation under its documented constraints. A graceful Ctrl+C waits for the bounded in-flight worker; abrupt termination can leave external work or ambiguous claims.

The server keeps its loopback, Host/Origin checks, CSRF, CSP and no-store rules. A project-bound one-time form token rejects replayed start submissions. Local trusted-owner use only; no LAN, proxy or tunnel. No automatic browser uploads outside the explicit start action. No live model/engine integration or screenshot-based UI certification is claimed by this implementation.
