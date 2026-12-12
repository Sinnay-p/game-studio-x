import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studio_x.asset_factory import AssetProvider
from studio_x.process_runtime import ProcessResult
from test_asset_factory import png


class ReferenceAssetsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.refs = self.root / "refs"
        self.refs.mkdir()
        (self.refs / "Hero Reference.png").write_bytes(png())
        (self.refs / "private.txt").write_text("never copy")
        self.request = {"plan": {"assets": [
            {"path": "Hero Reference.png", "bytes": len(png()), "sha256": hashlib.sha256(png()).hexdigest()},
            {"path": "private.txt", "bytes": 10, "sha256": "unused"}]}, "references": str(self.refs)}
        self.out = self.root / "output"
        self.out.mkdir()
        (self.out / "asset-plan.md").write_text("Generate hero")

    def provider_run(self, argv, cwd, policy):
        request = json.loads(Path(argv[1]).read_text())
        self.inputs = request
        if request.get("reference_images"):
            for item in request["reference_images"]:
                path = cwd / item["staged_path"]
                self.assertEqual(path.read_bytes(), png())
                self.assertFalse(path.is_symlink())
            self.assertEqual(len(list((cwd / "references").iterdir())), 1)
        else:
            self.assertFalse((cwd / "references").exists())
        (Path(argv[2]) / "hero.png").write_bytes(png())
        return ProcessResult("succeeded", 0, b'{"files":["hero.png"]}', b"", 23, 0.1)

    def test_default_does_not_expose_pixels(self):
        with patch("studio_x.asset_factory.run_trusted_process", side_effect=self.provider_run):
            self.assertEqual(AssetProvider(Path("/bin/sh"))(self.request, self.out)["status"], "succeeded")
        self.assertNotIn("reference_images", self.inputs)

    def test_explicit_opt_in_stages_only_verified_png(self):
        with patch("studio_x.asset_factory.run_trusted_process", side_effect=self.provider_run):
            result = AssetProvider(Path("/bin/sh"), reference_images=True)(self.request, self.out)
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual(self.inputs["reference_images"][0]["source"], "Hero Reference.png")
        self.assertIn("reference-images.json", result["artifacts"])
        self.assertEqual(self.inputs["schema_version"], 2)

    def test_changed_reference_never_invokes_provider(self):
        (self.refs / "Hero Reference.png").write_bytes(b"modified")
        with patch("studio_x.asset_factory.run_trusted_process") as runner:
            with self.assertRaises(ValueError):
                AssetProvider(Path("/bin/sh"), reference_images=True)(self.request, self.out)
        runner.assert_not_called()
