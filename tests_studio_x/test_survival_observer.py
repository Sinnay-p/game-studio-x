import json
import unittest

from studio_x.process_runtime import ProcessResult
from studio_x.survival_observer import assess_observer_output, TRACE_PREFIX, COMPLETE
from test_gameplay_contract import sample_trace


def observed(trace=None, extra=b"", status="succeeded", code=0):
    trace = sample_trace() if trace is None else trace
    stdout = b"Godot Engine\n" + TRACE_PREFIX + json.dumps(trace).encode() + b"\n" + COMPLETE + b"\n" + extra
    return ProcessResult(status, code, stdout, b"", len(stdout), 0.1)


class SurvivalObserverTests(unittest.TestCase):
    def test_actual_process_envelope_is_required_but_not_certification(self):
        outcome = assess_observer_output(observed())
        self.assertEqual(outcome["status"], "trace_matches")
        self.assertEqual(outcome["evidence_kind"], "isolated_observer_output")
        self.assertFalse(outcome["gameplay_verified"])
        self.assertFalse(outcome["publication_authorized"])

    def test_missing_duplicate_or_error_output_fails_closed(self):
        for result in (
                observed(extra=b"SCRIPT ERROR: failure\n"),
                observed(extra=TRACE_PREFIX + b"{}\n"),
                observed(extra=COMPLETE + b"\n"),
                observed(status="timed_out", code=None),
                observed(code=1),
                ProcessResult("succeeded", 0, b"Godot Engine\n", b"", 12, 0.1)):
            with self.subTest(result=result):
                self.assertEqual(assess_observer_output(result)["status"], "observation_failed")

    def test_matching_process_does_not_hide_gameplay_mismatch(self):
        trace = sample_trace()
        trace["samples"][1]["x"] = 0
        outcome = assess_observer_output(observed(trace))
        self.assertEqual(outcome["status"], "trace_mismatch")
        self.assertIn("movement", outcome["failed_checks"])

    def test_invalid_trace_is_not_a_pass(self):
        trace = sample_trace()
        trace["samples"].pop()
        self.assertEqual(assess_observer_output(observed(trace))["status"], "observation_failed")
