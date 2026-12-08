"""Opt-in bounded observation of a selected Claude Code conversation."""
from __future__ import annotations

from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import stat

from studio_x.claude_handoff import ClaudeHandoff

MAX_BYTES = 256 * 1024
MAX_MESSAGES = 40
MAX_TEXT = 4000


class Conversation:
    """Read only one known session, not a general Claude history browser."""

    def __init__(self, handoff: ClaudeHandoff, config_dir: Path):
        self.handoff = handoff
        self.config_dir = Path(config_dir).expanduser().absolute()

    def read(self, project_id: str, handoff_id: str) -> dict:
        """Return recent matching text records without importing or altering the transcript."""
        plan = self.handoff.read_record(project_id, handoff_id)
        empty = {"state": "not_recorded", "messages": [], "truncated": False}
        if os.name != "posix":
            raise ValueError("Conversation observation requires a POSIX host")
        slug = re.sub(r"[^a-zA-Z0-9-]", "-", plan["cwd"])
        if not slug or len(slug.encode("ascii")) > 240:
            return {**empty, "state": "unsupported_path"}
        with ExitStack() as stack:
            flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            try:
                directory = os.open(self.config_dir, flags)
                stack.callback(os.close, directory)
                for part in ("projects", slug):
                    directory = os.open(part, flags, dir_fd=directory)
                    stack.callback(os.close, directory)
                fd = os.open(plan["session_id"] + ".jsonl",
                             os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
                stack.callback(os.close, fd)
            except FileNotFoundError:
                return empty
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("Expected a regular, non-linked transcript")
            start = max(0, info.st_size - MAX_BYTES)
            os.lseek(fd, start, os.SEEK_SET)
            with os.fdopen(os.dup(fd), "rb") as stream:
                raw = stream.read(min(info.st_size, MAX_BYTES))
        lines = raw.split(b"\n")
        lines.pop()
        if start and lines:
            lines.pop(0)
        messages = []
        clipped = False
        for line in lines:
            try:
                record = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if not isinstance(record, dict):
                continue
            role = record.get("type")
            if (role not in ("user", "assistant") or record.get("sessionId") != plan["session_id"]
                    or record.get("cwd") != plan["cwd"] or record.get("isSidechain")
                    or record.get("isMeta") or record.get("isCompactSummary")):
                continue
            message = record.get("message")
            if not isinstance(message, dict) or message.get("role") != role:
                continue
            content = message.get("content")
            if isinstance(content, str) and role == "user":
                text = content
            elif isinstance(content, list):
                # User tool-result turns are not user conversation messages.
                if role == "user" and any(not isinstance(b, dict) or b.get("type") != "text"
                                          for b in content):
                    continue
                text = "\n".join(b["text"] for b in content if isinstance(b, dict)
                                 and b.get("type") == "text" and isinstance(b.get("text"), str))
            else:
                continue
            # Ignore blank messages and replace invalid Unicode surrogates.
            text = text.encode("utf-8", errors="replace").decode("utf-8")
            if not text.strip():
                continue
            clipped = clipped or len(text) > MAX_TEXT
            messages.append({"role": role, "text": text[:MAX_TEXT]})
        return {"state": "available", "messages": messages[-MAX_MESSAGES:],
                "truncated": bool(start or clipped or len(messages) > MAX_MESSAGES)}
