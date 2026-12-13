"""Validate relative Markdown links in the bundled skill."""
from __future__ import annotations

import re
from pathlib import Path

from bio_scroll.core.paths import SKILL_DIR

LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
EXTERNAL_SCHEMES = {"http:", "https:", "ftp:", "ftps:", "mailto:", "data:", "tel:"}
IGNORE_DIRS = {".git", "__pycache__", "release-dist", ".ruff_cache", ".venv", "venv"}


def markdown_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*.md"):
        if any(part in IGNORE_DIRS for part in path.parts):
            continue
        files.append(path)
    return sorted(files)


def strip_code_fences(text: str) -> str:
    lines: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            lines.append(line)
    return "\n".join(lines)


def collect_errors(root: Path = SKILL_DIR) -> list[str]:
    errors: list[str] = []
    for md_path in markdown_files(root):
        text = strip_code_fences(md_path.read_text(encoding="utf-8"))
        for target in LINK_RE.findall(text):
            target = target.strip()
            if not target or target.startswith("#"):
                continue
            scheme = target.split(":", 1)[0].lower() + ":"
            if scheme in EXTERNAL_SCHEMES:
                continue
            target_path, _, _anchor = target.partition("#")
            if not target_path:
                continue
            resolved = (md_path.parent / target_path).resolve()
            try:
                resolved.relative_to(root.resolve())
            except ValueError:
                errors.append(f"{md_path.relative_to(root)}: link escapes skill directory: {target}")
                continue
            if not resolved.exists():
                errors.append(f"{md_path.relative_to(root)}: missing link target: {target}")
    return errors


def main() -> int:
    errors = collect_errors()
    if errors:
        print("Markdown link validation failed:")
        for error in errors:
            print(f"  - {error}")
        return 1
    print("Markdown link validation passed.")
    return 0
