"""Offline checks for live fixture construction, not an engine run."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from studio_x.godot_factory import game_manifest
from studio_x.survival_observer import SURVIVAL_HARNESS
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
            image_id = "sha256:" + "a" * 64

            def observe_survival(self, request, output, *, seed):
                # Deliberately wrong for the two negative cases.
                record = {"status": "trace_matches", "gameplay_verified": False,
                          "publication_authorized": False, "container_removed": True,
                          "requested_seed": seed, "seed": seed,
                          "failed_checks": [], "process_status": "succeeded", "exit_code": 0,
                          "manifest_sha256": hashlib.sha256((Path(request["prior_outputs"]["vertical_slice"]) / "manifest.json").read_bytes()).hexdigest(),
                          "harness_sha256": hashlib.sha256(SURVIVAL_HARNESS.encode("utf-8")).hexdigest(),
                          "image_id": self.image_id}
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


    def test_exact_failure_and_observation_identity_are_required(self):
        class FixtureObserver:
            image_id = "sha256:" + "a" * 64

            def __init__(self, change):
                self.change = change

            def observe_survival(self, request, output, *, seed):
                candidate = Path(request["prior_outputs"]["vertical_slice"])
                case = candidate.name.removesuffix("-candidate")
                status, detail = CASES[case]
                record = {
                    "status": status, "gameplay_verified": False,
                    "publication_authorized": False, "container_removed": True,
                    "requested_seed": seed, "process_status": "succeeded", "exit_code": 0,
                    "manifest_sha256": hashlib.sha256((candidate / "manifest.json").read_bytes()).hexdigest(),
                    "harness_sha256": hashlib.sha256(SURVIVAL_HARNESS.encode("utf-8")).hexdigest(),
                    "image_id": self.image_id,
                }
                if case == "missing_action":
                    record["reason"] = detail
                else:
                    record["seed"] = seed
                    record["failed_checks"] = [detail] if detail else []
                if case == "movement_disabled":
                    record.update(self.change)
                (output / "gameplay-observation.json").write_text(json.dumps(record))
                return {"status": status}

        cases = (
            ({}, []),
            ({"failed_checks": ["movement", "combat"]}, ["movement_disabled"]),
            ({"manifest_sha256": "0" * 64}, ["movement_disabled"]),
            ({"harness_sha256": "0" * 64}, ["movement_disabled"]),
            ({"image_id": "sha256:" + "b" * 64}, ["movement_disabled"]),
            ({"seed": 41}, ["movement_disabled"]),
            ({"requested_seed": True}, ["movement_disabled"]),
            ({"process_status": "failed"}, ["movement_disabled"]),
            ({"exit_code": 1}, ["movement_disabled"]),
        )
        with tempfile.TemporaryDirectory() as tmp:
            for index, (change, expected) in enumerate(cases):
                with self.subTest(change=change):
                    self.assertEqual(run_cases(FixtureObserver(change), Path(tmp) / str(index)), expected)
