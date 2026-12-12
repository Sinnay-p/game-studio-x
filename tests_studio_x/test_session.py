import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studio_x.session import interactive_session_lock, main, resume_command, resume_selected_command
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

    @unittest.skipUnless(os.name == "posix", "POSIX advisory locks required")
    def test_interactive_commands_reject_concurrent_game_session(self):
        UpstreamProvisioner(self.store, self.repo).provision("alpha")
        with interactive_session_lock(self.store, "alpha"):
            # A separate CLI process must contend on the same game lock.
            child = subprocess.run([sys.executable, "-c",
                "import sys; from pathlib import Path; from studio_x.session import interactive_session_lock; "
                "from studio_x.workspaces import WorkspaceStore; "
                "with_lock = interactive_session_lock(WorkspaceStore(Path(sys.argv[1])), 'alpha'); "
                "with_lock.__enter__()",
                str(self.root)], capture_output=True, text=True, timeout=10)
            self.assertNotEqual(child.returncode, 0)
            self.assertIn("already has an interactive session", child.stderr)
            with interactive_session_lock(self.store, "beta"):
                pass
            for command in (["start", "alpha"], ["launch", "alpha", "0" * 32], ["resume", "alpha"]):
                with self.subTest(command=command), patch.object(sys, "argv",
                        ["session", "--root", str(self.root), *command]), patch(
                        "studio_x.session.sys.stdin.isatty", return_value=True), patch(
                        "studio_x.session.sys.stdout.isatty", return_value=True), patch(
                        "studio_x.session.shutil.which", return_value="/usr/bin/claude"), patch(
                        "studio_x.session.subprocess.call") as call, self.assertRaises(SystemExit) as exc:
                    main()
                self.assertEqual(exc.exception.code, 2)
                call.assert_not_called()
        with interactive_session_lock(self.store, "alpha"):
            pass

    @unittest.skipUnless(os.name == "posix", "POSIX advisory locks required")
    def test_lock_releases_on_exception_and_rejects_symlink(self):
        with self.assertRaises(RuntimeError):
            with interactive_session_lock(self.store, "alpha"):
                raise RuntimeError("interrupted")
        with interactive_session_lock(self.store, "alpha"):
            pass
        lock = self.root / "projects/alpha/interactive.lock"
        lock.unlink()
        outside = self.root.parent / "sentinel"
        outside.write_text("unchanged")
        lock.symlink_to(outside)
        with self.assertRaises((ValueError, OSError)):
            with interactive_session_lock(self.store, "alpha"):
                pass
        self.assertEqual(outside.read_text(), "unchanged")

    def test_unattended_launch_is_rejected(self):
        result = subprocess.run([sys.executable, "-m", "studio_x.session",
                                 "--root", str(self.root), "start", "alpha"],
                                stdin=subprocess.DEVNULL, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("interactive terminal", result.stderr)
        self.assertFalse((self.root / "projects/alpha/handoffs").exists())


if __name__ == "__main__":
    unittest.main()
