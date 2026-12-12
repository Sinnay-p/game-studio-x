"""Local ComfyUI adapter using an explicitly trusted API-format workflow.

No model-selected nodes or endpoints. A timeout does not cancel remote work.
The local ComfyUI service and its installed nodes are trusted by the operator.
"""
from __future__ import annotations

import copy
import hashlib
import http.client
import json
from pathlib import Path
import re
import tempfile
import time
from urllib.parse import urlencode
from uuid import uuid4

from studio_x.asset_factory import MAX_ASSETS, MAX_FILE, MAX_TOTAL, publish_media, stage_reference_images
from studio_x.autonomous import _regular
from studio_x.workspaces import _publish

TOKENS = {
    "$STUDIO_PROMPT": ("CLIPTextEncode", "text"),
    "$STUDIO_REFERENCE": ("LoadImage", "image"),
    "$STUDIO_PREFIX": ("SaveImage", "filename_prefix"),
}


def bind_workflow(graph, prompt, reference, prefix):
    if not isinstance(graph, dict) or not 1 <= len(graph) <= 256:
        raise ValueError("Expected bounded ComfyUI API workflow")
    bound = copy.deepcopy(graph)
    used = set()
    for node in bound.values():
        if not isinstance(node, dict) or not isinstance(node.get("inputs"), dict):
            raise ValueError("Invalid API workflow node")
        for key, value in node["inputs"].items():
            if isinstance(value, str) and value in TOKENS:
                if TOKENS[value] != (node.get("class_type"), key):
                    raise ValueError("Invalid placeholder location")
                if value == "$STUDIO_REFERENCE" and reference is None:
                    raise ValueError("Workflow requires an explicitly authorized PNG reference")
                node["inputs"][key] = {"$STUDIO_PROMPT": prompt, "$STUDIO_REFERENCE": reference,
                                       "$STUDIO_PREFIX": prefix}[value]
                used.add(value)
        if node.get("class_type") == "SaveImage" and node["inputs"].get("filename_prefix") != prefix:
            raise ValueError("All SaveImage nodes must use the Studio prefix")
    if reference is not None and "$STUDIO_REFERENCE" not in used:
        raise ValueError("Reference sharing enabled but workflow has no reference placeholder")
    if not {"$STUDIO_PROMPT", "$STUDIO_PREFIX"}.issubset(used):
        raise ValueError("Workflow must contain prompt and output prefix placeholders")
    return bound


