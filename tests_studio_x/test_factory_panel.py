import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock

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
