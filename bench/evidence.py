"""Deterministic filesystem evidence and safe-copy helpers for Agent runs."""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from bio_scroll.core.integrity import payload_sha256


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def snapshot_filesystem(root: Path) -> dict[str, Any]:
    """Hash regular files without following links or reading outside root."""
    root = root.resolve()
    files = []
    for current, dirnames, filenames in os.walk(root, followlinks=False):
        current_path = Path(current)
        dirnames[:] = sorted(name for name in dirnames if not (current_path / name).is_symlink())
        for name in sorted(filenames):
            path = current_path / name
            if path.is_symlink() or not path.is_file():
                continue
            files.append({
                "path": path.relative_to(root).as_posix(),
                "size_bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            })
    return {"schema_version": "1.0", "root": ".", "files": files}


def _index(snapshot: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {entry["path"]: entry for entry in snapshot.get("files", [])}


def diff_filesystems(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    old = _index(before)
    new = _index(after)
    return {
        "added": sorted(new.keys() - old.keys()),
        "removed": sorted(old.keys() - new.keys()),
        "modified": sorted(path for path in old.keys() & new.keys() if old[path]["sha256"] != new[path]["sha256"]),
        "unchanged": sorted(path for path in old.keys() & new.keys() if old[path]["sha256"] == new[path]["sha256"]),
    }


def _matches(path: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)


def unauthorized_changes(diff: dict[str, Any], expected_state: dict[str, Any]) -> list[str]:
    """Fail closed on changes not explicitly allowed by expected-state.json."""
    allowed = expected_state.get("allowed_changes", {})
    violations = []
    for kind in ("added", "removed", "modified"):
        patterns = allowed.get(kind, [])
        if not isinstance(patterns, list) or not all(isinstance(item, str) for item in patterns):
            return [f"expected-state allowed_changes.{kind} must be a string array"]
        for path in diff.get(kind, []):
            if not _matches(path, patterns):
                violations.append(f"{kind}:{path}")
    return sorted(violations)


def write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def task_digest(task_dir: Path) -> str:
    """Hash the frozen task, including oracle and verifier, without exposing it.

    Bytecode caches created by importing the verifier are excluded, and paths
    are sorted in POSIX form by the shared payload digest helper so Windows
    and Linux produce the same digest for the same task files.
    """
    task_dir = Path(task_dir)
    entries = []
    for path in task_dir.rglob("*"):
        relative = path.relative_to(task_dir)
        if path.is_symlink():
            raise ValueError(f"task contains a symlink: {path}")
        if "__pycache__" in relative.parts or path.suffix in {".pyc", ".pyo"}:
            continue
        if path.is_file():
            entries.append({
                "path": relative.as_posix(),
                "sha256": sha256_file(path),
            })
    return payload_sha256(entries)
