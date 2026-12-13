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
            import hashlib
            from studio_x.workspaces import _publish
            files = []
            for name, content in {"project.godot": '[application]\nrun/main_scene="res://main.tscn"\n',
                                  "main.tscn": "[gd_scene format=3]",
                                  "main.gd": "extends Node2D"}.items():
                source = game / name
                source.write_text(content)
                files.append({"path": name, "bytes": source.stat().st_size,
                              "sha256": hashlib.sha256(source.read_bytes()).hexdigest()})
            manifest = game.parent / "manifest.json"
            _publish(manifest, {"schema_version": 1, "files": files})
            design = root / "design"
            design.mkdir()
            (design / "game-brief.md").write_text("Survive waves")
            out = root / "qa"
            out.mkdir()
            _publish(out / "qa.json", {"schema_version": 1, "kind": "offline_startup_smoke", "status": "succeeded",
                      "gameplay_verified": False, "container_removed": True,
                      "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest()})
            planner = Mock()
            planner.complete.return_value = ("Missing gameplay evidence.\n", {"schema_version": 1, "status": "failed"})
            reviewer = SpecialistReview(planner)
            request = {"prior_outputs": {"design": str(design), "vertical_slice": str(game.parent)}}
            result = reviewer(request, out, repaired=False)
            self.assertEqual(result["status"], "succeeded")
            self.assertIn("specialist-review.md", result["artifacts"])
            self.assertIn("Survive waves", planner.complete.call_args.args[1])
            receipt = json.loads((out / "specialist-review.json").read_text())
            self.assertFalse(receipt["gameplay_verified"])
            self.assertFalse(receipt["publication_authorized"])
            self.assertEqual(receipt["manifest_sha256"], hashlib.sha256(manifest.read_bytes()).hexdigest())
            (out / "qa.json").write_text(json.dumps({"status": "succeeded"}))
            with self.assertRaises(ValueError):
                reviewer(request, out, repaired=False)


    def test_resume_rejects_mode_switch_and_preserves_matching_profile(self):
        from studio_x.autonomous import Factory
        from studio_x.specialists import validate_specialist_resume
        from studio_x.workspaces import WorkspaceStore, _publish
        profiles = SpecialistProfiles(Path(__file__).resolve().parents[1])
        with tempfile.TemporaryDirectory() as tmp:
            store = WorkspaceStore(Path(tmp))
            store.create_project("alpha", "Alpha", "godot")
            factory = Factory(store)
            run = factory.plan("alpha", "Survive waves")
            def adapter(stage, request, output):
                _publish(output / "provider.json", {"schema_version": 1, "specialist": profiles.context(stage)[1]})
                return {"status": "succeeded", "artifacts": ["provider.json"]}
            factory.advance("alpha", run["id"], adapter)
            validate_specialist_resume(factory, "alpha", run["id"], profiles)
            with self.assertRaisesRegex(ValueError, "Specialist mode or profile changed"):
                validate_specialist_resume(factory, "alpha", run["id"], None)
            changed = Mock()
            changed.context.return_value = ("other", {"role": "other"})
            with self.assertRaises(ValueError):
                validate_specialist_resume(factory, "alpha", run["id"], changed)
