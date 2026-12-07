import base64
import os
import tempfile
import unittest
from pathlib import Path

from studio_x.execution import ExecutionPolicy
from studio_x.runtime_receipts import DiagnosticRuntime
from studio_x.workspaces import WorkspaceStore


@unittest.skipUnless(os.name == "posix", "POSIX process runtime required")
class DiagnosticRuntimeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "private"
        self.store = WorkspaceStore(self.root)
        for game in ("alpha", "beta"):
            self.store.create_project(game, game, "godot")
        self.run = self.store.create_run("alpha", "runtime diagnostic")
        self.runtime = DiagnosticRuntime(self.store)

    def plan(self, policy=None):
        return self.runtime.plan("alpha", self.run["id"], policy or ExecutionPolicy())

    def test_real_diagnostic_is_durable_and_not_a_model_receipt(self):
        request = self.plan()
        receipt = self.runtime.execute("alpha", self.run["id"], request["id"])
        self.assertEqual(receipt["status"], "succeeded")
        self.assertEqual(receipt["mode"], "local_diagnostic")
        self.assertFalse(receipt["model_invoked"])
        self.assertEqual(base64.b64decode(receipt["stdout_b64"]), b"studio-x runtime ready\n")
        self.assertEqual(receipt["request_sha256"], request["sha256"])
        reopened = DiagnosticRuntime(WorkspaceStore(self.root))
        self.assertEqual(reopened.inspect("alpha", self.run["id"], request["id"])["receipt"], receipt)
        with self.assertRaises(FileExistsError):
            reopened.execute("alpha", self.run["id"], request["id"])
        with self.assertRaises(FileNotFoundError):
            reopened.inspect("beta", self.run["id"], request["id"])

    def test_persistent_cancellation_prevents_launch(self):
        request = self.plan()
        self.runtime.cancel("alpha", self.run["id"], request["id"])
        reopened = DiagnosticRuntime(WorkspaceStore(self.root))
        self.assertEqual(reopened.inspect("alpha", self.run["id"], request["id"])["state"], "cancel_requested")
        receipt = reopened.execute("alpha", self.run["id"], request["id"])
        self.assertEqual(receipt["status"], "cancelled")
        self.assertIsNone(receipt["exit_code"])
        self.assertEqual(receipt["stdout_b64"], "")

    def test_actual_output_limit_is_recorded(self):
        request = self.plan(ExecutionPolicy(max_output_bytes=4))
        receipt = self.runtime.execute("alpha", self.run["id"], request["id"])
        self.assertEqual(receipt["status"], "output_limit")
        self.assertEqual(receipt["stdout_b64"], "")
        self.assertGreater(receipt["observed_output_bytes"], 4)

    def test_tampered_request_fails_before_launch(self):
        request = self.plan()
        path = self.root / "projects/alpha/runs" / (self.run["id"] + ".diagnostics") / request["id"] / "request.json"
        path.write_text(path.read_text().replace("runtime ready", "modified"))
        # Mutate a field guaranteed to be present in the request.
        path.write_text(path.read_text().replace("local_diagnostic", "other"))
        with self.assertRaises(ValueError):
            self.runtime.execute("alpha", self.run["id"], request["id"])

    def test_tampered_receipt_is_not_reported_as_success(self):
        request = self.plan()
        self.runtime.execute("alpha", self.run["id"], request["id"])
        path = self.root / "projects/alpha/runs" / (self.run["id"] + ".diagnostics") / request["id"] / "receipt.json"
        path.write_text(path.read_text().replace('"succeeded"', '"failed"'))
        with self.assertRaises(ValueError):
            self.runtime.inspect("alpha", self.run["id"], request["id"])

    def test_interrupted_claim_is_not_replayed(self):
        request = self.plan()
        self.runtime.claim("alpha", self.run["id"], request["id"])
        self.assertEqual(self.runtime.inspect("alpha", self.run["id"], request["id"])["state"], "claimed_without_receipt")
        with self.assertRaises(FileExistsError):
            self.runtime.execute("alpha", self.run["id"], request["id"])


if __name__ == "__main__":
    unittest.main()
