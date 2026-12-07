import tempfile
import unittest
from pathlib import Path

from studio_x.workspaces import WorkspaceStore
from studio_x.evidence import EvidenceStore


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "private"
        self.workspaces = WorkspaceStore(self.root)
        for project in ("alpha", "beta"):
            self.workspaces.create_project(project, project, "godot")
        self.evidence = EvidenceStore(self.workspaces)
        self.artifact = self.root / "projects/alpha/artifacts/preview.txt"
        self.artifact.write_bytes(b"abc")

    def test_artifact_approval_is_bound_to_exact_bytes_and_project(self):
        item = self.evidence.register("alpha", "preview.txt")
        self.assertEqual(item["sha256"], "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
        approval = self.evidence.approve("alpha", item["id"], "owner")
        reopened = EvidenceStore(WorkspaceStore(self.root))
        self.assertEqual(reopened.verify_approval("alpha", approval["id"]), approval)
        with self.assertRaises(FileNotFoundError):
            reopened.verify_approval("beta", approval["id"])
        self.artifact.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            reopened.verify_approval("alpha", approval["id"])
        with self.assertRaises(ValueError):
            reopened.approve("alpha", item["id"], "owner")

    def test_rejects_traversal_and_symlink(self):
        for name in ("../project.json", "/tmp/file", "a/b", "a\\b"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.evidence.register("alpha", name)
        link = self.artifact.with_name("link.txt")
        try:
            link.symlink_to(self.artifact)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        with self.assertRaises(ValueError):
            self.evidence.register("alpha", "link.txt")

    def test_checkpoint_reopens_and_stale_writer_is_rejected(self):
        run = self.workspaces.create_run("alpha", "prototype")
        first = self.evidence.checkpoint("alpha", run["id"], 0, "brief saved")
        self.assertEqual(first["sequence"], 1)
        reopened = EvidenceStore(WorkspaceStore(self.root))
        self.assertEqual(reopened.checkpoints("alpha", run["id"]), [first])
        with self.assertRaises(ValueError):
            reopened.checkpoint("alpha", run["id"], 0, "stale")
        second = reopened.checkpoint("alpha", run["id"], 1, "review requested")
        self.assertEqual(second["sequence"], 2)
        self.assertEqual(reopened.checkpoints("alpha", run["id"]), [first, second])
        self.assertEqual(self.workspaces.get_run("alpha", run["id"])["status"], "planned")
        with self.assertRaises(FileNotFoundError):
            reopened.checkpoints("beta", run["id"])

    def test_checkpoint_tampering_is_detected(self):
        run = self.workspaces.create_run("alpha", "prototype")
        self.evidence.checkpoint("alpha", run["id"], 0, "brief saved")
        folder = self.root / "projects/alpha/runs" / (run["id"] + ".checkpoints")
        path = folder / "00000001.json"
        path.write_text(path.read_text().replace("brief saved", "changed"))
        with self.assertRaises(ValueError):
            self.evidence.checkpoints("alpha", run["id"])


if __name__ == "__main__":
    unittest.main()
