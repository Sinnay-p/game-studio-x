"""G2b proposal seam: a bounded fake provider, never a paid call."""
import json
from pathlib import Path
import unittest
from unittest.mock import Mock

from studio_x.creative_contract import session_status
from studio_x.creative_director import start_creative_session, propose
from studio_x.specialists import CreativeProfiles


INPUTS = {"idea": "Defend a lighthouse", "references": [], "configuration": {"engine": "godot"}}
DRAFT = {"options": [
    {"id": "tide", "title": "Tidewatch", "concept": "Survive a rising tide",
     "tradeoffs": "Simple waves, limited enemy variety"},
    {"id": "light", "title": "Lightkeeper", "concept": "Aim the light to repel enemies",
     "tradeoffs": "Novel targeting, more animation work"}],
    "recommended": "light", "rationale": "Distinctive aiming mechanic to prototype"}


class CreativeProposalTests(unittest.TestCase):
    def planner(self):
        profiles = CreativeProfiles(Path(__file__).resolve().parents[1])
        planner = Mock()
        planner.specialists = profiles
        planner.budget = 1.0
        _, profile = profiles.context("creative_proposal")
        planner.complete.return_value = (json.dumps(DRAFT), {
            "stage": "creative_proposal", "process_status": "succeeded", "exit_code": 0,
            "specialist": profile, "estimated_cost_usd": 0.02})
        return planner

    def test_proposal_uses_one_director_call_and_retains_bound_evidence(self):
        state = start_creative_session(INPUTS)
        planner = self.planner()
        result = propose(state, INPUTS, planner, authorized=True)
        status = session_status(result["state"])
        self.assertEqual(status["phase"], "review_required")
        self.assertEqual(status["option_ids"], ["tide", "light"])
        self.assertEqual(status["recommended"], "light")
        self.assertEqual(session_status(state)["phase"], "proposal_required")
        self.assertEqual(result["draft"], DRAFT)
        self.assertEqual(result["receipt"]["draft_sha256"], status["draft_sha256"])
        self.assertEqual(result["receipt"]["session_sha256"], state["session_sha256"])
        self.assertEqual(result["receipt"]["provider"]["specialist"]["role"], "creative-director")
        self.assertEqual(len(result["receipt"]["task_sha256"]), 64)
        self.assertFalse(result["receipt"]["production_authorized"])
        planner.complete.assert_called_once()
        self.assertEqual(planner.complete.call_args.args[0], "creative_proposal")

    def test_no_call_without_permission_or_matching_input_snapshot(self):
        state = start_creative_session(INPUTS)
        planner = self.planner()
        for inputs, authorized in ((INPUTS, False), (INPUTS, 1),
                                  ({**INPUTS, "idea": "Different idea"}, True)):
            with self.assertRaises(ValueError):
                propose(state, inputs, planner, authorized=authorized)
        planner.complete.assert_not_called()

    def test_rejects_bad_output_and_wrong_role_without_transition(self):
        state = start_creative_session(INPUTS)
        for text, wrong_role in ((None, False), ("not JSON", False),
                                 (json.dumps({**DRAFT, "recommended": "unknown"}), False),
                                 (json.dumps(DRAFT), True)):
            planner = self.planner()
            _, receipt = planner.complete.return_value
            if wrong_role:
                receipt = {**receipt, "specialist": {"role": "producer"}}
            planner.complete.return_value = (text, receipt)
            with self.assertRaises(ValueError):
                propose(state, INPUTS, planner, authorized=True)
            self.assertEqual(session_status(state)["phase"], "proposal_required")
            planner.complete.assert_called_once()
