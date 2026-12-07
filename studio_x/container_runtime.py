"""Run the original read-only project-state helper in a local offline container."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
from uuid import uuid4

from studio_x.execution import ExecutionPolicy, _sealed, _verify
from studio_x.process_runtime import ProcessResult, run_trusted_process
from studio_x.upstream import UpstreamProvisioner
from studio_x.workspaces import WorkspaceStore, _directory, _now, _publish, _read, _run_id

_MODE = "offline_upstream_observation"
_HELPER = ".claude/scripts/project-state.sh"


class ContainerRuntime:
    """Trusted local Docker daemon and image; fixed upstream command, no model."""

    def __init__(self, provisioner: UpstreamProvisioner, image_id: str,
                 socket: Path = Path("/var/run/docker.sock")):
        if not isinstance(image_id, str) or not re.fullmatch(r"sha256:[a-f0-9]{64}", image_id):
            raise ValueError("Provide the content-addressed ID of a trusted local image")
        self.provisioner = provisioner
        self.workspaces = provisioner.workspaces
        self.image_id = image_id
        self.socket = Path(socket).expanduser().absolute()

    def _docker(self, args: list[str], cwd: Path, *, timeout=30, output=131072) -> ProcessResult:
        binary = shutil.which("docker")
        if not binary:
            raise ValueError("Docker CLI not installed")
        if not self.socket.is_socket():
            raise ValueError("Expected a local Unix Docker socket")
        return run_trusted_process([str(Path(binary).resolve()), "--host",
                                    "unix://" + str(self.socket), *args], cwd,
                                   ExecutionPolicy(timeout, output))

    @staticmethod
    def _require(result: ProcessResult, step: str) -> bytes:
        if result.status != "succeeded":
            raise ValueError(f"Docker {step} failed: {result.status} (exit {result.exit_code})")
        return result.stdout

    def _isolation(self, raw: bytes, mount: Path, uid: str) -> dict:
        entries = json.loads(raw)
        if not isinstance(entries, list) or len(entries) != 1:
            raise ValueError("Unexpected Docker inspect response")
        info = entries[0]
        host = info["HostConfig"]
        config = info["Config"]
        mounts = info.get("Mounts", [])
        bind = [m for m in mounts if m.get("Destination") == "/workspace"]
        if (info["Image"] != self.image_id or host.get("NetworkMode") != "none"
                or host.get("ReadonlyRootfs") is not True or host.get("Privileged")
                or set(host.get("CapDrop") or []) != {"ALL"} or host.get("CapAdd")
                or not any(s in ("no-new-privileges", "no-new-privileges=true")
                           for s in host.get("SecurityOpt") or [])
                or host.get("PidsLimit") != 64 or host.get("Memory") != 268435456
                or host.get("MemorySwap") != 268435456 or host.get("NanoCpus") != 1000000000
                or config.get("User") != uid or config.get("WorkingDir") != "/workspace"
                or config.get("Entrypoint") != ["/bin/bash"]
                or config.get("Cmd") != [_HELPER, "--root", "/workspace"]
                or host.get("Devices") or host.get("DeviceRequests")
                or host.get("PidMode") == "host" or host.get("IpcMode") == "host"
                or len(bind) != 1 or bind[0].get("Type") != "bind"
                or bind[0].get("RW") is not False
                or Path(bind[0].get("Source", "")).resolve() != mount.resolve()
                or any(m.get("Destination") not in ("/workspace", "/tmp") or
                       (m.get("Destination") == "/tmp" and m.get("Type") != "tmpfs")
                       for m in mounts)):
            raise ValueError("Container isolation configuration did not match policy")
        return {"network": "none", "root_read_only": True, "workspace_read_only": True,
                "user": uid, "capabilities_dropped": "ALL", "no_new_privileges": True,
                "memory_bytes": 268435456, "pids": 64, "cpus": 1}

    @staticmethod
    def _facts(raw: bytes) -> dict:
        facts = {}
        for line in raw.decode("utf-8").splitlines():
            fields = line.split("\t")
            if len(fields) != 3 or fields[0] in facts:
                raise ValueError("Invalid upstream project-state output")
            key, value, source = fields
            facts[key] = {"value": value, "source": source}
        if (not {"root", "engine", "stage", "phase", "phase_inferred"}.issubset(facts)
                or facts["root"]["value"] != "/workspace"):
            raise ValueError("Incomplete upstream project-state output")
        return facts

    def _folder(self, project_id: str, *, create=False) -> Path:
        self.workspaces.get_project(project_id)
        return _directory(self.workspaces._project(project_id) / "container-observations",
                          create=create)

    def observe(self, project_id: str) -> dict:
        """Verify and copy the clean upstream snapshot, then run one offline helper."""
        if os.name != "posix" or os.getuid() == 0:
            raise ValueError("Run as a non-root POSIX operator")
        snapshot = self.provisioner.verify(project_id)
        project = self.workspaces._project(project_id)
        observation_id = uuid4().hex
        name = "studio-x-" + observation_id
        uid = f"{os.getuid()}:{os.getgid()}"
        with tempfile.TemporaryDirectory(prefix=".container-", dir=project) as temp:
            stage = Path(temp)
            mount = stage / "workspace"
            shutil.copytree(project / "source", mount, symlinks=True)
            actual = {}
            for path in mount.rglob("*"):
                if path.is_symlink():
                    raise ValueError("Unexpected symlink in staged snapshot")
                if path.is_dir():
                    continue
                if not path.is_file():
                    raise ValueError("Unexpected staged entry")
                data = path.read_bytes()
                actual[path.relative_to(mount).as_posix()] = {
                    "sha256": hashlib.sha256(data).hexdigest(), "size": len(data),
                    "executable": bool(path.stat().st_mode & stat.S_IXUSR)}
            if actual != snapshot["files"] or "," in str(mount):
                raise ValueError("Staged snapshot or mount path invalid")
            args = ["create", "--pull=never", "--name", name, "--network=none",
                    "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges=true",
                    "--pids-limit=64", "--memory=256m", "--memory-swap=256m", "--cpus=1",
                    "--user", uid, "--env", "HOME=/tmp", "--log-driver=none",
                    "--tmpfs", "/tmp:rw,nosuid,nodev,noexec,size=64m",
                    "--mount", f"type=bind,src={mount},dst=/workspace,readonly",
                    "--workdir", "/workspace", "--entrypoint", "/bin/bash",
                    self.image_id, _HELPER, "--root", "/workspace"]
            created = False
            try:
                self._require(self._docker(args, stage), "create")
                created = True
                isolation = self._isolation(self._require(
                    self._docker(["inspect", name], stage), "inspect"), mount, uid)
                result = self._docker(["start", "-a", name], stage, timeout=30, output=65536)
            finally:
                # The Docker CLI process is not the container. Always remove the
                # container by its unique name, even if attach timed out.
                cleanup = self._docker(["rm", "-f", name], stage)
                if cleanup.status != "succeeded" and (created or b"No such container" not in cleanup.stderr):
                    raise ValueError(f"Container cleanup not confirmed; inspect local Docker container {name}")
            facts = self._facts(result.stdout) if result.status == "succeeded" else {}
        receipt = _sealed({"schema_version": 1, "id": observation_id, "project_id": project_id,
                           "mode": _MODE, "revision": snapshot["revision"],
                           "snapshot_sha256": _sealed(snapshot)["sha256"], "image_id": self.image_id,
                           "helper": _HELPER, "isolation": isolation, "container_removed": True,
                           "status": result.status, "exit_code": result.exit_code,
                           "stdout_b64": base64.b64encode(result.stdout).decode("ascii"),
                           "stderr_b64": base64.b64encode(result.stderr).decode("ascii"),
                           "facts": facts, "model_invoked": False, "created_at": _now()})
        _publish(self._folder(project_id, create=True) / f"{observation_id}.json", receipt)
        return receipt

    def get(self, project_id: str, observation_id: str) -> dict:
        """Read a saved observation; hashes detect accidental edits, not malicious owners."""
        name = _run_id(observation_id)
        record = _read(self._folder(project_id) / f"{name}.json")
        _verify(record)
        if (record.get("id"), record.get("project_id"), record.get("mode")) != (name, project_id, _MODE):
            raise ValueError("Observation identity mismatch")
        if record.get("model_invoked") is not False:
            raise ValueError("Unexpected observation mode")
        return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--checkout", type=Path, default=Path.cwd())
    parser.add_argument("--image-id", required=True)
    parser.add_argument("--socket", type=Path, default=Path("/var/run/docker.sock"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("observe").add_argument("project_id")
    show = commands.add_parser("show")
    show.add_argument("project_id")
    show.add_argument("observation_id")
    args = parser.parse_args()
    try:
        runtime = ContainerRuntime(UpstreamProvisioner(WorkspaceStore(args.root), args.checkout),
                                   args.image_id, args.socket)
        result = (runtime.observe(args.project_id) if args.command == "observe"
                  else runtime.get(args.project_id, args.observation_id))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"container observation error: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result.get("status") == "succeeded" else 1


if __name__ == "__main__":
    raise SystemExit(main())
