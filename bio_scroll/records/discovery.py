"""Discover Markdown records without treating plans as records."""
from __future__ import annotations

from pathlib import Path

from bio_scroll.core.frontmatter import parse_frontmatter


def record_files(directory: Path):
    """Yield record paths and their front matter."""
    for path in sorted(directory.rglob("*.md")):
        if any(s.startswith(".") for s in path.relative_to(directory).parts):
            continue
        fm, _ = parse_frontmatter(path.read_text(encoding="utf-8"))
        if fm.get("doc_type", "").strip().lower() in {"experiment-plan", "plan"}:
            continue
        if "record_id" in fm or "experiment_type" in fm:
            yield path, fm
