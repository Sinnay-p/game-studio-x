"""Validate upstream entrypoint metadata without executing any instructions."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

import yaml

from studio_x.catalog import discover


class _UniqueLoader(yaml.SafeLoader):
    """Reject duplicate keys rather than silently accepting the last value."""


def _mapping(loader, node):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)
        if not isinstance(key, str) or key in result:
            raise ValueError(f"Invalid or duplicate metadata key: {key!r}")
        result[key] = loader.construct_object(value_node)
    return result


_UniqueLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping
)


def _metadata(raw: bytes) -> dict[str, Any]:
    lines = raw.decode("utf-8-sig").splitlines()
    if not lines or lines[0] != "---":
        raise ValueError("Missing YAML frontmatter")
    try:
        end = lines.index("---", 1)
    except ValueError as exc:
        raise ValueError("Unterminated YAML frontmatter") from exc
    # Reject aliases and anchors: metadata needs no graph or recursive objects.
    source = "\n".join(lines[1:end])
    if len(source) > 65536:
        raise ValueError("Frontmatter exceeds size limit")
    if any(isinstance(token, (yaml.tokens.AliasToken, yaml.tokens.AnchorToken))
           for token in yaml.scan(source)):
        raise ValueError("YAML anchors and aliases are not supported")
    value = yaml.load(source, Loader=_UniqueLoader)
    if not isinstance(value, dict):
        raise ValueError("Expected metadata mapping")
    return value


def validate_catalogue(root: Path) -> dict[str, Any]:
    root = Path(root).resolve(strict=True)
    entries = []
    for entry in discover(root)["entries"]:
        path = root / entry["path"]
        try:
            if path.is_symlink() or not path.is_file():
                raise ValueError("Expected regular entrypoint")
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
                raise ValueError("Entrypoint changed during validation")
            meta = _metadata(raw)
            name = entry["id"].split(":", 1)[1]
            if meta.get("name") != name:
                raise ValueError(f"Expected metadata name {name!r}")
            description = meta.get("description")
            if not isinstance(description, str) or not description.strip():
                raise ValueError("Expected non-empty description")
            model = meta.get("model")
            if model is not None and not isinstance(model, str):
                raise ValueError("Expected model string")
            disabled = meta.get("disable-model-invocation", False)
            if not isinstance(disabled, bool):
                raise ValueError("Expected boolean disable-model-invocation")
            # A narrowly defined alias convention, not a general body parser.
            tools = meta.get("allowed-tools")
            match = (re.fullmatch(r"Skill\(([a-z0-9-]+)\)", tools.strip())
                     if isinstance(tools, str) and disabled and entry["kind"] == "skill"
                     else None)
            entries.append({**entry, "name": name, "description": description,
                            "model": model, "alias_of": f"skill:{match[1]}" if match else None,
                            "execution_status": "not_authorized"})
        except (ValueError, UnicodeError, yaml.YAMLError) as exc:
            raise ValueError(f"{entry['path']}: {exc}") from exc
    by_id = {entry["id"]: entry for entry in entries}
    for entry in entries:
        seen = {entry["id"]}
        target = entry["alias_of"]
        while target is not None:
            if target not in by_id:
                raise ValueError(f"{entry['id']}: missing alias target {target}")
            if target in seen:
                raise ValueError(f"{entry['id']}: cyclic alias")
            seen.add(target)
            target = by_id[target]["alias_of"]
    return {"schema_version": 1, "entries": entries}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    try:
        result = validate_catalogue(args.root)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"metadata error: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
