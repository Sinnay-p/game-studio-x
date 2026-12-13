"""G2b proposal seam: a bounded fake provider, never a paid call."""
import json
from pathlib import Path
import unittest
from unittest.mock import Mock

from studio_x.creative_contract import advance, session_status
from studio_x.creative_director import start_creative_session, propose, review, revise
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


class CreativeReviewTests(unittest.TestCase):
    def setUp(self):
        self.planner = CreativeProposalTests().planner()
        self.proposal = propose(start_creative_session(INPUTS), INPUTS,
                                self.planner, authorized=True)
        self.planner.complete.reset_mock()

    def response(self, stage, payload):
        _, profile = self.planner.specialists.context(stage)
        self.planner.complete.return_value = (json.dumps(payload), {
            "stage": stage, "specialist": profile, "process_status": "succeeded",
            "exit_code": 0, "estimated_cost_usd": 0.02})

    def test_one_consolidated_review_requires_human_decision(self):
        self.response("creative_review", {"findings": []})
        result = review(self.proposal["state"], INPUTS, DRAFT,
                        self.planner, authorized=True)
        self.planner.complete.assert_called_once()
        prompt = self.planner.complete.call_args.args[1].lower()
        for perspective in ("creative", "technical", "art", "production"):
            self.assertIn(perspective, prompt)
        status = session_status(result["state"])
        self.assertEqual(status["phase"], "awaiting_decision")
        self.assertEqual(result["receipt"]["draft_sha256"], status["draft_sha256"])
        self.assertFalse(result["receipt"]["production_authorized"])
        self.assertEqual(result["receipt"]["review_mode"], "consolidated")
        self.assertEqual(session_status(advance(result["state"], {
            "type": "approve", "draft_sha256": status["draft_sha256"],
            "option_id": "light"}))["phase"], "approved")

    def test_blocking_review_revision_and_fresh_review(self):
        self.response("creative_review", {"findings": [
            {"id": "scope", "blocking": True, "evidence": "Reduce animation scope"}]})
        result = review(self.proposal["state"], INPUTS, DRAFT,
                        self.planner, authorized=True)
        status = session_status(result["state"])
        self.assertEqual(status["phase"], "revision_required")
        self.planner.complete.reset_mock()
        updated = {**DRAFT, "rationale": "Prototype with one animation"}
        self.response("creative_revision", updated)
        revised = revise(result["state"], INPUTS, DRAFT, self.planner,
                         authorized=True)
        self.planner.complete.assert_called_once()
        self.assertIn("Reduce animation scope", self.planner.complete.call_args.args[1])
        new_status = session_status(revised["state"])
        self.assertEqual(new_status["phase"], "review_required")
        self.assertNotEqual(new_status["draft_sha256"], status["draft_sha256"])
        self.response("creative_review", {"findings": [
            {"id": "scope", "blocking": True, "evidence": "Still too much"}]})
        exhausted = review(revised["state"], INPUTS, updated, self.planner,
                           authorized=True)
        self.assertEqual(session_status(exhausted["state"])["phase"], "round_limit_reached")
        self.planner.complete.reset_mock()
        with self.assertRaises(ValueError):
            revise(exhausted["state"], INPUTS, updated, self.planner, authorized=True)
        self.planner.complete.assert_not_called()

    def test_review_rejects_stale_draft_and_missing_permission_before_call(self):
        state = self.proposal["state"]
        for draft, authorized in (({**DRAFT, "rationale": "Different"}, True),
                                  (DRAFT, False)):
            with self.assertRaises(ValueError):
                review(state, INPUTS, draft, self.planner, authorized=authorized)
        self.planner.complete.assert_not_called()

    def test_malformed_findings_do_not_advance(self):
        self.response("creative_review", {"findings": [
            {"id": "scope", "blocking": "false", "evidence": "Invalid"}]})
        with self.assertRaises(ValueError):
            review(self.proposal["state"], INPUTS, DRAFT, self.planner, authorized=True)
        self.assertEqual(session_status(self.proposal["state"])["phase"], "review_required")


    def test_large_utf8_draft_remains_reviewable_and_revisable(self):
        original = {**DRAFT, "rationale": "\u03b1" * 5000}
        _, profile = self.planner.specialists.context("creative_proposal")
        self.planner.complete.return_value = (json.dumps(original, ensure_ascii=False), {
            "stage": "creative_proposal", "specialist": profile,
            "process_status": "succeeded", "exit_code": 0, "estimated_cost_usd": 0.02})
        proposed = propose(start_creative_session(INPUTS), INPUTS,
                           self.planner, authorized=True)
        self.response("creative_review", {"findings": [
            {"id": "scope", "blocking": True, "evidence": "Shorten rationale"}]})
        reviewed = review(proposed["state"], INPUTS, proposed["draft"],
                          self.planner, authorized=True)
        self.assertEqual(session_status(reviewed["state"])["phase"], "revision_required")
        self.response("creative_revision", DRAFT)
        revised = revise(reviewed["state"], INPUTS, proposed["draft"],
                         self.planner, authorized=True)
        self.assertEqual(session_status(revised["state"])["phase"], "review_required")


    def test_invalid_unicode_finding_is_rejected_before_advancing(self):
        self.response("creative_review", {"findings": [
            {"id": "scope", "blocking": True, "evidence": "\ud800"}]})
        with self.assertRaises(ValueError):
            review(self.proposal["state"], INPUTS, DRAFT,
                   self.planner, authorized=True)
        self.assertEqual(session_status(self.proposal["state"])["phase"], "review_required")

    def test_oversized_snapshot_is_rejected_before_any_provider_call(self):
        self.planner.complete.reset_mock()
        with self.assertRaises(ValueError):
            start_creative_session({**INPUTS, "idea": "x" * 63000})
        self.planner.complete.assert_not_called()

    def test_large_accepted_components_fit_combined_revision_prompt(self):
        snapshot = {**INPUTS, "idea": "x" * 30000}
        draft = {**DRAFT, "rationale": "y" * 22500}
        findings = [{"id": "scope", "blocking": True, "evidence": "z" * 22500}]
        self.response("creative_proposal", draft)
        proposed = propose(start_creative_session(snapshot), snapshot,
                           self.planner, authorized=True)
        self.response("creative_review", {"findings": findings})
        reviewed = review(proposed["state"], snapshot, draft,
                          self.planner, authorized=True)
        self.response("creative_revision", DRAFT)
        revised = revise(reviewed["state"], snapshot, draft, self.planner,
                         authorized=True)
        stage, prompt = self.planner.complete.call_args.args
        self.assertEqual(stage, "creative_revision")
        # Reserve the maximum specialist guidance and framing overhead.
        self.assertLessEqual(len(prompt.encode("utf-8")) + 17000, 100000)
        self.assertEqual(session_status(revised["state"])["phase"], "review_required")
