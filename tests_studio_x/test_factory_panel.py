import tempfile
import threading
import unittest
from pathlib import Path

from studio_x.factory_panel import FactoryPanel, parse_intake
from studio_x.session import interactive_session_lock
from studio_x.workspaces import WorkspaceStore


def multipart(fields, uploads=()):
    boundary = "StudioTestBoundary"
    chunks = []
    for key, value in fields.items():
        chunks.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n'.encode() + value.encode() + b"\r\n")
    for name, content in uploads:
        chunks.append(f'--{boundary}\r\nContent-Disposition: form-data; name="assets"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode() + content + b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode())
    return "multipart/form-data; boundary=" + boundary, b"".join(chunks)


class FactoryPanelTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = WorkspaceStore(Path(tmp.name) / "private")
        self.store.create_project("alpha", "Alpha", "godot")
        self.store.create_project("beta", "Beta", "godot")
        self.started = threading.Event()
        self.release = threading.Event()
        self.calls = []
        def adapter(stage, request, output):
            self.calls.append(stage)
            if stage == "design":
                self.started.set()
                if not self.release.wait(5):
                    raise RuntimeError("fixture timeout")
            (output / "evidence.txt").write_text("fixture")
            return {"status": "succeeded", "artifacts": ["evidence.txt"]}
        self.panel = FactoryPanel(self.store, adapter, description="Fixture provider")
        self.addCleanup(self.finish)

    def finish(self):
        self.release.set()
        self.panel.join()

    def test_intake_parses_native_file_form_and_rejects_unsafe_names(self):
        fields = {"csrf": "token", "project_id": "alpha", "idea": "Survive waves", "confirm": "yes"}
        kind, body = multipart(fields, [("Hero Reference.png", b"fixture")])
        parsed, uploads = parse_intake(kind, body)
        self.assertEqual(parsed, fields)
        self.assertEqual(uploads, [("Hero Reference.png", b"fixture")])
        for name in ("../escape.png", "tool.sh", ".hidden.png", "a\\b.png"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                parse_intake(*multipart(fields, [(name, b"fixture")]))
        with self.assertRaises(ValueError):
            parse_intake(*multipart(fields, [("a.png", b"a"), ("A.PNG", b"b")]))

    def test_start_is_nonblocking_and_tracks_only_observed_active_run(self):
        run = self.panel.start("alpha", "Survive waves", [("hero.png", b"fixture")])
        self.assertTrue(self.started.wait(5))
        active = self.panel.observe("alpha", run)
        self.assertTrue(active["active"])
        with self.assertRaises(ValueError):
            self.panel.start("beta", "Another game", [])
        with self.assertRaises(ValueError):
            with interactive_session_lock(self.store, "alpha"):
                pass
        with self.assertRaises((ValueError, OSError)):
            self.panel.observe("beta", run)
        self.release.set()
        self.panel.join()
        final = self.panel.observe("alpha", run)
        self.assertFalse(final["active"])
        self.assertEqual(final["state"], "adapter_stages_complete")
        self.assertFalse(final["game_verified"])
        self.assertEqual(len(self.calls), 5)
        self.assertIn(run, self.panel.list_runs("alpha"))
        self.assertEqual(self.panel.list_runs("beta"), [])
        self.assertEqual((self.panel.factory._folder("alpha", run) / "references/hero.png").read_bytes(), b"fixture")

    def test_dispatched_plan_without_worker_requires_reconciliation(self):
        from studio_x.factory_view import state_label
        from studio_x.workspaces import _publish
        plan = self.panel.factory.plan("alpha", "Survive waves")
        _publish(self.panel.factory._folder("alpha", plan["id"]) / "ui-dispatch.json",
                 {"schema_version": 1, "kind": "approved_browser_production"})
        observed = self.panel.observe("alpha", plan["id"])
        self.assertFalse(observed["active"])
        self.assertIn("outcome unknown", state_label(observed))
        self.assertFalse(self.panel.approved_build_ready("alpha", plan["id"]))
        self.assertEqual(self.calls, [])

    def test_existing_interactive_session_rejects_start_before_snapshot(self):
        with interactive_session_lock(self.store, "alpha"):
            with self.assertRaises(ValueError):
                self.panel.start("alpha", "Survive waves", [])
        self.assertEqual(self.panel.list_runs("alpha"), [])

    def test_unverified_fixture_cannot_be_downloaded(self):
        run = self.panel.start("alpha", "Survive waves", [])
        self.release.set()
        self.panel.join()
        with self.assertRaises((ValueError, OSError)):
            self.panel.candidate("alpha", run)


    def test_registered_source_candidate_is_available_and_tamper_rejected(self):
        import hashlib
        import zipfile
        from studio_x.godot_factory import package_candidate
        from studio_x.workspaces import _publish
        def adapter(stage, request, output):
            if stage == "vertical_slice":
                game = output / "game"
                game.mkdir()
                entries = []
                for name, data in {"project.godot": b"[application]", "main.tscn": b"[gd_scene format=3]"}.items():
                    (game / name).write_bytes(data)
                    entries.append({"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
                _publish(output / "manifest.json", {"schema_version": 1, "files": entries})
                return {"status": "succeeded", "artifacts": ["manifest.json", "game/project.godot", "game/main.tscn"]}
            if stage == "qa":
                manifest = Path(request["prior_outputs"]["vertical_slice"]) / "manifest.json"
                _publish(output / "qa.json", {"schema_version": 1, "kind": "offline_startup_smoke",
                         "status": "succeeded", "container_removed": True,
                         "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest()})
                return {"status": "succeeded", "artifacts": ["qa.json"]}
            if stage == "package":
                return package_candidate(request, output)
            (output / "evidence.txt").write_text("fixture")
            return {"status": "succeeded", "artifacts": ["evidence.txt"]}
        panel = FactoryPanel(self.store, adapter, description="Fixture")
        run = panel.start("alpha", "Survive waves", [])
        panel.join()
        archive = panel.candidate("alpha", run)
        with zipfile.ZipFile(archive) as zipped:
            self.assertEqual(set(zipped.namelist()), {"project.godot", "main.tscn"})
        with self.assertRaises((ValueError, OSError)):
            panel.candidate("beta", run)
        archive.write_bytes(b"tampered")
        with self.assertRaises(ValueError):
            panel.candidate("alpha", run)
