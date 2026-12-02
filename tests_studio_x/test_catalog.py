import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from studio_x.catalog import discover


class CatalogueTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / ".claude/agents").mkdir(parents=True)
        (self.root / ".claude/skills").mkdir()

    def put(self, path, content):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)
        return file

    def test_discovers_agents_and_skills_not_support_documents(self):
        self.put(".claude/skills/start/SKILL.md", b"abc")
        self.put(".claude/skills/start/references/guide.md", b"ignored")
        self.put(".claude/agents/creative-director.md", b"abc")
        self.put(".claude/skills/alias/SKILL.md", b"abc")
        self.put(".claude/agents/README.txt", b"ignored")
        result = discover(self.root)
        digest = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        self.assertEqual(result, {"schema_version": 1, "entries": [
            {"id": "agent:creative-director", "kind": "agent", "path": ".claude/agents/creative-director.md", "sha256": digest},
            {"id": "skill:alias", "kind": "skill", "path": ".claude/skills/alias/SKILL.md", "sha256": digest},
            {"id": "skill:start", "kind": "skill", "path": ".claude/skills/start/SKILL.md", "sha256": digest},
        ]})

    def test_updated_entry_changes_digest(self):
        file = self.put(".claude/skills/start/SKILL.md", b"abc")
        before = discover(self.root)
        file.write_bytes(b"")
        self.assertEqual(discover(self.root)["entries"][0]["sha256"], hashlib.sha256(b"").hexdigest())
        self.assertNotEqual(before, discover(self.root))

    def test_missing_directory_fails(self):
        (self.root / ".claude/skills").rmdir()
        with self.assertRaises(ValueError):
            discover(self.root)

    def test_symlink_entry_fails(self):
        target = self.put("outside.md", b"private")
        link = self.root / ".claude/agents/unsafe.md"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        with self.assertRaises(ValueError):
            discover(self.root)

    def test_cli_emits_json_without_writing(self):
        self.put(".claude/skills/start/SKILL.md", b"abc")
        before = sorted(str(p) for p in self.root.rglob("*"))
        result = subprocess.run(
            [sys.executable, "-m", "studio_x.catalog", "--root", str(self.root)],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(json.loads(result.stdout)["entries"][0]["id"], "skill:start")
        self.assertEqual(sorted(str(p) for p in self.root.rglob("*")), before)


if __name__ == "__main__":
    unittest.main()
