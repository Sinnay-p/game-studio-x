"""Loopback-only, operator-controlled Studio X Command Center pilot."""
from __future__ import annotations

import argparse
import json
import os
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import secrets
import shlex
import shutil
import subprocess
from urllib.parse import parse_qs, urlencode, urlsplit

from studio_x.claude_handoff import ClaudeHandoff
from studio_x.conversation import Conversation
from studio_x.conversation_client import CONVERSATION_SCRIPT
from studio_x.agent_activity import AgentActivity
from studio_x.activity_client import ACTIVITY_SCRIPT
from studio_x.metadata import validate_catalogue
from studio_x.factory_panel import FactoryPanel, MAX_BODY, factory_url, parse_intake
from studio_x.factory_view import render_factory, state_label
from studio_x.creative_view import creative_url, render_creative, creative_decision, creative_handoff, creative_intake, creative_start, creative_production
from studio_x.factory_client import FACTORY_SCRIPT
from studio_x.execution_settings import (execution_settings, save_execution_settings,
                                         TEST_DRIVE_BRIEF, TEST_DRIVE_ID, MODES)
from studio_x.session_history import SessionHistory
from studio_x.terminal_launch import TerminalLaunch
from studio_x.upstream import UpstreamProvisioner
from studio_x.workspaces import ENGINES, WorkspaceStore, _project_id, _read

CSS = """
:root{color-scheme:dark;--bg:#15191e;--panel:#1d2229;--line:#353d47;--text:#eef2f6;--muted:#a9b5c3;--accent:#b9e8a3;--ink:#172116;--error:#ffb5ad;font:16px/1.5 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text)}
a{color:inherit;text-underline-offset:3px}a:hover{color:var(--accent)}
:focus-visible{outline:2px solid var(--accent);outline-offset:3px}::selection{background:var(--accent);color:var(--ink)}
header{border-bottom:1px solid var(--line);padding:16px 32px;display:flex;justify-content:space-between;align-items:center;gap:12px}
.brand{font-weight:750;letter-spacing:-.03em;text-decoration:none}.local{color:var(--muted);font-size:.875rem}
.layout{display:grid;grid-template-columns:280px minmax(0,1fr);min-height:calc(100vh - 60px);max-width:1440px;margin:auto}
aside{background:var(--panel);padding:28px 20px;border-right:1px solid var(--line)}
main{padding:42px clamp(20px,5vw,72px);max-width:960px;width:100%}h1{font-size:2rem;line-height:1.2;letter-spacing:-.03em;margin:0 0 12px;overflow-wrap:anywhere}
h2{font-size:1.25rem;letter-spacing:-.02em;margin:0 0 12px}h3{font-size:1rem;margin:0 0 8px}p{margin:0 0 16px;max-width:70ch}
.muted,small{color:var(--muted)}small{display:block;font-size:.875rem}
nav ul{list-style:none;padding:0;margin:0 0 28px}nav li{margin:4px 0}
nav a{display:block;padding:10px 12px;text-decoration:none;border:1px solid transparent;border-radius:8px;overflow-wrap:anywhere}
nav a[aria-current=page]{border-color:var(--line);background:#2c3630;color:var(--accent)}nav a:hover{background:#293039}
nav small{font-size:.75rem}section{border-top:1px solid var(--line);padding:24px 0;margin-top:24px}
label{display:block;font-size:.875rem;font-weight:600;margin:0 0 6px}
input,select,button{font:inherit}input,select{width:100%;min-height:44px;background:var(--bg);border:1px solid #596573;border-radius:7px;color:var(--text);padding:9px 10px}
.field{margin-bottom:16px}.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px}button{border:1px solid transparent;border-radius:7px;padding:10px 16px;min-height:44px;background:var(--accent);color:var(--ink);font-weight:700;cursor:pointer}
[hidden]{display:none!important}.activity-controls{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:12px}.activity-controls button{background:transparent;color:var(--text);border-color:var(--line)}.activity-controls button:hover{background:#293039}
button:hover{background:#d2f3c3}button:active{background:#9cd783}button:disabled{opacity:.5;cursor:not-allowed}
.meta{display:flex;gap:18px;flex-wrap:wrap;font-size:.875rem;color:var(--muted)}
pre{background:#101419;border:1px solid var(--line);border-radius:8px;padding:16px;white-space:pre-wrap;overflow-wrap:anywhere;font-size:.875rem;user-select:all;line-height:1.6}
code{font-family:ui-monospace,SFMono-Regular,Consolas,monospace}.notice{border:1px solid var(--line);border-radius:8px;padding:16px;margin:20px 0}
.error{color:var(--error);border-color:#94554f}.status{color:var(--accent)}.steps{padding-left:22px}.steps li{padding:4px 0}
@media(max-width:720px){header{padding:14px 18px}.layout{display:block}aside{border-right:0;border-bottom:1px solid var(--line);padding:20px}main{padding:26px 20px}.pair{grid-template-columns:1fr}nav ul{margin-bottom:16px}}
"""


def _e(value) -> str:
    return escape(str(value), quote=True)


def _url(project_id: str, handoff_id: str | None = None) -> str:
    params = {"project": project_id}
    if handoff_id is not None:
        params["handoff"] = handoff_id
    return "/?" + urlencode(params)


