"""Offline checks for live fixture construction, not an engine run."""
import json
from pathlib import Path
import tempfile
import unittest

from studio_x.godot_factory import game_manifest
from tests_live_studio_x.survival_fixture import CASES, run_cases, write_fixture


class SurvivalFixtureTests(unittest.TestCase):
    def test_each_fixture_is_manifest_bound_and_differentiated(self):
        with tempfile.TemporaryDirectory() as tmp:
            for case in CASES:
                with self.subTest(case=case):
                    root = Path(tmp) / case
                    request = write_fixture(root, case)
                    _, game, names = game_manifest(request)
                    self.assertEqual(set(names), {"project.godot", "main.tscn", "main.gd", "player.gd"})
                    self.assertEqual("MOVEMENT_ENABLED = false" in (game / "main.gd").read_text(),
                                     case == "movement_disabled")
                    self.assertEqual("move_right=" in (game / "project.godot").read_text(),
                                     case != "missing_action")
                    self.assertNotIn("STUDIO_X_SURVIVAL_TRACE", (game / "main.gd").read_text())
                    with self.assertRaises(FileExistsError):
                        write_fixture(root, case)

    def test_mismatching_evidence_is_reported_and_retained(self):
        class FakeObserver:
            def observe_survival(self, request, output, *, seed):
                # Deliberately wrong for the two negative cases.
                record = {"status": "trace_matches", "gameplay_verified": False,
                          "publication_authorized": False, "container_removed": True,
                          "requested_seed": seed}
                (output / "gameplay-observation.json").write_text(json.dumps(record))
                return {"status": "trace_matches"}
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "evidence"
            self.assertEqual(run_cases(FakeObserver(), output),
                             ["movement_disabled", "missing_action"])
            for case in CASES:
                self.assertTrue((output / case / "gameplay-observation.json").exists())
            with self.assertRaises(FileExistsError):
                run_cases(FakeObserver(), output)
