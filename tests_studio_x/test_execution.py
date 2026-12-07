import tempfile
import unittest
from pathlib import Path

from studio_x.workspaces import WorkspaceStore
from studio_x.execution import ExecutionStore, ExecutionPolicy, FixtureProvider


class ExecutionTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "private"
        self.workspaces = WorkspaceStore(self.root)
        self.workspaces.create_project("alpha", "Alpha", "godot")
        self.workspaces.create_project("beta", "Beta", "web")
        self.run = self.workspaces.create_run("alpha", "prototype")
        self.store = ExecutionStore(self.workspaces)

    def test_fixture_receipt_is_persistent_and_never_claims_real_execution(self):
        policy = ExecutionPolicy(timeout_seconds=2, max_output_bytes=100)
        request = self.store.plan("alpha", self.run["id"], "make a brief", policy)
        receipt = self.store.execute_fixture("alpha", self.run["id"], request["id"],
                                             FixtureProvider("brief ready"))
        self.assertEqual(receipt["status"], "fixture_succeeded")
        self.assertEqual(receipt["output"], "brief ready")
        self.assertEqual(receipt["request_sha256"], request["sha256"])
        self.assertEqual(receipt["external_spend"], 0)
        reopened = ExecutionStore(WorkspaceStore(self.root))
        self.assertEqual(reopened.get_receipt("alpha", self.run["id"], request["id"]), receipt)
        with self.assertRaises(FileNotFoundError):
            reopened.get_receipt("beta", self.run["id"], request["id"])
        with self.assertRaises(FileExistsError):
            reopened.execute_fixture("alpha", self.run["id"], request["id"], FixtureProvider("again"))

    def test_output_budget_fails_without_retaining_oversized_output(self):
        request = self.store.plan("alpha", self.run["id"], "brief",
                                  ExecutionPolicy(max_output_bytes=4))
        receipt = self.store.execute_fixture("alpha", self.run["id"], request["id"],
                                             FixtureProvider("12345"))
        self.assertEqual(receipt["status"], "fixture_failed")
        self.assertEqual(receipt["reason"], "output_limit")
        self.assertNotIn("output", receipt)

    def test_policy_rejects_invalid_or_unbounded_values(self):
        for kwargs in ({"timeout_seconds": 0}, {"timeout_seconds": 301},
                       {"max_output_bytes": 0}, {"max_output_bytes": 1000001},
                       {"timeout_seconds": True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                ExecutionPolicy(**kwargs)

    def test_interrupted_claim_is_not_automatically_replayed(self):
        request = self.store.plan("alpha", self.run["id"], "brief", ExecutionPolicy())
        self.store.claim("alpha", self.run["id"], request["id"])
        reopened = ExecutionStore(WorkspaceStore(self.root))
        self.assertEqual(reopened.inspect("alpha", self.run["id"], request["id"])["state"],
                         "claimed_without_receipt")
        with self.assertRaises(FileExistsError):
            reopened.execute_fixture("alpha", self.run["id"], request["id"], FixtureProvider("again"))

    def test_modified_request_is_rejected(self):
        request = self.store.plan("alpha", self.run["id"], "brief", ExecutionPolicy())
        path = (self.root / "projects/alpha/runs" / (self.run["id"] + ".execution")
                / request["id"] / "request.json")
        path.write_text(path.read_text().replace('"brief"', '"modified"'))
        with self.assertRaises(ValueError):
            self.store.execute_fixture("alpha", self.run["id"], request["id"], FixtureProvider("x"))


if __name__ == "__main__":
    unittest.main()
