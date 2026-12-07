import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studio_x.claude_handoff import ClaudeHandoff
from studio_x.session_history import SessionHistory
from studio_x.terminal_launch import TerminalLaunch
from studio_x.upstream import UpstreamProvisioner
from studio_x.workspaces import WorkspaceStore


class TerminalLaunchTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "private workspace"
        self.store = WorkspaceStore(self.root)
        self.store.create_project("alpha", "Alpha", "godot")
        self.repo = Path(__file__).resolve().parents[1]
        provisioner = UpstreamProvisioner(self.store, self.repo)
        provisioner.provision("alpha")
        self.handoff = ClaudeHandoff(provisioner)
        self.plan = self.handoff.prepare("alpha", "brainstorm", "do not interpolate; $HOME")
        self.history = SessionHistory(self.handoff)

    def test_explicit_launch_opens_fixed_tracked_command_and_is_not_replayed(self):
        launcher = TerminalLaunch(self.history, enabled=True)
        with patch("studio_x.terminal_launch.sys.platform", "darwin"), patch(
                "studio_x.terminal_launch.subprocess.run") as run:
            result = launcher.request("alpha", self.plan["id"])
            self.assertEqual(result["state"], "terminal_requested")
            args = run.call_args.args[0]
            self.assertEqual(args[0], "/usr/bin/osascript")
            self.assertIn("launch alpha " + self.plan["id"], args[-1])
            self.assertNotIn("do not interpolate", args[-1])
            self.assertIn(str(self.root), args[-1])
            self.assertFalse(run.call_args.kwargs.get("shell", False))
            self.assertEqual(self.history.get("alpha", self.plan["id"])["state"], "prepared")
            with self.assertRaises(FileExistsError):
                launcher.request("alpha", self.plan["id"])
            self.assertEqual(run.call_count, 1)
        self.assertEqual(TerminalLaunch(self.history).get("alpha", self.plan["id"]), result)

    def test_disabled_or_changed_workspace_does_not_open_terminal(self):
        with patch("studio_x.terminal_launch.sys.platform", "darwin"), patch(
                "studio_x.terminal_launch.subprocess.run") as run:
            with self.assertRaises(ValueError):
                TerminalLaunch(self.history).request("alpha", self.plan["id"])
            (Path(self.plan["cwd"]) / "project.yaml").write_text("changed")
            with self.assertRaises(ValueError):
                TerminalLaunch(self.history, enabled=True).request("alpha", self.plan["id"])
            run.assert_not_called()

    def test_failed_dispatch_is_not_claimed_as_success_or_replayed(self):
        import subprocess
        launcher = TerminalLaunch(self.history, enabled=True)
        with patch("studio_x.terminal_launch.sys.platform", "darwin"), patch(
                "studio_x.terminal_launch.subprocess.run", side_effect=subprocess.TimeoutExpired("osascript", 10)) as run:
            with self.assertRaises(subprocess.TimeoutExpired):
                launcher.request("alpha", self.plan["id"])
            self.assertEqual(launcher.get("alpha", self.plan["id"])["state"], "dispatch_unconfirmed")
            with self.assertRaises(FileExistsError):
                launcher.request("alpha", self.plan["id"])
            self.assertEqual(run.call_count, 1)


if __name__ == "__main__":
    unittest.main()
