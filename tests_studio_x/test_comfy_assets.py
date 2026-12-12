import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studio_x.comfy_assets import ComfyAssets, bind_workflow
from test_asset_factory import png


def workflow():
    return {
        "1": {"class_type": "LoadImage", "inputs": {"image": "$STUDIO_REFERENCE"}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": "$STUDIO_PROMPT"}},
        "3": {"class_type": "SaveImage", "inputs": {"filename_prefix": "$STUDIO_PREFIX", "images": ["9", 0]}},
    }


class ComfyAssetsTests(unittest.TestCase):
    def test_exact_placeholders_only(self):
        graph = workflow()
        bound = bind_workflow(graph, "game art", "reference.png", "studio-x/test")
        self.assertEqual(bound["1"]["inputs"]["image"], "reference.png")
        self.assertEqual(bound["2"]["inputs"]["text"], "game art")
        self.assertEqual(bound["3"]["inputs"]["images"], ["9", 0])
        self.assertEqual(graph["2"]["inputs"]["text"], "$STUDIO_PROMPT")
        with self.assertRaises(ValueError):
            bind_workflow(graph, "game art", None, "studio-x/test")

    def test_bad_placeholder_location_rejected(self):
        graph = workflow()
        graph["1"]["inputs"]["other"] = "$STUDIO_PROMPT"
        with self.assertRaises(ValueError):
            bind_workflow(graph, "art", "reference.png", "studio-x/test")

    def test_downloads_only_successful_history_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            graph = workflow()
            del graph["1"]
            path = root / "workflow.json"
            path.write_text(json.dumps(graph))
            (root / "asset-plan.md").write_text("Hero sprite")
            provider = ComfyAssets(path, timeout=10)
            submitted = {}
            def call(method, route, **kwargs):
                if route == "/prompt":
                    submitted.update(json.loads(kwargs["body"]))
                    return {"prompt_id": "test-id"}
                if route == "/history/test-id":
                    return {"test-id": {"status": {"completed": True, "status_str": "success"},
                        "outputs": {"3": {"images": [{"filename": "hero.png", "subfolder": submitted["prompt"]["3"]["inputs"]["filename_prefix"].rsplit("/", 1)[0], "type": "output"}]}}}}
                self.assertTrue(route.startswith("/view?"))
                return png()
            with patch.object(provider, "_call", side_effect=call):
                result = provider({"plan": {"assets": []}}, root)
            self.assertEqual(result["status"], "succeeded")
            self.assertIn("generated/art-01.png", result["artifacts"])
            self.assertEqual((root / "generated/art-01.png").read_bytes(), png())


    def test_reference_opt_in_uploads_only_selected_snapshot(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "workflow.json"
            path.write_text(json.dumps(workflow()))
            (root / "asset-plan.md").write_text("Hero sprite")
            refs = root / "refs"
            refs.mkdir()
            (refs / "hero.png").write_bytes(png())
            request = {"plan": {"assets": [{"path": "hero.png", "bytes": len(png()),
                        "sha256": hashlib.sha256(png()).hexdigest()}]}, "references": str(refs)}
            provider = ComfyAssets(path, timeout=10, reference_images=True)
            submitted = {}
            def upload(image, name):
                self.assertEqual(image.read_bytes(), png())
                submitted["reference"] = name
                return name
            def call(method, route, **kwargs):
                if route == "/prompt":
                    submitted["prompt"] = json.loads(kwargs["body"])["prompt"]
                    self.assertEqual(submitted["prompt"]["1"]["inputs"]["image"], submitted["reference"])
                    return {"prompt_id": "test-id"}
                if route == "/history/test-id":
                    return {"test-id": {"status": {"completed": True, "status_str": "success"},
                        "outputs": {"3": {"images": [{"filename": "hero.png", "subfolder":
                        submitted["prompt"]["3"]["inputs"]["filename_prefix"].rsplit("/", 1)[0], "type": "output"}]}}}}
                return png()
            with patch.object(provider, "_upload", side_effect=upload) as uploader:
                with patch.object(provider, "_call", side_effect=call):
                    result = provider(request, root)
            self.assertEqual(result["status"], "succeeded")
            uploader.assert_called_once()
            self.assertIn("reference-images.json", result["artifacts"])
            receipt = json.loads((root / "asset-provider.json").read_text())
            self.assertEqual(receipt["uploaded_reference"], submitted["reference"])

    def test_reference_workflow_requires_explicit_opt_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "workflow.json"
            path.write_text(json.dumps(workflow()))
            with self.assertRaises(ValueError):
                ComfyAssets(path)
