import json
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import Mock

from studio_x.asset_factory import generated_assets
from studio_x.pixel_assets import PixelAssets, render_specs


def spec():
    return {"sprites": [{"name": "hero", "palette": {"a": "#3366ff"}, "rows": [".a", "aa"]}],
            "sounds": [{"name": "hit", "frequency": 220, "duration_ms": 100, "shape": "sine"}]}


class PixelAssetTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_renders_real_png_and_wave(self):
        names = render_specs(json.dumps(spec()), self.root)
        self.assertEqual(names, ["hero.png", "hit.wav"])
        self.assertTrue((self.root / "hero.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
        with wave.open(str(self.root / "hit.wav"), "rb") as audio:
            self.assertEqual(audio.getnframes(), 2205)
            self.assertEqual(audio.getframerate(), 22050)

    def test_rejects_unknown_palette_and_path(self):
        for key, value in [("rows", ["zz", "aa"]), ("name", "../hero")]:
            bad = spec()
            bad["sprites"][0][key] = value
            with self.assertRaises(ValueError):
                render_specs(json.dumps(bad), self.root)

    def test_provider_publishes_manifest_for_builder(self):
        (self.root / "asset-plan.md").write_text("Hero and hit effect")
        planner = Mock()
        planner.complete.return_value = (json.dumps(spec()), {"schema_version": 1, "status": "failed"})
        request = {"plan": {"assets": []}}
        result = PixelAssets(planner)(request, self.root)
        self.assertEqual(result["status"], "succeeded")
        media = generated_assets({"prior_outputs": {"asset_plan": str(self.root)},
                                  "prior_artifacts": {"asset_plan": result["artifacts"]}})
        self.assertEqual(set(media), {"assets/generated/hero.png", "assets/generated/hit.wav"})
        self.assertEqual(planner.complete.call_count, 1)
