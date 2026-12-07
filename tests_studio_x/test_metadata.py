import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from studio_x.metadata import validate_catalogue


class MetadataTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / ".claude/agents").mkdir(parents=True)
        (self.root / ".claude/skills").mkdir()

    def put(self, kind, name, fields, body=""):
        path = (self.root / ".claude/agents" / (name + ".md")
                if kind == "agent" else
                self.root / ".claude/skills" / name / "SKILL.md")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("---\n" + fields + "\n---\n" + body, encoding="utf-8")
        return path

    def test_metadata_and_explicit_alias_are_read_only(self):
        self.put("agent", "artist", 'name: artist\ndescription: "Art: direction"\nmodel: inherit')
        self.put("skill", "target", "name: target\ndescription: >-\n  Build a game\n  safely.\nmodel: sonnet")
        self.put("skill", "old", "name: old\ndescription: Old command\ndisable-model-invocation: true\nallowed-tools: Skill(target)", "!\x60touch NEVER\x60")
        result = validate_catalogue(self.root)
        entries = {entry["id"]: entry for entry in result["entries"]}
        self.assertEqual(result["schema_version"], 1)
        self.assertEqual(entries["agent:artist"]["description"], "Art: direction")
        self.assertEqual(entries["skill:target"]["description"], "Build a game safely.")
        self.assertEqual(entries["skill:old"]["alias_of"], "skill:target")
        self.assertEqual(entries["skill:old"]["execution_status"], "not_authorized")
        self.assertFalse((self.root / "NEVER").exists())

    def test_rejects_name_mismatch_and_duplicate_yaml_keys(self):
        for fields in ("name: wrong\ndescription: text", "name: test\nname: test\ndescription: text"):
            with self.subTest(fields=fields):
                self.put("skill", "test", fields)
                with self.assertRaises(ValueError):
                    validate_catalogue(self.root)

    def test_rejects_dangling_and_cyclic_aliases(self):
        self.put("skill", "a", "name: a\ndescription: A\ndisable-model-invocation: true\nallowed-tools: Skill(b)")
        with self.assertRaises(ValueError):
            validate_catalogue(self.root)
        self.put("skill", "b", "name: b\ndescription: B\ndisable-model-invocation: true\nallowed-tools: Skill(a)")
        with self.assertRaises(ValueError):
            validate_catalogue(self.root)

    def test_rejects_invalid_frontmatter_and_unsafe_yaml(self):
        for fields in ("name: test\ndescription: []", "name: test\ndescription: !!python/object/apply:os.system ['echo unsafe']"):
            with self.subTest(fields=fields):
                self.put("skill", "test", fields)
                with self.assertRaises(ValueError):
                    validate_catalogue(self.root)

    def test_cli_reports_errors_and_never_emits_partial_success(self):
        self.put("skill", "test", "name: wrong\ndescription: text")
        result = subprocess.run([sys.executable, "-m", "studio_x.metadata",
                                 "--root", str(self.root)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("test", result.stderr)

    def test_full_upstream_inventory(self):
        root = Path(__file__).resolve().parents[1]
        if not (root / ".claude/agents").is_dir():
            self.skipTest("upstream checkout not available")
        result = validate_catalogue(root)
        entries = {entry["id"]: entry for entry in result["entries"]}
        self.assertGreaterEqual(sum(e["kind"] == "agent" for e in entries.values()), 49)
        self.assertGreaterEqual(sum(e["kind"] == "skill" for e in entries.values()), 78)
        self.assertEqual(entries["skill:settings"]["alias_of"], "skill:project-settings")
        self.assertTrue(all(e["execution_status"] == "not_authorized" for e in entries.values()))


if __name__ == "__main__":
    unittest.main()
