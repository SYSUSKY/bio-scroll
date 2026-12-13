"""Validate bundled JSON files parse as UTF-8 JSON."""
from __future__ import annotations

import json
from pathlib import Path

from bio_scroll.core.paths import SKILL_DIR

IGNORE_DIRS = {".git", "__pycache__", "release-dist", ".ruff_cache", ".venv", "venv"}


def json_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*.json"):
        if any(part in IGNORE_DIRS for part in path.parts):
            continue
        files.append(path)
    return sorted(files)


def collect_errors(root: Path = SKILL_DIR) -> list[str]:
    errors: list[str] = []
    for path in json_files(root):
        try:
            json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{path.relative_to(root)}: {exc}")
    return errors


def main() -> int:
    errors = collect_errors()
    if errors:
        print("JSON validation failed:")
        for error in errors:
            print(f"  - {error}")
        return 1
    print("JSON validation passed.")
    return 0
