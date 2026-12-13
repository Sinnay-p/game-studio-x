import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import Mock

from studio_x.character_animation import render_characters, animation_resources
from studio_x.pixel_assets import PixelAssets
from studio_x.asset_factory import generated_assets
from studio_x.godot_factory import GodotBuilder


def character():
    return {"name": "hero", "palette": {"a": "#3366ff", "b": "#ee8844"}, "clips": [
        {"name": "idle", "fps": 4, "loop": True, "frames": [[".a", "aa"], ["a.", "aa"]]},
        {"name": "attack", "fps": 12, "loop": False, "frames": [[".a", "aa"], ["ab", "aa"], ["a.", "aa"]]},
    ]}


class CharacterAnimationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_sheet_layout_preserves_clip_frames_and_shared_palette(self):
        records = render_characters([character()], self.root)
        png = (self.root / "hero-sheet.png").read_bytes()
        self.assertEqual(struct.unpack(">II", png[16:24]), (24, 16))
        self.assertEqual(records[0]["clips"][0]["frames"], [[0, 0], [8, 0]])
        self.assertEqual(records[0]["clips"][1]["frames"], [[0, 8], [8, 8], [16, 8]])
        self.assertEqual(records[0]["frame_size"], [8, 8])
        # Read the actual RGBA pixels: transparent first pixel, blue first frame,
        # orange attack highlight, transparent padding after the shorter idle clip.
        offset, compressed = 8, bytearray()
        while offset < len(png):
            size = struct.unpack_from(">I", png, offset)[0]
            if png[offset + 4:offset + 8] == b"IDAT":
                compressed.extend(png[offset + 8:offset + 8 + size])
            offset += size + 12
        rows = zlib.decompress(compressed)
        def pixel(x, y):
            start = y * (24 * 4 + 1) + 1 + x * 4
            return tuple(rows[start:start + 4])
        self.assertEqual(pixel(0, 0), (0, 0, 0, 0))
        self.assertEqual(pixel(4, 0), (51, 102, 255, 255))
        self.assertEqual(pixel(12, 8), (238, 136, 68, 255))
        self.assertEqual(pixel(16, 0), (0, 0, 0, 0))

    def test_invalid_or_inconsistent_frames_do_not_render(self):
        for change in ("size", "palette", "duplicate", "path", "fps", "loop"):
            with self.subTest(change=change):
                item = character()
                if change == "size":
                    item["clips"][1]["frames"][0] = ["a"]
                elif change == "palette":
                    item["clips"][1]["frames"][0] = ["zz", "aa"]
                elif change == "duplicate":
                    item["clips"][1]["name"] = "idle"
                elif change == "path":
                    item["name"] = "../hero"
                elif change == "fps":
                    item["clips"][0]["fps"] = 0
                else:
                    item["clips"][0]["loop"] = "yes"
                with self.assertRaises(ValueError):
                    render_characters([item], self.root)
                self.assertEqual(list(self.root.iterdir()), [])

    def test_pipeline_registers_sheet_and_builds_native_resource(self):
        output = self.root / "asset"
        output.mkdir()
        (output / "asset-plan.md").write_text("Animated hero")
        design = self.root / "design"
        design.mkdir()
        (design / "game-brief.md").write_text("Survive waves")
        refs = self.root / "refs"
        refs.mkdir()
        planner = Mock()
        planner.complete.return_value = (json.dumps({"sprites": [], "sounds": [], "characters": [character()]}),
                                         {"schema_version": 1, "status": "failed"})
        plan = {"assets": []}
        result = PixelAssets(planner)({"plan": plan}, output)
        self.assertEqual(result["status"], "succeeded")
        self.assertIn("character-animations.json", result["artifacts"])
        request = {"plan": plan, "references": str(refs),
                   "prior_outputs": {"design": str(design), "asset_plan": str(output)},
                   "prior_artifacts": {"asset_plan": result["artifacts"]}}
        assets = generated_assets(request)
        resources, descriptions = animation_resources(request, assets)
        key = "assets/generated/hero-frames.tres"
        self.assertIn(key, resources)
        self.assertIn('type="SpriteFrames"', resources[key])
        self.assertIn("Rect2(16, 8, 8, 8)", resources[key])
        self.assertIn('"loop": false', resources[key])
        self.assertEqual(descriptions[0]["resource"], "res://" + key)
        planner.complete.return_value = (json.dumps({"files": [
            {"path": "project.godot", "content": '[application]\nrun/main_scene="res://main.tscn"\n'},
            {"path": "main.tscn", "content": '[gd_scene format=3]\n[node name="Main" type="Node2D"]\n'},
        ]}), {"schema_version": 1, "status": "failed"})
        candidate = self.root / "candidate"
        candidate.mkdir()
        built = GodotBuilder(planner)("vertical_slice", request, candidate)
        self.assertEqual(built["status"], "succeeded")
        self.assertIn("game/" + key, built["artifacts"])
        self.assertIn("res://" + key, planner.complete.call_args.args[1])
        request["prior_outputs"]["vertical_slice"] = str(candidate)
        repaired = self.root / "repair"
        repaired.mkdir()
        self.assertEqual(GodotBuilder(planner).repair(request, repaired, "engine error")["status"], "succeeded")
        self.assertEqual((candidate / "game" / key).read_bytes(), (repaired / "game" / key).read_bytes())
        request["prior_artifacts"]["asset_plan"].remove("character-animations.json")
        with self.assertRaises(ValueError):
            animation_resources(request, assets)


    def test_sheet_name_collision_and_duplicate_character_rejected(self):
        for characters, reserved in (([character(), character()], []), ([character()], ["hero-sheet.png"])):
            with self.subTest(reserved=reserved), self.assertRaises(ValueError):
                render_characters(characters, self.root, reserved_names=reserved)
            self.assertEqual(list(self.root.iterdir()), [])
