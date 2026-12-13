"""Browser-level regression for the local Command Center's native forms."""
import tempfile
import threading
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

from studio_x.command_center import make_server
from studio_x.workspaces import WorkspaceStore


class BrowserFormTest(unittest.TestCase):
    def test_native_form_workflow_on_both_loopback_hosts(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "private"
            with make_server(root, Path(__file__).resolve().parents[1], port=0) as server:
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    with sync_playwright() as pw:
                        browser = pw.chromium.launch()
                        try:
                            for i, host in enumerate(("127.0.0.1", "localhost")):
                                with self.subTest(host=host):
                                    page = browser.new_page()
                                    page.set_default_timeout(15000)
                                    page.goto(f"http://{host}:{server.server_port}/")
                                    pid = f"browser-{i}"
                                    page.get_by_label("Game title").fill("Browser Game")
                                    page.get_by_label("Project ID").fill(pid)
                                    with page.expect_response(lambda r: r.request.method == "POST") as pending:
                                        page.get_by_role("button", name="Create game").click()
                                    response = pending.value
                                    self.assertEqual(response.status, 303, "Native create form rejected; Origin=" +
                                                     str(response.request.header_value("origin")))
                                    page.get_by_role("button", name="Provision original studio").click()
                                    page.get_by_role("button", name="Prepare Claude session").click()
                                    page.get_by_text("Session prepared", exact=True).wait_for()
                                    prompt = page.get_by_role("heading", name="Claude prompt", exact=True).locator("xpath=following-sibling::pre[1]")
                                    self.assertEqual(prompt.inner_text().strip(), "/start")
                                    self.assertEqual(WorkspaceStore(root).get_project(pid)["title"], "Browser Game")
                                    page.close()
                        finally:
                            browser.close()
                finally:
                    server.shutdown()
                    thread.join(timeout=5)


    def test_activity_updates_without_reloading_or_discarding_form_input(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "private"
            with make_server(root, Path(__file__).resolve().parents[1], port=0) as server:
                app = server.app
                app.store.create_project("alpha", "Alpha", "godot")
                app.provisioner.provision("alpha")
                plan = app.handoff.prepare("alpha", "start")
                other = app.handoff.prepare("alpha", "brainstorm")
                log = root / "projects/alpha/source/production/session-logs/agent-audit.log"
                log.parent.mkdir(parents=True, exist_ok=True)
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    with sync_playwright() as pw:
                        browser = pw.chromium.launch()
                        try:
                            page = browser.new_page()
                            page.set_default_timeout(15000)
                            page.goto(f"http://127.0.0.1:{server.server_port}/?project=alpha&handoff={plan['id']}")
                            page.get_by_label("Skill arguments (optional)").fill("unsaved concept")
                            page.get_by_text("No audit log recorded yet.", exact=True).wait_for()
                            log.write_text(f"20261208_010203 | {plan['session_id']} | Agent invoked: qa-lead\n"
                                           f"20261208_010204 | {other['session_id']} | Agent invoked: art-director\n")
                            page.get_by_text("qa-lead", exact=True).wait_for()
                            self.assertEqual(page.get_by_text("art-director", exact=True).count(), 0)
                            self.assertEqual(page.get_by_label("Skill arguments (optional)").input_value(), "unsaved concept")
                            page.get_by_role("button", name="Pause activity updates").click()
                            with log.open("a") as out:
                                out.write(f"20261208_010205 | {plan['session_id']} | Agent completed: qa-lead\n")
                            page.wait_for_timeout(3500)
                            self.assertEqual(page.locator("#activity-events li").filter(has_text="Completed").count(), 0)
                            page.get_by_role("button", name="Resume activity updates").click()
                            page.locator("#activity-events li").filter(has_text="Completed").wait_for()
                            self.assertEqual(page.get_by_label("Skill arguments (optional)").input_value(), "unsaved concept")
                        finally:
                            browser.close()
                finally:
                    server.shutdown()
                    thread.join(timeout=5)


    def test_conversation_updates_only_selected_session_and_can_pause(self):
        import json
        import re
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "private"
            with make_server(root, Path(__file__).resolve().parents[1], port=0) as server:
                app = server.app
                app.store.create_project("alpha", "Alpha", "godot")
                app.provisioner.provision("alpha")
                plan = app.handoff.prepare("alpha", "start")
                config = Path(temp) / "claude-config"
                app.enable_conversations(config)
                directory = config / "projects" / re.sub(r"[^a-zA-Z0-9-]", "-", plan["cwd"])
                directory.mkdir(parents=True)
                log = directory / (plan["session_id"] + ".jsonl")
                def append(text, session=None):
                    with log.open("a") as out:
                        out.write(json.dumps({"type": "assistant", "sessionId": session or plan["session_id"],
                                             "cwd": plan["cwd"], "message": {"role": "assistant",
                                             "content": [{"type": "text", "text": text}]}}) + "\n")
                append("Initial reply")
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    with sync_playwright() as pw:
                        browser = pw.chromium.launch()
                        try:
                            page = browser.new_page()
                            page.set_default_timeout(15000)
                            page.goto(f"http://127.0.0.1:{server.server_port}/?project=alpha&handoff={plan['id']}")
                            page.get_by_role("link", name="View conversation").click()
                            page.get_by_text("Initial reply", exact=True).wait_for()
                            append("Another <script>alert(1)</script> reply")
                            append("FOREIGN_SESSION", session="other")
                            page.get_by_text("Another <script>alert(1)</script> reply", exact=True).wait_for()
                            self.assertEqual(page.get_by_text("FOREIGN_SESSION", exact=True).count(), 0)
                            self.assertEqual(page.locator("#conversation-messages script").count(), 0)
                            page.get_by_role("button", name="Pause conversation updates").click()
                            append("Paused reply")
                            page.wait_for_timeout(3500)
                            self.assertEqual(page.get_by_text("Paused reply", exact=True).count(), 0)
                            page.get_by_role("button", name="Resume conversation updates").click()
                            page.get_by_text("Paused reply", exact=True).wait_for()
                        finally:
                            browser.close()
                finally:
                    server.shutdown()
                    thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
