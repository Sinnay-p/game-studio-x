import os
import shutil
import tempfile
import unittest
from pathlib import Path

from studio_x.container_runtime import ContainerRuntime
from studio_x.upstream import UpstreamProvisioner
from studio_x.workspaces import WorkspaceStore


class ContainerRuntimeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "private"
        self.store = WorkspaceStore(self.root)
        self.store.create_project("alpha", "Alpha", "godot")
        self.provisioner = UpstreamProvisioner(self.store, Path(__file__).resolve().parents[1])

    def test_requires_content_addressed_local_image(self):
        for image in ("ubuntu:24.04", "latest", "sha256:abc"):
            with self.subTest(image=image), self.assertRaises(ValueError):
                ContainerRuntime(self.provisioner, image)

    def test_container_executes_original_project_state_without_modifying_game(self):
        image = os.environ.get("STUDIO_X_TEST_IMAGE_ID")
        if not image:
            self.skipTest("set STUDIO_X_TEST_IMAGE_ID to enable Docker integration")
        self.assertIsNotNone(shutil.which("docker"))
        self.provisioner.provision("alpha")
        runtime = ContainerRuntime(self.provisioner, image)
        receipt = runtime.observe("alpha")
        self.assertEqual(receipt["status"], "succeeded")
        self.assertEqual(receipt["exit_code"], 0)
        self.assertEqual(receipt["mode"], "offline_upstream_observation")
        self.assertFalse(receipt["model_invoked"])
        self.assertEqual(receipt["isolation"]["network"], "none")
        self.assertTrue(receipt["isolation"]["root_read_only"])
        self.assertTrue(receipt["isolation"]["workspace_read_only"])
        self.assertTrue(receipt["container_removed"])
        self.assertEqual(receipt["facts"]["root"]["value"], "/workspace")
        self.assertIn("stage", receipt["facts"])
        self.assertIn("engine", receipt["facts"])
        self.assertEqual(runtime.get("alpha", receipt["id"]), receipt)
        self.provisioner.verify("alpha")
        self.store.create_project("beta", "Beta", "web")
        with self.assertRaises(FileNotFoundError):
            runtime.get("beta", receipt["id"])

    def test_requires_verified_initial_snapshot_before_docker(self):
        image = os.environ.get("STUDIO_X_TEST_IMAGE_ID")
        if not image:
            self.skipTest("Docker integration not configured")
        self.provisioner.provision("alpha")
        (self.root / "projects/alpha/source/project.yaml").write_text("changed")
        with self.assertRaises(ValueError):
            ContainerRuntime(self.provisioner, image).observe("alpha")


if __name__ == "__main__":
    unittest.main()
