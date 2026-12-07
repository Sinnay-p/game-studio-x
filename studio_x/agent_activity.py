"""Read the original studio's agent audit events, without running game code."""
from __future__ import annotations

from contextlib import ExitStack
import os
import re
import stat

from studio_x.claude_handoff import ClaudeHandoff

MAX_BYTES = 128 * 1024
MAX_EVENTS = 100
_EVENT = re.compile(rb"([0-9]{8}_[0-9]{6}) \| ([^|\r\n]+) \| Agent (invoked|completed): ([A-Za-z0-9][A-Za-z0-9_.:/-]{0,127})")


class AgentActivity:
    """Bounded, session-scoped observation of the original project-local audit log."""

    def __init__(self, handoff: ClaudeHandoff):
        self.handoff = handoff

    def read(self, project_id: str, handoff_id: str) -> dict:
        plan = self.handoff.read_record(project_id, handoff_id)
        source = self.handoff.workspaces._project(project_id) / "source"
        empty = {"state": "not_recorded", "events": [], "truncated": False}
        # Walk fixed relative paths without following directory or file links.
        # This is a local-owner reader, not attestation against a hostile owner.
        if os.name != "posix":
            raise ValueError("Agent audit observation requires a POSIX host")
        with ExitStack() as stack:
            flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            directory = os.open(source, flags)
            stack.callback(os.close, directory)
            try:
                for part in ("production", "session-logs"):
                    directory = os.open(part, flags, dir_fd=directory)
                    stack.callback(os.close, directory)
                fd = os.open("agent-audit.log", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                             dir_fd=directory)
                stack.callback(os.close, fd)
            except FileNotFoundError:
                return empty
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("Expected a regular, non-linked agent audit log")
            start = max(0, info.st_size - MAX_BYTES)
            os.lseek(fd, start, os.SEEK_SET)
            with os.fdopen(os.dup(fd), "rb") as stream:
                data = stream.read(min(info.st_size, MAX_BYTES))
        # Never interpret a torn final write or a partial record at the tail boundary.
        lines = data.split(b"\n")
        lines.pop()
        if start and lines:
            lines.pop(0)
        events = []
        session_id = plan["session_id"].encode("ascii")
        for line in lines:
            match = _EVENT.fullmatch(line)
            if match is None or match[2] != session_id:
                continue
            events.append({"timestamp": match[1].decode("ascii"),
                           "event": match[3].decode("ascii"), "agent": match[4].decode("ascii")})
        return {"state": "available", "events": events[-MAX_EVENTS:],
                "truncated": bool(start or len(events) > MAX_EVENTS)}
