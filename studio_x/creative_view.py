"""Local creative decision surface; all decisions use the existing session API."""
from html import escape
from urllib.parse import urlencode

from studio_x.autonomous import Factory
from studio_x.creative_session import (creative_status, decide_creative, handoff_creative,
                                       prepared_creative_plan)
from studio_x.factory_panel import factory_url, list_factory_runs, plan_uploaded_references
from studio_x.session import interactive_session_lock
from studio_x.workspaces import _publish


def e(value):
    return escape(str(value), quote=True)


def creative_url(project_id, run_id=None):
    query = {"project": project_id}
    if run_id is not None:
        query["run"] = run_id
    return "/creative?" + urlencode(query)


def creative_decision(app, project_id, fields):
    required = {"project_id", "run_id", "session_sha256", "decision"}
    if set(fields) not in (required, required | {"option_id"}):
        raise ValueError("Invalid creative decision form")
    if app.store.get_project(project_id)["engine"] != "godot":
        raise ValueError("Creative sessions require a Godot project")
    try:
        decide_creative(Factory(app.store), project_id, fields["run_id"],
                        expected_session_sha256=fields["session_sha256"],
                        decision=fields["decision"], option_id=fields.get("option_id"))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        raise ValueError("Decision not recorded. Refresh the session and check its current review and owner.") from exc
    return creative_url(project_id, fields["run_id"])


def creative_handoff(app, project_id, fields):
    if set(fields) != {"project_id", "run_id", "session_sha256"}:
        raise ValueError("Invalid creative handoff form")
    if app.store.get_project(project_id)["engine"] != "godot":
        raise ValueError("Creative sessions require a Godot project")
    try:
        handoff_creative(Factory(app.store), project_id, fields["run_id"],
                         expected_session_sha256=fields["session_sha256"],
                         reuse_existing=True)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        raise ValueError("Build plan not prepared. Refresh the approved session and inspect its reference inventory or existing plan.") from exc
    return creative_url(project_id, fields["run_id"])


def creative_start(app, project_id, fields):
    if (set(fields) != {"project_id", "run_id", "plan_sha256", "nonce", "confirm"}
            or fields["confirm"] != "yes" or app.factory_panel is None):
        raise ValueError("Explicit creative authorization and configured provider required")
    try:
        app.factory_panel.start_creative(project_id, fields["run_id"],
                                         fields["plan_sha256"], fields["nonce"])
    except (ValueError, OSError, KeyError, TypeError) as exc:
        raise ValueError("Creative session not started. Refresh the brief, check setup and active sessions.") from exc
    return creative_url(project_id, fields["run_id"])


def creative_production(app, project_id, fields):
    required = {"project_id", "run_id", "session_sha256", "build_id",
                "plan_sha256", "nonce", "confirm"}
    if (set(fields) != required or fields["confirm"] != "yes"
            or app.factory_panel is None):
        raise ValueError("Explicit production authorization and configured factory required")
    try:
        app.factory_panel.start_approved(project_id, fields["run_id"],
                                         fields["session_sha256"], fields["build_id"],
                                         fields["plan_sha256"], fields["nonce"])
    except (ValueError, OSError, KeyError, TypeError) as exc:
        raise ValueError("Production not started. Refresh the approved plan, check setup and active sessions.") from exc
    return factory_url(project_id, fields["build_id"])


def creative_intake(app, project_id, idea, uploads):
    factory = Factory(app.store)
    with interactive_session_lock(app.store, project_id):
        plan = plan_uploaded_references(factory, project_id, idea, uploads)
        _publish(factory._folder(project_id, plan["id"]) / "ui-creative-intake.json",
                 {"schema_version": 1, "plan_sha256": plan["sha256"]})
    return creative_url(project_id, plan["id"])


