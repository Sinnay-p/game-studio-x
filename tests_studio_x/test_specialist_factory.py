import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from studio_x.specialists import SpecialistProfiles, SpecialistReview
from studio_x.claude_factory import ClaudePlanner
from studio_x.process_runtime import ProcessResult


class SpecialistFactoryTests(unittest.TestCase):
    def test_existing_specialists_are_stage_scoped(self):
        profiles = SpecialistProfiles(Path(__file__).resolve().parents[1])
        for stage, name in (("design", "game-designer"), ("asset_plan", "art-director"),
                            ("pixel_assets", "art-director"), ("vertical_slice", "godot-specialist"),
                            ("repair", "godot-specialist"), ("qa_review", "qa-lead")):
            guidance, evidence = profiles.context(stage)
            self.assertIn(name, evidence["role"])
            self.assertEqual(len(evidence["source_sha256"]), 64)
            self.assertNotIn("Question-First Workflow", guidance)
            self.assertNotIn("Collaboration Protocol", guidance)
            self.assertTrue(guidance)
        with self.assertRaises(ValueError):
            profiles.context("arbitrary")

    def test_planner_records_role_without_granting_tools(self):
        profiles = SpecialistProfiles(Path(__file__).resolve().parents[1])
        planner = ClaudePlanner(Path("/bin/sh"), "fake-key", 1.0, specialists=profiles)
        payload = {"type": "result", "subtype": "success", "is_error": False,
                   "total_cost_usd": 0.02, "result": "design"}
        with patch("studio_x.claude_factory.run_trusted_process",
                   return_value=ProcessResult("succeeded", 0, json.dumps(payload).encode(), b"", 50, 0.1)) as run:
            text, receipt = planner.complete("design", "design this game")
        self.assertEqual(text, "design\n")
        self.assertEqual(receipt["specialist"]["role"], "game-designer")
        argv = run.call_args.args[0]
        self.assertIn("Core Loop Design", argv[-1])
        self.assertEqual(argv[argv.index("--tools") + 1], "")

    def test_review_is_advisory_and_preserves_no_gameplay_claim(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            game = root / "vertical" / "game"
            game.mkdir(parents=True)
            source = game / "main.gd"
            source.write_text("extends Node2D")
            import hashlib
            from studio_x.workspaces import _publish
            _publish(game.parent / "manifest.json", {"files": [
                {"path": "main.gd", "bytes": source.stat().st_size, "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}]})
            design = root / "design"
            design.mkdir()
            (design / "game-brief.md").write_text("Survive waves")
            out = root / "qa"
            out.mkdir()
            _publish(out / "qa.json", {"kind": "offline_startup_smoke", "status": "succeeded", "gameplay_verified": False})
            planner = Mock()
            planner.complete.return_value = ("Missing gameplay evidence.\n", {"status": "failed"})
            reviewer = SpecialistReview(planner)
            request = {"prior_outputs": {"design": str(design), "vertical_slice": str(game.parent)}}
            # The review requires a valid manifest with both entrypoint files.
            with self.assertRaises(ValueError):
                reviewer(request, out, repaired=False)
            self.assertFalse((out / "specialist-review.md").exists())
