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
            result = ProcessResult("succeeded", 0, b"Godot Engine\n" + log + b"\nSTUDIO_X_SMOKE_COMPLETE\n", b"", len(log), 0.1)
            self.assertFalse(GodotQA.clean_result(result))
        self.assertTrue(GodotQA.clean_result(ProcessResult("succeeded", 0, b"Godot Engine\nSTUDIO_X_SMOKE_COMPLETE\n", b"", 38, 0.1)))

    def test_package_never_uses_unverified_qa(self):
        with self.assertRaises(ValueError):
            package_candidate(self.request, self.output)


    def test_factory_dispatch_packages_exact_source(self):
        import hashlib
        import zipfile
        from studio_x.autonomous import Factory
        from studio_x.godot_factory import FactoryBuild
        from studio_x.workspaces import WorkspaceStore, _publish
        store = WorkspaceStore(self.root / "private")
        store.create_project("alpha", "Alpha", "godot")
        factory = Factory(store)
        plan = factory.plan("alpha", "Survive waves")
        planner = unittest.mock.Mock()
        planner.complete.return_value = (json.dumps(bundle()), {"schema_version": 1, "status": "failed"})

        def planning(stage, request, output):
            name = {"design": "game-brief.md", "asset_plan": "asset-plan.md"}[stage]
            (output / name).write_text("survive waves")
            return {"status": "succeeded", "artifacts": [name]}
        planner.side_effect = planning

        def qa(stage, request, output):
            source = Path(request["prior_outputs"]["vertical_slice"])
            _publish(output / "qa.json", {"schema_version": 1, "kind": "offline_startup_smoke",
                     "status": "succeeded", "manifest_sha256": hashlib.sha256(
                         (source / "manifest.json").read_bytes()).hexdigest(), "container_removed": True})
            return {"status": "succeeded", "artifacts": ["qa.json"]}

        state = factory.run("alpha", plan["id"], FactoryBuild(planner, qa))
        self.assertEqual(state["state"], "adapter_stages_complete")
        self.assertFalse(state["game_verified"])
        archive = factory._folder("alpha", plan["id"]) / "package/output/game-candidate.zip"
        with zipfile.ZipFile(archive) as zipped:
            self.assertEqual(set(zipped.namelist()), {"project.godot", "main.tscn", "scripts/main.gd"})

    def test_test_drive_requires_matching_observation_before_packaging(self):
        import hashlib
        from studio_x.autonomous import Factory
        from studio_x.godot_factory import FactoryBuild
        from studio_x.survival_observer import SURVIVAL_HARNESS
        from studio_x.workspaces import WorkspaceStore, _publish
        store = WorkspaceStore(self.root / "private")
        store.create_project("alpha", "Alpha", "godot")
        factory = Factory(store)
        planner = unittest.mock.Mock()
        planner.complete.return_value = (json.dumps(bundle()), {"schema_version": 1, "status": "failed"})

        def planning(stage, request, output):
            name = {"design": "game-brief.md", "asset_plan": "asset-plan.md"}[stage]
            (output / name).write_text("survive waves")
            return {"status": "succeeded", "artifacts": [name]}
        planner.side_effect = planning
        qa = unittest.mock.Mock()
        qa.image_id = "fixture-image"

        def smoke(stage, request, output):
            source = Path(request["prior_outputs"]["vertical_slice"])
            _publish(output / "qa.json", {"schema_version": 1, "kind": "offline_startup_smoke",
                     "status": "succeeded", "manifest_sha256": hashlib.sha256(
                         (source / "manifest.json").read_bytes()).hexdigest(), "container_removed": True})
            return {"status": "succeeded", "artifacts": ["qa.json"]}
        qa.side_effect = smoke
        for trace_status, tampered, expected in (("trace_matches", False, "adapter_stages_complete"),
                                               ("trace_mismatch", False, "failed"),
                                               ("trace_matches", True, "failed")):
            with self.subTest(trace_status=trace_status, tampered=tampered):
                def observe(request, output, *, seed):
                    source = Path(request["prior_outputs"]["vertical_slice"])
                    digest = hashlib.sha256((source / "manifest.json").read_bytes()).hexdigest()
                    _publish(output / "gameplay-observation.json", {
                        "schema_version": 1, "status": trace_status,
                        "manifest_sha256": "0"*64 if tampered else digest,
                        "image_id": qa.image_id,
                        "harness_sha256": hashlib.sha256(SURVIVAL_HARNESS.encode()).hexdigest(),
                        "seed": seed, "requested_seed": seed, "process_status": "succeeded",
                        "exit_code": 0, "container_removed": True, "gameplay_verified": False,
                        "publication_authorized": False})
                    (output / "gameplay-observation.log").write_text("synthetic fixture")
                    return {"status": trace_status, "artifacts": ["gameplay-observation.json",
                                                                  "gameplay-observation.log"]}
                qa.observe_survival.side_effect = observe
                plan = factory.plan("alpha", "Survival Arena")
                state = factory.run("alpha", plan["id"], FactoryBuild(planner, qa, survival_test_drive=True))
                self.assertEqual(state["state"], expected)
                self.assertFalse(state["game_verified"])
                folder = factory._folder("alpha", plan["id"])
                self.assertEqual((folder / "package/output/game-candidate.zip").exists(),
                                 expected == "adapter_stages_complete")
                self.assertTrue((folder / "qa/output/survival/gameplay-observation.json").exists())
                self.assertIn("studio_x_player", planner.complete.call_args.args[1])
        self.assertEqual(qa.observe_survival.call_count, 3)

    def test_test_drive_cannot_advance_with_ordinary_adapter(self):
        from studio_x.autonomous import Factory
        from studio_x.workspaces import WorkspaceStore, _publish
        store = WorkspaceStore(self.root / "private")
        store.create_project("alpha", "Alpha", "godot")
        factory = Factory(store)
        plan = factory.plan("alpha", "Survival Arena")
        _publish(factory._folder("alpha", plan["id"]) / "ui-dispatch.json", {
            "schema_version": 1, "kind": "autonomous_test_drive",
            "plan_sha256": plan["sha256"], "settings": {"repair": False}})
        adapter = unittest.mock.Mock()
        with self.assertRaisesRegex(ValueError, "original survival QA"):
            factory.advance("alpha", plan["id"], adapter)
        adapter.assert_not_called()
        self.assertEqual(factory.status("alpha", plan["id"])["state"], "planned")

    def test_test_drive_can_disable_diagnosed_startup_repair(self):
        from studio_x.godot_factory import FactoryBuild
        from studio_x.workspaces import _publish
        planner = unittest.mock.Mock()
        def qa(stage, request, output):
            _publish(output / "qa.json", {"schema_version": 1, "kind": "offline_startup_smoke",
                     "status": "failed", "container_removed": True, "process_status": "succeeded"})
            (output / "engine.log").write_text("Godot Engine\nSCRIPT ERROR: bad script")
            return {"status": "failed", "artifacts": ["qa.json", "engine.log"]}
        result = FactoryBuild(planner, qa, survival_test_drive=True, allow_repair=False)(
            "qa", self.request, self.output)
        self.assertEqual(result["status"], "failed")
        planner.complete.assert_not_called()

    def test_startup_marker_is_required(self):
        self.assertFalse(GodotQA.clean_result(ProcessResult("succeeded", 0, b"Godot Engine", b"", 12, 0.1)))


    def test_single_repair_retests_and_packages_replacement(self):
        import hashlib
        import zipfile
        from studio_x.autonomous import Factory
        from studio_x.godot_factory import FactoryBuild
        from studio_x.workspaces import WorkspaceStore, _publish
        store = WorkspaceStore(self.root / "private")
        store.create_project("alpha", "Alpha", "godot")
        factory = Factory(store)
        plan = factory.plan("alpha", "Survive waves")
        planner = unittest.mock.Mock()
        original = bundle()
        repaired = bundle()
        repaired["files"][2]["content"] = "extends Node2D\n# repaired"
        planner.complete.side_effect = [
            (json.dumps(original), {"schema_version": 1, "status": "failed"}),
            (json.dumps(repaired), {"schema_version": 1, "status": "failed"}),
        ]
        def planning(stage, request, output):
            name = {"design": "game-brief.md", "asset_plan": "asset-plan.md"}[stage]
            (output / name).write_text("survive waves")
            return {"status": "succeeded", "artifacts": [name]}
        planner.side_effect = planning
        calls = []
        def qa(stage, request, output):
            source = Path(request["prior_outputs"]["vertical_slice"])
            calls.append(source)
            ok = len(calls) == 2
            _publish(output / "qa.json", {"schema_version": 1, "kind": "offline_startup_smoke",
                     "status": "succeeded" if ok else "failed",
                     "manifest_sha256": hashlib.sha256((source / "manifest.json").read_bytes()).hexdigest(),
                     "container_removed": True, "process_status": "succeeded"})
            (output / "engine.log").write_text("Godot Engine" if ok else "Godot Engine\nSCRIPT ERROR: bad script")
            return {"status": "succeeded" if ok else "failed", "artifacts": ["qa.json", "engine.log"]}
        state = factory.run("alpha", plan["id"], FactoryBuild(planner, qa))
        self.assertEqual(state["state"], "adapter_stages_complete")
        self.assertEqual(len(calls), 2)
        self.assertEqual(planner.complete.call_count, 2)
        self.assertIn("SCRIPT ERROR", planner.complete.call_args.args[1])
        run_dir = factory._folder("alpha", plan["id"])
        self.assertTrue((run_dir / "qa/output/repair-selection.json").is_file())
        with zipfile.ZipFile(run_dir / "package/output/game-candidate.zip") as zipped:
            self.assertIn(b"# repaired", zipped.read("scripts/main.gd"))
        self.assertNotIn("# repaired", (run_dir / "vertical_slice/output/game/scripts/main.gd").read_text())

    def test_no_repair_on_timeout(self):
        from studio_x.godot_factory import FactoryBuild
        from studio_x.workspaces import _publish
        planner = unittest.mock.Mock()
        def qa(stage, request, output):
            _publish(output / "qa.json", {"schema_version": 1, "kind": "offline_startup_smoke",
                     "status": "failed", "container_removed": True, "process_status": "timed_out"})
            (output / "engine.log").write_text("timeout")
            return {"status": "failed", "artifacts": ["qa.json", "engine.log"]}
        outcome = FactoryBuild(planner, qa).qa_with_repair(self.request, self.output)
        self.assertEqual(outcome["status"], "failed")
        planner.complete.assert_not_called()


    def test_unregistered_repair_selection_cannot_change_package(self):
        from studio_x.workspaces import _publish
        qa_root = self.root / "qa"
        qa_root.mkdir()
        vertical = self.root / "vertical"
        vertical.mkdir()
        _publish(qa_root / "repair-selection.json", {"schema_version": 1, "kind": "repaired_candidate"})
        request = {"prior_outputs": {"qa": str(qa_root), "vertical_slice": str(vertical)},
                   "prior_artifacts": {"qa": ["qa.json"], "vertical_slice": ["manifest.json"]}}
        with self.assertRaisesRegex(ValueError, "not bound to the QA receipt"):
            package_candidate(request, self.output)


    def test_infrastructure_failure_does_not_authorize_paid_repair(self):
        from studio_x.godot_factory import FactoryBuild
        from studio_x.workspaces import _publish
        for log in ("docker: Error response from daemon: startup failed",
                    "Godot Engine\nERROR: Could not initialize display server",
                    "SCRIPT ERROR: bad script without engine startup"):
            with self.subTest(log=log), tempfile.TemporaryDirectory() as tmp:
                planner = unittest.mock.Mock()
                def qa(stage, request, output):
                    _publish(output / "qa.json", {"schema_version": 1, "kind": "offline_startup_smoke",
                             "status": "failed", "container_removed": True, "process_status": "failed"})
                    (output / "engine.log").write_text(log)
                    return {"status": "failed", "artifacts": ["qa.json", "engine.log"]}
                outcome = FactoryBuild(planner, qa).qa_with_repair(self.request, Path(tmp))
                self.assertEqual(outcome["status"], "failed")
                planner.complete.assert_not_called()
                self.assertFalse((Path(tmp) / "repaired").exists())
