"""Render model-authored character frames without executing generated code."""
from __future__ import annotations

from pathlib import Path
import re
import struct
import zlib

from studio_x.asset_factory import _name
from studio_x.autonomous import _regular
from studio_x.workspaces import _directory, _read

SCALE = 4
MAX_CHARACTERS = 4
MAX_CLIPS = 6
MAX_FRAMES = 8
MAX_DIM = 32
MAX_PIXELS = 40000
IDENTIFIER = re.compile(r"[a-z][a-z0-9_]{0,39}")


def identifier(value):
    """Return a portable, Godot-safe character or clip identifier."""
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ValueError("Invalid character or animation name")
    return value


def _chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def _palette(value):
    if not isinstance(value, dict) or not 1 <= len(value) <= 16:
        raise ValueError("Invalid character palette")
    colors = {".": b"\0\0\0\0"}
    for key, color in value.items():
        if not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z0-9]", key) or not isinstance(color, str) or not re.fullmatch(r"#[a-fA-F0-9]{6}", color):
            raise ValueError("Invalid character palette color")
        colors[key] = bytes.fromhex(color[1:]) + b"\xff"
    return colors


def _clip_fields(clip):
    name = identifier(clip["name"])
    fps, loop = clip["fps"], clip["loop"]
    if type(fps) is not int or not 1 <= fps <= 24 or type(loop) is not bool:
        raise ValueError("Invalid animation timing")
    frames = clip["frames"]
    if not isinstance(frames, list) or not 1 <= len(frames) <= MAX_FRAMES:
        raise ValueError("Invalid animation frame count")
    return name, fps, loop, frames


def _render(item):
    if not isinstance(item, dict) or set(item) != {"name", "palette", "clips"}:
        raise ValueError("Invalid character specification")
    name = identifier(item["name"])
    colors = _palette(item["palette"])
    clips = item["clips"]
    if not isinstance(clips, list) or not 1 <= len(clips) <= MAX_CLIPS:
        raise ValueError("Invalid character clip count")
    width = height = None
    prepared, seen = [], set()
    moving = False
    for clip in clips:
        if not isinstance(clip, dict) or set(clip) != {"name", "fps", "loop", "frames"}:
            raise ValueError("Invalid character clip")
        clip_name, fps, loop, frames = _clip_fields(clip)
        if clip_name in seen:
            raise ValueError("Duplicate animation name")
        seen.add(clip_name)
        for frame in frames:
            if not isinstance(frame, list) or not 1 <= len(frame) <= MAX_DIM or not all(isinstance(row, str) for row in frame):
                raise ValueError("Invalid animation frame")
            if width is None:
                width, height = len(frame[0]), len(frame)
            if not 1 <= width <= MAX_DIM or len(frame) != height or any(
                    len(row) != width or any(ch not in colors for ch in row) for row in frame):
                raise ValueError("Animation frames must share dimensions and palette")
            if not any(ch != "." for row in frame for ch in row):
                raise ValueError("Empty character frame")
        moving |= len({tuple(frame) for frame in frames}) > 1
        prepared.append((clip_name, fps, loop, frames))
    if "idle" not in seen or not moving:
        raise ValueError("Character needs idle and at least one changing clip")
    columns = max(len(frames) for _, _, _, frames in prepared)
    tile_w, tile_h = width * SCALE, height * SCALE
    transparent = colors["."] * tile_w
    scanlines = []
    records = []
    for y, (clip_name, fps, loop, frames) in enumerate(prepared):
        for row in range(height):
            pixels = b"".join(b"".join(colors[ch] * SCALE for ch in frame[row]) for frame in frames)
            pixels += transparent * (columns - len(frames))
            scanlines.append((b"\0" + pixels) * SCALE)
        records.append({"name": clip_name, "fps": fps, "loop": loop,
                        "frames": [[x * tile_w, y * tile_h] for x in range(len(frames))]})
    sheet = _name(name + "-sheet.png")
    png = (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB",
           columns * tile_w, len(prepared) * tile_h, 8, 6, 0, 0, 0))
           + _chunk(b"IDAT", zlib.compress(b"".join(scanlines))) + _chunk(b"IEND", b""))
    return {"name": name, "sheet": sheet, "frame_size": [tile_w, tile_h], "clips": records}, png


