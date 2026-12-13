"""Fail-closed parsing of bounded survival observer process output.

This is not a security attestation: a game sharing the engine process can
forge its output. Even a matching trace never certifies gameplay.
"""
from __future__ import annotations

import json
import re

from studio_x.gameplay_contract import assess_survival_trace

TRACE_PREFIX = b"STUDIO_X_SURVIVAL_TRACE:"
UNSUPPORTED_PREFIX = b"STUDIO_X_OBSERVER_UNSUPPORTED:"
COMPLETE = b"STUDIO_X_OBSERVER_COMPLETE"
MAX_OUTPUT = 1_000_000
MAX_TRACE = 16_384
_UNSUPPORTED = {b"missing_scene", b"missing_actions", b"missing_instrumentation"}
_ENGINE_ERROR = re.compile(
    rb"(?im)^\s*(?:SCRIPT ERROR|ERROR|Parse Error|Failed to load)\s*:"
)


def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("Duplicate JSON field")
        value[key] = item
    return value


def assess_observer_output(result, *, expected_seed=None):
    """Assess one bounded process envelope; never infer execution provenance."""
    evidence = {"schema_version": 1, "scenario": "survival_v1",
                "evidence_kind": "isolated_observer_output",
                "gameplay_verified": False, "publication_authorized": False}

    def failed(reason, status="observation_failed"):
        return {**evidence, "status": status, "reason": reason}

    if (result.status != "succeeded" or result.exit_code != 0
            or result.observed_output_bytes > MAX_OUTPUT
            or len(result.stdout) + len(result.stderr) > MAX_OUTPUT):
        return failed("incomplete_process")
    logs = result.stdout + b"\n" + result.stderr
    if not re.search(rb"(?m)^Godot Engine(?:\s|$)", logs) or _ENGINE_ERROR.search(logs):
        return failed("missing_engine_or_engine_error")
    lines = result.stdout.splitlines()
    markers = [i for i, line in enumerate(lines) if line == COMPLETE]
    observations = [(i, line) for i, line in enumerate(lines)
                    if line.startswith((TRACE_PREFIX, UNSUPPORTED_PREFIX))]
    if (len(markers) != 1 or len(observations) != 1
            or observations[0][0] >= markers[0]):
        return failed("ambiguous_or_missing_observation")
    line = observations[0][1]
    if line.startswith(UNSUPPORTED_PREFIX):
        reason = line[len(UNSUPPORTED_PREFIX):]
        if reason in _UNSUPPORTED:
            return failed(reason.decode("ascii"), "instrumentation_missing")
        return failed("invalid_instrumentation_reason")
    raw = line[len(TRACE_PREFIX):]
    if len(raw) > MAX_TRACE:
        return failed("trace_too_large")
    try:
        trace = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
        assessed = assess_survival_trace(trace)
    except (ValueError, TypeError, RecursionError):
        return failed("invalid_trace")
    if expected_seed is not None and (type(expected_seed) is not int
            or assessed["seed"] != expected_seed):
        return failed("seed_mismatch")
    return {**assessed, **evidence}
