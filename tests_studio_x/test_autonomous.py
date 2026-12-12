"""Contract tests for the one-brief factory intake (no live model calls)."""
import tempfile
import unittest
from pathlib import Path

from studio_x.autonomous import Factory, STAGES
from studio_x.workspaces import WorkspaceStore


class FactoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.store = WorkspaceStore(base / "private")
        self.store.create_project("alpha", "Alpha", "godot")
        self.store.create_project("beta", "Beta", "godot")
        self.factory = Factory(self.store)
        self.assets = base / "refs"
        self.assets.mkdir()
        (self.assets / "hero.png").write_bytes(b"fixture image")

    def test_intake_copies_assets_and_preserves_idea(self):
        plan = self.factory.plan("alpha", "Survive waves", self.assets)
        self.assertEqual(plan["idea"], "Survive waves")
        self.assertEqual(plan["engine"], "godot")
        self.assertEqual([s["id"] for s in plan["stages"]], list(STAGES))
        self.assertEqual(plan["assets"][0]["path"], "hero.png")
        (self.assets / "hero.png").write_bytes(b"changed")
        self.assertEqual(self.factory.status("alpha", plan["id"])["state"], "planned")

    def test_rejects_linked_reference(self):
        (self.assets / "link.png").symlink_to(self.assets / "hero.png")
        with self.assertRaises(ValueError):
            self.factory.plan("alpha", "Idea", self.assets)

    def test_isolation_and_no_fake_execution(self):
        plan = self.factory.plan("alpha", "Idea")
        with self.assertRaises(FileNotFoundError):
            self.factory.status("beta", plan["id"])
        status = self.factory.status("alpha", plan["id"])
        self.assertEqual(status["next_stage"], STAGES[0])
        self.assertEqual(status["completed"], [])
        self.assertEqual(plan["execution"], "not_started")

    def test_empty_idea_and_unsupported_engine(self):
        with self.assertRaises(ValueError):
            self.factory.plan("alpha", " ")
        self.store.create_project("gamma", "Gamma", "unity")
        with self.assertRaises(ValueError):
            self.factory.plan("gamma", "Idea")

    def test_checkpoint_resume_and_fail_closed(self):
        plan = self.factory.plan("alpha", "Idea")
        run = plan["id"]
        calls = []
        def adapter(stage, request, output):
            calls.append(stage)
            (output / "evidence.txt").write_text("fixture")
            return {"status": "succeeded", "artifacts": ["evidence.txt"]}
        first = self.factory.advance("alpha", run, adapter)
        self.assertEqual(first["completed"], [STAGES[0]])
        reopened = Factory(self.store)
        second = reopened.advance("alpha", run, adapter)
        self.assertEqual(second["completed"], list(STAGES[:2]))
        self.assertEqual(calls, list(STAGES[:2]))

    def test_interrupted_claim_not_automatically_replayed(self):
        plan = self.factory.plan("alpha", "Idea")
        def broken(*args):
            raise RuntimeError("interrupted")
        with self.assertRaises(RuntimeError):
            self.factory.advance("alpha", plan["id"], broken)
        self.assertEqual(self.factory.status("alpha", plan["id"])["state"], "interrupted")
        with self.assertRaises(ValueError):
            self.factory.advance("alpha", plan["id"], broken)

    def test_missing_artifact_is_not_success(self):
        plan = self.factory.plan("alpha", "Idea")
        with self.assertRaises(ValueError):
            self.factory.advance("alpha", plan["id"], lambda *args:
                                 {"status": "succeeded", "artifacts": ["missing"]})
        self.assertEqual(self.factory.status("alpha", plan["id"])["completed"], [])

    def test_failed_stage_is_not_advanced(self):
        plan = self.factory.plan("alpha", "Idea")
        result = self.factory.advance("alpha", plan["id"], lambda *args:
                                      {"status": "failed", "artifacts": []})
        self.assertEqual(result["state"], "failed")
        self.assertEqual(result["next_stage"], STAGES[0])
        with self.assertRaises(ValueError):
            self.factory.advance("alpha", plan["id"], lambda *args: {})
