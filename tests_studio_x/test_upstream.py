import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path

from studio_x.catalog import discover
from studio_x.workspaces import WorkspaceStore
from studio_x.upstream import UpstreamProvisioner, UPSTREAM_REVISION


class UpstreamTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo = Path(__file__).resolve().parents[1]
        subprocess.run(["git", "-C", str(cls.repo), "cat-file", "-e",
                        UPSTREAM_REVISION + "^{commit}"], check=True,
                       capture_output=True)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "private"
        self.store = WorkspaceStore(self.root)
        for game in ("alpha", "beta"):
            self.store.create_project(game, game, "godot")
        self.provisioner = UpstreamProvisioner(self.store, self.repo)

    def git_bytes(self, path):
        return subprocess.check_output(["git", "-C", str(self.repo), "show",
                                        UPSTREAM_REVISION + ":" + path])

    def test_two_projects_reuse_exact_upstream_agents_skills_and_hooks(self):
        first = self.provisioner.provision("alpha")
        second = self.provisioner.provision("beta")
        self.assertEqual(first["revision"], UPSTREAM_REVISION)
        self.assertEqual(first["files"], second["files"])
        alpha = self.root / "projects/alpha/source"
        beta = self.root / "projects/beta/source"
        for path in (".claude/agents/creative-director.md", ".claude/skills/brainstorm/SKILL.md",
                     ".claude/hooks/log-agent.sh", ".claude/settings.json",
                     "CLAUDE.md", "project.yaml", "LICENSE"):
            with self.subTest(path=path):
                self.assertEqual((alpha / path).read_bytes(), self.git_bytes(path))
                self.assertEqual((beta / path).read_bytes(), self.git_bytes(path))
        entries = discover(alpha)["entries"]
        self.assertEqual(sum(e["kind"] == "agent" for e in entries), 49)
        self.assertEqual(sum(e["kind"] == "skill" for e in entries), 78)
        self.assertFalse((alpha / ".claude/hooks/log-agent.sh").stat().st_mode & 0o100)
        self.assertTrue((alpha / ".claude/scripts/one-shot-check.sh").stat().st_mode & 0o100)
        self.assertFalse((alpha / "studio_x").exists())
        self.assertFalse((alpha / ".github").exists())
        self.assertFalse((alpha / ".git").exists())
        self.assertEqual(self.provisioner.verify("alpha"), first)
        (alpha / "project.yaml").write_text("changed")
        with self.assertRaises(ValueError):
            self.provisioner.verify("alpha")
        self.assertEqual(self.provisioner.verify("beta"), second)

    def test_nonempty_source_is_not_overwritten(self):
        path = self.root / "projects/alpha/source/keep.txt"
        path.write_text("owner data")
        with self.assertRaises(ValueError):
            self.provisioner.provision("alpha")
        self.assertEqual(path.read_text(), "owner data")

    def test_local_checkout_files_are_never_copied(self):
        checkout = self.root.parent / "checkout"
        subprocess.run(["git", "clone", "--shared", "--no-checkout",
                        str(self.repo), str(checkout)], check=True, capture_output=True)
        (checkout / ".claude").mkdir()
        (checkout / ".claude/settings.local.json").write_text("secret sentinel")
        (checkout / "CLAUDE.md").write_text("local override")
        provisioner = UpstreamProvisioner(self.store, checkout)
        provisioner.provision("alpha")
        source = self.root / "projects/alpha/source"
        self.assertFalse((source / ".claude/settings.local.json").exists())
        self.assertEqual((source / "CLAUDE.md").read_bytes(), self.git_bytes("CLAUDE.md"))
        with self.assertRaises((ValueError, FileExistsError)):
            provisioner.provision("alpha")

    def test_added_files_invalidate_clean_snapshot(self):
        self.provisioner.provision("alpha")
        (self.root / "projects/alpha/source/unexpected.txt").write_text("extra")
        with self.assertRaises(ValueError):
            self.provisioner.verify("alpha")


if __name__ == "__main__":
    unittest.main()
