import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studio_x.godot_factory import GodotBuilder, validate_bundle, collect_assets, GodotQA, package_candidate
from studio_x.process_runtime import ProcessResult


def bundle():
    return {"files": [
        {"path": "project.godot", "content": '[application]\nrun/main_scene="res://main.tscn"\n'},
        {"path": "main.tscn", "content": '[gd_scene format=3]\n[node name="Main" type="Node2D"]\n'},
        {"path": "scripts/main.gd", "content": "extends Node2D\n"},
    ]}


class GodotFactoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.output = self.root / "output"
        self.output.mkdir()
        self.refs = self.root / "refs"
        self.refs.mkdir()
        self.design = self.root / "design"
        self.design.mkdir()
        (self.design / "game-brief.md").write_text("survive waves")
        self.assets = self.root / "assets"
        self.assets.mkdir()
        (self.assets / "asset-plan.md").write_text("use hero art")
        self.request = {"plan": {"idea": "Survive waves", "assets": []},
                        "references": str(self.refs),
                        "prior_outputs": {"design": str(self.design), "asset_plan": str(self.assets)}}

    def test_valid_bundle_requires_entry_scene(self):
        self.assertIn("project.godot", validate_bundle(json.dumps(bundle())))
        invalid = bundle()
        invalid["files"].pop(1)
        with self.assertRaises(ValueError):
            validate_bundle(json.dumps(invalid))

    def test_reject_paths_and_native_payloads(self):
        for name in ("../escape.gd", "/tmp/escape.gd", "addons/evil.gd",
                     ".git/config", "assets/base/evil.gd", "code.gdextension",
                     "scripts\\escape.gd", "scripts/../escape.gd", "scripts/a//b.gd"):
            with self.subTest(name=name):
                invalid = bundle()
                invalid["files"].append({"path": name, "content": "bad"})
                with self.assertRaises(ValueError):
                    validate_bundle(json.dumps(invalid))

    def test_reject_duplicate_and_parent_file_conflicts(self):
        for name in ("MAIN.TSCN", "main.tscn/child.gd"):
            invalid = bundle()
            invalid["files"].append({"path": name, "content": "bad"})
            with self.assertRaises(ValueError):
                validate_bundle(json.dumps(invalid))

    def test_builder_never_runs_generated_code(self):
        planner = unittest.mock.Mock()
        planner.complete.return_value = (json.dumps(bundle()), {"schema_version": 1, "status": "failed"})
        result = GodotBuilder(planner)("vertical_slice", self.request, self.output)
        self.assertEqual(result["status"], "succeeded")
        self.assertTrue((self.output / "game/project.godot").is_file())
        self.assertIn("survive waves", planner.complete.call_args.args[1])
        self.assertIn("game/main.tscn", result["artifacts"])

    def test_asset_ingestion_skips_executables_and_validates_bytes(self):
        import hashlib
        (self.refs / "hero.png").write_bytes(b"fixture")
        (self.refs / "script.gd").write_bytes(b"do not copy")
        self.request["plan"]["assets"] = [
            {"path": "hero.png", "bytes": 7, "sha256": hashlib.sha256(b"fixture").hexdigest()},
            {"path": "script.gd", "bytes": 11, "sha256": "unused"}]
        assets = collect_assets(self.request)
        self.assertEqual(list(assets), ["assets/base/hero.png"])
        (self.refs / "hero.png").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            collect_assets(self.request)

    def test_qa_rejects_error_logs_even_with_zero_exit(self):
        for log in (b"SCRIPT ERROR: parse failed", b"ERROR: Cannot load scene"):
            result = ProcessResult("succeeded", 0, log, b"", len(log), 0.1)
            self.assertFalse(GodotQA.clean_result(result))
        self.assertTrue(GodotQA.clean_result(ProcessResult("succeeded", 0, b"Godot Engine", b"", 12, 0.1)))

    def test_package_never_uses_unverified_qa(self):
        with self.assertRaises(ValueError):
            package_candidate(self.request, self.output)
