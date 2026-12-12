import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

from studio_x.asset_factory import AssetProvider, generated_assets
from studio_x.process_runtime import ProcessResult
from studio_x.workspaces import _publish


def png():
    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\0\xff\0\0\xff")) + chunk(b"IEND", b""))


class AssetFactoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "output"
        self.out.mkdir()
        (self.out / "asset-plan.md").write_text("Create a hero.")
        self.request = {"plan": {"assets": []}, "prior_outputs": {}}
        self.provider = AssetProvider(Path("/bin/sh"))

    def invoke(self, names, data):
        def fake(argv, cwd, policy):
            directory = Path(argv[-1])
            for name in names:
                if "/" not in name:
                    (directory / name).write_bytes(data)
            return ProcessResult("succeeded", 0, json.dumps({"files": names}).encode(), b"", 50, 0.1)
        with patch("studio_x.asset_factory.run_trusted_process", side_effect=fake):
            return self.provider(self.request, self.out)

    def test_valid_generated_asset_is_bound_to_receipt(self):
        result = self.invoke(["hero.png"], png())
        self.assertEqual(result["status"], "succeeded")
        self.request["prior_outputs"]["asset_plan"] = str(self.out)
        self.request["prior_artifacts"] = {"asset_plan": result["artifacts"]}
        media = generated_assets(self.request)
        self.assertEqual(list(media), ["assets/generated/hero.png"])
        self.assertEqual(media["assets/generated/hero.png"].read_bytes(), png())
        media["assets/generated/hero.png"].write_bytes(b"changed")
        with self.assertRaises(ValueError):
            generated_assets(self.request)

    def test_reject_invalid_media_and_unsafe_names(self):
        for names, data in [(["hero.png"], b"not a PNG"), (["hero.png"], png()[:-12]), (["../hero.png"], png()),
                            (["hero.gd"], b"extends Node"), (["hero.png", "HERO.png"], png())]:
            with self.subTest(names=names):
                with tempfile.TemporaryDirectory() as tmp:
                    self.out = Path(tmp)
                    (self.out / "asset-plan.md").write_text("Create a hero.")
                    self.assertEqual(self.invoke(names, data)["status"], "failed")
                    self.assertFalse((self.out / "generated").exists())

    def test_unregistered_generated_manifest_fails_closed(self):
        _publish(self.out / "generated-assets.json", {"schema_version": 1, "files": []})
        self.request["prior_outputs"]["asset_plan"] = str(self.out)
        self.request["prior_artifacts"] = {"asset_plan": ["asset-plan.md"]}
        with self.assertRaises(ValueError):
            generated_assets(self.request)


    def test_build_uses_registered_media_and_repair_reuses_it(self):
        from unittest.mock import Mock
        from studio_x.godot_factory import GodotBuilder
        generated = self.invoke(["hero.png"], png())
        design = self.root / "design"
        design.mkdir()
        (design / "game-brief.md").write_text("Hero game")
        refs = self.root / "refs"
        refs.mkdir()
        request = {"plan": {"assets": []}, "references": str(refs),
                   "prior_outputs": {"design": str(design), "asset_plan": str(self.out)},
                   "prior_artifacts": {"asset_plan": generated["artifacts"]}}
        bundle = {"files": [
            {"path": "project.godot", "content": '[application]\nrun/main_scene="res://main.tscn"\n'},
            {"path": "main.tscn", "content": '[gd_scene format=3]\n[node name="Main" type="Node2D"]\n'},
        ]}
        planner = Mock()
        planner.complete.return_value = (json.dumps(bundle), {"schema_version": 1, "status": "failed"})
        builder = GodotBuilder(planner)
        vertical = self.root / "vertical"
        vertical.mkdir()
        result = builder("vertical_slice", request, vertical)
        self.assertEqual(result["status"], "succeeded")
        self.assertIn("game/assets/generated/hero.png", result["artifacts"])
        self.assertIn("assets/generated/hero.png", planner.complete.call_args.args[1])
        request["prior_outputs"]["vertical_slice"] = str(vertical)
        repair = self.root / "repair"
        repair.mkdir()
        fixed = builder.repair(request, repair, "script error")
        self.assertEqual(fixed["status"], "succeeded")
        self.assertEqual((repair / "game/assets/generated/hero.png").read_bytes(), png())
        self.assertEqual(planner.complete.call_count, 2)
