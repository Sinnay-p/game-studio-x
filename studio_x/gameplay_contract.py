"""Deterministic assessment of survival scenario observations.

This is a trace contract, not an engine runner. A matching trace may be synthetic
or supplied by untrusted game code. Never certify gameplay from this alone.
"""
from __future__ import annotations

import math

PHASES = ("initial", "movement", "combat", "progression", "damage", "defeat", "restart")
FIELDS = {"phase", "tick", "x", "hp", "wave", "kills", "state"}
MAX_TICK = 36000


def _integer(value, low, high):
    return type(value) is int and low <= value <= high


def _number(value, low, high):
    return type(value) in (float, int) and low <= value <= high and math.isfinite(value)


def assess_survival_trace(trace):
    """Validate a versioned observation sequence and evaluate fixed assertions."""
    if (not isinstance(trace, dict) or set(trace) != {"schema_version", "scenario", "seed", "samples"}
            or type(trace["schema_version"]) is not int or trace["schema_version"] != 1
            or trace["scenario"] != "survival_v1" or not _integer(trace["seed"], 0, 2**32 - 1)):
        raise ValueError("Invalid survival trace envelope")
    samples = trace["samples"]
    if not isinstance(samples, list) or len(samples) != len(PHASES):
        raise ValueError("Expected seven ordered phase observations")
    previous_tick = -1
    for phase, sample in zip(PHASES, samples):
        if (not isinstance(sample, dict) or set(sample) != FIELDS or sample["phase"] != phase
                or not _integer(sample["tick"], 0, MAX_TICK) or sample["tick"] <= previous_tick
                or not _number(sample["x"], -1000000, 1000000)
                or not _number(sample["hp"], 0, 1000000)
                or not _integer(sample["wave"], 1, 10000)
                or not _integer(sample["kills"], 0, 1000000)
                or sample["state"] not in ("playing", "defeated", "victorious")):
            raise ValueError("Invalid observation in " + phase)
        previous_tick = sample["tick"]
    start, move, combat, progress, damage, defeat, restart = samples
    playing = all(s["state"] == "playing" and s["hp"] > 0
                  for s in (start, move, combat, progress, damage, restart))
    baseline = start["tick"] == 0 and start["wave"] == 1 and start["kills"] == 0 and start["hp"] > 0
    monotonic = all(b["wave"] >= a["wave"] and b["kills"] >= a["kills"]
                    for a, b in zip(samples[:5], samples[1:6]))
    checks = {
        "baseline": baseline and playing,
        "movement": abs(move["x"] - start["x"]) >= 1 and move["state"] == "playing",
        "combat": combat["kills"] > move["kills"] and combat["state"] == "playing",
        "progression": progress["wave"] > combat["wave"] and progress["state"] == "playing",
        "damage": 0 < damage["hp"] < progress["hp"] and damage["state"] == "playing",
        "defeat": defeat["hp"] == 0 and defeat["state"] == "defeated",
        "restart": (restart["state"] == "playing" and restart["hp"] == start["hp"]
                    and restart["wave"] == start["wave"] and restart["kills"] == start["kills"]
                    and abs(restart["x"] - start["x"]) < 1),
        "continuity": monotonic,
    }
    failed = [name for name, ok in checks.items() if not ok]
    return {"schema_version": 1, "scenario": "survival_v1", "seed": trace["seed"],
            "status": "trace_mismatch" if failed else "trace_matches",
            "checks": checks, "failed_checks": failed,
            "evidence_kind": "supplied_trace_only", "gameplay_verified": False,
            "publication_authorized": False}
