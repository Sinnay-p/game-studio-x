"""Private per-game preferences; no setting is an authorization to execute."""
from __future__ import annotations

import json
import os
import tempfile
from uuid import uuid4

from studio_x.session import interactive_session_lock
from studio_x.workspaces import _read

MODES = ("manual", "guided", "autonomous")
TEST_DRIVE_ID = "survival_arena_v1"
TEST_DRIVE_BRIEF = (
    "Survival Arena — original, small 2D Godot 4 test drive. "
    "One hero, keyboard movement, attack, three escalating enemy waves, health, damage, "
    "score, defeat and restart; simple original pixel art and sound, no external references. "
    "Use the survival_v1 input/state contract. Keep scope fixed; no monetization, network, "
    "external assets or publication. Temporary original visuals are permitted. "
    "The owner must still confirm applicable upstream approvals and actual playtest."
)


def execution_settings(store, project_id):
    if store.get_project(project_id)["engine"] != "godot":
        raise ValueError("Execution settings require Godot.")
    path = store._project(project_id) / "execution-settings.json"
    if not path.exists() and not path.is_symlink():
        return {"schema_version": 1, "project_id": project_id, "mode": "guided",
                "repair": True, "revision": "default"}
    record = _read(path)
    if (set(record) != {"schema_version", "project_id", "mode", "repair", "revision"}
            or record["project_id"] != project_id or record["mode"] not in MODES
            or type(record["repair"]) is not bool
            or not isinstance(record["revision"], str) or len(record["revision"]) != 32):
        raise ValueError("Invalid execution settings.")
    return record


def save_execution_settings(store, project_id, mode, repair):
    if mode not in MODES or type(repair) is not bool:
        raise ValueError("Invalid execution settings.")
    with interactive_session_lock(store, project_id):
        execution_settings(store, project_id)
        path = store._project(project_id) / "execution-settings.json"
        record = {"schema_version": 1, "project_id": project_id, "mode": mode,
                  "repair": repair, "revision": uuid4().hex}
        # Preferences alone are mutable. Dispatch and evidence records stay immutable.
        fd, name = tempfile.mkstemp(prefix=".settings-", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(record, handle, sort_keys=True)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(name, path)
        finally:
            if os.path.exists(name):
                os.unlink(name)
        return record
