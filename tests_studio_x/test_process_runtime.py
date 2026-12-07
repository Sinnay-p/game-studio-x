import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from studio_x.execution import ExecutionPolicy
from studio_x.process_runtime import run_trusted_process


@unittest.skipUnless(os.name == "posix", "POSIX process groups required")
class ProcessRuntimeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def run_code(self, code, policy=None, cancel=None):
        return run_trusted_process([sys.executable, "-I", "-c", code],
                                   self.root, policy or ExecutionPolicy(), cancel=cancel)

    def test_real_process_reports_exit_and_separate_streams(self):
        result = self.run_code("import sys; print('ready'); print('diagnostic', file=sys.stderr)")
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.stdout, b"ready\n")
        self.assertEqual(result.stderr, b"diagnostic\n")
        failed = self.run_code("raise SystemExit(7)")
        self.assertEqual((failed.status, failed.exit_code), ("failed", 7))

    def test_environment_is_not_inherited_and_home_is_disposable(self):
        with patch.dict(os.environ, {"STUDIO_SECRET_SENTINEL": "never pass this"}):
            result = self.run_code("import os; print(os.getenv('STUDIO_SECRET_SENTINEL')); print(os.environ['HOME'])")
        lines = result.stdout.decode().splitlines()
        self.assertEqual(lines[0], "None")
        self.assertFalse(Path(lines[1]).exists())
        self.assertNotEqual(lines[1], str(Path.home()))

    def test_timeout_terminates_process_within_bound(self):
        start = time.monotonic()
        result = self.run_code("import time; time.sleep(30)", ExecutionPolicy(timeout_seconds=1))
        self.assertEqual(result.status, "timed_out")
        self.assertLess(time.monotonic() - start, 5)
        self.assertLess(result.exit_code, 0)

    def test_combined_output_limit_is_enforced(self):
        result = self.run_code("import os; os.write(1,b'a'*80); os.write(2,b'b'*80)",
                               ExecutionPolicy(max_output_bytes=100))
        self.assertEqual(result.status, "output_limit")
        self.assertEqual(result.stdout, b"")
        self.assertEqual(result.stderr, b"")
        self.assertGreater(result.observed_output_bytes, 100)

    def test_cancellation_prevents_launch_or_stops_running_process(self):
        event = threading.Event()
        event.set()
        result = self.run_code("raise RuntimeError('must not launch')", cancel=event)
        self.assertEqual(result.status, "cancelled")
        self.assertIsNone(result.exit_code)
        event.clear()
        timer = threading.Timer(0.2, event.set)
        timer.start()
        self.addCleanup(timer.cancel)
        result = self.run_code("import time; time.sleep(30)", cancel=event)
        self.assertEqual(result.status, "cancelled")
        self.assertLess(result.exit_code, 0)

    def test_timeout_cleans_up_descendant_that_keeps_pipe_open(self):
        code = ("import subprocess,sys; "
                "subprocess.Popen([sys.executable,'-I','-c','import time; time.sleep(30)'])")
        start = time.monotonic()
        result = self.run_code(code, ExecutionPolicy(timeout_seconds=1))
        self.assertEqual(result.status, "timed_out")
        self.assertLess(time.monotonic() - start, 5)

    def test_requires_explicit_executable_and_real_working_directory(self):
        with self.assertRaises(ValueError):
            run_trusted_process(["python", "-V"], self.root, ExecutionPolicy())
        with self.assertRaises((ValueError, FileNotFoundError)):
            run_trusted_process([sys.executable, "-V"], self.root / "missing", ExecutionPolicy())


if __name__ == "__main__":
    unittest.main()
