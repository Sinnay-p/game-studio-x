import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from studio_x.workspaces import WorkspaceStore


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "private-studio"
        self.store = WorkspaceStore(self.root)

    def test_two_games_reopen_with_separate_runs_and_artifacts(self):
        self.store.create_project("alpha", "Alpha", "godot")
        self.store.create_project("beta", "Beta", "web")
        run = self.store.create_run("alpha", "prototype")
        (self.root / "projects/alpha/artifacts/preview.txt").write_text("alpha")
        reopened = WorkspaceStore(self.root)
        self.assertEqual([p["id"] for p in reopened.list_projects()], ["alpha", "beta"])
        self.assertEqual(reopened.get_project("beta")["engine"], "web")
        self.assertEqual(reopened.get_run("alpha", run["id"]), run)
        self.assertEqual(run["status"], "planned")
        self.assertEqual(reopened.list_runs("beta"), [])
        with self.assertRaises(FileNotFoundError):
            reopened.get_run("beta", run["id"])
        self.assertFalse((self.root / "projects/beta/artifacts/preview.txt").exists())

    def test_invalid_project_ids_engine_and_duplicates_never_overwrite(self):
        for bad in ("../escape", "/tmp/escape", ".", "a/b", "A", "con", "aux", "a\\b"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.store.create_project(bad, "Unsafe", "godot")
        with self.assertRaises(ValueError):
            self.store.create_project("alpha", "Alpha", "unknown")
        self.store.create_project("alpha", "Alpha", "godot")
        with self.assertRaises(FileExistsError):
            self.store.create_project("alpha", "Overwrite", "web")
        self.assertEqual(self.store.get_project("alpha")["title"], "Alpha")
        self.assertFalse((self.root / "escape").exists())

    def test_repository_root_is_rejected(self):
        repo = Path(self.temp.name) / "checkout"
        repo.mkdir()
        (repo / ".git").write_text("gitdir: elsewhere")
        with self.assertRaises(ValueError):
            WorkspaceStore(repo / "private")
        self.assertFalse((repo / "private").exists())

    def test_symlinked_project_and_runs_are_rejected(self):
        self.store.create_project("alpha", "Alpha", "godot")
        self.store.create_project("beta", "Beta", "web")
        projects = self.root / "projects"
        try:
            (projects / "alias").symlink_to(projects / "alpha", target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        with self.assertRaises(ValueError):
            self.store.get_project("alias")
        (projects / "beta/runs").rmdir()
        (projects / "beta/runs").symlink_to(projects / "alpha/runs", target_is_directory=True)
        with self.assertRaises(ValueError):
            self.store.create_run("beta", "prototype")
        self.assertEqual(self.store.list_runs("alpha"), [])

    def test_corrupt_or_misbound_manifest_fails_closed(self):
        self.store.create_project("alpha", "Alpha", "godot")
        path = self.root / "projects/alpha/project.json"
        value = json.loads(path.read_text())
        value["id"] = "beta"
        path.write_text(json.dumps(value))
        with self.assertRaises(ValueError):
            self.store.get_project("alpha")

    def test_cli_round_trip_and_read_only_missing_root(self):
        def cli(*args):
            return subprocess.run([sys.executable, "-m", "studio_x.workspaces",
                                   "--root", str(self.root), *args],
                                  capture_output=True, text=True)
        missing = cli("list")
        self.assertEqual(missing.returncode, 0, missing.stderr)
        self.assertEqual(json.loads(missing.stdout), [])
        self.assertFalse(self.root.exists())
        created = cli("create", "alpha", "--title", "Alpha", "--engine", "godot")
        self.assertEqual(created.returncode, 0, created.stderr)
        self.assertEqual(json.loads(cli("show", "alpha").stdout)["id"], "alpha")
        run = cli("run-create", "alpha", "prototype")
        self.assertEqual(run.returncode, 0, run.stderr)
        run_id = json.loads(run.stdout)["id"]
        self.assertEqual(json.loads(cli("run-show", "alpha", run_id).stdout)["status"], "planned")
        self.assertEqual(cli("show", "../escape").returncode, 2)


if __name__ == "__main__":
    unittest.main()
