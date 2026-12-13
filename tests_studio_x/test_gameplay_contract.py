import copy
import unittest

from studio_x.gameplay_contract import assess_survival_trace


def sample_trace():
    # Synthetic observations only, not evidence that a real Godot game ran.
    return {"schema_version": 1, "scenario": "survival_v1", "seed": 42,
            "samples": [
                {"phase": "initial", "tick": 0, "x": 0, "hp": 100, "wave": 1, "kills": 0, "state": "playing"},
                {"phase": "movement", "tick": 30, "x": 20, "hp": 100, "wave": 1, "kills": 0, "state": "playing"},
                {"phase": "combat", "tick": 60, "x": 20, "hp": 100, "wave": 1, "kills": 1, "state": "playing"},
                {"phase": "progression", "tick": 120, "x": 20, "hp": 100, "wave": 2, "kills": 2, "state": "playing"},
                {"phase": "damage", "tick": 180, "x": 20, "hp": 60, "wave": 2, "kills": 2, "state": "playing"},
                {"phase": "defeat", "tick": 240, "x": 20, "hp": 0, "wave": 2, "kills": 2, "state": "defeated"},
                {"phase": "restart", "tick": 270, "x": 0, "hp": 100, "wave": 1, "kills": 0, "state": "playing"},
            ]}


class GameplayContractTests(unittest.TestCase):
    def test_complete_trace_matches_all_six_checks_without_certification(self):
        result = assess_survival_trace(sample_trace())
        self.assertEqual(result["status"], "trace_matches")
        self.assertEqual(result["failed_checks"], [])
        self.assertFalse(result["gameplay_verified"])
        self.assertEqual(result["seed"], 42)

    def test_no_motion_no_damage_or_no_restart_fails(self):
        for index, field, value, check in (
                (1, "x", 0, "movement"), (2, "kills", 0, "combat"),
                (3, "wave", 1, "progression"), (4, "hp", 100, "damage"),
                (5, "state", "playing", "defeat"), (6, "kills", 2, "restart")):
            with self.subTest(check=check):
                trace = sample_trace()
                trace["samples"][index][field] = value
                result = assess_survival_trace(trace)
                self.assertEqual(result["status"], "trace_mismatch")
                self.assertIn(check, result["failed_checks"])

    def test_missing_duplicate_unordered_and_forged_fields_rejected(self):
        mutations = [
            lambda t: t["samples"].pop(),
            lambda t: t["samples"][2].update(phase="movement"),
            lambda t: t["samples"][2].update(tick=30),
            lambda t: t["samples"][1].update(x=float("nan")),
            lambda t: t["samples"][1].update(hp=True),
            lambda t: t.update(gameplay_verified=True),
            lambda t: t.update(seed=2**64),
        ]
        for mutate in mutations:
            trace = copy.deepcopy(sample_trace())
            mutate(trace)
            with self.assertRaises(ValueError):
                assess_survival_trace(trace)
