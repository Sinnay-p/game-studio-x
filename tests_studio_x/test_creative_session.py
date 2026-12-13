"""Private creative run tests: existing workspace, no real provider calls."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from studio_x.autonomous import Factory
from studio_x.creative_session import run_creative, creative_status, decide_creative, handoff_creative
from studio_x.specialists import CreativeProfiles
from studio_x.workspaces import WorkspaceStore


class CreativeSessionTests(unittest.TestCase):
    def test_private_run_stops_for_human_decision_and_never_replays(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = WorkspaceStore(Path(tmp))
            store.create_project("alpha", "Alpha", "godot")
            factory = Factory(store)
            plan = factory.plan("alpha", "Survive waves")
            planner = Mock()
            planner.budget = 0.5
            planner.specialists = CreativeProfiles(Path(__file__).resolve().parents[1])
            draft = {"options": [
                {"id": "a", "title": "A", "concept": "Defend", "tradeoffs": "Small"},
                {"id": "b", "title": "B", "concept": "Dodge", "tradeoffs": "Simple"}],
                "recommended": "a", "rationale": "Test the core loop"}

            def complete(stage, prompt, **kwargs):
                _, profile = planner.specialists.context(stage)
                return json.dumps(draft if stage == "creative_proposal" else {"findings": []}), {
                    "stage": stage, "specialist": profile, "process_status": "succeeded",
                    "exit_code": 0, "estimated_cost_usd": 0.02}

            planner.complete.side_effect = complete
            config = {"engine": "godot", "mode": "lean"}
            with self.assertRaises(ValueError):
                run_creative(factory, "alpha", plan["id"], config, planner)
            planner.complete.assert_not_called()
            result = run_creative(factory, "alpha", plan["id"], config, planner, authorized=True)
            self.assertEqual(result["phase"], "awaiting_decision")
            self.assertFalse(result["production_authorized"])
            self.assertEqual(result["draft"], draft)
            self.assertEqual(planner.complete.call_count, 2)
            self.assertEqual(creative_status(factory, "alpha", plan["id"]), result)
            with self.assertRaises(ValueError):
                run_creative(factory, "alpha", plan["id"], config, planner, authorized=True)
            self.assertEqual(planner.complete.call_count, 2)
            self.assertEqual(factory.status("alpha", plan["id"])["state"], "planned")
            with self.assertRaises(ValueError):
                decide_creative(factory, "alpha", plan["id"],
                                expected_session_sha256="0" * 64,
                                decision="approve", option_id="a")
            approved = decide_creative(factory, "alpha", plan["id"],
                                       expected_session_sha256=result["session_sha256"],
                                       decision="approve", option_id="a")
            self.assertEqual(approved["phase"], "approved")
            self.assertEqual(approved["selected_option"], "a")
            self.assertFalse(approved["production_authorized"])
            self.assertEqual(creative_status(factory, "alpha", plan["id"]), approved)
            self.assertEqual(planner.complete.call_count, 2)


    def test_interrupted_attempt_remains_visible_and_cannot_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = WorkspaceStore(Path(tmp))
            store.create_project("alpha", "Alpha", "godot")
            factory = Factory(store)
            plan = factory.plan("alpha", "Survive waves")
            planner = Mock()
            planner.budget = 0.5
            planner.specialists = CreativeProfiles(Path(__file__).resolve().parents[1])
            planner.complete.side_effect = RuntimeError("interrupted")
            config = {"engine": "godot", "mode": "lean"}
            with self.assertRaises(RuntimeError):
                run_creative(factory, "alpha", plan["id"], config, planner, authorized=True)
            result = creative_status(factory, "alpha", plan["id"])
            self.assertEqual(result["phase"], "reconciliation_required")
            self.assertFalse(result["production_authorized"])
            with self.assertRaises(ValueError):
                run_creative(factory, "alpha", plan["id"], config, planner, authorized=True)
            self.assertEqual(planner.complete.call_count, 1)


    def test_handoff_plans_only_selected_concept_with_exact_reference_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = WorkspaceStore(root / "workspace")
            store.create_project("alpha", "Alpha", "godot")
            factory = Factory(store)
            refs = root / "assets"
            refs.mkdir()
            (refs / "hero.png").write_bytes(b"fixture")
            plan = factory.plan("alpha", "Survive waves", assets=refs)
            planner = Mock()
            planner.budget = 0.5
            planner.specialists = CreativeProfiles(Path(__file__).resolve().parents[1])
            draft = {"options": [
                {"id": "a", "title": "First", "concept": "Unchosen mechanic", "tradeoffs": "Small"},
                {"id": "b", "title": "Second", "concept": "Chosen mechanic", "tradeoffs": "Simple"}],
                "recommended": "a", "rationale": "First was recommended"}

            def complete(stage, prompt, **kwargs):
                _, profile = planner.specialists.context(stage)
                return json.dumps(draft if stage == "creative_proposal" else {"findings": []}), {
                    "stage": stage, "specialist": profile, "process_status": "succeeded",
                    "exit_code": 0, "estimated_cost_usd": 0.02}

            planner.complete.side_effect = complete
            result = run_creative(factory, "alpha", plan["id"], {"engine": "godot"},
                                  planner, authorized=True)
            with self.assertRaises(ValueError):
                handoff_creative(factory, "alpha", plan["id"],
                                 expected_session_sha256=result["session_sha256"])
            approved = decide_creative(factory, "alpha", plan["id"],
                                       expected_session_sha256=result["session_sha256"],
                                       decision="approve", option_id="b")
            with self.assertRaises(ValueError):
                handoff_creative(factory, "alpha", plan["id"],
                                 expected_session_sha256=result["session_sha256"])
            source_folder, _ = factory._plan("alpha", plan["id"])
            unexpected = source_folder / "references" / "unapproved.png"
            unexpected.write_bytes(b"not in snapshot")
            with self.assertRaises(ValueError):
                handoff_creative(factory, "alpha", plan["id"],
                                 expected_session_sha256=approved["session_sha256"])
            unexpected.unlink()
            result = handoff_creative(factory, "alpha", plan["id"],
                                      expected_session_sha256=approved["session_sha256"])
            build = result["plan"]
            self.assertNotEqual(build["id"], plan["id"])
            self.assertEqual(build["assets"], plan["assets"])
            self.assertIn("Chosen mechanic", build["idea"])
            self.assertNotIn("Unchosen mechanic", build["idea"])
            self.assertIn("Survive waves", build["idea"])
            self.assertEqual(result["source_session_sha256"], approved["session_sha256"])
            self.assertFalse(result["production_authorized"])
            self.assertEqual(factory.status("alpha", build["id"])["state"], "planned")
            self.assertEqual(planner.complete.call_count, 2)
