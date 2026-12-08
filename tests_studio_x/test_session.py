import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from studio_x.session import resume_command, resume_selected_command
from studio_x.claude_handoff import ClaudeHandoff
from studio_x.upstream import UpstreamProvisioner
from studio_x.workspaces import WorkspaceStore


class SessionTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "private"
        self.store = WorkspaceStore(self.root)
        self.repo = Path(__file__).resolve().parents[1]
        self.store.create_project("alpha", "Alpha", "godot")
        self.store.create_project("beta", "Beta", "web")

    def test_resume_uses_own_workspace_after_game_edits(self):
        UpstreamProvisioner(self.store, self.repo).provision("alpha")
        source = self.root / "projects/alpha/source"
        (source / "game.txt").write_text("private game")
        cwd, argv = resume_command(self.store, "alpha")
        self.assertEqual(cwd, source)
        self.assertEqual(argv[-1], "--continue")
        self.assertNotIn("--dangerously-skip-permissions", argv)
        with self.assertRaises(FileNotFoundError):
            resume_command(self.store, "beta")
        with self.assertRaises(ValueError):
            resume_command(self.store, "../alpha")

    def test_selected_resume_targets_exact_handoff_after_game_edits(self):
        provisioner = UpstreamProvisioner(self.store, self.repo)
        provisioner.provision("alpha")
        provisioner.provision("beta")
        handoff = ClaudeHandoff(provisioner)
        first = handoff.prepare("alpha", "start")
        second = handoff.prepare("alpha", "brainstorm")
        source = self.root / "projects/alpha/source"
        (source / "game.txt").write_text("private game")
        cwd, argv = resume_selected_command(handoff, "alpha", first["id"])
        self.assertEqual(cwd, source)
        self.assertEqual(argv[-2:], ["--resume", first["session_id"]])
        self.assertNotIn(second["session_id"], argv)
        self.assertNotIn("--continue", argv)
        self.assertNotIn("--dangerously-skip-permissions", argv)
        self.assertEqual(resume_selected_command(handoff, "alpha", second["id"])[1][-1],
                         second["session_id"])
        with self.assertRaises(FileNotFoundError):
            resume_selected_command(handoff, "beta", first["id"])
        with self.assertRaises(ValueError):
            resume_selected_command(handoff, "alpha", "../bad")

    def test_unattended_launch_is_rejected(self):
        result = subprocess.run([sys.executable, "-m", "studio_x.session",
                                 "--root", str(self.root), "start", "alpha"],
                                stdin=subprocess.DEVNULL, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("interactive terminal", result.stderr)
        self.assertFalse((self.root / "projects/alpha/handoffs").exists())


if __name__ == "__main__":
    unittest.main()
