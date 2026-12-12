# Studio X — run and continue a game

Status: interactive operator pilot. The control plane provisions the original Claude Code Game Studios framework and prepares a verified initial handoff. The terminal launcher can start or resume Claude interactively; the browser prepares sessions only. Unattended tasks, live model spend enforcement and completed-game certification are not supported.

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

Use `ID` as a placeholder for your game's project ID. Start and resume require an interactive terminal and an installed, authenticated Claude Code CLI. The browser prepares an exact tracked launch command and displays persistent session history. On macOS, explicitly opt in with `./studio ui --native-terminal` to open a prepared session in Terminal; Claude still runs interactively there. The browser does not launch a playable game. Stop the browser server with Ctrl+C; game data is retained. For a different workspace, set an absolute private `STUDIO_ROOT` before invoking the launcher. Python 3.12 is the local default, and the locked environment supports Python 3.10+.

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
