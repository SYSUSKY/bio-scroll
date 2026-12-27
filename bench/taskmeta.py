"""Optional task-package metadata: pair definitions, allowed changes, protected artifacts.

These files live inside the frozen task directory, so they are covered by
``task_digest`` and cannot change after a study plan freezes the task hash.
"""
from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path
from typing import Any

PAIR_ROLES = ("A", "B")
CHANGE_KINDS = ("added", "removed", "modified")
TASK_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


def _load_object(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path.name} must be valid JSON") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"{path.name} must contain an object")
    return payload


def _string_list(value: Any, label: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) and item.strip() for item in value):
        raise ValueError(f"{label} must be a non-empty-string array")
    return [item.strip() for item in value]


def _relative_pattern(pattern: str, label: str) -> str:
    normalized = pattern.replace("\\", "/")
    path = Path(normalized)
    if path.is_absolute() or ".." in path.parts or normalized.startswith("./"):
        raise ValueError(f"{label} contains an unsafe relative path: {pattern}")
    return normalized


def load_allowed_changes(task_dir: Path, expected_state: dict[str, Any]) -> dict[str, list[str]] | None:
    """Load optional allowed-changes.json and reconcile it with expected-state.

    The standalone file, when present, is authoritative and must agree with
    expected-state.json's allowed_changes if that field is also present.
    """
    path = task_dir / "allowed-changes.json"
    existing = expected_state.get("allowed_changes")
    if not path.is_file():
        if existing is None:
            return None
        if not isinstance(existing, dict):
            raise ValueError("expected-state allowed_changes must be an object")
        return existing
    data = _load_object(path)
    if set(data) != set(CHANGE_KINDS):
        raise ValueError("allowed-changes.json must contain exactly added, removed, modified")
    normalized = {}
    for kind in CHANGE_KINDS:
        patterns = _string_list(data.get(kind), f"allowed-changes.json {kind}")
        normalized[kind] = [_relative_pattern(pattern, f"allowed-changes.json {kind}") for pattern in patterns]
    if existing is not None and existing != normalized:
        raise ValueError("allowed-changes.json conflicts with expected-state.json allowed_changes")
    return normalized


def load_protected_artifacts(task_dir: Path) -> list[str] | None:
    """Load optional protected-artifacts.json: files that must not be changed."""
    path = task_dir / "protected-artifacts.json"
    if not path.is_file():
        return None
    data = _load_object(path)
    if set(data) != {"paths"}:
        raise ValueError("protected-artifacts.json must contain exactly paths")
    paths = _string_list(data.get("paths"), "protected-artifacts.json paths")
    if not paths:
        raise ValueError("protected-artifacts.json paths must not be empty")
    unique = []
    for pattern in paths:
        normalized = _relative_pattern(pattern, "protected-artifacts.json paths")
        if normalized not in unique:
            unique.append(normalized)
    return unique


def protected_artifact_violations(
    before: dict[str, Any], diff: dict[str, Any], patterns: list[str]
) -> list[str]:
    """Return protected pre-existing files that were modified or removed."""
    before_paths = [entry["path"] for entry in before.get("files", [])]
    changed = set(diff.get("modified", [])) | set(diff.get("removed", []))
    violations = []
    for path in before_paths:
        if any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns) and path in changed:
            kind = "modified" if path in diff.get("modified", []) else "removed"
            violations.append(f"{kind}:{path}")
    return sorted(set(violations))


def load_pair_definition(task_dir: Path, task_id: str) -> dict[str, str] | None:
    """Load optional pair-definition.json for a paired task contrast (A/B)."""
    path = task_dir / "pair-definition.json"
    if not path.is_file():
        return None
    data = _load_object(path)
    required = ("pair_id", "pair_role", "contrast", "sibling_task_id")
    missing = [field for field in required if field not in data]
    if missing:
        raise ValueError("pair-definition.json requires " + ", ".join(required))
    for field in required:
        if not isinstance(data[field], str) or not data[field].strip():
            raise ValueError(f"pair-definition.json {field} must be a non-empty string")
    if data["pair_role"] not in PAIR_ROLES:
        raise ValueError("pair-definition.json pair_role must be A or B")
    sibling = data["sibling_task_id"].strip()
    if not TASK_ID.fullmatch(sibling):
        raise ValueError("pair-definition.json sibling_task_id is not a valid task id")
    if sibling == task_id:
        raise ValueError("pair-definition.json sibling_task_id must differ from the task id")
    return {
        "pair_id": data["pair_id"].strip(),
        "pair_role": data["pair_role"],
        "contrast": data["contrast"].strip(),
        "sibling_task_id": sibling,
    }