class CommandCenter:
    """Render the operator workflow using existing workspace and handoff APIs."""

    def __init__(self, root: Path, checkout: Path, *, native_terminal: bool = False):
        self.store = WorkspaceStore(root)
        self.provisioner = UpstreamProvisioner(self.store, checkout)
        self.handoff = ClaudeHandoff(self.provisioner)
        self.history = SessionHistory(self.handoff)
        self.activity = AgentActivity(self.handoff)
        self.conversation = None
        self.terminal = TerminalLaunch(self.history, enabled=native_terminal)
        self.token = secrets.token_urlsafe(32)
        self.factory_panel = None
        self.factory_setup = None
        self.creative_setup = None
        self.creative_intake_nonces = {}

    def enable_factory(self, adapter, description):
        """Enable only with explicit local operator configuration."""
        self.factory_panel = FactoryPanel(self.store, adapter, description=description)

    def issue_creative_nonce(self, project_id):
        token = secrets.token_urlsafe(24)
        self.creative_intake_nonces[token] = project_id
        while len(self.creative_intake_nonces) > 64:
            del self.creative_intake_nonces[next(iter(self.creative_intake_nonces))]
        return token

    def consume_creative_nonce(self, project_id, token):
        if self.creative_intake_nonces.get(token) != project_id:
            raise ValueError("Creative form expired or already used.")
        del self.creative_intake_nonces[token]

    def render_readiness(self):
        """Show operator prerequisites without running providers or Docker from a GET."""
        configured = self.factory_setup
        if configured is None:
            rows = (
                ("Claude CLI on PATH", "Found" if shutil.which("claude") else "Missing", "Install or select a trusted Claude executable; no authentication check was made."),
                ("Dedicated API key", "Present" if os.environ.get("ANTHROPIC_API_KEY", "").strip() else "Missing", "Configure the key in your local environment. Its value is never displayed."),
                ("Provider budget", "Not configured", "Set an estimated per-call budget and a provider-side spending limit."),
                ("Docker & Godot editor image", "Not checked", "Select a trusted local Godot image and a non-root Docker environment."),
            )
        else:
            rows = configured
        heading = ("Factory enabled" if self.factory_panel is not None else
                   "Factory not enabled" if configured is None else "Setup required")
        items = "".join(f'<li><strong>{_e(name)} — {_e(state)}</strong><small>{_e(action)}</small></li>'
                        for name, state, action in rows)
        if self.factory_panel is not None and self.factory_panel.creative_planner is not None:
            items += ('<li><strong>Godot fixture validation — Passed at startup</strong>'
                      '<small>Positive and negative fixture expectations matched; generated gameplay is not verified.</small></li>')
        else:
            items += ('<li><strong>Godot fixture validation — Not verified here</strong>'
                      '<small>Run the positive and negative engine fixtures in the trusted local container. '
                      'Image preflight alone does not establish gameplay.</small></li>')
        if self.creative_setup is not None:
            items += f'<li><strong>Creative setup</strong><small>{_e(self.creative_setup)}</small></li>'
        return f"""<section aria-labelledby="readiness-title"><h2 id="readiness-title">Environment readiness</h2>
        <p role="status"><strong>{_e(heading)}</strong></p><ul class="steps">{items}</ul>
        <details><summary>Setup and validation commands</summary>
        <p>Run from the control-plane checkout as a non-root operator. The trusted editor image must already exist locally. Do not enter credentials in the browser.</p>
        <pre><code>GODOT_IMAGE_ID=$(docker image inspect --format '{{{{.Id}}}}' YOUR_TRUSTED_IMAGE)
./studio ui --factory-build --factory-godot-image "$GODOT_IMAGE_ID" --factory-budget-usd APPROVED_PER_CALL_USD --creative-config /absolute/private/config.json --creative-fixture-output /absolute/private/new-evidence-dir</code></pre>
        <p>Set GODOT_IMAGE_ID to the inspected content ID. For Docker Desktop, use --factory-docker-socket if needed. This explicit startup option runs the three fixtures into a new private evidence directory before enabling creative execution. Use a fresh directory on each opted-in startup.</p>
        <p>See <a href="https://github.com/Sinnay-p/game-studio-x/blob/main/docs/studio-x/RUN-GUIDE.md#first-playable-uat-agent-handoff">First playable UAT runbook</a>.</p></details>
        </section>"""

    def enable_conversations(self, config_dir: Path):
        """Explicit local-operator opt-in; never set from a browser request."""
        self.conversation = Conversation(self.handoff, config_dir)

    def hidden(self, project_id: str | None = None) -> str:
        value = f'<input type="hidden" name="csrf" value="{_e(self.token)}">'
        if project_id is not None:
            value += f'<input type="hidden" name="project_id" value="{_e(project_id)}">'
        return value

    def _create_form(self) -> str:
        options = "".join(f'<option value="{engine}">{engine.title()}</option>' for engine in ENGINES)
        return f"""<form method="post" action="/create">{self.hidden()}
        <div class="field"><label for="title">Game title</label><input id="title" name="title" required maxlength="160" placeholder="Below Zero"></div>
        <div class="field"><label for="project_id">Project ID</label><input id="project_id" name="project_id" required maxlength="63" pattern="[a-z0-9][a-z0-9-]*" placeholder="below-zero"><small>Lowercase letters, digits and hyphens.</small></div>
        <div class="field"><label for="engine">Engine</label><select id="engine" name="engine">{options}</select></div>
        <button type="submit">Create game</button></form>"""

    def render(self, project_id: str | None = None, handoff_id: str | None = None,
               error: str | None = None) -> str:
        projects = self.store.list_projects()
        selected = self.store.get_project(project_id) if project_id else None
        rows = []
        for project in projects:
            pid = project["id"]
            active = ' aria-current="page"' if pid == project_id else ""
            rows.append(f'<li><a href="{_e(_url(pid))}"{active}>{_e(project["title"])}<small>{_e(pid)} · {_e(project["engine"])}</small></a></li>')
        nav = "".join(rows) or '<li class="muted">No games yet.</li>'
        content = self._project_page(selected, handoff_id) if selected else (
            '<h1>Your game studio</h1><p class="muted">Create a private Godot game and work toward the first playable prototype.</p>'
            '<section><h2>Start a new game</h2><ol class="steps"><li>Create a private workspace using the form.</li><li>Check the environment and run the Godot fixtures.</li><li>Choose creative direction, approve a concept and build.</li><li>Observe actual gameplay before export.</li></ol>'
            '<p>For the original interactive Claude workflow, provision the studio and prepare a session. The experimental direct build is separate.</p></section>'
            + self.render_readiness())
        message = f'<div role="alert" class="notice error">{_e(error)}</div>' if error else ""
        return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Studio X · Command Center</title><style>{CSS}</style><script src="/assets/activity.js" defer></script></head>
        <body><header><a class="brand" href="/">STUDIO X / Command Center</a><span class="local">Local · operator-controlled</span></header>
        <div class="layout"><aside><nav aria-label="Game projects"><h2>Games</h2><ul>{nav}</ul></nav>
        <h2>Create a game</h2>{self._create_form()}</aside><main>{message}{content}</main></div></body></html>"""

    def _execution_settings(self, project_id):
        settings = execution_settings(self.store, project_id)
        options = "".join(f'<option value="{mode}"{" selected" if mode == settings["mode"] else ""}>{mode.title()}</option>'
                          for mode in MODES)
        repair = "".join(f'<option value="{value}"{" selected" if settings["repair"] == (value == "yes") else ""}>{label}</option>'
                         for value, label in (("yes", "Allow one diagnosed startup repair"), ("no", "Stop on startup failure")))
        body = (f'<section><h2>Execution settings</h2><form method="post" action="/execution/settings">{self.hidden(project_id)}'
                f'<div class="field"><label for="execution-mode">Preferred workflow</label><select id="execution-mode" name="mode">{options}</select></div>'
                f'<div class="field"><label for="execution-repair">Test drive repair</label><select id="execution-repair" name="repair">{repair}</select></div>'
                '<button type="submit">Save settings</button></form>'
                '<p>Manual: original interactive studio. Guided: creative review and explicit production approval. '
                'Autonomous: fixed Survival Arena test drive, after explicit authorization. '
                'Settings select the preferred workflow; they never grant spending or publication permission.</p>'
                '<p>Gameplay observation required for test drive. Desktop executable export is not yet available. '
                'Uncertain paid attempts are never replayed automatically.</p>')
        if settings["mode"] == "manual":
            body += '<p>Use Studio setup and the original interactive Claude session below.</p>'
        elif settings["mode"] == "guided":
            body += f'<p><a href="{_e(creative_url(project_id))}">Continue guided creative workflow</a></p>'
        else:
            body += f'<h3>Survival Arena</h3><p>{_e(TEST_DRIVE_BRIEF)}</p>'
            panel = self.factory_panel
            if panel is None or panel.creative_planner is None or panel.test_drive_adapter is None:
                body += '<p>Test drive unavailable: complete local provider setup and the three Godot fixtures.</p>'
            elif panel.busy:
                body += '<p>A local worker is active. Refresh after it finishes.</p>'
            else:
                budget = panel.creative_planner.budget
                nonce = panel.issue_nonce(("test_drive", project_id, settings["revision"], TEST_DRIVE_ID))
                body += (f'<p>Uses the configured Claude provider and local pixel/audio generation; no reference uploads. '
                         f'Estimated maximum six calls at ${budget:.2f} each (up to ${6*budget:.2f}, not a billing cap). '
                         'The fixed brief replaces open-ended concept discovery; all applicable upstream approvals remain required.</p>'
                         f'<form method="post" action="/execution/test-drive">{self.hidden(project_id)}'
                         f'<input type="hidden" name="test_drive_nonce" value="{_e(nonce)}">'
                         '<div class="field"><label><input type="checkbox" name="confirm" value="yes" required> '
                         'I approve this exact preset, original temporary visuals, applicable upstream approvals and estimated provider budget. No publication.</label></div>'
                         '<button type="submit">Start Autonomous Test Drive</button></form>')
        return body + '</section>'

    def _project_page(self, project: dict, handoff_id: str | None) -> str:
        pid = project["id"]
        directory = self.store._project(pid)
        source = directory / "source"
        receipt = directory / "upstream.json"
        provisioned = receipt.exists() or receipt.is_symlink()
        if provisioned:
            record = _read(receipt)
            if record.get("project_id") != pid:
                raise ValueError("Provisioning receipt belongs to a different project")
        title = f'<h1>{_e(project["title"])}</h1><div class="meta"><span>{_e(pid)}</span><span>Engine intent: {_e(project["engine"])}</span><span>{_e(directory)}</span></div>'
        if project["engine"] == "godot":
            title += f'<p><a href="{_e(creative_url(pid))}">Creative sessions</a></p>'
            if self.factory_panel is not None:
                title += f'<p><a href="{_e(factory_url(pid))}">Open autonomous factory</a></p>'
            title += self._execution_settings(pid) + self.render_readiness()
        if not provisioned:
            claimed = (directory / "upstream.claim.json").exists()
            if claimed or any(source.iterdir()):
                step = '<p class="notice">Source is not empty or provisioning was interrupted. Inspect the private workspace manually; existing files will not be overwritten.</p>'
            else:
                step = f'<p>The workspace is ready. Install the pinned original agents, skills, hooks and configuration into its source directory.</p><form method="post" action="/provision">{self.hidden(pid)}<button type="submit">Provision original studio</button></form>'
            return title + '<section><h2>Studio setup</h2>' + step + '</section>'
        # Read names from the original catalogue at the checkout; prepare()
        # verifies the actual game snapshot and selected original entrypoint.
        skills = [entry["name"] for entry in validate_catalogue(self.provisioner.checkout)["entries"]
                  if entry["kind"] == "skill"]
        options = "".join(f'<option value="{_e(skill)}"{" selected" if skill == "start" else ""}>/{_e(skill)}</option>' for skill in skills)
        session = ""
        activity = ""
        conversation = ""
        selected_resume = ""
        if handoff_id:
            plan = self.handoff.read_record(pid, handoff_id)
            state = self.history.get(pid, handoff_id)
            activity = self._activity_panel(pid, handoff_id)
            if self.conversation is not None:
                url = _e('/conversation?' + urlencode({'project': pid, 'handoff': handoff_id}))
                conversation = f'<section><h2>Claude conversation</h2><p>Read recent local text messages for this session. Private content may be visible.</p><a href="{url}">View conversation</a></section>'
            launcher = str(self.provisioner.checkout / "studio")
            launch = "STUDIO_ROOT=" + shlex.quote(str(self.store.root)) + " " + shlex.join(
                [launcher, "launch", pid, handoff_id])
            exact_resume = "STUDIO_ROOT=" + shlex.quote(str(self.store.root)) + " " + shlex.join(
                [launcher, "resume", pid, "--handoff", handoff_id])
            selected_resume = f'<section><h2>Resume selected session</h2><p>Use this exact session after it exists and the previous Claude process has stopped. Check your terminal first; this does not start a new session or select the latest one.</p><pre><code>{_e(exact_resume)}</code></pre></section>'
            if state["state"] == "prepared":
                dispatch = self.terminal.get(pid, handoff_id)
                native = ""
                if dispatch["state"] != "not_requested":
                    message = ("Terminal open requested. Claude execution is not yet confirmed."
                               if dispatch["state"] == "terminal_requested" else
                               "Terminal dispatch unconfirmed. Check Terminal before using the manual command.")
                    native = f'<p role="status" class="notice">{_e(message)}</p>'
                elif self.terminal.available:
                    native = f'<form method="post" action="/open-terminal">{self.hidden(pid)}<input type="hidden" name="handoff_id" value="{_e(handoff_id)}"><p>Open the prepared Claude session in macOS Terminal. Review its permission prompts there.</p><button type="submit">Open Claude in Terminal</button></form>'
                session = f"""<section><h2 class="status">Session prepared</h2><p>No Claude process has been launched by Studio X. Run the tracked command in an interactive terminal, then enter the original skill prompt in Claude Code. The initial snapshot is rechecked at launch.</p>
                {native}<h3>Terminal command</h3><pre><code>{_e(launch)}</code></pre>
                <h3>Claude prompt</h3><pre><code>{_e(plan["initial_prompt"])}</code></pre>
                <small>Session ID: {_e(plan["session_id"])}</small>
                <details><summary>Untracked manual command (advanced)</summary><pre><code>{_e(plan["command"])}</code></pre></details></section>"""
            else:
                status = ("Exit code: " + str(state["exit_code"]) if state["state"] == "exited"
                          else "Launch claimed; no exit recorded. Inspect your terminal before resuming.")
                session = f'<section><h2>Session record</h2><p>{_e(status)}</p><small>Session ID: {_e(plan["session_id"])}</small></section>'
        rows = []
        for record in self.history.list(pid):
            state = {"prepared": "Prepared (not observed running)",
                     "launch_claimed": "Claimed; exit unknown",
                     "exited": "Exited"}[record["state"]]
            if record["state"] == "exited":
                state += f' ({record["exit_code"]})'
            rows.append(f'<li><a href="{_e(_url(pid, record["handoff_id"]))}">/{_e(record["skill"])}</a> — {_e(state)}<small>{_e(record["created_at"])}</small></li>')
        history = '<section><h2>Session history</h2><p class="muted">Tracked initial launches only. An exit code is not proof of game-task completion.</p>' + (
            '<ul class="steps">' + "".join(rows) + '</ul>' if rows else '<p>No sessions prepared yet.</p>') + '</section>'
        resume = "cd " + shlex.quote(str(source)) + " && claude --permission-mode default --setting-sources project --no-chrome --strict-mcp-config --continue"
        return title + f"""<section><h2>Original studio</h2><p class="status">Provisioning receipt present</p><p class="muted">The original studio owns game-development decisions. Initial handoffs require an unchanged snapshot; after editing, continue the existing Claude session instead.</p>
        <form method="post" action="/prepare">{self.hidden(pid)}
        <div class="field"><label for="skill">Original skill</label><select id="skill" name="skill">{options}</select></div>
        <div class="field"><label for="arguments">Skill arguments (optional)</label><input id="arguments" name="arguments" maxlength="4000" placeholder="Persistent city survival simulation"></div>
        <button type="submit">Prepare Claude session</button></form></section>{session}{activity}{conversation}{history}{selected_resume}
        <section><h2>Continue an existing game</h2><p>For an exact registered session, select it from Session history above. The fallback below resumes the most recent session in this game directory. Review effective Claude permissions before running.</p><pre><code>{_e(resume)}</code></pre><small>The Command Center shows initial launch records and recent upstream audit events for a selected session, not a live process monitor. It does not launch playable builds yet.</small></section>"""

    def _activity_panel(self, project_id: str, handoff_id: str) -> str:
        refresh = _e(_url(project_id, handoff_id))
        endpoint = _e("/api/activity?" + urlencode({"project": project_id, "handoff": handoff_id}))
        head = (f'<section id="agent-activity" data-activity-url="{endpoint}"><h2>Agent activity</h2>'
                f'<div class="activity-controls"><button type="button" id="activity-toggle" hidden>Pause activity updates</button>'
                f'<a href="{refresh}">Refresh activity</a></div>'
                '<p class="muted" id="activity-status">Manual observation</p>')
        try:
            observation = self.activity.read(project_id, handoff_id)
        except (OSError, ValueError):
            observation = {"state": "unavailable", "events": [], "truncated": False}
        rows = []
        for event in reversed(observation["events"]):
            verb = "Invoked" if event["event"] == "invoked" else "Completed"
            rows.append(f'<li><strong>{_e(event["agent"])}</strong> — {verb}<small>{_e(event["timestamp"])} · upstream local time</small></li>')
        if not rows:
            messages = {"not_recorded": "No audit log recorded yet.",
                        "available": "No matching events in the recent audit window.",
                        "unavailable": "Agent audit log unavailable or unsafe to read."}
            rows.append(f'<li>{messages[observation["state"]]}</li>')
        hidden = "" if observation["truncated"] else " hidden"
        return (head + '<p class="muted">Original studio hook observations, not proof of running agents or completed game tasks.</p>'
                + '<ol class="steps" id="activity-events">' + "".join(rows) + '</ol>'
                + f'<p class="muted" id="activity-window"{hidden}>Recent window only; older records may be omitted.</p></section>')

    def render_conversation(self, project_id: str, handoff_id: str) -> str:
        """Show escaped, bounded transcript text with no write or send action."""
        observation = self.conversation.read(project_id, handoff_id)
        back = _e(_url(project_id, handoff_id))
        refresh = _e("/conversation?" + urlencode({"project": project_id, "handoff": handoff_id}))
        rows = []
        for message in observation["messages"]:
            role = "You" if message["role"] == "user" else "Claude"
            rows.append(f'<section><h2>{role}</h2><p class="conversation-text">{_e(message["text"])}</p></section>')
        if not rows:
            rows.append('<p>No matching conversation text found. The session may not have started, or its transcript layout may be unsupported.</p>')
        hidden = "" if observation["truncated"] else " hidden"
        endpoint = _e("/api/conversation?" + urlencode({"project": project_id, "handoff": handoff_id}))
        return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Claude conversation · Studio X</title><style>{CSS}
        .conversation-text{{white-space:pre-wrap;overflow-wrap:anywhere;max-width:80ch}}</style><script src="/assets/conversation.js" defer></script></head>
        <body><header><a href="{back}">Back to session</a><span class="local">Local · read-only</span></header>
        <main><h1>Claude conversation</h1><p class="muted">Recent text records, not a complete transcript. Tool payloads, reasoning blocks and other sessions are excluded. Text can still contain private information.</p>
        <div id="conversation-panel" data-conversation-url="{endpoint}"><div class="activity-controls"><button type="button" id="conversation-toggle" hidden>Pause conversation updates</button><a href="{refresh}">Refresh conversation</a></div><p class="muted" id="conversation-status">Manual observation</p><div id="conversation-messages">{''.join(rows)}</div><p class="muted" id="conversation-window"{hidden}>Recent, bounded view only; some text or messages may be omitted.</p></div></main></body></html>"""

    def mutate(self, route: str, fields: dict[str, str]) -> str:
        pid = _project_id(fields.get("project_id"))
        if route == "/execution/settings":
            if set(fields) != {"project_id", "mode", "repair"} or fields["repair"] not in ("yes", "no"):
                raise ValueError("Invalid execution settings.")
            save_execution_settings(self.store, pid, fields["mode"], fields["repair"] == "yes")
            return _url(pid)
        if route == "/execution/test-drive":
            if (set(fields) != {"project_id", "test_drive_nonce", "confirm"}
                    or fields["confirm"] != "yes" or self.factory_panel is None):
                raise ValueError("Explicit test drive authorization and configured factory required.")
            return factory_url(pid, self.factory_panel.start_test_drive(pid, fields["test_drive_nonce"]))
        if route == "/creative/decide":
            return creative_decision(self, pid, fields)
        if route == "/creative/start":
            return creative_start(self, pid, fields)
        if route == "/creative/production":
            return creative_production(self, pid, fields)
        if route == "/creative/handoff":
            return creative_handoff(self, pid, fields)
        if route == "/create":
            self.store.create_project(pid, fields.get("title"), fields.get("engine"))
        elif route == "/provision":
            self.provisioner.provision(pid)
        elif route == "/prepare":
            plan = self.handoff.prepare(pid, fields.get("skill"), fields.get("arguments", ""))
            return _url(pid, plan["id"])
        elif route == "/open-terminal":
            handoff_id = fields.get("handoff_id")
            self.terminal.request(pid, handoff_id)
            return _url(pid, handoff_id)
        else:
            raise ValueError("Unknown action")
        return _url(pid)


