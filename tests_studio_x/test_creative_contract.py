"""G2a creative decision contract: offline fixtures, no provider execution."""
import unittest

from studio_x.creative_contract import start_session, advance, session_status


A = "a" * 64
B = "b" * 64
C = "c" * 64
D = "d" * 64
E = "e" * 64


def session():
    return start_session(idea_sha256=A, references_sha256=B, configuration_sha256=C)


def proposed():
    return advance(session(), {"type": "proposal", "draft_sha256": D,
                               "option_ids": ["one", "two"], "recommended": "one"})


def reviewed(state, findings=()):
    return advance(state, {"type": "review", "draft_sha256": session_status(state)["draft_sha256"],
                           "receipt_sha256": E, "findings": list(findings)})


class CreativeContractTests(unittest.TestCase):
    def test_explicit_decision_is_bound_to_reviewed_draft_and_selected_option(self):
        state = reviewed(proposed())
        self.assertEqual(session_status(state)["phase"], "awaiting_decision")
        for draft, option in ((A, "one"), (D, "unknown")):
            with self.assertRaises(ValueError):
                advance(state, {"type": "approve", "draft_sha256": draft, "option_id": option})
        approved = advance(state, {"type": "approve", "draft_sha256": D, "option_id": "two"})
        self.assertEqual(session_status(approved)["phase"], "approved")
        self.assertEqual(session_status(approved)["selected_option"], "two")
        self.assertEqual(session_status(state)["phase"], "awaiting_decision")
        with self.assertRaises(ValueError):
            advance(approved, {"type": "stop"})

    def test_blocking_finding_requires_revision_and_fresh_review(self):
        state = reviewed(proposed(), [{"id": "scope", "blocking": True, "evidence": "Two weeks of art"}])
        self.assertEqual(session_status(state)["phase"], "revision_required")
        with self.assertRaises(ValueError):
            advance(state, {"type": "approve", "draft_sha256": D, "option_id": "one"})
        state = advance(state, {"type": "revision", "previous_draft_sha256": D,
                                "draft_sha256": A, "option_ids": ["one", "two"], "recommended": "two"})
        self.assertEqual(session_status(state)["phase"], "review_required")
        with self.assertRaises(ValueError):
            advance(state, {"type": "review", "draft_sha256": D, "receipt_sha256": E, "findings": []})
        state = reviewed(state)
        with self.assertRaises(ValueError):
            advance(state, {"type": "approve", "draft_sha256": D, "option_id": "one"})
        self.assertEqual(session_status(advance(state, {"type": "approve", "draft_sha256": A,
                                                        "option_id": "two"}))["phase"], "approved")

    def test_round_limit_stops_revision_but_allows_pivot_or_stop(self):
        finding = {"id": "risk", "blocking": True, "evidence": "Unproven mechanic"}
        state = reviewed(proposed(), [finding])
        state = advance(state, {"type": "revision", "previous_draft_sha256": D,
                                "draft_sha256": A, "option_ids": ["one", "two"], "recommended": "one"})
        state = reviewed(state, [finding])
        self.assertEqual(session_status(state)["phase"], "round_limit_reached")
        with self.assertRaises(ValueError):
            advance(state, {"type": "revision", "previous_draft_sha256": A, "draft_sha256": B,
                            "option_ids": ["one", "two"], "recommended": "one"})
        for action, expected in (("pivot", "pivoted"), ("stop", "stopped")):
            self.assertEqual(session_status(advance(state, {"type": action}))["phase"], expected)

    def test_malformed_or_mutated_history_cannot_be_approved(self):
        state = reviewed(proposed())
        state["events"][0]["draft_sha256"] = A
        with self.assertRaises(ValueError):
            session_status(state)
        with self.assertRaises(ValueError):
            advance(session(), {"type": "proposal", "draft_sha256": D,
                                "option_ids": ["one", "one"], "recommended": "one"})
        with self.assertRaises(ValueError):
            advance(proposed(), {"type": "review", "draft_sha256": D, "receipt_sha256": E,
                                 "findings": [{"id": "risk", "blocking": "false", "evidence": "risk"}]})

    def test_user_can_request_revision_after_nonblocking_review(self):
        state = reviewed(proposed())
        state = advance(state, {"type": "request_revision", "draft_sha256": D})
        self.assertEqual(session_status(state)["phase"], "revision_required")
        with self.assertRaises(ValueError):
            advance(state, {"type": "revision", "previous_draft_sha256": D,
                            "draft_sha256": D, "option_ids": ["one", "two"], "recommended": "one"})

    def test_inputs_and_returned_status_are_detached_and_digest_is_deterministic(self):
        event = {"type": "proposal", "draft_sha256": D,
                 "option_ids": ["one", "two"], "recommended": "one"}
        state = advance(session(), event)
        self.assertEqual(state, advance(session(), event))
        event["option_ids"].append("three")
        status = session_status(state)
        status["option_ids"].append("four")
        self.assertEqual(session_status(state)["option_ids"], ["one", "two"])
        state["inputs"]["idea_sha256"] = B
        with self.assertRaises(ValueError):
            session_status(state)

    def test_review_requires_evidence_and_unique_finding_ids(self):
        finding = {"id": "risk", "blocking": False, "evidence": "Known limitation"}
        for findings in ([finding, finding], [{**finding, "evidence": " "}]):
            with self.assertRaises(ValueError):
                reviewed(proposed(), findings)
        self.assertEqual(session_status(reviewed(proposed(), [finding]))["phase"],
                         "awaiting_decision")