def render_creative(app, project_id, run_id, css):
    project = app.store.get_project(project_id)
    if project["engine"] != "godot":
        raise ValueError("Creative sessions require a Godot project")
    factory = Factory(app.store)
    back = "/?" + urlencode({"project": project_id})
    history = creative_url(project_id)
    body = f'<p><a href="{e(back)}">Back to game</a></p><h1>{e(project["title"])} · Creative sessions</h1>'
    if run_id is None:
        rows = []
        for run in list_factory_runs(app.store, project_id):
            folder, _ = factory._plan(project_id, run)
            path = folder / "creative"
            intake = folder / "ui-creative-intake.json"
            if path.exists() or path.is_symlink():
                rows.append(f'<li><a href="{e(creative_url(project_id, run))}">Review session {e(run)}</a></li>')
            elif intake.exists() or intake.is_symlink():
                rows.append(f'<li><a href="{e(creative_url(project_id, run))}">Open saved brief {e(run)}</a></li>')
        body += (f'<section><h2>Game idea and references</h2><p>No provider calls or production are started when saving this brief.</p>'
                 f'<form method="post" action="/creative/intake" enctype="multipart/form-data">{app.hidden(project_id)}'
                 f'<input type="hidden" name="nonce" value="{e(app.issue_creative_nonce(project_id))}">'
                 '<div class="field"><label for="creative-idea">Game idea</label><textarea id="creative-idea" name="idea" required maxlength="16000" rows="5"></textarea></div>'
                 '<div class="field"><label for="creative-assets">Base assets (optional)</label><input id="creative-assets" name="assets" type="file" multiple accept=".png,.jpg,.jpeg,.webp,.wav,.ogg"><small>Up to 24 media files, 8 MiB each and 32 MiB combined. Stored privately.</small></div>'
                 '<div class="field"><label class="creative-confirm"><input type="checkbox" name="confirm" value="yes" required> I have permission to use these references.</label></div>'
                 '<button type="submit">Save creative brief</button></form></section>'
                 '<section><h2>Saved briefs and sessions</h2>'
                 + ('<ul class="steps">' + "".join(rows) + '</ul>' if rows else
                    '<p>No creative sessions recorded yet.</p>') + '</section>')
    else:
        status = creative_status(factory, project_id, run_id)
        phase = status["phase"]
        labels = {"not_started": "Not started", "awaiting_decision": "Ready for concept decision",
                  "round_limit_reached": "Blocked — review limit reached", "approved": "Concept approved",
                  "pivoted": "Concept rejected — pivot", "stopped": "Creative session stopped",
                  "reconciliation_required": "In progress or outcome unknown"}
        body += f'<p><a href="{e(history)}">All creative sessions</a></p><p role="status"><strong>{e(labels.get(phase, phase))}</strong></p>'
        body += '<p>Concept approval does not authorize production or publication.</p>'
        if phase == "not_started":
            _, plan = factory._plan(project_id, run_id)
            body += f'<section><h2>Saved game idea</h2><p class="creative-idea">{e(plan["idea"])}</p>'
            body += '<h3>Reference inventory</h3>'
            if plan["assets"]:
                body += '<ul class="steps">' + "".join(f'<li>{e(asset["path"])}</li>' for asset in plan["assets"]) + '</ul>'
            else:
                body += '<p>No base assets supplied.</p>'
            body += '</section>'
            folder = factory._folder(project_id, run_id)
            dispatch = folder / "ui-dispatch.json"
            if (factory.status(project_id, run_id)["state"] != "planned"
                    or dispatch.exists() or dispatch.is_symlink()):
                body += ('<section><h2>Production plan</h2><p>This plan has already entered production '
                         'or has a recorded build dispatch. Inspect its build evidence rather than '
                         'starting a creative session for this plan.</p></section>')
            else:
                body += ('<section><h2>Next: creative direction</h2><p>No provider calls have been made '
                         'for this creative session.</p>')
                panel = app.factory_panel
                if panel is None or panel.creative_planner is None:
                    body += ('<p>Complete Godot fixture validation and configure creative execution at startup '
                             'using --creative-config and --creative-fixture-output. Use the runbook.</p>')
                elif panel.busy:
                    body += '<p>A local factory or creative worker is active. Refresh after it finishes.</p>'
                else:
                    budget = panel.creative_planner.budget
                    nonce = panel.issue_nonce((project_id, run_id, plan["sha256"]))
                    body += (f'<p>Estimated per-call budget: ${budget:.2f}; maximum four calls '
                             f'(up to ${4 * budget:.2f} estimated total, not a hard billing cap). '
                             'Set a provider-side spending limit. The idea, reference metadata (not image bytes) '
                             'and effective configuration will be sent to Claude.</p>'
                             f'<details><summary>Effective creative configuration</summary><pre>{e(panel.creative_config)}</pre></details>'
                             f'<form method="post" action="/creative/start">{app.hidden(project_id)}'
                             f'<input type="hidden" name="run_id" value="{e(run_id)}">'
                             f'<input type="hidden" name="plan_sha256" value="{e(plan["sha256"])}">'
                             f'<input type="hidden" name="nonce" value="{e(nonce)}">'
                             '<div class="field"><label class="creative-confirm"><input type="checkbox" name="confirm" value="yes" required> '
                             'I authorize this creative session, its inputs and estimated budget. No production authorization.</label></div>'
                             '<button type="submit">Start Creative Session</button></form>')
                body += f'<pre><code>{e(run_id)}</code></pre></section>'
        if status["draft"] is not None:
            draft = status["draft"]
            body += '<section><h2>Game concepts</h2>'
            for option in draft["options"]:
                marks = []
                if option["id"] == draft["recommended"]:
                    marks.append("Recommended")
                if option["id"] == status.get("selected_option"):
                    marks.append("Selected")
                label = " · ".join(marks)
                body += (f'<article class="concept"><h3>{e(option["title"])}</h3><small>{e(label)}</small>'
                         f'<p>{e(option["concept"])}</p><p><strong>Tradeoffs:</strong> {e(option["tradeoffs"])}</p></article>')
            body += f'<p><strong>Recommendation rationale:</strong> {e(draft["rationale"])}</p></section>'
            body += '<section><h2>Consolidated review</h2>'
            if status.get("review_receipt_sha256") is None:
                body += '<p>Review not recorded for this draft.</p>'
            elif not status["findings"]:
                body += '<p>No findings recorded in the current review.</p>'
            else:
                body += '<ul class="steps">' + "".join(
                    f'<li><strong>{"Blocking" if finding["blocking"] else "Advisory"} — {e(finding["id"])}</strong><p>{e(finding["evidence"])}</p></li>'
                    for finding in status["findings"]) + '</ul>'
            body += '</section>'
        receipts = status.get("provider_receipts", [])
        if receipts:
            body += f'<section><h2>Provider receipts</h2><p>{len(receipts)} recorded calls. Estimated costs, not invoices.</p><ul class="steps">'
            for receipt in receipts:
                cost = receipt.get("estimated_cost_usd")
                amount = f"${cost:.4f}" if type(cost) in (float, int) else "Unavailable"
                body += f'<li>{e(receipt.get("stage", "Unknown"))} — {e(amount)}</li>'
            body += '</ul></section>'
        if phase in ("awaiting_decision", "round_limit_reached"):
            hidden = (app.hidden(project_id) +
                      f'<input type="hidden" name="run_id" value="{e(run_id)}">'
                      f'<input type="hidden" name="session_sha256" value="{e(status["session_sha256"])}">')
            body += '<section><h2>Your decision</h2>'
            if phase == "awaiting_decision":
                options = "".join(f'<option value="{e(option["id"])}">{e(option["title"])}</option>' for option in status["draft"]["options"])
                body += (f'<form method="post" action="/creative/decide">{hidden}'
                         '<input type="hidden" name="decision" value="approve">'
                         '<div class="field"><label for="selected-concept">Select a concept</label>'
                         f'<select id="selected-concept" name="option_id" required><option value="" selected disabled>Choose an option</option>{options}</select></div>'
                         '<button type="submit">Approve selected concept</button></form>')
            else:
                body += '<p>Blocking findings remain. Approval is unavailable.</p>'
            body += (f'<form method="post" action="/creative/decide" class="activity-controls">{hidden}'
                     '<button name="decision" value="pivot" type="submit">Pivot to a new idea</button>'
                     '<button name="decision" value="stop" type="submit">Stop session</button></form></section>')
        elif phase == "approved":
            body += '<section><h2>Next: prepare production</h2><p>Prepare a private factory plan from the exact selected concept and reference inventory. This does not start a build or spend money.</p>'
            try:
                prepared = prepared_creative_plan(factory, project_id, run_id,
                                                   expected_session_sha256=status["session_sha256"])
            except (ValueError, OSError, KeyError, TypeError):
                body += '<p role="alert">Prepared plan unavailable or unsafe to read. Inspect the private workspace before continuing.</p>'
            else:
                if prepared is None:
                    body += (f'<form method="post" action="/creative/handoff">{app.hidden(project_id)}'
                             f'<input type="hidden" name="run_id" value="{e(run_id)}">'
                             f'<input type="hidden" name="session_sha256" value="{e(status["session_sha256"])}">'
                             '<button type="submit">Prepare build plan</button></form>')
                else:
                    body += f'<p class="status">Build plan prepared</p><p>Plan ID: <code id="prepared-build-id">{e(prepared["id"])}</code></p>'
                    panel = app.factory_panel
                    if panel is not None:
                        body += f'<p><a href="{e(factory_url(project_id, prepared["id"]))}">Open build plan and progress</a></p>'
                    if panel is None or panel.creative_planner is None:
                        body += '<p>Complete factory setup and Godot fixture validation before authorizing production.</p>'
                    elif not panel.approved_build_ready(project_id, prepared["id"]):
                        body += '<p>Production already dispatched or the plan requires inspection. Open its progress and reconcile any interrupted outcome; no automatic replay.</p>'
                    elif panel.busy:
                        body += '<p>A local factory or creative worker is active. Refresh after it finishes.</p>'
                    else:
                        digest = status["session_sha256"]
                        nonce = panel.issue_nonce(("approved_production", project_id, run_id, digest,
                                                  prepared["id"], prepared["sha256"]))
                        body += (f'<h3>Authorize production</h3><p>{e(panel.description)}</p>'
                                 '<p>Only the selected concept and exact prepared plan will be used. '
                                 'Concept approval alone is not a production or budget grant. '
                                 'Complete all applicable upstream approvals before proceeding.</p>'
                                 f'<form method="post" action="/creative/production">{app.hidden(project_id)}'
                                 f'<input type="hidden" name="run_id" value="{e(run_id)}">'
                                 f'<input type="hidden" name="session_sha256" value="{e(digest)}">'
                                 f'<input type="hidden" name="build_id" value="{e(prepared["id"])}">'
                                 f'<input type="hidden" name="plan_sha256" value="{e(prepared["sha256"])}">'
                                 f'<input type="hidden" name="nonce" value="{e(nonce)}">'
                                 '<div class="field"><label class="creative-confirm"><input type="checkbox" name="confirm" value="yes" required> '
                                 'I confirm required approvals and authorize this exact production plan, its reference usage '
                                 'and configured provider budget. I do not authorize publication.</label></div>'
                                 '<button type="submit">Start Production</button></form>')
            body += '</section>'
        elif phase == "reconciliation_required":
            if app.factory_panel is not None and app.factory_panel.creative_active(project_id, run_id):
                body += f'<p role="status">Creative worker active. <a href="{e(creative_url(project_id, run_id))}">Refresh session</a> to see recorded results.</p>'
            else:
                body += '<p>Outcome not verified. Inspect the local receipts and reconcile possible charges before starting another run. Do not retry automatically.</p>'
        if status.get("session_sha256"):
            body += f'<details><summary>Session digest</summary><pre><code>{e(status["session_sha256"])}</code></pre></details>'
    body += '<p><a href="https://github.com/Sinnay-p/game-studio-x/blob/main/docs/studio-x/RUN-GUIDE.md#first-playable-uat-agent-handoff">First playable UAT runbook</a></p>'
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Creative sessions · Studio X</title><style>{css} .concept{{border-bottom:1px solid var(--line);padding:16px 0;overflow-wrap:anywhere}} .concept p{{white-space:pre-wrap}} main{{overflow-wrap:anywhere}} textarea{{font:inherit;width:100%;background:var(--bg);color:var(--text);border:1px solid #596573;border-radius:7px;padding:10px;resize:vertical}} .creative-confirm input{{width:auto;min-height:auto}} .creative-idea{{white-space:pre-wrap}} .activity-controls{{margin-top:16px}}</style></head><body><header><a class="brand" href="/">STUDIO X / Command Center</a><span class="local">Local · creative review</span></header><main>{body}</main></body></html>'