class _Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def log_message(self, format, *args):
        # Do not log private titles, prompts, filesystem paths or tokens.
        pass

    @property
    def app(self) -> CommandCenter:
        return self.server.app

    def _send(self, status: int, body: str = "", location: str | None = None,
              content_type: str = "text/html; charset=utf-8"):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        # no-referrer makes native POST navigation send Origin: null in Chromium.
        # Preserve same-origin navigation metadata without leaking cross-site URLs.
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        if location is not None:
            self.send_header("Location", location)
        self.end_headers()
        if data:
            self.wfile.write(data)

    def _host_allowed(self) -> bool:
        port = self.server.server_address[1]
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def _origin_allowed(self) -> bool:
        origin = self.headers.get("Origin")
        if origin is not None and origin != "http://" + self.headers.get("Host", ""):
            return False
        return self.headers.get("Sec-Fetch-Site") not in ("cross-site", "same-site")

    @staticmethod
    def _fields(raw: str) -> dict[str, str]:
        # Python 3.10 strict parsing rejects an empty query string.
        if not raw:
            return {}
        parsed = parse_qs(raw, keep_blank_values=True, max_num_fields=12, strict_parsing=True)
        if any(len(values) != 1 for values in parsed.values()):
            raise ValueError("Duplicate form or query field")
        return {key: values[0] for key, values in parsed.items()}

    def _error(self, status: int, message: str):
        self._send(status, f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Studio X</title><style>{CSS}</style><main><h1>Request not completed</h1><p role="alert">{_e(message)}</p><a href="/">Return to Command Center</a></main></html>')

    def do_GET(self):
        if not self._host_allowed():
            return self._error(403, "Use the local Command Center address.")
        try:
            url = urlsplit(self.path)
            if url.netloc or url.scheme:
                return self._error(404, "Page not found.")
            if url.path == "/assets/factory.js" and not url.query and self.app.factory_panel is not None:
                return self._send(200, FACTORY_SCRIPT, content_type="application/javascript; charset=utf-8")
            if url.path == "/creative":
                if not self._origin_allowed():
                    return self._error(403, "Cross-origin actions are not permitted.")
                query = self._fields(url.query)
                if set(query) not in ({"project"}, {"project", "run"}):
                    raise ValueError("Select a project and creative session.")
                try:
                    page = render_creative(self.app, _project_id(query["project"]), query.get("run"), CSS)
                except (ValueError, OSError, KeyError, TypeError):
                    return self._error(400, "Creative evidence unavailable or unsafe to read.")
                return self._send(200, page)
            if url.path in ("/factory", "/api/factory", "/factory/download"):
                return self._get_factory(url.path, url.query)
            if url.path == "/assets/activity.js" and not url.query:
                return self._send(200, ACTIVITY_SCRIPT, content_type="application/javascript; charset=utf-8")
            if url.path == "/assets/conversation.js" and not url.query and self.app.conversation is not None:
                return self._send(200, CONVERSATION_SCRIPT, content_type="application/javascript; charset=utf-8")
            if url.path in ("/conversation", "/api/conversation"):
                return self._get_conversation(url.query, as_json=url.path == "/api/conversation")
            if url.path == "/api/activity":
                return self._get_activity(url.query)
            if url.path != "/":
                return self._error(404, "Page not found.")
            query = self._fields(url.query)
            if set(query) - {"project", "handoff"} or ("handoff" in query and not query.get("project")):
                raise ValueError("Invalid project selection")
            if "project" in query:
                _project_id(query["project"])
            self._send(200, self.app.render(query.get("project"), query.get("handoff")))
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            self._error(400, str(exc))

    def _get_conversation(self, raw_query: str, *, as_json: bool = False):
        if not self._origin_allowed():
            return self._error(403, "Cross-origin actions are not permitted.")
        if self.app.conversation is None:
            return self._error(404, "Conversation viewing is disabled.")
        query = self._fields(raw_query)
        if set(query) != {"project", "handoff"}:
            return self._error(400, "Select a project and session.")
        try:
            project_id = _project_id(query["project"])
            if as_json:
                observation = self.app.conversation.read(project_id, query["handoff"])
                return self._send(200, json.dumps(observation), content_type="application/json; charset=utf-8")
            page = self.app.render_conversation(project_id, query["handoff"])
        except (OSError, ValueError):
            return self._error(400, "Conversation unavailable or unsafe to read.")
        self._send(200, page)

    def _get_activity(self, raw_query: str):
        if not self._origin_allowed():
            return self._error(403, "Cross-origin actions are not permitted.")
        query = self._fields(raw_query)
        if set(query) != {"project", "handoff"}:
            return self._error(400, "Select a project and session.")
        try:
            observation = self.app.activity.read(_project_id(query["project"]), query["handoff"])
        except (OSError, ValueError):
            return self._send(400, '{"error":"Activity unavailable"}',
                              content_type="application/json; charset=utf-8")
        self._send(200, json.dumps(observation), content_type="application/json; charset=utf-8")

    def _get_factory(self, route, raw_query):
        if not self._origin_allowed():
            return self._error(403, "Cross-origin actions are not permitted.")
        panel = self.app.factory_panel
        if panel is None:
            return self._error(404, "Autonomous factory is disabled.")
        try:
            query = self._fields(raw_query)
            if set(query) not in ({"project"}, {"project", "run"}) or (route != "/factory" and "run" not in query):
                raise ValueError("Invalid factory selection")
            pid = _project_id(query["project"])
            run = query.get("run")
            if route == "/factory":
                return self._send(200, render_factory(self.app, pid, run, CSS))
            if route == "/factory/download":
                archive = panel.candidate(pid, run)
                with archive.open("rb") as stream:
                    self.send_response(200)
                    self.send_header("Content-Type", "application/zip")
                    self.send_header("Content-Disposition", 'attachment; filename="game-candidate.zip"')
                    self.send_header("Content-Length", str(os.fstat(stream.fileno()).st_size))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    shutil.copyfileobj(stream, self.wfile, length=65536)
                return
            state = panel.observe(pid, run)
            ready = False
            if state["state"] == "adapter_stages_complete":
                try:
                    panel.candidate(pid, run)
                except (ValueError, OSError):
                    pass
                else:
                    ready = True
            return self._send(200, json.dumps({**state, "label": state_label(state),
                "download_ready": ready, "download_url": "/factory/download?" + urlencode({"project": pid, "run": run})}),
                content_type="application/json; charset=utf-8")
        except (ValueError, OSError, KeyError):
            return self._error(400, "Factory evidence unavailable or unsafe to read.")

    def _start_factory(self):
        creative = self.path == "/creative/intake"
        panel = self.app.factory_panel
        if not creative and panel is None:
            return self._error(404, "Autonomous factory is disabled.")
        if self.headers.get_content_type() != "multipart/form-data":
            return self._error(415, "Expected a local reference upload form.")
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                raise ValueError("Invalid upload length")
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError("Incomplete upload")
            fields, uploads = parse_intake(self.headers["Content-Type"], body)
            if not secrets.compare_digest(fields.pop("csrf", "").encode("utf-8"), self.app.token.encode("utf-8")):
                return self._error(403, "Form expired. Reload the local page.")
            if set(fields) != {"project_id", "idea", "confirm", "nonce"} or fields["confirm"] != "yes":
                return self._error(400, "Confirm reference permission before saving." if creative else
                                   "Confirm model use and reference permission before starting.")
            pid = _project_id(fields["project_id"])
            if creative:
                self.app.consume_creative_nonce(pid, fields["nonce"])
                return self._send(303, location=creative_intake(self.app, pid, fields["idea"], uploads))
            panel.consume_nonce(pid, fields["nonce"])
            run = panel.start(pid, fields["idea"], uploads)
            return self._send(303, location=factory_url(pid, run))
        except (ValueError, OSError, UnicodeError):
            return self._error(400, "Creative brief not saved. Check the game, upload limits and whether a session is active." if creative else
                               "Build not started. Check the game, upload limits and whether a session is active.")

    def do_POST(self):
        if not self._host_allowed() or not self._origin_allowed():
            return self._error(403, "Cross-origin actions are not permitted.")
        if self.path in ("/factory/start", "/creative/intake"):
            return self._start_factory()
        if self.path not in ("/create", "/provision", "/prepare", "/open-terminal", "/creative/decide", "/creative/handoff", "/creative/start", "/creative/production", "/execution/settings", "/execution/test-drive"):
            return self._error(404, "Action not found.")
        if self.headers.get_content_type() != "application/x-www-form-urlencoded":
            return self._error(415, "Expected a local form submission.")
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 32768:
                raise ValueError("Invalid form length")
            fields = self._fields(self.rfile.read(length).decode("utf-8"))
            if not secrets.compare_digest(fields.pop("csrf", "").encode("utf-8"),
                                          self.app.token.encode("utf-8")):
                return self._error(403, "Form expired. Reload the local page.")
            destination = self.app.mutate(self.path, fields)
            self._send(303, location=destination)
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            self._error(400, str(exc))


def make_server(root: Path, checkout: Path, *, port: int = 8765,
                native_terminal: bool = False, conversation_viewer: bool = False) -> HTTPServer:
    """Bind exclusively to IPv4 loopback; never expose this trusted-owner pilot remotely."""
    app = CommandCenter(root, checkout, native_terminal=native_terminal)
    if conversation_viewer:
        app.enable_conversations(Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude"))
    server = HTTPServer(("127.0.0.1", port), _Handler)
    server.app = app
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--checkout", type=Path, default=Path.cwd())
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--native-terminal", action="store_true",
                        help="Opt in to macOS Terminal session dispatch from local UI")
    parser.add_argument("--conversation-viewer", action="store_true",
                        help="Opt in to reading recent local Claude transcript text")
    parser.add_argument("--factory-build", action="store_true", help="Enable local autonomous builds")
    parser.add_argument("--factory-godot-image", help="Trusted local Godot image content ID")
    parser.add_argument("--factory-budget-usd", type=float, help="Estimated Claude budget per call")
    parser.add_argument("--factory-claude", type=Path, help="Trusted local Claude Code executable")
    parser.add_argument("--factory-docker-socket", type=Path, default=Path("/var/run/docker.sock"))
    parser.add_argument("--factory-comfy-workflow", type=Path)
    parser.add_argument("--factory-comfy-port", type=int, default=8188)
    parser.add_argument("--factory-reference-images", action="store_true")
    parser.add_argument("--creative-config", type=Path, help="Private effective creative configuration JSON (no secrets)")
    parser.add_argument("--creative-fixture-output", type=Path, help="Explicitly run the three Godot fixtures into a new private directory before enabling creative execution")
    args = parser.parse_args()
    adapter = description = None
    creative_planner = creative_config = None
    setup = None
    if args.factory_build:
        setup = [
            ("Claude Code & dedicated API key", "Not checked", "Install a trusted Claude CLI and set ANTHROPIC_API_KEY locally."),
            ("Provider budget", "Not checked", "Set an estimated per-call budget using --factory-budget-usd."),
            ("Docker & Godot editor image", "Not checked", "Select a trusted local Godot image using --factory-godot-image."),
            ("Optional asset provider", "Not checked", "Use the default pixel provider or configure a trusted local ComfyUI workflow."),
        ]
        try:
            from studio_x.claude_factory import ClaudePlanner
            from studio_x.godot_factory import GodotQA, FactoryBuild
            from studio_x.specialists import SpecialistProfiles, SpecialistReview
            from studio_x.pixel_assets import PixelAssets
            if args.factory_godot_image is None or args.factory_budget_usd is None:
                if args.factory_godot_image is None:
                    setup[2] = (setup[2][0], "Required", setup[2][2])
                if args.factory_budget_usd is None:
                    setup[1] = (setup[1][0], "Required", setup[1][2])
                raise ValueError("Missing factory configuration")
            import math
            if not math.isfinite(args.factory_budget_usd) or not 0.01 <= args.factory_budget_usd <= 10:
                setup[1] = (setup[1][0], "Invalid", "Set an estimated per-call budget between 0.01 and 10 USD.")
                raise ValueError("Invalid budget")
            setup[1] = (setup[1][0], "Configured", "Estimated per call; not a hard aggregate billing cap.")
            if args.factory_reference_images and args.factory_comfy_workflow is None:
                setup[3] = (setup[3][0], "Setup required", "Reference-image sharing requires a configured local ComfyUI workflow.")
                raise ValueError("Missing ComfyUI workflow")
            executable = args.factory_claude or shutil.which("claude")
            setup[0] = (setup[0][0], "Setup required", "Check the trusted Claude executable and dedicated local API key.")
            if not executable:
                raise ValueError("Claude Code executable is required.")
            planner = ClaudePlanner(Path(executable), os.environ.get("ANTHROPIC_API_KEY", ""),
                                    args.factory_budget_usd, specialists=SpecialistProfiles(args.checkout))
            setup[0] = (setup[0][0], "Configured", "Executable and key configuration accepted; live authentication not verified.")
            setup[2] = (setup[2][0], "Setup required", "Check the trusted image content ID, Docker socket and non-root operator.")
            qa = GodotQA(args.factory_godot_image, args.factory_docker_socket)
            qa.preflight()
            setup[2] = (setup[2][0], "Image preflight passed", "Run the actual Godot fixtures separately before first playable UAT.")
            setup[3] = (setup[3][0], "Setup required", "Check the configured local asset provider.")
            provider = PixelAssets(planner)
            label = "AI-guided pixel sprites and sound effects"
            if args.factory_comfy_workflow:
                from studio_x.comfy_assets import ComfyAssets
                provider = ComfyAssets(args.factory_comfy_workflow, port=args.factory_comfy_port,
                                       reference_images=args.factory_reference_images)
                label = "Local ComfyUI images" + (" with reference-image upload" if args.factory_reference_images else "")
            adapter = FactoryBuild(planner, qa, provider, SpecialistReview(planner))
            setup[3] = (setup[3][0], "Configured", "Provider configured; actual asset generation not verified.")
            description = (f"{label}. Claude specialist roles enabled. Estimated budget per Claude call: "
                           f"${args.factory_budget_usd:.2f}; up to six calls, not a hard billing cap. "
                           "Game idea, planning text and asset metadata are sent to Claude. "
                           "Local providers may have separate costs.")
        except (ValueError, OSError):
            # Keep the read-only setup and original studio available; paid actions stay disabled.
            adapter = description = None
    creative_setup = None
    if args.creative_config is not None or args.creative_fixture_output is not None:
        creative_setup = "Creative execution disabled: check factory setup, configuration and fixture results."
        if adapter is not None and args.creative_config is not None and args.creative_fixture_output is not None:
            try:
                from studio_x.specialists import CreativeProfiles
                from studio_x.workspaces import _outside_git
                from tests_live_studio_x.survival_fixture import run_cases
                config_path = args.creative_config.resolve(strict=True)
                output = args.creative_fixture_output.absolute()
                _outside_git(config_path)
                _outside_git(output.resolve())
                if not config_path.is_file() or config_path.stat().st_size > 32000:
                    raise ValueError("Invalid creative configuration")
                config = json.loads(config_path.read_text(encoding="utf-8"))
                if not isinstance(config, dict):
                    raise ValueError("Expected effective creative configuration JSON")
                if run_cases(qa, output):
                    raise ValueError("Godot fixture expectations failed")
                creative_planner = ClaudePlanner(Path(executable), os.environ.get("ANTHROPIC_API_KEY", ""),
                    args.factory_budget_usd, specialists=CreativeProfiles(args.checkout))
                creative_config = config
                creative_setup = "Godot fixtures matched during this startup; generated gameplay is not verified."
            except (ValueError, OSError, KeyError, TypeError):
                creative_planner = creative_config = None
        print(creative_setup, flush=True)
    with make_server(args.root, args.checkout, port=args.port,
                     native_terminal=args.native_terminal,
                     conversation_viewer=args.conversation_viewer) as server:
        server.app.factory_setup = setup
        server.app.creative_setup = creative_setup
        if adapter is not None:
            server.app.enable_factory(adapter, description)
            if creative_planner is not None:
                server.app.factory_panel.enable_creative(creative_planner, creative_config)
                server.app.factory_panel.enable_test_drive(lambda repair: FactoryBuild(
                    planner, qa, PixelAssets(planner), SpecialistReview(planner),
                    survival_test_drive=True, allow_repair=repair))
        print(f"Studio X: http://127.0.0.1:{server.server_address[1]}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if server.app.factory_panel is not None:
                server.app.factory_panel.join()


if __name__ == "__main__":
    main()
