import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studio_x.claude_factory import ClaudePlanner
from studio_x.process_runtime import ProcessResult


class ClaudePlannerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / "output"
        self.output.mkdir()
        self.request = {"plan": {"idea": "Survive waves", "assets": []},
                        "prior_outputs": {}, "task": "Design"}
        self.planner = ClaudePlanner(Path("/bin/sh"), "fake-key", 1.0)

    def test_design_receipt_and_restricted_command(self):
        response = {"type": "result", "subtype": "success", "is_error": False,
                    "total_cost_usd": 0.02, "result": "# Game brief"}
        with patch("studio_x.claude_factory.run_trusted_process",
                   return_value=ProcessResult("succeeded", 0, json.dumps(response).encode(), b"", 50, 0.1)) as run:
            result = self.planner("design", self.request, self.output)
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual((self.output / "game-brief.md").read_text(), "# Game brief\n")
        argv = run.call_args.args[0]
        self.assertIn("--bare", argv)
        self.assertEqual(argv[argv.index("--tools") + 1], "")
        self.assertIn("--strict-mcp-config", argv)
        self.assertIn("--max-budget-usd", argv)
        self.assertNotIn("fake-key", argv)
        self.assertNotIn("fake-key", (self.output / "provider.json").read_text())
        self.assertEqual(run.call_args.kwargs["anthropic_api_key"], "fake-key")

    def test_model_error_and_over_budget_fail_closed(self):
        for response in (
            {"type": "result", "subtype": "error_max_turns", "is_error": True, "total_cost_usd": 0.2},
            {"type": "result", "subtype": "success", "is_error": False, "total_cost_usd": 1.1, "result": "text"},
            {"type": "result", "subtype": "success", "is_error": False, "result": "text"},
        ):
            with self.subTest(response=response), tempfile.TemporaryDirectory() as folder:
                with patch("studio_x.claude_factory.run_trusted_process",
                           return_value=ProcessResult("succeeded", 0, json.dumps(response).encode(), b"", 50, 0.1)):
                    result = self.planner("design", self.request, Path(folder))
                self.assertEqual(result["status"], "failed")
                self.assertFalse((Path(folder) / "game-brief.md").exists())

    def test_unsupported_stage_never_calls_model(self):
        with patch("studio_x.claude_factory.run_trusted_process") as run:
            with self.assertRaises(ValueError):
                self.planner("vertical_slice", self.request, self.output)
            run.assert_not_called()

    def test_asset_plan_consumes_previous_design(self):
        design = self.root / "design"
        design.mkdir()
        (design / "game-brief.md").write_text("Approved direction")
        self.request["prior_outputs"]["design"] = str(design)
        self.request["plan"]["assets"] = [{"path": "hero.png", "rights": "unverified"}]
        response = {"type": "result", "subtype": "success", "is_error": False,
                    "total_cost_usd": 0.02, "result": "# Asset plan"}
        with patch("studio_x.claude_factory.run_trusted_process",
                   return_value=ProcessResult("succeeded", 0, json.dumps(response).encode(), b"", 50, 0.1)) as run:
            result = self.planner("asset_plan", self.request, self.output)
        self.assertEqual(result["status"], "succeeded")
        prompt = run.call_args.args[0][-1]
        self.assertIn("Approved direction", prompt)
        self.assertIn("hero.png", prompt)
        self.assertTrue((self.output / "asset-plan.md").exists())

    def test_planning_stops_at_vertical_slice_and_reopens(self):
        from studio_x.autonomous import Factory
        from studio_x.claude_factory import prepare_planning
        from studio_x.workspaces import WorkspaceStore
        store = WorkspaceStore(self.root / "private")
        store.create_project("alpha", "Alpha", "godot")
        factory = Factory(store)
        plan = factory.plan("alpha", "Survive waves")
        calls = []
        def adapter(stage, request, output):
            calls.append(stage)
            (output / "evidence.md").write_text("fixture")
            return {"status": "succeeded", "artifacts": ["evidence.md"]}
        state = prepare_planning(factory, "alpha", plan["id"], adapter)
        self.assertEqual(state["next_stage"], "vertical_slice")
        self.assertEqual(calls, ["design", "asset_plan"])
        self.assertFalse(state["game_verified"])
        self.assertEqual(prepare_planning(Factory(store), "alpha", plan["id"], adapter), state)
        self.assertEqual(len(calls), 2)

    def test_explicit_credential_is_scoped_to_child(self):
        import os
        import sys
        from studio_x.execution import ExecutionPolicy
        from studio_x.process_runtime import run_trusted_process
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "ambient-key", "UNRELATED_TOKEN": "private"}):
            code = "import os; print(os.getenv('ANTHROPIC_API_KEY')); print(os.getenv('UNRELATED_TOKEN'))"
            argv = [sys.executable, "-I", "-c", code]
            plain = run_trusted_process(argv, self.root, ExecutionPolicy())
            scoped = run_trusted_process(argv, self.root, ExecutionPolicy(), anthropic_api_key="explicit-key")
        self.assertEqual(plain.stdout, b"None\nNone\n")
        self.assertEqual(scoped.stdout, b"explicit-key\nNone\n")
