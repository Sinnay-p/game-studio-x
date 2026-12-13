"""Server-rendered factory surface, preserving the existing Command Center identity."""
from html import escape
import shlex
from urllib.parse import urlencode

from studio_x.autonomous import STAGES
from studio_x.factory_panel import factory_url

LABELS = {"design": "Game design", "asset_plan": "Art direction & assets",
          "vertical_slice": "Godot development", "qa": "Runtime QA & repair",
          "package": "Source packaging"}

CSS = """
textarea{font:inherit;width:100%;min-height:132px;background:var(--bg);color:var(--text);border:1px solid #596573;border-radius:7px;padding:12px;resize:vertical}
input[type=checkbox]{width:20px;min-height:20px;flex:none;accent-color:var(--accent)}
.confirm{display:flex;align-items:flex-start;gap:10px;font-weight:400}
input[type=file]{padding:10px;overflow:hidden}
input::file-selector-button{font:inherit;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:5px;margin-right:10px;padding:5px 9px}
.factory-stage{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px;border-bottom:1px solid var(--line);padding:12px 0}
.factory-stage:last-child{border-bottom:0}.factory-stage span:last-child{text-align:right;font-size:.875rem}
.factory-history{list-style:none;padding:0}.factory-history li{padding:10px 0;border-bottom:1px solid var(--line);overflow-wrap:anywhere}
.factory-action{display:inline-block;background:var(--accent);color:var(--ink);border-radius:7px;padding:10px 16px;font-weight:700;text-decoration:none}
.factory-action:hover{background:#d2f3c3;color:var(--ink)}
"""


def e(value):
    return escape(str(value), quote=True)


def state_label(state):
    if state["active"]:
        return "Build active"
    if state["state"] == "adapter_stages_complete":
        return "Pipeline stages complete"
    if state["worker_outcome"] == "worker_error":
        return "Build stopped — inspect local evidence"
    if state.get("dispatch_recorded") and state["worker_outcome"] is None and state["state"] in ("planned", "ready"):
        return "Dispatched — outcome unknown; inspect evidence"
    return {"planned": "Not started", "ready": "Checkpoint ready",
            "failed": "Stage failed", "interrupted": "Interrupted or outcome unknown"}.get(state["state"], "Unknown")


def render_recovery(panel, project_id, run_id, state):
    """Offer read-only, state-specific guidance, never dispatch or retry."""
    root = shlex.quote(str(panel.store.root))
    prefix = f"STUDIO_ROOT={root} ./studio factory"
    identity = f"{shlex.quote(project_id)} {shlex.quote(run_id)}"
    status_command = f"{prefix} status {identity}"
    body = '<section><h2>Checkpoint recovery</h2>'
    if state["active"]:
        return body + '<p>While a worker is active, wait for recorded evidence; do not start a parallel build. Use Refresh status when the worker stops to see current checkpoint guidance.</p></section>'
    if state["state"] == "adapter_stages_complete":
        return body + '<p>All adapter stages have completed. Proceed to actual gameplay, visual review and desktop export, not another build.</p></section>'
    body += f'<p>Inspect the exact run from the original checkout:</p><pre><code>{e(status_command)}</code></pre>'
    if state["state"] == "interrupted":
        body += ('<p><strong>Unresolved stage claim.</strong> A provider call or stage may already have run. '
                 'Reconcile the process, receipts and possible charges. Do not retry the stage or delete its claim.</p>')
    elif state["state"] == "failed":
        body += ('<p><strong>Stage failure requires inspection.</strong> Inspect the retained receipt and artifacts. '
                 'This run cannot continue automatically; do not overwrite or delete the failed stage.</p>')
    elif state["state"] == "ready":
        body += (f'<p><strong>Verified checkpoint available.</strong> Next unclaimed stage: '
                 f'{e(LABELS[state["next_stage"]])}. Completed stage receipts and artifacts passed integrity checks.</p>')
        if state.get("test_drive"):
            body += '<p>Test drive continuation is not supported by the ordinary CLI template. Inspect the retained evidence; do not bypass the required survival observation.</p>'
        elif panel.busy:
            body += '<p>Another local worker is active. Recheck after it finishes.</p>'
        else:
            body += ('<p>First reconcile all previous processes and provider charges, confirm no other CLI or UI worker '
                     'owns the game, and obtain separate owner authorization for remaining work. Use the same checkout, '
                     'workspace, trusted Godot image, socket, budget and original provider configuration. '
                     'A checkpoint is not a new approval.</p>')
            command = (f'{prefix} continue-build {identity}'
                       ' --claude "${CLAUDE_EXECUTABLE:?set original Claude executable}"'
                       ' --budget-usd "${APPROVED_PER_CALL_USD:?set approved budget}"'
                       ' --godot-image "${GODOT_IMAGE_ID:?set original image ID}"'
                       ' --docker-socket "${DOCKER_SOCKET:?set original socket}"'
                       ' --specialists --pixel-assets')
            body += ('<p>CLI continuation template for the default browser pixel/audio configuration only. '
                     'Set the variables to the original approved values before executing. For the original ComfyUI '
                     'configuration, replace --pixel-assets with --comfy-workflow and its original path and port; '
                     'include --reference-images only if originally configured and still authorized. '
                     'For other CLI-originated plans, use their original options, not this template.</p>'
                     f'<pre><code>{e(command)}</code></pre>'
                     '<p>The CLI validates the prior receipts and resumes only unclaimed stages. The browser does not execute this command.</p>')
    elif state["dispatch_recorded"]:
        body += ('<p><strong>Do not restart this dispatch.</strong> No completed checkpoint exists and a worker outcome '
                 'may be unknown. Inspect the original dispatch and reconcile the process and possible charges first.</p>')
    else:
        body += '<p>No production checkpoint exists. For the guided workflow, open the approved creative session and separately authorize its prepared plan.</p>'
    return body + '</section>'