def render_characters(characters, directory, *, reserved_names=()):
    """Validate all character specs and then render one transparent atlas per character."""
    if not isinstance(characters, list) or len(characters) > MAX_CHARACTERS:
        raise ValueError("Too many character specifications")
    rendered = [_render(item) for item in characters]
    pixel_count = sum((entry["frame_size"][0] // SCALE) * (entry["frame_size"][1] // SCALE) *
                      sum(len(clip["frames"]) for clip in entry["clips"]) for entry, _ in rendered)
    if pixel_count > MAX_PIXELS:
        raise ValueError("Total character pixel budget exceeded")
    names = [entry["sheet"] for entry, _ in rendered]
    if len(names) != len(set(names)) or set(names).intersection(reserved_names):
        raise ValueError("Duplicate character sheet or media name")
    for entry, png in rendered:
        with (directory / entry["sheet"]).open("xb") as stream:
            stream.write(png)
    return [entry for entry, _ in rendered]


def _resource(entry, assets):
    if not isinstance(entry, dict) or set(entry) != {"name", "sheet", "frame_size", "clips"}:
        raise ValueError("Invalid animation record")
    name = identifier(entry["name"])
    sheet = _name(name + "-sheet.png")
    if entry["sheet"] != sheet:
        raise ValueError("Unexpected animation sheet")
    asset_key = "assets/generated/" + sheet
    if asset_key not in assets:
        raise ValueError("Animation sheet missing from verified media")
    size = entry["frame_size"]
    if (not isinstance(size, list) or len(size) != 2 or any(type(n) is not int or
            not SCALE <= n <= MAX_DIM * SCALE or n % SCALE for n in size)):
        raise ValueError("Invalid animation frame size")
    w, h = size
    clips = entry["clips"]
    if not isinstance(clips, list) or not 1 <= len(clips) <= MAX_CLIPS:
        raise ValueError("Invalid animation clips")
    with assets[asset_key].open("rb") as stream:
        header = stream.read(24)
    if len(header) != 24 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
        raise ValueError("Invalid animation sheet header")
    image_w, image_h = struct.unpack(">II", header[16:24])
    seen, subresources, animations, descriptions = set(), [], [], []
    columns = 0
    for y, clip in enumerate(clips):
        if not isinstance(clip, dict) or set(clip) != {"name", "fps", "loop", "frames"}:
            raise ValueError("Invalid animation clip record")
        clip_name, fps, loop, frames = _clip_fields(clip)
        if clip_name in seen:
            raise ValueError("Duplicate animation clip")
        seen.add(clip_name)
        columns = max(columns, len(frames))
        frame_entries = []
        for x, position in enumerate(frames):
            if (not isinstance(position, list) or len(position) != 2 or
                    any(type(n) is not int for n in position) or position != [x * w, y * h]):
                raise ValueError("Invalid animation frame position")
            if position[0] + w > image_w or position[1] + h > image_h:
                raise ValueError("Animation region outside sheet")
            rid = f"Atlas_{y}_{x}"
            subresources.append(f'[sub_resource type="AtlasTexture" id="{rid}"]\natlas = ExtResource("1")\nregion = Rect2({position[0]}, {position[1]}, {w}, {h})\n')
            frame_entries.append(f'{{"duration": 1.0, "texture": SubResource("{rid}")}}')
        animations.append('{"frames": [' + ", ".join(frame_entries) + '], "loop": ' +
                          str(loop).lower() + ', "name": &"' + clip_name + '", "speed": ' + str(fps) + '.0}')
        descriptions.append({"name": clip_name, "fps": fps, "loop": loop, "frame_count": len(frames)})
    if "idle" not in seen or (image_w, image_h) != (columns * w, len(clips) * h):
        raise ValueError("Animation sheet does not match clip layout")
    content = (f'[gd_resource type="SpriteFrames" load_steps={len(subresources) + 2} format=3]\n\n'
               f'[ext_resource type="Texture2D" path="res://{asset_key}" id="1"]\n\n'
               + "\n".join(subresources) + "\n[resource]\nanimations = [" + ",\n".join(animations) + "]\n")
    path = "assets/generated/" + name + "-frames.tres"
    return path, content, {"character": name, "resource": "res://" + path, "clips": descriptions,
                           "frame_size": size}


def animation_resources(request, assets):
    """Build native resource text from only receipt-bound character metadata and media."""
    prior = request.get("prior_outputs", {})
    if "asset_plan" not in prior:
        return {}, []
    root = _directory(Path(prior["asset_plan"]))
    filename = "character-animations.json"
    manifest = root / filename
    declared = request.get("prior_artifacts", {}).get("asset_plan", [])
    registered = filename in declared
    if registered != (manifest.exists() or manifest.is_symlink()):
        raise ValueError("Character animation manifest not bound to stage receipt")
    if not registered:
        return {}, []
    manifest = _regular(root, filename)
    if manifest.stat().st_size > 65536:
        raise ValueError("Animation manifest exceeds size limit")
    records = _read(manifest).get("characters")
    if not isinstance(records, list) or not 1 <= len(records) <= MAX_CHARACTERS:
        raise ValueError("Invalid character manifest")
    resources, descriptions = {}, []
    for entry in records:
        path, text, description = _resource(entry, assets)
        if path in resources or path in assets:
            raise ValueError("Duplicate animation resource")
        resources[path] = text
        descriptions.append(description)
    return resources, descriptions
