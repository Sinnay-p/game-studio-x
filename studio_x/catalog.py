"""Read-only inventory of conventional upstream agent and skill entrypoints."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def discover(root: Path) -> dict[str, Any]:
    """Return a deterministic, path-derived catalogue; never execute entrypoints.

    A missing root or symlinked candidate is invalid. Digests cover only the
    entrypoint bytes, not transitive dependencies or execution configuration.
    """
    root = Path(root).resolve(strict=True)
    claude = root / ".claude"
    agents = claude / "agents"
    skills = claude / "skills"
    for directory in (claude, agents, skills):
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError(f"Expected regular catalogue directory: {directory}")

    entries = []
    candidates = []
    for path in sorted(agents.iterdir()):
        if path.suffix == ".md":
            candidates.append(("agent", path.stem, path))
    for directory in sorted(skills.iterdir()):
        if directory.is_symlink():
            raise ValueError(f"Symlinked skill directory: {directory}")
        if directory.is_dir():
            path = directory / "SKILL.md"
            if path.exists() or path.is_symlink():
                candidates.append(("skill", directory.name, path))

    for kind, name, path in candidates:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected regular catalogue file: {path}")
        entries.append({
            "id": f"{kind}:{name}",
            "kind": kind,
            "path": path.relative_to(root).as_posix(),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        })
    return {"schema_version": 1, "entries": sorted(entries, key=lambda e: e["id"])}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    try:
        result = discover(args.root)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"catalogue error: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