def render_factory(app, project_id, run_id, base_css):
    project = app.store.get_project(project_id)
    panel = app.factory_panel
    back = "/?" + urlencode({"project": project_id})
    heading = f'<p><a href="{e(back)}">Back to game</a></p><h1>{e(project["title"])} · Autonomous factory</h1>'
    if run_id is None:
        disabled = panel.busy or project["engine"] != "godot"
        note = ("A build is already active. Open its run below." if panel.busy else
                "Autonomous builds currently support Godot only." if disabled else "")
        rows = "".join(f'<li><a href="{e(factory_url(project_id, run))}">Run {e(run[:12])}</a><small>{e(run)}</small></li>'
                       for run in panel.list_runs(project_id))
        history = rows or "<li>No builds yet. Start one from the brief above.</li>"
        body = heading + f"""
        <p class="muted">Experimental direct build: describe your game and add optional reference files. This path does not run the creative review or require concept approval. For the first playable, follow the <a href="{e("/creative?" + urlencode({"project": project_id}))}">guided creative workflow</a> instead.</p>
        <section><h2>Start a build</h2><p>{e(panel.description)}</p>
        <form action="/factory/start" method="post" enctype="multipart/form-data">{app.hidden(project_id)}<input type="hidden" name="nonce" value="{e(panel.issue_nonce(project_id))}">
        <fieldset {"disabled" if disabled else ""} style="border:0;padding:0;margin:0;min-width:0">
        <div class="field"><label for="factory-idea">Game idea</label><textarea id="factory-idea" name="idea" required maxlength="16000" placeholder="A side-view survival game with escalating enemy waves, a hero and a unique ultimate."></textarea></div>
        <div class="field"><label for="factory-assets">Base assets (optional)</label><input id="factory-assets" name="assets" type="file" multiple accept=".png,.jpg,.jpeg,.webp,.wav,.ogg" aria-describedby="asset-help"><small id="asset-help">Select up to 24 media files. 8 MiB each, 32 MiB combined. References are copied to the private workspace.</small></div>
        <div class="field"><label class="confirm"><input type="checkbox" name="confirm" value="yes" required><span>I authorize this build to use the configured model and budget. I have permission to use these references.</span></label></div>
        <button type="submit">Start autonomous build</button></fieldset></form>
        <p role="status" class="muted">{e(note)}</p></section>
        <section><h2>Build history</h2><ul class="factory-history">{history}</ul></section>"""
    else:
        state = panel.observe(project_id, run_id)
        if state.get("test_drive"):
            heading += ('<section><h2>Autonomous Test Drive · Survival Arena</h2>'
                        '<p>Gameplay observation is required before source packaging. A matching trace is advisory evidence, '
                        'not human gameplay certification or desktop export. Refresh status to inspect the recorded result.</p>')
            observation = state.get("survival_observation")
            if observation:
                heading += (f'<p>Recorded survival observation: <strong>{e(observation["status"])}</strong>. '
                            f'QA gate: {"passed" if observation["qa_gate_passed"] else "not passed"}.</p>')
            else:
                heading += '<p>No receipt-bound gameplay observation recorded yet.</p>'
            heading += '</section>'
        refresh = factory_url(project_id, run_id)
        endpoint = "/api/factory?" + urlencode({"project": project_id, "run": run_id})
        stages = []
        for stage in STAGES:
            label = "Complete" if stage in state["completed"] else (
                "Active / awaiting receipt" if state["active"] and stage == state["next_stage"] else
                "Failed" if state["state"] == "failed" and stage == state["next_stage"] else
                "Interrupted / unknown" if state["state"] == "interrupted" and stage == state["next_stage"] else "Pending")
            stages.append(f'<div class="factory-stage"><span>{e(LABELS[stage])}</span><span id="factory-stage-{stage}">{e(label)}</span></div>')
        download = ""
        if state["state"] == "adapter_stages_complete":
            try:
                panel.candidate(project_id, run_id)
            except (ValueError, OSError):
                pass
            else:
                href = "/factory/download?" + urlencode({"project": project_id, "run": run_id})
                download = f'<a id="factory-download" class="factory-action" href="{e(href)}">Download Godot source ZIP</a>'
        body = heading + f"""
        <p><a href="{e(factory_url(project_id))}">Build history</a></p>
        <section id="factory-observation" data-url="{e(endpoint)}"><h2>Build progress</h2>
        <p class="status" id="factory-status" role="status" aria-live="polite">{e(state_label(state))}</p>
        <p class="muted">{e(run_id)}</p><div>{"".join(stages)}</div>
        <p id="factory-update-note" class="muted">Stages reflect recorded evidence. A running stage has no verified completion yet.</p>
        <div class="activity-controls"><button type="button" id="factory-toggle" hidden>Pause updates</button><a href="{e(refresh)}">Refresh status</a></div>
        </section><section><h2>Result &amp; next step</h2><p id="factory-result-action">{download}</p>
        <p>Source candidates are not exported executables. Startup QA does not prove gameplay, visual quality or commercial rights. Publication is not authorized.</p>
        <p class="muted">If the build stops or its outcome is unknown, inspect its private evidence before attempting another build. No automatic replay. A verified source candidate still requires actual gameplay observation, visual review and desktop export.</p></section>{render_recovery(panel, project_id, run_id, state)}"""
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Autonomous factory · Studio X</title><style>{base_css}{CSS}</style><script src="/assets/factory.js" defer></script></head><body><header><a class="brand" href="/">STUDIO X / Command Center</a><span class="local">Local · autonomous opt-in</span></header><main>{body}</main></body></html>'
