import http.client
import json
import re
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

from studio_x.command_center import main, make_server
from studio_x.workspaces import WorkspaceStore


class CommandCenterTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "private"
        self.store = WorkspaceStore(self.root)
        self.server = make_server(self.root, Path(__file__).resolve().parents[1], port=0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)
        self.port = self.server.server_address[1]
        self.host = f"127.0.0.1:{self.port}"

    def close_server(self):
        self.server.shutdown()
        self.thread.join(timeout=5)
        self.server.server_close()

    def request(self, method="GET", path="/", fields=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            body = urlencode(fields) if fields is not None else None
            request_headers = {"Content-Type": "application/x-www-form-urlencoded"} if body is not None else {}
            request_headers.update(headers or {})
            conn.request(method, path, body=body, headers=request_headers)
            response = conn.getresponse()
            return response.status, dict(response.getheaders()), response.read().decode()
        finally:
            conn.close()

    def token(self):
        status, headers, body = self.request()
        self.assertEqual(status, 200)
        self.assertIn("Content-Security-Policy", headers)
        self.assertIn("no-store", headers["Cache-Control"])
        self.assertEqual(headers["Referrer-Policy"], "same-origin")
        return re.search(r'name="csrf" value="([^"]+)"', body).group(1)

    def test_autonomous_test_drive_settings_and_one_shot_authorization(self):
        from unittest.mock import Mock
        from studio_x.autonomous import Factory, STAGES
        from studio_x.factory_panel import list_factory_runs
        self.store.create_project("alpha", "Alpha", "godot")
        self.store.create_project("beta", "Beta", "godot")
        app = self.server.app
        observed = []
        repair_options = []

        def make_adapter(allow_repair):
            repair_options.append(allow_repair)
            def adapter(stage, request, output):
                observed.append((stage, request["plan"]["idea"]))
                (output / "evidence.txt").write_text("fixture")
                return {"status": "succeeded", "artifacts": ["evidence.txt"]}
            adapter.survival_test_drive = True
            adapter.allow_repair = allow_repair
            return adapter

        app.enable_factory(Mock(), "Configured fixture")
        self.addCleanup(app.factory_panel.join)
        page_path = "/?project=alpha"
        csrf = self.token()
        settings = {"csrf": csrf, "project_id": "alpha", "mode": "autonomous", "repair": "no"}
        self.assertIn("Execution settings", self.request(path=page_path)[2])
        self.assertEqual(self.request("POST", "/execution/settings", {**settings, "mode": "invalid"})[0], 400)
        self.assertEqual(self.request("POST", "/execution/settings", {**settings, "csrf": "wrong"})[0], 403)
        self.assertEqual(self.request("POST", "/execution/settings", settings)[0], 303)
        self.assertNotIn("Start Autonomous Test Drive", self.request(path=page_path)[2])
        self.assertNotIn("Start Autonomous Test Drive", self.request(path="/?project=beta")[2])
        fields = {"csrf": csrf, "project_id": "alpha", "confirm": "yes", "test_drive_nonce": "invalid"}
        self.assertEqual(self.request("POST", "/execution/test-drive", fields)[0], 400)
        planner = Mock()
        planner.budget = 0.5
        app.factory_panel.enable_creative(planner, {"engine": "godot"})
        app.factory_panel.enable_test_drive(make_adapter)
        page = self.request(path=page_path)[2]
        self.assertIn("Start Autonomous Test Drive", page)
        self.assertIn("Survival Arena", page)
        self.assertIn("Gameplay observation required", page)
        fields["test_drive_nonce"] = re.search(r'name="test_drive_nonce" value="([^"]+)"', page).group(1)
        self.assertEqual(self.request("POST", "/execution/test-drive", {**fields, "confirm": "no"})[0], 400)
        self.assertEqual(self.request("POST", "/execution/test-drive", {**fields, "project_id": "beta"})[0], 400)
        self.assertEqual(self.request("POST", "/execution/test-drive", fields,
                                      {"Origin": "https://example.com"})[0], 403)
        self.assertEqual(observed, [])
        self.assertEqual(self.request("POST", "/execution/settings", {**settings, "repair": "yes"})[0], 303)
        self.assertEqual(self.request("POST", "/execution/test-drive", fields)[0], 400)
        self.assertEqual(self.request("POST", "/execution/settings", settings)[0], 303)
        page = self.request(path=page_path)[2]
        fields["test_drive_nonce"] = re.search(r'name="test_drive_nonce" value="([^"]+)"', page).group(1)
        status, headers, _ = self.request("POST", "/execution/test-drive", fields)
        self.assertEqual(status, 303)
        app.factory_panel.join()
        run = headers["Location"].split("run=")[1]
        self.assertEqual(Factory(self.store).status("alpha", run)["state"], "adapter_stages_complete")
        self.assertEqual(repair_options, [False])
        self.assertEqual([x[0] for x in observed], list(STAGES))
        self.assertTrue(all("Survival Arena" in x[1] for x in observed))
        self.assertEqual(self.request("POST", "/execution/test-drive", fields)[0], 400)
        self.assertEqual(list_factory_runs(self.store, "alpha"), [run])
        self.assertEqual(list_factory_runs(self.store, "beta"), [])
        self.assertIn("Autonomous Test Drive", self.request(path=headers["Location"])[2])

    def test_setup_is_visible_before_factory_is_enabled(self):
        status, _, page = self.request()
        self.assertEqual(status, 200)
        self.assertIn("Environment readiness", page)
        self.assertIn("Factory not enabled", page)
        self.assertIn("Godot fixture validation", page)
        self.assertIn("Not verified", page)
        self.assertIn("--factory-godot-image", page)
        self.store.create_project("alpha", "Alpha", "godot")
        _, _, page = self.request(path="/?project=alpha")
        self.assertIn("Environment readiness", page)
        self.assertNotIn("Open autonomous factory", page)
        self.assertEqual(self.request(path="/factory?project=alpha")[0], 404)

    def test_invalid_factory_configuration_keeps_ui_open_with_specific_guidance(self):
        # Exercise the real CLI entrypoint, replacing only the server lifetime.
        import sys
        from unittest.mock import MagicMock
        app = self.server.app
        server = MagicMock()
        server.__enter__.return_value = server
        server.app = app
        server.server_address = self.server.server_address
        argv = ["command_center", "--root", str(self.root), "--factory-build"]
        with patch.object(sys, "argv", argv), patch(
                "studio_x.command_center.make_server", return_value=server):
            main()
        server.serve_forever.assert_called_once()
        status, _, page = self.request()
        self.assertEqual(status, 200)
        self.assertIn("Setup required", page)
        self.assertIn("Select a trusted local Godot image", page)
        self.assertIn("Set an estimated per-call budget", page)
        self.assertIsNone(app.factory_panel)

    def test_creative_review_and_exact_decision_without_provider_enabled(self):
        from unittest.mock import Mock
        from studio_x.autonomous import Factory
        from studio_x.creative_session import run_creative, creative_status
        from studio_x.specialists import CreativeProfiles
        self.store.create_project("alpha", "Alpha", "godot")
        self.store.create_project("beta", "Beta", "godot")
        factory = Factory(self.store)
        plan = factory.plan("alpha", "Survive waves")
        planner = Mock()
        planner.budget = 0.5
        planner.specialists = CreativeProfiles(Path(__file__).resolve().parents[1])
        draft = {"options": [
            {"id": "a", "title": "First <script>", "concept": "Defend", "tradeoffs": "Small"},
            {"id": "b", "title": "Second", "concept": "Dodge", "tradeoffs": "Simple"}],
            "recommended": "a", "rationale": "Test the core loop"}

        def complete(stage, prompt, **kwargs):
            _, profile = planner.specialists.context(stage)
            result = draft if stage == "creative_proposal" else {
                "findings": [{"id": "art", "blocking": False, "evidence": "Use a simple palette"}]}
            return json.dumps(result), {"stage": stage, "specialist": profile,
                "process_status": "succeeded", "exit_code": 0, "estimated_cost_usd": 0.02}

        planner.complete.side_effect = complete
        result = run_creative(factory, "alpha", plan["id"], {"engine": "godot"},
                              planner, authorized=True)
        path = "/creative?project=alpha&run=" + plan["id"]
        self.assertIn("Creative sessions", self.request(path="/?project=alpha")[2])
        self.assertIn(plan["id"], self.request(path="/creative?project=alpha")[2])
        status, _, page = self.request(path=path)
        self.assertEqual(status, 200)
        self.assertIn("First &lt;script&gt;", page)
        self.assertNotIn("First <script>", page)
        self.assertIn("Use a simple palette", page)
        self.assertIn("Approve selected concept", page)
        self.assertEqual(self.request(path=path.replace("alpha", "beta"))[0], 400)
        fields = {"csrf": self.token(), "project_id": "alpha", "run_id": plan["id"],
                  "session_sha256": result["session_sha256"], "decision": "approve", "option_id": "b"}
        self.assertEqual(self.request("POST", "/creative/decide", fields,
                                      {"Origin": "https://example.com"})[0], 403)
        self.assertEqual(self.request("POST", "/creative/decide",
                                      {**fields, "csrf": "wrong"})[0], 403)
        self.assertEqual(self.request("POST", "/creative/decide",
                                      {**fields, "session_sha256": "0" * 64})[0], 400)
        status, headers, _ = self.request("POST", "/creative/decide", fields)
        self.assertEqual(status, 303)
        self.assertEqual(headers["Location"], path)
        self.assertEqual(creative_status(factory, "alpha", plan["id"])["selected_option"], "b")
        self.assertIn("Concept approved", self.request(path=path)[2])
        self.assertEqual(self.request("POST", "/creative/decide", fields)[0], 400)
        self.assertEqual(factory.status("alpha", plan["id"])["state"], "planned")
        approved = creative_status(factory, "alpha", plan["id"])
        prepare = {"csrf": self.token(), "project_id": "alpha", "run_id": plan["id"],
                   "session_sha256": approved["session_sha256"]}
        self.assertIn("Prepare build plan", self.request(path=path)[2])
        self.assertEqual(self.request("POST", "/creative/handoff",
                                      {**prepare, "session_sha256": result["session_sha256"]})[0], 400)
        self.assertEqual(self.request("POST", "/creative/handoff",
                                      {**prepare, "project_id": "beta"})[0], 400)
        self.assertEqual(self.request("POST", "/creative/handoff", prepare,
                                      {"Origin": "https://example.com"})[0], 403)
        self.assertEqual(self.request("POST", "/creative/handoff",
                                      {**prepare, "csrf": "wrong"})[0], 403)
        self.assertEqual(self.request("POST", "/creative/handoff", prepare)[0], 303)
        _, _, page = self.request(path=path)
        self.assertIn("Build plan prepared", page)
        build_id = re.search(r'id="prepared-build-id">([0-9a-f]{32})<', page).group(1)
        self.assertNotEqual(build_id, plan["id"])
        _, build = factory._plan("alpha", build_id)
        self.assertIn("Dodge", build["idea"])
        self.assertNotIn("Defend", build["idea"])
        self.assertEqual(build["assets"], plan["assets"])
        self.assertEqual(factory.status("alpha", build_id)["state"], "planned")
        self.assertEqual(self.request("POST", "/creative/handoff", prepare)[0], 303)
        self.assertIn(build_id, self.request(path=path)[2])
        from studio_x.factory_panel import list_factory_runs
        self.assertEqual(set(list_factory_runs(self.store, "alpha")), {plan["id"], build_id})
        self.assertEqual(planner.complete.call_count, 2)

        from studio_x.session import interactive_session_lock
        from studio_x.autonomous import STAGES
        received = []
        entered, release = threading.Event(), threading.Event()

        def production(stage, request, output):
            received.append((stage, request["plan"]["id"], request["plan"]["idea"]))
            if stage == "design":
                entered.set()
                if not release.wait(10):
                    raise RuntimeError("Test did not release build worker")
            (output / "evidence.txt").write_text("fixture")
            return {"status": "succeeded", "artifacts": ["evidence.txt"]}

        app = self.server.app
        app.enable_factory(production, "Fixture production budget and provider")
        self.addCleanup(app.factory_panel.join)
        self.addCleanup(release.set)
        fields = {**prepare, "build_id": build_id, "plan_sha256": build["sha256"],
                  "confirm": "yes", "nonce": "invalid"}
        self.assertNotIn("Start Production", self.request(path=path)[2])
        self.assertEqual(self.request("POST", "/creative/production", fields)[0], 400)
        app.factory_panel.enable_creative(planner, {"engine": "godot"})
        page = self.request(path=path)[2]
        self.assertIn("Start Production", page)
        self.assertIn("Fixture production budget and provider", page)
        fields["nonce"] = re.search(r'name="nonce" value="([^"]+)"', page).group(1)
        for changes in ({"confirm": "no"}, {"project_id": "beta"},
                        {"session_sha256": result["session_sha256"]},
                        {"build_id": plan["id"]}, {"plan_sha256": "0"*64}):
            self.assertEqual(self.request("POST", "/creative/production", {**fields, **changes})[0], 400)
        self.assertEqual(self.request("POST", "/creative/production", fields,
                                      {"Origin": "https://example.com"})[0], 403)
        self.assertEqual(self.request("POST", "/creative/production", {**fields, "csrf": "wrong"})[0], 403)
        with interactive_session_lock(self.store, "alpha"):
            self.assertEqual(self.request("POST", "/creative/production", fields)[0], 400)
        self.assertEqual(received, [])
        self.assertEqual(factory.status("alpha", build_id)["state"], "planned")
        status, headers, _ = self.request("POST", "/creative/production", fields)
        self.assertEqual(status, 303)
        self.assertEqual(headers["Location"], "/factory?project=alpha&run=" + build_id)
        try:
            self.assertTrue(entered.wait(5))
            self.assertEqual(self.request("POST", "/creative/production", fields)[0], 400)
            self.assertNotIn("Start Production", self.request(path=path)[2])
        finally:
            release.set()
        app.factory_panel.join()
        self.assertEqual([entry[0] for entry in received], list(STAGES))
        self.assertTrue(all(entry[1] == build_id and "Dodge" in entry[2]
                            and "Defend" not in entry[2] for entry in received))
        self.assertEqual(factory.status("alpha", build_id)["state"], "adapter_stages_complete")
        self.assertEqual(factory.status("alpha", plan["id"])["state"], "planned")
        self.assertEqual(planner.complete.call_count, 2)
        self.assertEqual(set(list_factory_runs(self.store, "alpha")), {plan["id"], build_id})
        self.assertNotIn("Start Production", self.request(path=path)[2])
        self.assertEqual(self.request("POST", "/creative/production", fields)[0], 400)

    def test_checkpoint_recovery_guidance_never_replays_a_stage(self):
        from studio_x.autonomous import Factory
        from studio_x.workspaces import _publish
        self.store.create_project("alpha", "Alpha", "godot")
        self.store.create_project("beta", "Beta", "godot")
        factory = Factory(self.store)
        calls = []

        def adapter(stage, request, output):
            calls.append(stage)
            (output / "evidence.txt").write_text("fixture")
            return {"status": "succeeded", "artifacts": ["evidence.txt"]}

        self.server.app.enable_factory(adapter, "Fixture production")
        plan = factory.plan("alpha", "Survive waves")
        run = plan["id"]
        page_path = "/factory?project=alpha&run=" + run

        def page():
            status, _, body = self.request(path=page_path)
            self.assertEqual(status, 200)
            return body

        self.assertNotIn("./studio factory continue-build", page())
        folder = factory._folder("alpha", run)
        _publish(folder / "ui-dispatch.json", {"schema_version": 1, "kind": "local_browser"})
        self.assertIn("Do not restart this dispatch", page())
        self.assertNotIn("./studio factory continue-build", page())
        self.assertEqual(calls, [])
        factory.advance("alpha", run, adapter)
        ready = page()
        self.assertIn("Verified checkpoint available", ready)
        self.assertIn("Art direction &amp; assets", ready)
        self.assertIn("./studio factory status alpha " + run, ready)
        self.assertIn("./studio factory continue-build alpha " + run, ready)
        self.assertIn("--specialists --pixel-assets", ready)
        self.assertIn("original provider configuration", ready)
        self.assertEqual(calls, ["design"])
        self.assertEqual(self.request(path=page_path.replace("alpha", "beta"))[0], 400)

        def interrupted(stage, request, output):
            calls.append(stage)
            raise RuntimeError("interrupted fixture")

        with self.assertRaises(RuntimeError):
            factory.advance("alpha", run, interrupted)
        blocked = page()
        self.assertIn("Unresolved stage claim", blocked)
        self.assertNotIn("./studio factory continue-build", blocked)
        self.assertEqual(calls, ["design", "asset_plan"])

        failed = factory.plan("alpha", "Failed fixture")
        def fail(stage, request, output):
            return {"status": "failed", "artifacts": []}
        factory.advance("alpha", failed["id"], fail)
        _, _, failed_page = self.request(path="/factory?project=alpha&run=" + failed["id"])
        self.assertIn("Stage failure requires inspection", failed_page)
        self.assertNotIn("./studio factory continue-build", failed_page)

    def test_creative_intake_is_private_and_does_not_start_provider(self):
        from test_factory_panel import multipart
        from studio_x.autonomous import Factory
        from studio_x.creative_session import creative_status
        from studio_x.factory_panel import list_factory_runs
        self.store.create_project("alpha", "Alpha", "godot")
        self.store.create_project("beta", "Beta", "godot")
        status, _, page = self.request(path="/creative?project=alpha")
        self.assertEqual(status, 200)
        self.assertIn("Save creative brief", page)
        nonce = re.search(r'name="nonce" value="([^"]+)"', page).group(1)
        fields = {"csrf": self.token(), "nonce": nonce, "project_id": "alpha",
                  "idea": "Survive <waves>", "confirm": "yes"}

        def submit(values, origin=None):
            kind, body = multipart(values, [("hero.png", b"fixture")])
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
            try:
                headers = {"Content-Type": kind}
                if origin:
                    headers["Origin"] = origin
                conn.request("POST", "/creative/intake", body=body, headers=headers)
                response = conn.getresponse()
                result = response.status, response.getheader("Location")
                response.read()
                return result
            finally:
                conn.close()

        self.assertEqual(submit(fields, "https://example.com")[0], 403)
        self.assertEqual(submit({**fields, "csrf": "wrong"})[0], 403)
        self.assertEqual(submit({**fields, "confirm": "no"})[0], 400)
        self.assertEqual(submit({**fields, "project_id": "beta"})[0], 400)
        status, destination = submit(fields)
        self.assertEqual(status, 303)
        run_id = destination.split("run=")[1]
        factory = Factory(self.store)
        self.assertEqual(factory.status("alpha", run_id)["state"], "planned")
        self.assertEqual(creative_status(factory, "alpha", run_id)["phase"], "not_started")
        self.assertIsNone(self.server.app.factory_panel)
        status, _, page = self.request(path=destination)
        self.assertEqual(status, 200)
        self.assertIn("Survive &lt;waves&gt;", page)
        self.assertIn("hero.png", page)
        self.assertIn("No provider calls", page)
        self.assertIn(run_id, self.request(path="/creative?project=alpha")[2])
        self.assertNotIn(run_id, self.request(path="/creative?project=beta")[2])
        self.assertEqual(submit(fields)[0], 400)
        self.assertEqual(list_factory_runs(self.store, "alpha"), [run_id])
        self.assertEqual(list_factory_runs(self.store, "beta"), [])

    def test_creative_start_requires_authorization_and_reuses_single_worker(self):
        from unittest.mock import Mock
        from studio_x.autonomous import Factory
        from studio_x.creative_session import creative_status, run_creative
        from studio_x.specialists import CreativeProfiles
        self.store.create_project("alpha", "Alpha", "godot")
        self.store.create_project("beta", "Beta", "godot")
        factory = Factory(self.store)
        plan = factory.plan("alpha", "Survive waves")
        planner = Mock()
        planner.budget = 0.5
        planner.specialists = CreativeProfiles(Path(__file__).resolve().parents[1])
        draft = {"options": [
            {"id": "a", "title": "First", "concept": "Defend", "tradeoffs": "Small"},
            {"id": "b", "title": "Second", "concept": "Dodge", "tradeoffs": "Simple"}],
            "recommended": "a", "rationale": "Test the core loop"}

        entered, release = threading.Event(), threading.Event()

        def complete(stage, prompt, **kwargs):
            if stage == "creative_proposal":
                entered.set()
                if not release.wait(10):
                    raise RuntimeError("Test did not release creative worker")
            _, profile = planner.specialists.context(stage)
            result = draft if stage == "creative_proposal" else {"findings": []}
            return json.dumps(result), {"stage": stage, "specialist": profile,
                "process_status": "succeeded", "exit_code": 0, "estimated_cost_usd": 0.02}

        planner.complete.side_effect = complete
        build = Mock()
        app = self.server.app
        app.enable_factory(build, "Fixture build")
        self.addCleanup(app.factory_panel.join)
        self.addCleanup(release.set)
        page_path = "/creative?project=alpha&run=" + plan["id"]
        fields = {"csrf": self.token(), "project_id": "alpha", "run_id": plan["id"],
                  "plan_sha256": plan["sha256"], "confirm": "yes"}
        self.assertNotIn("Start Creative Session", self.request(path=page_path)[2])
        self.assertEqual(self.request("POST", "/creative/start", fields)[0], 400)
        planner.complete.assert_not_called()
        app.factory_panel.enable_creative(planner, {"engine": "godot"})
        page = self.request(path=page_path)[2]
        self.assertIn("Start Creative Session", page)
        self.assertIn("$2.00", page)
        fields["nonce"] = re.search(r'name="nonce" value="([^"]+)"', page).group(1)
        self.assertEqual(self.request("POST", "/creative/start", fields,
                                      {"Origin": "https://example.com"})[0], 403)
        self.assertEqual(self.request("POST", "/creative/start", {**fields, "csrf": "wrong"})[0], 403)
        self.assertEqual(self.request("POST", "/creative/start", {**fields, "confirm": "no"})[0], 400)
        self.assertEqual(self.request("POST", "/creative/start", {**fields, "project_id": "beta"})[0], 400)
        self.assertEqual(self.request("POST", "/creative/start", {**fields, "plan_sha256": "0"*64})[0], 400)
        planner.complete.assert_not_called()
        status, headers, _ = self.request("POST", "/creative/start", fields)
        self.assertEqual(status, 303)
        self.assertEqual(headers["Location"], page_path)
        try:
            self.assertTrue(entered.wait(5))
            self.assertIn("Creative worker active", self.request(path=page_path)[2])
            with self.assertRaises(ValueError):
                run_creative(factory, "alpha", plan["id"], {"engine": "godot"},
                             planner, authorized=True)
            self.assertEqual(self.request("POST", "/creative/start", fields)[0], 400)
        finally:
            release.set()
        app.factory_panel.join()
        self.assertEqual(creative_status(factory, "alpha", plan["id"])["phase"], "awaiting_decision")
        self.assertIn("Approve selected concept", self.request(path=page_path)[2])
        self.assertEqual(self.request("POST", "/creative/start", fields)[0], 400)
        self.assertEqual(planner.complete.call_count, 2)
        build.assert_not_called()
        self.assertEqual(factory.status("alpha", plan["id"])["state"], "planned")

    def test_autonomous_factory_is_opt_in_and_scoped(self):
        from test_factory_panel import multipart
        self.store.create_project("alpha", "Alpha", "godot")
        self.store.create_project("beta", "Beta", "godot")
        status, _, _ = self.request(path="/factory?project=alpha")
        self.assertEqual(status, 404)
        def adapter(stage, request, output):
            (output / "evidence.txt").write_text("fixture")
            return {"status": "succeeded", "artifacts": ["evidence.txt"]}
        self.server.app.enable_factory(adapter, "Fixture provider")
        self.addCleanup(self.server.app.factory_panel.join)
        _, _, page = self.request(path="/?project=alpha")
        self.assertIn("Open autonomous factory", page)
        status, _, page = self.request(path="/factory?project=alpha")
        self.assertEqual(status, 200)
        self.assertIn("Start autonomous build", page)
        self.assertIn('enctype="multipart/form-data"', page)
        nonce = re.search(r'name="nonce" value="([^"]+)"', page).group(1)
        fields = {"csrf": self.token(), "nonce": nonce, "project_id": "alpha",
                  "idea": "Survive waves", "confirm": "yes"}
        kind, body = multipart(fields, [("hero.png", b"fixture")])
        def submit(origin=None):
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
            try:
                headers = {"Content-Type": kind}
                if origin:
                    headers["Origin"] = origin
                conn.request("POST", "/factory/start", body=body, headers=headers)
                response = conn.getresponse()
                result = response.status, response.getheader("Location")
                response.read()
                return result
            finally:
                conn.close()
        self.assertEqual(submit("https://example.com")[0], 403)
        status, destination = submit()
        self.assertEqual(status, 303)
        self.server.app.factory_panel.join()
        run = destination.split("run=")[1]
        status, _, page = self.request(path=destination)
        self.assertEqual(status, 200)
        self.assertIn("Pipeline stages complete", page)
        self.assertNotIn("Download Godot source ZIP", page)
        status, _, creative_page = self.request(path="/creative?project=alpha&run=" + run)
        self.assertEqual(status, 200)
        self.assertIn("This plan has already entered production", creative_page)
        self.assertNotIn("No provider calls have been made", creative_page)
        self.assertNotIn("Next: creative direction", creative_page)
        status, _, data = self.request(path="/api/factory?project=alpha&run=" + run)
        self.assertEqual(status, 200)
        self.assertFalse(json.loads(data)["download_ready"])
        self.assertEqual(self.request(path="/api/factory?project=beta&run=" + run)[0], 400)
        self.assertEqual(submit()[0], 400)
        self.assertEqual(len(self.server.app.factory_panel.list_runs("alpha")), 1)

    def test_create_provision_prepare_and_resume_original_skill(self):
        token = self.token()
        status, headers, _ = self.request("POST", "/create",
            {"csrf": token, "project_id": "alpha", "title": "Alpha", "engine": "godot"})
        self.assertEqual(status, 303)
        self.assertEqual(headers["Location"], "/?project=alpha")
        status, _, page = self.request(path=headers["Location"])
        self.assertEqual(status, 200)
        self.assertIn("Provision original studio", page)
        status, _, _ = self.request("POST", "/provision", {"csrf": token, "project_id": "alpha"})
        self.assertEqual(status, 303)
        self.assertTrue((self.root / "projects/alpha/source/.claude/skills/start/SKILL.md").is_file())
        status, _, page = self.request(path="/?project=alpha")
        self.assertIn("Prepare Claude session", page)
        self.assertIn("--continue", page)
        status, headers, _ = self.request("POST", "/prepare", {
            "csrf": token, "project_id": "alpha", "skill": "brainstorm", "arguments": "city survival"})
        self.assertEqual(status, 303)
        status, _, page = self.request(path=headers["Location"])
        self.assertEqual(status, 200)
        self.assertIn("/brainstorm city survival", page)
        self.assertIn("--session-id", page)
        self.assertIn("Session history", page)
        self.assertIn("launch alpha", page)
        self.assertIn("Prepared (not observed running)", page)
        _, _, history_page = self.request(path="/?project=alpha")
        self.assertIn("/brainstorm", history_page)
        self.assertIn("Prepared (not observed running)", history_page)
        self.assertIn("No Claude process has been launched", page)
        self.assertEqual(self.store.get_project("alpha")["title"], "Alpha")
        self.assertEqual(self.store.list_runs("alpha"), [])

    def test_selected_resume_command_names_exact_handoff_after_edits(self):
        self.store.create_project("alpha", "Alpha", "godot")
        self.server.app.provisioner.provision("alpha")
        first = self.server.app.handoff.prepare("alpha", "start")
        other = self.server.app.handoff.prepare("alpha", "brainstorm")
        (Path(first["cwd"]) / "game.txt").write_text("private game")
        status, _, page = self.request(path="/?project=alpha&handoff=" + first["id"])
        self.assertEqual(status, 200)
        self.assertIn("Resume selected session", page)
        self.assertIn("resume alpha --handoff " + first["id"], page)
        self.assertNotIn("resume alpha --handoff " + other["id"], page)
        self.assertIn("previous Claude process has stopped", page)

    def test_selected_session_displays_only_its_original_audit_events(self):
        self.store.create_project("alpha", "Alpha", "godot")
        self.server.app.provisioner.provision("alpha")
        first = self.server.app.handoff.prepare("alpha", "start")
        other = self.server.app.handoff.prepare("alpha", "brainstorm")
        log = self.root / "projects/alpha/source/production/session-logs/agent-audit.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(f"20261208_010203 | {first['session_id']} | Agent invoked: qa-lead\n"
                       f"20261208_010204 | {other['session_id']} | Agent invoked: art-director\n"
                       f"20261208_010205 | {first['session_id']} | Agent completed: qa-lead\n")
        status, _, page = self.request(path="/?project=alpha&handoff=" + first["id"])
        self.assertEqual(status, 200)
        self.assertIn("Agent activity", page)
        self.assertIn("Refresh activity", page)
        self.assertIn("qa-lead</strong> — Completed", page)
        self.assertIn("qa-lead</strong> — Invoked", page)
        self.assertNotIn("art-director</strong>", page)
        self.assertIn("not proof of running agents", page)

    def test_activity_endpoint_is_read_only_scoped_and_same_origin(self):
        self.store.create_project("alpha", "Alpha", "godot")
        self.store.create_project("beta", "Beta", "godot")
        self.server.app.provisioner.provision("alpha")
        plan = self.server.app.handoff.prepare("alpha", "start")
        path = "/api/activity?project=alpha&handoff=" + plan["id"]
        status, headers, body = self.request(path=path)
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "application/json; charset=utf-8")
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(json.loads(body), {"state": "not_recorded", "events": [], "truncated": False})
        self.assertEqual(self.request(path=path, headers={"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.request(path=path, headers={"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.request(path=path.replace("project=alpha", "project=beta"))[0], 400)
        self.assertEqual(self.request(path=path + "&project=beta")[0], 400)
        self.assertEqual(self.request(path=path, headers={"Host": "evil.example"})[0], 403)
        self.assertEqual(self.request("POST", path, {})[0], 404)
        status, headers, script = self.request(path="/assets/activity.js")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "application/javascript; charset=utf-8")
        self.assertIn("script-src 'self'", headers["Content-Security-Policy"])
        self.assertNotIn("'unsafe-eval'", headers["Content-Security-Policy"])
        self.assertNotIn(self.server.app.token, script)

    def test_opt_in_conversation_view_is_scoped_and_text_only(self):
        self.store.create_project("alpha", "Alpha", "godot")
        self.store.create_project("beta", "Beta", "godot")
        self.server.app.provisioner.provision("alpha")
        plan = self.server.app.handoff.prepare("alpha", "start")
        config = self.root.parent / "claude-config"
        directory = config / "projects" / re.sub(r"[^a-zA-Z0-9-]", "-", plan["cwd"])
        directory.mkdir(parents=True)
        path = directory / (plan["session_id"] + ".jsonl")
        common = {"sessionId": plan["session_id"], "cwd": plan["cwd"]}
        def row(role, content, **fields):
            return json.dumps({**common, "type": role,
                               "message": {"role": role, "content": content}, **fields})
        path.write_text("\n".join([
            row("user", "Build a city"),
            row("assistant", [{"type": "thinking", "thinking": "PRIVATE_REASONING"},
                              {"type": "text", "text": "A <script>safe</script> plan"},
                              {"type": "tool_use", "input": {"key": "PRIVATE_TOOL"}}]),
            row("user", [{"type": "tool_result", "content": "PRIVATE_RESULT"}]),
            row("user", "PRIVATE_META", isMeta=True),
            row("assistant", "PRIVATE_OTHER", sessionId="other"),
            row("assistant", "PRIVATE_CWD", cwd="/other"),
            row("assistant", "PRIVATE_SIDECHAIN", isSidechain=True),
        ]) + "\n" + row("user", "PARTIAL_WRITE"))
        url = "/conversation?project=alpha&handoff=" + plan["id"]
        self.assertEqual(self.request(path=url)[0], 404)
        api = url.replace("/conversation?", "/api/conversation?")
        self.assertEqual(self.request(path=api)[0], 404)
        self.server.app.enable_conversations(config)
        status, headers, body = self.request(path=url)
        self.assertEqual(status, 200)
        self.assertIn("no-store", headers["Cache-Control"])
        self.assertIn("Build a city", body)
        api_status, api_headers, api_body = self.request(path=api)
        self.assertEqual(api_status, 200)
        self.assertEqual(api_headers["Cache-Control"], "no-store")
        self.assertEqual(api_headers["Content-Type"], "application/json; charset=utf-8")
        self.assertEqual(json.loads(api_body)["messages"], [{"role": "user", "text": "Build a city"}, {"role": "assistant", "text": "A <script>safe</script> plan"}])
        self.assertEqual(self.request(path=api, headers={"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.request(path=api, headers={"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.request(path=api.replace("project=alpha", "project=beta"))[0], 400)
        self.assertEqual(self.request(path=api + "&path=/etc/passwd")[0], 400)
        self.assertEqual(self.request("POST", api, {})[0], 404)
        self.assertIn("A &lt;script&gt;safe&lt;/script&gt; plan", body)
        for text in ("PRIVATE_", "PARTIAL_WRITE", "<script>safe</script>"):
            self.assertNotIn(text, body)
        self.assertEqual(self.request(path=url.replace("project=alpha", "project=beta"))[0], 400)
        self.assertEqual(self.request(path=url, headers={"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.request(path=url + "&path=/etc/passwd")[0], 400)
        path.unlink()
        path.symlink_to(config / "unrelated.jsonl")
        self.assertEqual(self.request(path=url)[0], 400)

    def test_conversation_bounds_and_missing_log(self):
        self.store.create_project("alpha", "Alpha", "godot")
        self.server.app.provisioner.provision("alpha")
        plan = self.server.app.handoff.prepare("alpha", "start")
        config = self.root.parent / "claude-config"
        self.server.app.enable_conversations(config)
        url = "/conversation?project=alpha&handoff=" + plan["id"]
        self.assertIn("No matching conversation text found", self.request(path=url)[2])
        directory = config / "projects" / re.sub(r"[^a-zA-Z0-9-]", "-", plan["cwd"])
        directory.mkdir(parents=True)
        path = directory / (plan["session_id"] + ".jsonl")
        def row(text):
            return json.dumps({"type": "user", "sessionId": plan["session_id"],
                               "cwd": plan["cwd"], "message": {"role": "user", "content": text}}) + "\n"
        path.write_text("x" * 280000 + "\n" + row("OLD_SENTINEL") +
                        "".join(row(f"record-{i:02d}") for i in range(45)) +
                        row("z" * 4000 + "CLIPPED_SENTINEL"))
        status, _, page = self.request(path=url)
        self.assertEqual(status, 200)
        self.assertIn("Recent, bounded view only", page)
        self.assertIn("record-44", page)
        self.assertIn("z" * 4000, page)
        self.assertNotIn("record-00", page)
        self.assertNotIn("OLD_SENTINEL", page)
        self.assertNotIn("CLIPPED_SENTINEL", page)

    def test_rejects_cross_origin_invalid_host_and_missing_token(self):
        token = self.token()
        fields = {"csrf": token, "project_id": "alpha", "title": "Alpha", "engine": "godot"}
        self.assertEqual(self.request("POST", "/create", fields,
                         {"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.request("POST", "/create", fields,
                         {"Origin": "null", "Sec-Fetch-Site": "same-origin"})[0], 403)
        self.assertEqual(self.request("POST", "/create", fields,
                         {"Origin": f"http://{self.host}", "Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.request("POST", "/create", {**fields, "csrf": "bad"})[0], 403)
        self.assertEqual(self.request(headers={"Host": "evil.example"})[0], 403)
        self.assertEqual(self.store.list_projects(), [])

    def test_terminal_dispatch_requires_opt_in_and_same_origin(self):
        token = self.token()
        self.store.create_project("alpha", "Alpha", "godot")
        self.server.app.provisioner.provision("alpha")
        plan = self.server.app.handoff.prepare("alpha", "start")
        fields = {"csrf": token, "project_id": "alpha", "handoff_id": plan["id"]}
        url = "/?project=alpha&handoff=" + plan["id"]
        with patch("studio_x.terminal_launch.sys.platform", "darwin"), patch(
                "studio_x.terminal_launch._run_osascript") as run:
            self.assertNotIn("Open Claude in Terminal", self.request(path=url)[2])
            self.assertEqual(self.request("POST", "/open-terminal", fields)[0], 400)
            self.server.app.terminal.enabled = True
            self.assertIn("Open Claude in Terminal", self.request(path=url)[2])
            self.assertEqual(self.request("POST", "/open-terminal", fields,
                             {"Origin": "https://evil.example"})[0], 403)
            self.assertEqual(self.request("POST", "/open-terminal", {**fields, "csrf": "bad"})[0], 403)
            run.assert_not_called()
            self.assertEqual(self.request("POST", "/open-terminal", fields)[0], 303)
            self.assertIn("Terminal open requested", self.request(path=url)[2])
            self.assertEqual(self.request("POST", "/open-terminal", fields)[0], 400)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(self.server.app.history.get("alpha", plan["id"])["state"], "prepared")

    def test_html_escapes_title_and_rejects_traversal(self):
        token = self.token()
        status, _, _ = self.request("POST", "/create", {"csrf": token, "project_id": "alpha",
                                      "title": "<script>alert(1)</script>", "engine": "web"})
        self.assertEqual(status, 303)
        _, _, page = self.request(path="/?project=alpha")
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertEqual(self.request(path="/?project=..%2Fescape")[0], 400)


if __name__ == "__main__":
    unittest.main()
