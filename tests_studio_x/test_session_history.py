import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studio_x.claude_handoff import ClaudeHandoff
from studio_x.session_history import SessionHistory
from studio_x.upstream import UpstreamProvisioner
from studio_x.workspaces import WorkspaceStore


class SessionHistoryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "private"
        self.store = WorkspaceStore(self.root)
        for game in ("alpha", "beta"):
            self.store.create_project(game, game, "godot")
        self.provisioner = UpstreamProvisioner(self.store, Path(__file__).resolve().parents[1])
        self.provisioner.provision("alpha")
        self.handoff = ClaudeHandoff(self.provisioner)
        self.plan = self.handoff.prepare("alpha", "brainstorm", "city game")
        self.history = SessionHistory(self.handoff)

    def test_exact_prepared_session_is_claimed_once_and_exit_is_observed(self):
        ident = self.plan["id"]
        self.assertEqual(self.history.get("alpha", ident)["state"], "prepared")
        with patch("studio_x.session_history.subprocess.call", return_value=7) as launch:
            result = self.history.launch("alpha", ident)
        launch.assert_called_once_with(self.plan["argv"], cwd=Path(self.plan["cwd"]))
        self.assertEqual(result["state"], "exited")
        self.assertEqual(result["exit_code"], 7)
        self.assertEqual(result["session_id"], self.plan["session_id"])
        self.assertEqual(result["handoff_sha256"], self.plan["sha256"])
        (Path(self.plan["cwd"]) / "game.txt").write_text("private game")
        reopened = SessionHistory(ClaudeHandoff(UpstreamProvisioner(WorkspaceStore(self.root),
                                                                    self.provisioner.checkout)))
        self.assertEqual(reopened.get("alpha", ident), result)
        self.assertEqual(reopened.list("alpha"), [result])
        self.assertEqual(reopened.list("beta"), [])
        with self.assertRaises(FileNotFoundError):
            reopened.get("beta", ident)
        with patch("studio_x.session_history.subprocess.call") as again:
            with self.assertRaises((ValueError, FileExistsError)):
                reopened.launch("alpha", ident)
            again.assert_not_called()

    def test_interrupted_launch_is_not_automatically_replayed(self):
        ident = self.plan["id"]
        with patch("studio_x.session_history.subprocess.call", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.history.launch("alpha", ident)
        self.assertEqual(self.history.get("alpha", ident)["state"], "launch_claimed")
        with patch("studio_x.session_history.subprocess.call") as again:
            with self.assertRaises(FileExistsError):
                self.history.launch("alpha", ident)
            again.assert_not_called()

    def test_modified_snapshot_is_not_launched(self):
        (Path(self.plan["cwd"]) / "project.yaml").write_text("changed")
        with patch("studio_x.session_history.subprocess.call") as launch:
            with self.assertRaises(ValueError):
                self.history.launch("alpha", self.plan["id"])
            launch.assert_not_called()
        self.assertEqual(self.history.get("alpha", self.plan["id"])["state"], "prepared")

    def test_modified_history_is_rejected(self):
        ident = self.plan["id"]
        with patch("studio_x.session_history.subprocess.call", return_value=0):
            self.history.launch("alpha", ident)
        receipt = self.root / "projects/alpha/session-history" / ident / "exit.json"
        receipt.write_text(receipt.read_text().replace('"exit_code": 0', '"exit_code": 9'))
        with self.assertRaises(ValueError):
            self.history.get("alpha", ident)


if __name__ == "__main__":
    unittest.main()
