"""Opt-in trusted local media provider; no implicit cloud calls or tool execution."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import struct
import tempfile
import wave
import zlib

from studio_x.autonomous import _digest, _regular
from studio_x.execution import ExecutionPolicy
from studio_x.process_runtime import run_trusted_process
from studio_x.workspaces import _directory, _publish, _read

MAX_ASSETS = 24
MAX_FILE = 8 * 1024 * 1024
MAX_TOTAL = 32 * 1024 * 1024
NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,62}\.(?:png|wav)")
RESERVED = {"con", "prn", "aux", "nul"} | {f"{p}{i}" for p in ("com", "lpt") for i in range(1, 10)}


def _name(value):
    if not isinstance(value, str) or not NAME.fullmatch(value) or value.split(".")[0] in RESERVED:
        raise ValueError("Expected a portable PNG/WAV filename")
    return value


def _media(path):
    size = path.stat().st_size
    if not 0 < size <= MAX_FILE:
        raise ValueError("Generated asset exceeds byte limit")
    if path.suffix == ".png":
        data = path.read_bytes()
        header = data[:33]
        if len(header) != 33 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
            raise ValueError("Invalid PNG header")
        width, height = struct.unpack(">II", header[16:24])
        if not (1 <= width <= 2048 and 1 <= height <= 2048):
            raise ValueError("PNG dimensions exceed limit")
        offset, has_data, ended = 8, False, False
        while offset + 12 <= len(data):
            length = struct.unpack_from(">I", data, offset)[0]
            end = offset + 12 + length
            if end > len(data):
                raise ValueError("Truncated PNG chunk")
            kind = data[offset + 4:offset + 8]
            if zlib.crc32(data[offset + 4:end - 4]) != struct.unpack_from(">I", data, end - 4)[0]:
                raise ValueError("Invalid PNG checksum")
            if kind == b"IDAT" and length:
                has_data = True
            if kind == b"IEND":
                ended = length == 0 and end == len(data)
                break
            offset = end
        if not (has_data and ended):
            raise ValueError("Incomplete PNG")
    else:
        try:
            with wave.open(str(path), "rb") as audio:
                rate, channels, frames = audio.getframerate(), audio.getnchannels(), audio.getnframes()
                if not (8000 <= rate <= 48000 and 1 <= channels <= 2 and
                        audio.getsampwidth() in (1, 2, 3, 4) and 0 < frames <= rate * 30):
                    raise ValueError("WAV parameters exceed limits")
                if len(audio.readframes(frames)) != frames * channels * audio.getsampwidth():
                    raise ValueError("Truncated WAV")
        except (wave.Error, EOFError) as exc:
            raise ValueError("Invalid WAV") from exc
    return size


def publish_media(media, output, names, origin):
    """Validate all media before publishing a receipt-bound snapshot."""
    names = [_name(n) for n in names]
    if not 1 <= len(names) <= MAX_ASSETS or len(names) != len(set(names)):
        raise ValueError("Invalid generated asset count")
    entries = []
    total = 0
    for name in names:
        path = _regular(_directory(media), name)
        size = _media(path)
        total += size
        if total > MAX_TOTAL:
            raise ValueError("Generated media total exceeds limit")
        entries.append({"path": name, "bytes": size, "sha256": _digest(path),
                        "origin": origin, "rights": "unverified"})
    artifacts = []
    target = output / "generated"
    target.mkdir(mode=0o700)
    try:
        for entry in entries:
            name = entry["path"]
            dest = target / name
            shutil.copyfile(_regular(media, name), dest)
            if dest.stat().st_size != entry["bytes"] or _digest(dest) != entry["sha256"]:
                raise ValueError("Generated media changed during copy")
            artifacts.append("generated/" + name)
        _publish(output / "generated-assets.json", {"schema_version": 1, "files": entries})
    except BaseException:
        shutil.rmtree(target)
        raise
    return artifacts + ["generated-assets.json"]


MAX_REFERENCE_IMAGES = 12
MAX_REFERENCE_BYTES = 24 * 1024 * 1024


def stage_reference_images(request, cwd):
    """Copy only verified PNG bytes into the provider's disposable directory."""
    root = _directory(Path(request["references"]))
    selected = [entry for entry in request["plan"]["assets"]
                if Path(entry["path"]).suffix.lower() == ".png"]
    if len(selected) > MAX_REFERENCE_IMAGES:
        raise ValueError("Too many reference images; reduce the reference set")
    target = cwd / "references"
    target.mkdir(mode=0o700)
    entries = []
    total = 0
    for i, entry in enumerate(selected):
        path = _regular(root, entry["path"])
        size = path.stat().st_size
        total += size
        if total > MAX_REFERENCE_BYTES or size != entry["bytes"] or _digest(path) != entry["sha256"]:
            raise ValueError("Reference image changed or exceeds byte limit")
        name = f"reference-{i + 1:02d}.png"
        dest = target / name
        shutil.copyfile(path, dest)
        if dest.stat().st_size != size or _digest(dest) != entry["sha256"]:
            raise ValueError("Reference image changed during copy")
        _media(dest)
        entries.append({"source": entry["path"], "staged_path": "references/" + name,
                        "bytes": size, "sha256": entry["sha256"], "rights": "unverified"})
    return entries


