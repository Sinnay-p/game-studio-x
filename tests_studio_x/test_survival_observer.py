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

    def test_seed_duplicate_fields_and_instrumentation_are_distinct(self):
        from studio_x.survival_observer import UNSUPPORTED_PREFIX
        self.assertEqual(assess_observer_output(observed(), expected_seed=43)["reason"],
                         "seed_mismatch")
        raw = observed()
        duplicate = raw.stdout.replace(b'"seed": 42', b'"seed": 42, "seed": 42')
        self.assertEqual(assess_observer_output(
            ProcessResult("succeeded", 0, duplicate, b"", len(duplicate), 0.1))["status"],
            "observation_failed")
        unsupported = b"Godot Engine\n" + UNSUPPORTED_PREFIX + b"missing_actions\n" + COMPLETE + b"\n"
        self.assertEqual(assess_observer_output(
            ProcessResult("succeeded", 0, unsupported, b"", len(unsupported), 0.1))["status"],
            "instrumentation_missing")

    def test_observer_uses_offline_runner_and_binds_candidate_and_seed(self):
        import hashlib
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from studio_x.godot_factory import GodotQA, SURVIVAL_SMOKE
        from studio_x.workspaces import _publish

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate = root / "candidate"
            game = candidate / "game"
            game.mkdir(parents=True)
            entries = []
            for name, content in (("project.godot", b"fixture"), ("main.tscn", b"fixture scene")):
                (game / name).write_bytes(content)
                entries.append({"path": name, "bytes": len(content),
                                "sha256": hashlib.sha256(content).hexdigest()})
            _publish(candidate / "manifest.json", {"schema_version": 1, "files": entries})
            output = root / "out"
            output.mkdir()
            request = {"prior_outputs": {"vertical_slice": str(candidate)}}
            qa = GodotQA("sha256:" + "a" * 64)
            calls = []

            def docker(args, cwd, policy=None):
                calls.append(args)
                if args[0] == "create":
                    mount_arg = args[args.index("--mount") + 1]
                    mount = Path(mount_arg.split(",")[1].removeprefix("src="))
                    self.assertEqual((mount / "game/main.tscn").read_bytes(), b"fixture scene")
                    self.assertEqual((mount / "seed.txt").read_text(), "42")
                    self.assertIn(b"Input.parse_input_event", (mount / "observer.gd").read_bytes())
                    self.assertIn("--network=none", args)
                    self.assertIn("--read-only", args)
                    self.assertIn("--pull=never", args)
                    self.assertEqual(args[-1], SURVIVAL_SMOKE)
                elif args[0] == "start":
                    return observed()
                return ProcessResult("succeeded", 0, b"", b"", 0, 0.1)

            with patch("studio_x.godot_factory.os.getuid", return_value=1000), \
                    patch.object(qa, "_docker", side_effect=docker), \
                    patch.object(qa, "_inspect") as inspect:
                receipt = qa.observe_survival(request, output, seed=42)
                self.assertEqual(inspect.call_args.kwargs["command"], SURVIVAL_SMOKE)
            self.assertEqual([a[0] for a in calls], ["create", "inspect", "start", "rm"])
            self.assertEqual(receipt["status"], "trace_matches")
            evidence = json.loads((output / "gameplay-observation.json").read_text())
            self.assertEqual(evidence["manifest_sha256"],
                             hashlib.sha256((candidate / "manifest.json").read_bytes()).hexdigest())
            self.assertEqual(evidence["requested_seed"], 42)
            self.assertEqual(evidence["image_id"], qa.image_id)
            self.assertTrue(evidence["container_removed"])
            self.assertFalse(evidence["gameplay_verified"])
            self.assertFalse((output / "qa.json").exists())

    def test_invalid_seed_and_nonempty_output_do_not_start_container(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from studio_x.godot_factory import GodotQA

        qa = GodotQA("sha256:" + "a" * 64)
        with tempfile.TemporaryDirectory() as tmp, patch.object(qa, "_docker") as docker:
            output = Path(tmp)
            for seed in (-1, 2**32, True, 4.5):
                with self.subTest(seed=seed), self.assertRaises(ValueError):
                    qa.observe_survival({}, output, seed=seed)
            (output / "existing").write_text("preserve")
            with self.assertRaises(ValueError):
                qa.observe_survival({}, output)
            self.assertEqual((output / "existing").read_text(), "preserve")
            docker.assert_not_called()
