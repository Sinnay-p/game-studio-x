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


# Controller-authored, mounted read-only outside the candidate project. The
# engine and game still share a process, so this is not tamper-proof evidence.
SURVIVAL_HARNESS = r'''extends SceneTree

var tick: int = 0
const ACTIONS = ["move_right", "attack", "restart"]
const PHASE_LIMITS = {"movement": 30, "combat": 600, "progression": 1800,
                      "damage": 600, "defeat": 1800, "restart": 120}

func _initialize() -> void:
    call_deferred("_observe")

func _unsupported(reason: String) -> void:
    print("STUDIO_X_OBSERVER_UNSUPPORTED:" + reason)
    quit(0)

func _has_property(node: Object, property: String) -> bool:
    for entry in node.get_property_list():
        if entry["name"] == property:
            return true
    return false

func _sample(phase: String) -> Dictionary:
    var scene = current_scene
    if not is_instance_valid(scene):
        return {}
    var players = get_nodes_in_group("studio_x_player")
    if players.size() != 1 or not players[0] is Node2D:
        return {}
    var player: Node2D = players[0]
    if player != scene and not scene.is_ancestor_of(player):
        return {}
    if not _has_property(player, "hp"):
        return {}
    for property in ["wave", "kills", "state"]:
        if not _has_property(scene, property):
            return {}
    var hp = player.get("hp")
    var wave = scene.get("wave")
    var kills = scene.get("kills")
    var state = scene.get("state")
    if typeof(hp) not in [TYPE_INT, TYPE_FLOAT] or typeof(wave) != TYPE_INT or typeof(kills) != TYPE_INT:
        return {}
    if typeof(state) not in [TYPE_STRING, TYPE_STRING_NAME]:
        return {}
    if not is_finite(float(hp)) or not is_finite(player.global_position.x):
        return {}
    return {"phase": phase, "tick": tick, "x": player.global_position.x,
            "hp": hp, "wave": wave, "kills": kills, "state": str(state)}

func _input_action(action: String, pressed: bool) -> void:
    var event = InputEventAction.new()
    event.action = action
    event.pressed = pressed
    event.strength = 1.0 if pressed else 0.0
    Input.parse_input_event(event)

func _step() -> void:
    await physics_frame
    await process_frame
    tick += 1

func _reached(phase: String, sample: Dictionary, previous: Dictionary, initial: Dictionary) -> bool:
    match phase:
        "combat":
            return sample["kills"] > previous["kills"]
        "progression":
            return sample["wave"] > previous["wave"]
        "damage":
            return sample["hp"] > 0 and sample["hp"] < previous["hp"]
        "defeat":
            return sample["hp"] == 0 and sample["state"] == "defeated"
        "restart":
            return (sample["state"] == "playing" and sample["hp"] == initial["hp"]
                    and sample["wave"] == initial["wave"] and sample["kills"] == initial["kills"]
                    and abs(sample["x"] - initial["x"]) < 1)
    return false

func _observe() -> void:
    var seed_text = FileAccess.get_file_as_string("/input/seed.txt")
    if not seed_text.is_valid_int():
        quit(2)
        return
    var scenario_seed = seed_text.to_int()
    seed(scenario_seed)
    Engine.physics_ticks_per_second = 60
    Engine.time_scale = 1.0
    for action in ACTIONS:
        if not InputMap.has_action(action):
            _unsupported("missing_actions")
            return
    if change_scene_to_file("res://main.tscn") != OK:
        _unsupported("missing_scene")
        return
    for frame in range(10):
        await process_frame
        if is_instance_valid(current_scene):
            break
    if not is_instance_valid(current_scene):
        _unsupported("missing_scene")
        return
    var initial = _sample("initial")
    if initial.is_empty():
        _unsupported("missing_instrumentation")
        return
    var samples: Array[Dictionary] = [initial]
    for phase in ["movement", "combat", "progression", "damage", "defeat", "restart"]:
        var previous: Dictionary = samples.back()
        var sample: Dictionary = {}
        for step in range(PHASE_LIMITS[phase]):
            if phase == "movement" and step == 0:
                _input_action("move_right", true)
            if phase in ["combat", "progression"]:
                if step % 12 == 0:
                    _input_action("attack", true)
                elif step % 12 == 1:
                    _input_action("attack", false)
            if phase == "restart":
                if step == 0:
                    _input_action("restart", true)
                elif step == 1:
                    _input_action("restart", false)
            await _step()
            sample = _sample(phase)
            if sample.is_empty():
                # Restart may briefly replace the scene; allow the bounded
                # restart window to settle instead of reading stale nodes.
                if phase == "restart":
                    continue
                _unsupported("missing_instrumentation")
                return
            if phase != "movement" and _reached(phase, sample, previous, initial):
                break
        for action in ACTIONS:
            _input_action(action, false)
        if sample.is_empty():
            _unsupported("missing_instrumentation")
            return
        samples.append(sample)
    print("STUDIO_X_SURVIVAL_TRACE:" + JSON.stringify({"schema_version": 1,
          "scenario": "survival_v1", "seed": scenario_seed, "samples": samples}))
    quit(0)
'''