class AssetProvider:
    """One trusted executable invocation; optional explicit reference pixel handoff.

    The host's existing bounded process runtime strips ambient credentials. The
    executable is trusted, not sandboxed. Model outputs never select commands.
    """
    def __init__(self, executable: Path, timeout=300, *, reference_images=False):
        if not executable.is_absolute():
            raise ValueError("Provide an absolute trusted asset-provider executable")
        self.executable = executable.resolve(strict=True)
        if not self.executable.is_file() or not os.access(self.executable, os.X_OK):
            raise ValueError("Asset provider must be executable")
        self.policy = ExecutionPolicy(timeout, 65536)
        if type(reference_images) is not bool:
            raise ValueError("Expected explicit boolean reference image policy")
        self.reference_images = reference_images

    def __call__(self, request, output):
        plan = _regular(output, "asset-plan.md")
        if plan.stat().st_size > 100000:
            raise ValueError("Asset plan exceeds provider input limit")
        inputs = {"schema_version": 1, "asset_plan": plan.read_text(encoding="utf-8"),
                  "base_assets": request["plan"]["assets"],
                  "limits": {"count": MAX_ASSETS, "file_bytes": MAX_FILE, "total_bytes": MAX_TOTAL,
                             "formats": ["png", "wav"]}}
        receipt = {"schema_version": 1, "kind": "trusted_local_asset_provider",
                   "status": "failed", "rights": "unverified"}
        artifacts = ["asset-provider.json"]
        with tempfile.TemporaryDirectory(prefix="studio-x-assets-") as directory:
            cwd = Path(directory)
            input_path = cwd / "request.json"
            media = cwd / "media"
            media.mkdir(mode=0o700)
            if self.reference_images:
                entries = stage_reference_images(request, cwd)
                inputs.update(schema_version=2, reference_images=entries)
                _publish(output / "reference-images.json", {"schema_version": 1, "files": entries})
                artifacts.append("reference-images.json")
            _publish(input_path, inputs)
            result = run_trusted_process([str(self.executable), str(input_path), str(media)], cwd, self.policy)
            receipt.update(process_status=result.status, exit_code=result.exit_code,
                           observed_output_bytes=result.observed_output_bytes)
            if result.status == "succeeded":
                try:
                    payload = json.loads(result.stdout)
                    if not isinstance(payload, dict) or set(payload) != {"files"} or not isinstance(payload["files"], list):
                        raise ValueError("Invalid provider result")
                    artifacts += publish_media(media, output, payload["files"], "configured_provider")
                except (ValueError, OSError, UnicodeError, RecursionError):
                    receipt["reason"] = "invalid_provider_output"
                else:
                    receipt["status"] = "succeeded"
        _publish(output / "asset-provider.json", receipt)
        return {"status": receipt["status"], "artifacts": artifacts}


def generated_assets(request):
    """Only import media registered in the successful asset-plan stage receipt."""
    prior = request.get("prior_outputs", {})
    if "asset_plan" not in prior:
        return {}
    root = _directory(Path(prior["asset_plan"]))
    manifest = root / "generated-assets.json"
    declared = request.get("prior_artifacts", {}).get("asset_plan", [])
    registered = "generated-assets.json" in declared
    if registered != (manifest.exists() or manifest.is_symlink()):
        raise ValueError("Generated manifest is not bound to stage receipt")
    if not registered:
        return {}
    if "asset-provider.json" not in declared or _read(root / "asset-provider.json").get("status") != "succeeded":
        raise ValueError("Missing successful asset provider receipt")
    files = _read(manifest)["files"]
    if not isinstance(files, list) or not 1 <= len(files) <= MAX_ASSETS:
        raise ValueError("Invalid generated manifest")
    result = {}
    total = 0
    for entry in files:
        name = _name(entry["path"])
        if "generated/" + name not in declared or "assets/generated/" + name in result:
            raise ValueError("Unregistered or duplicate generated media")
        path = _regular(_directory(root / "generated"), name)
        size = _media(path)
        total += size
        if size != entry["bytes"] or _digest(path) != entry["sha256"] or total > MAX_TOTAL:
            raise ValueError("Generated media snapshot changed")
        result["assets/generated/" + name] = path
    return result