class ComfyAssets:
    def __init__(self, workflow: Path, *, port=8188, timeout=300, reference_images=False):
        if type(port) is not int or not 1 <= port <= 65535 or type(timeout) is not int or not 1 <= timeout <= 300:
            raise ValueError("Invalid local ComfyUI port or timeout")
        if not workflow.is_file() or workflow.stat().st_size > 512000:
            raise ValueError("Provide a trusted API workflow JSON of at most 512 KB")
        workflow_bytes = workflow.read_bytes()
        if len(workflow_bytes) > 512000:
            raise ValueError("Workflow exceeds byte limit")
        self.workflow_sha256 = hashlib.sha256(workflow_bytes).hexdigest()
        self.graph = json.loads(workflow_bytes)
        if type(reference_images) is not bool:
            raise ValueError("Expected explicit boolean reference image policy")
        bind_workflow(self.graph, "preflight", "reference.png" if reference_images else None, "studio-x/preflight/art")
        self.port = port
        self.timeout = timeout
        self.reference_images = reference_images
        self.deadline = 0

    def _call(self, method, route, *, body=None, headers=None, raw=False):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("ComfyUI deadline reached")
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=min(remaining, 10))
        try:
            conn.request(method, route, body=body, headers=headers or {})
            response = conn.getresponse()
            if response.status != 200:
                raise ValueError("ComfyUI returned HTTP " + str(response.status))
            limit = MAX_FILE if raw else 2 * 1024 * 1024
            data = bytearray()
            while True:
                remaining = self.deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("ComfyUI deadline reached")
                if conn.sock is not None:
                    conn.sock.settimeout(min(remaining, 10))
                block = response.read1(min(65536, limit + 1 - len(data)))
                if not block:
                    break
                data.extend(block)
                if len(data) > limit:
                    raise ValueError("ComfyUI response exceeds limit")
            return bytes(data) if raw else json.loads(data)
        finally:
            conn.close()

    def _json_post(self, route, payload):
        return self._call("POST", route, body=json.dumps(payload).encode(),
                          headers={"Content-Type": "application/json"})

    def _upload(self, path, name):
        boundary = uuid4().hex
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{name}"\r\n'
                'Content-Type: image/png\r\n\r\n').encode() + path.read_bytes()
        body += (f'\r\n--{boundary}\r\nContent-Disposition: form-data; name="type"\r\n\r\ninput'
                 f'\r\n--{boundary}--\r\n').encode()
        response = self._call("POST", "/upload/image", body=body,
                              headers={"Content-Type": "multipart/form-data; boundary=" + boundary})
        if response.get("name") != name or response.get("subfolder", "") != "" or response.get("type") != "input":
            raise ValueError("Unexpected ComfyUI upload result")
        return name

    def __call__(self, request, output):
        self.deadline = time.monotonic() + self.timeout
        plan = _regular(output, "asset-plan.md")
        if plan.stat().st_size > 100000:
            raise ValueError("Asset plan exceeds provider input limit")
        prompt = plan.read_text(encoding="utf-8")
        run = uuid4().hex
        prefix = "studio-x/" + run + "/art"
        receipt = {"schema_version": 1, "kind": "local_comfyui", "status": "failed",
                   "rights": "unverified", "prompt_id": None, "workflow_sha256": self.workflow_sha256,
                   "output_folder": "studio-x/" + run, "uploaded_reference": None}
        artifacts = ["asset-provider.json"]
        with tempfile.TemporaryDirectory(prefix="studio-x-comfy-") as directory:
            cwd = Path(directory)
            media = cwd / "media"
            media.mkdir()
            try:
                reference = None
                if self.reference_images:
                    entries = stage_reference_images(request, cwd)
                    if not entries:
                        raise ValueError("No PNG references supplied")
                    entry = entries[0]
                    reference = "studio-x-" + run + ".png"
                    graph = bind_workflow(self.graph, prompt, reference, prefix)
                    _publish(output / "reference-images.json", {"schema_version": 1, "files": [entry]})
                    artifacts.append("reference-images.json")
                    receipt["uploaded_reference"] = reference
                    self._upload(cwd / entry["staged_path"], reference)
                else:
                    graph = bind_workflow(self.graph, prompt, None, prefix)
                response = self._json_post("/prompt", {"prompt": graph, "client_id": run})
                prompt_id = response.get("prompt_id")
                if not isinstance(prompt_id, str) or not re.fullmatch(r"[a-zA-Z0-9-]{1,80}", prompt_id) or response.get("node_errors"):
                    raise ValueError("ComfyUI rejected workflow")
                receipt["prompt_id"] = prompt_id
                while True:
                    history = self._call("GET", "/history/" + prompt_id)
                    if prompt_id in history:
                        record = history[prompt_id]
                        status = record.get("status", {})
                        if status.get("status_str") != "success" or status.get("completed") is not True:
                            raise ValueError("ComfyUI workflow failed")
                        break
                    remaining = self.deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError("ComfyUI deadline reached")
                    time.sleep(min(0.5, remaining))
                names = []
                total = 0
                expected_folder = "studio-x/" + run
                for node_id, node in graph.items():
                    if node.get("class_type") != "SaveImage":
                        continue
                    for image in record.get("outputs", {}).get(node_id, {}).get("images", []):
                        filename = image.get("filename")
                        if (not isinstance(filename, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+\.png", filename)
                                or image.get("type") != "output" or image.get("subfolder") != expected_folder):
                            raise ValueError("Unexpected ComfyUI output path")
                        if len(names) >= MAX_ASSETS:
                            raise ValueError("Too many generated images")
                        data = self._call("GET", "/view?" + urlencode({"filename": filename,
                                          "subfolder": expected_folder, "type": "output"}), raw=True)
                        total += len(data)
                        if total > MAX_TOTAL:
                            raise ValueError("Generated images exceed total byte limit")
                        title = node.get("_meta", {}).get("title", "")
                        match = re.fullmatch(r"Studio Asset: ([a-z0-9][a-z0-9_-]{0,40})", title) if isinstance(title, str) else None
                        label = match.group(1) if match else "art"
                        name = f"{label}-{len(names) + 1:02d}.png"
                        (media / name).write_bytes(data)
                        names.append(name)
                artifacts += publish_media(media, output, names, "local_comfyui")
                receipt["status"] = "succeeded"
            except (ValueError, OSError, http.client.HTTPException, KeyError, TypeError, AttributeError):
                # Do not log raw provider errors or retry a possibly accepted prompt.
                receipt["reason"] = "local_comfyui_failed_or_unknown"
        _publish(output / "asset-provider.json", receipt)
        return {"status": receipt["status"], "artifacts": artifacts}
