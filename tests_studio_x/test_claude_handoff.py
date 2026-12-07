import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from uuid import UUID

from studio_x.workspaces import WorkspaceStore
from studio_x.upstream import UpstreamProvisioner
from studio_x.claude_handoff import ClaudeHandoff


class HandoffTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "private"
        self.store = WorkspaceStore(self.root)
        for game in ("alpha", "beta"):
            self.store.create_project(game, game, "godot")
        self.repo = Path(__file__).resolve().parents[1]
        self.provisioner = UpstreamProvisioner(self.store, self.repo)
        self.provisioner.provision("alpha")
        self.provisioner.provision("beta")
        self.handoff = ClaudeHandoff(self.provisioner)

    def test_prepares_original_skill_and_persistent_manual_command(self):
        plan = self.handoff.prepare("alpha", "brainstorm", "city simulation")
        source = self.root / "projects/alpha/source"
        self.assertEqual(plan["cwd"], str(source))
        self.assertEqual(plan["skill"], "brainstorm")
        self.assertEqual(plan["skill_sha256"], hashlib.sha256(
            (source / ".claude/skills/brainstorm/SKILL.md").read_bytes()).hexdigest())
        self.assertEqual(plan["initial_prompt"], "/brainstorm city simulation")
        self.assertEqual(plan["argv"], ["claude", "--permission-mode", "default",
                         "--setting-sources", "project", "--no-chrome",
                         "--strict-mcp-config", "--session-id", plan["session_id"]])
        UUID(plan["session_id"])
        self.assertEqual(plan["status"], "operator_handoff_only")
        self.assertEqual(self.handoff.get("alpha", plan["id"]), plan)
        with self.assertRaises(FileNotFoundError):
            self.handoff.get("beta", plan["id"])

    def test_rejects_nonexistent_and_path_like_skills(self):
        for name in ("../../brainstorm", "missing-skill", "--print", "/brainstorm"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.handoff.prepare("alpha", name, "")
        with self.assertRaises(ValueError):
            self.handoff.prepare("alpha", "brainstorm", "line\n/other")

    def test_alias_uses_original_entrypoint(self):
        plan = self.handoff.prepare("alpha", "settings", "engine.name")
        self.assertEqual(plan["skill"], "settings")
        self.assertEqual(plan["initial_prompt"], "/settings engine.name")

    def test_modified_snapshot_invalidates_handoff(self):
        plan = self.handoff.prepare("alpha", "brainstorm", "city")
        (self.root / "projects/alpha/source/.claude/skills/brainstorm/SKILL.md").write_text("changed")
        with self.assertRaises(ValueError):
            self.handoff.get("alpha", plan["id"])
        with self.assertRaises(ValueError):
            self.handoff.prepare("alpha", "brainstorm", "city")

    def test_cli_prepares_json_without_launching_claude(self):
        result = subprocess.run([sys.executable, "-m", "studio_x.claude_handoff",
                                 "--root", str(self.root), "--checkout", str(self.repo),
                                 "prepare", "alpha", "start"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertEqual(plan["initial_prompt"], "/start")
        self.assertEqual(plan["status"], "operator_handoff_only")


if __name__ == "__main__":
    unittest.main()
