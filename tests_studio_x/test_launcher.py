import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from studio_x.workspaces import WorkspaceStore


class LauncherTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.root = self.directory / "private workspace"
        self.repo = Path(__file__).resolve().parents[1]
        self.bin = self.directory / "bin"
        self.bin.mkdir()
        self.log = self.directory / "uv.log"
        fake_uv = self.bin / "uv"
        fake_uv.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$TEST_UV_LOG"\n')
        fake_uv.chmod(0o700)
        self.env = {**os.environ, "PATH": str(self.bin) + os.pathsep + os.environ["PATH"],
                    "STUDIO_ROOT": str(self.root), "TEST_UV_LOG": str(self.log)}

    def invoke(self, *args):
        return subprocess.run([str(self.repo / "studio"), *args], cwd=self.directory,
                              env=self.env, capture_output=True, text=True)

    def test_ui_routes_to_uv_from_any_directory(self):
        result = self.invoke("ui", "--port", "8766")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.log.read_text().splitlines(),
                         ["run", "--locked", "python", "-m", "studio_x.command_center",
                          "--root", str(self.root), "--port", "8766"])

    def test_create_preserves_arguments_and_workspace(self):
        result = self.invoke("create", "alpha", "--title", "Alpha Beta", "--engine", "godot")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.log.read_text().splitlines()[-6:],
                         ["create", "alpha", "--title", "Alpha Beta", "--engine", "godot"])

    def test_setup_test_and_help_are_simple(self):
        self.assertEqual(self.invoke("setup").returncode, 0)
        self.assertEqual(self.log.read_text().splitlines(), ["sync", "--locked"])
        self.assertEqual(self.invoke("test").returncode, 0)
        self.assertEqual(self.log.read_text().splitlines(),
                         ["run", "--locked", "python", "-m", "unittest", "discover", "-s", "tests_studio_x", "-v"])
        self.assertIn("./studio ui", self.invoke("help").stdout)
        self.assertNotEqual(self.invoke("unknown").returncode, 0)

    def test_start_and_resume_route_to_explicit_session_module(self):
        self.assertEqual(self.invoke("start", "alpha", "brainstorm", "--arguments", "city game").returncode, 0)
        self.assertEqual(self.log.read_text().splitlines()[-5:],
                         ["start", "alpha", "brainstorm", "--arguments", "city game"])
        self.assertEqual(self.invoke("launch", "alpha", "abc").returncode, 0)
        self.assertEqual(self.log.read_text().splitlines()[-3:], ["launch", "alpha", "abc"])
        self.assertEqual(self.invoke("resume", "alpha").returncode, 0)
        self.assertEqual(self.log.read_text().splitlines()[-2:], ["resume", "alpha"])
        self.assertEqual(self.invoke("resume", "alpha", "--handoff", "abc").returncode, 0)
        self.assertEqual(self.log.read_text().splitlines()[-4:], ["resume", "alpha", "--handoff", "abc"])


if __name__ == "__main__":
    unittest.main()
