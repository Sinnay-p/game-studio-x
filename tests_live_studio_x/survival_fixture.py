"""Explicit live-engine fixture for the F2 survival observer.

Run with an operator-provided trusted local Godot image; never pulls an
image, runs game code on the host, or requires a provider credential.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from studio_x.godot_factory import GodotQA
from studio_x.survival_observer import SURVIVAL_HARNESS
from studio_x.workspaces import _publish

PROJECT = """config_version=5

[application]
config/name="Studio X Observer Fixture"
run/main_scene="res://main.tscn"

[rendering]
renderer/rendering_method="gl_compatibility"

[input]
move_right={"deadzone": 0.5, "events": []}
attack={"deadzone": 0.5, "events": []}
restart={"deadzone": 0.5, "events": []}
"""
SCENE = """[gd_scene load_steps=3 format=3]

[ext_resource type="Script" path="res://main.gd" id="1"]
[ext_resource type="Script" path="res://player.gd" id="2"]

[node name="Main" type="Node2D"]
script = ExtResource("1")

[node name="Player" type="Node2D" parent="." groups=["studio_x_player"]]
script = ExtResource("2")
"""
PLAYER = """extends Node2D
var hp: int = 100
"""
MAIN = """extends Node2D

var wave: int = 1
var kills: int = 0
var state: String = "playing"
var damage_clock: int = 0
const MOVEMENT_ENABLED = true
@onready var player = $Player

func _input(event: InputEvent) -> void:
    if state == "defeated" and event.is_action_pressed("restart"):
        wave = 1
        kills = 0
        state = "playing"
        damage_clock = 0
        player.hp = 100
        player.position = Vector2.ZERO
    elif state == "playing" and event.is_action_pressed("attack"):
        kills += 1
        if kills >= 2:
            wave = 2

func _physics_process(delta: float) -> void:
    if state != "playing":
        return
    if MOVEMENT_ENABLED and Input.is_action_pressed("move_right"):
        player.position.x += 120.0 * delta
    if wave >= 2:
        damage_clock += 1
        if damage_clock >= 20:
            damage_clock = 0
            player.hp = maxi(0, player.hp - 25)
            if player.hp == 0:
                state = "defeated"
"""

CASES = {
    "positive": ("trace_matches", None),
    "movement_disabled": ("trace_mismatch", "movement"),
    "missing_action": ("instrumentation_missing", "missing_actions"),
}


def write_fixture(root, case):
    """Write the selected independent fixture and its exact manifest."""
    if case not in CASES:
        raise ValueError("Unknown survival fixture")
    root = Path(root)
    root.mkdir(mode=0o700)
    game = root / "game"
    game.mkdir()
    project = PROJECT
    main = MAIN
    if case == "movement_disabled":
        main = MAIN.replace("MOVEMENT_ENABLED = true", "MOVEMENT_ENABLED = false")
    elif case == "missing_action":
        project = PROJECT.replace('move_right={"deadzone": 0.5, "events": []}\n', "")
    files = {"project.godot": project, "main.tscn": SCENE, "main.gd": main, "player.gd": PLAYER}
    entries = []
    for name, content in sorted(files.items()):
        raw = content.encode("utf-8")
        (game / name).write_bytes(raw)
        entries.append({"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    _publish(root / "manifest.json", {"schema_version": 1, "files": entries,
                                     "gameplay_verified": False, "asset_rights": "unverified"})
    return {"prior_outputs": {"vertical_slice": str(root)}}


def run_cases(qa, output):
    """Execute three known fixtures and retain receipts even when an assertion fails."""
    output = Path(output)
    output.mkdir(mode=0o700)
    failures = []
    harness_hash = hashlib.sha256(SURVIVAL_HARNESS.encode("utf-8")).hexdigest()
    image_id = qa.image_id
    for case, (expected_status, expected_detail) in CASES.items():
        candidate = output / (case + "-candidate")
        request = write_fixture(candidate, case)
        manifest_hash = hashlib.sha256((candidate / "manifest.json").read_bytes()).hexdigest()
        evidence_dir = output / case
        evidence_dir.mkdir(mode=0o700)
        receipt = qa.observe_survival(request, evidence_dir, seed=42)
        record = json.loads((evidence_dir / "gameplay-observation.json").read_text(encoding="utf-8"))
        if expected_status == "instrumentation_missing":
            detail_ok = record.get("reason") == expected_detail
        else:
            expected_failures = [expected_detail] if expected_detail else []
            detail_ok = (record.get("failed_checks") == expected_failures
                         and type(record.get("seed")) is int and record["seed"] == 42)
        if (receipt["status"] != expected_status or record.get("status") != expected_status
                or not detail_ok or record.get("gameplay_verified") is not False
                or record.get("publication_authorized") is not False
                or record.get("container_removed") is not True
                or type(record.get("requested_seed")) is not int
                or record["requested_seed"] != 42
                or record.get("manifest_sha256") != manifest_hash
                or record.get("harness_sha256") != harness_hash
                or record.get("image_id") != image_id
                or record.get("process_status") != "succeeded"
                or type(record.get("exit_code")) is not int or record["exit_code"] != 0):
            failures.append(case)
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot-image", required=True, help="Trusted local image content ID")
    parser.add_argument("--docker-socket", type=Path, default=Path("/var/run/docker.sock"))
    parser.add_argument("--output", type=Path, required=True, help="New directory for retained evidence")
    args = parser.parse_args()
    qa = GodotQA(args.godot_image, socket=args.docker_socket)
    qa.preflight()
    failures = run_cases(qa, args.output)
    if failures:
        print("Fixture expectations failed: " + ", ".join(failures))
        return 1
    print("Fixture expectations matched; no generated game was certified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
