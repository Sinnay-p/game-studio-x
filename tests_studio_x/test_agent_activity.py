import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from studio_x.agent_activity import AgentActivity
from studio_x.claude_handoff import ClaudeHandoff
from studio_x.upstream import UpstreamProvisioner
from studio_x.workspaces import WorkspaceStore


class AgentActivityTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "private"
        self.store = WorkspaceStore(self.root)
        provisioner = UpstreamProvisioner(self.store, Path(__file__).resolve().parents[1])
        for game in ("alpha", "beta"):
            self.store.create_project(game, game, "godot")
            provisioner.provision(game)
        handoff = ClaudeHandoff(provisioner)
        self.plan = handoff.prepare("alpha", "start")
        self.other = handoff.prepare("alpha", "brainstorm")
        self.activity = AgentActivity(handoff)
        self.source = self.root / "projects/alpha/source"
        self.log = self.source / "production/session-logs/agent-audit.log"

    def hook(self, script, session, agent):
        subprocess.run(["bash", ".claude/hooks/" + script], cwd=self.source,
                       input=json.dumps({"session_id": session, "agent_type": agent}),
                       text=True, capture_output=True, check=True, timeout=10)

    def test_reads_real_original_hook_events_only_for_selected_session(self):
        ident = self.plan["id"]
        self.assertEqual(self.activity.read("alpha", ident)["state"], "not_recorded")
        self.hook("log-agent.sh", self.plan["session_id"], "creative-director")
        self.hook("log-agent.sh", self.other["session_id"], "art-director")
        self.hook("log-agent-stop.sh", self.plan["session_id"], "creative-director")
        result = self.activity.read("alpha", ident)
        self.assertEqual(result["state"], "available")
        self.assertEqual([(e["event"], e["agent"]) for e in result["events"]],
                         [("invoked", "creative-director"), ("completed", "creative-director")])
        self.assertFalse(result["truncated"])
        self.assertEqual(len(self.activity.read("alpha", self.other["id"])["events"]), 1)
        with self.assertRaises(FileNotFoundError):
            self.activity.read("beta", ident)

    def test_untrusted_log_bytes_are_bounded_and_partial_records_ignored(self):
        self.log.parent.mkdir(parents=True, exist_ok=True)
        session = self.plan["session_id"]
        valid = f"20261208_010203 | {session} | Agent invoked: qa-lead\n"
        self.log.write_bytes(b"x" * 140000 + b"\n" + valid.encode() * 110 +
                             f"20261208_010204 | {session} | Agent completed: <script>\n".encode() +
                             valid.rstrip().encode())
        result = self.activity.read("alpha", self.plan["id"])
        self.assertTrue(result["truncated"])
        self.assertEqual(len(result["events"]), 100)
        self.assertTrue(all(e["agent"] == "qa-lead" for e in result["events"]))

    def test_rejects_linked_log_and_directory(self):
        self.log.parent.mkdir(parents=True, exist_ok=True)
        outside = self.root.parent / "private.txt"
        outside.write_text("not a game log")
        self.log.symlink_to(outside)
        with self.assertRaises((ValueError, OSError)):
            self.activity.read("alpha", self.plan["id"])
        self.log.unlink()
        self.log.parent.rmdir()
        self.log.parent.symlink_to(outside.parent, target_is_directory=True)
        with self.assertRaises((ValueError, OSError)):
            self.activity.read("alpha", self.plan["id"])


if __name__ == "__main__":
    unittest.main()
