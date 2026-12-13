"""Discover Markdown records without treating plans as records."""
from __future__ import annotations

from pathlib import Path

from bio_scroll.core.frontmatter import parse_frontmatter

PLAN_TYPES = {"experiment-plan", "plan"}


def discover_records(directory: Path) -> dict[str, object]:
    """Scan a project without letting one unreadable Markdown file abort the batch."""
    root = Path(directory).expanduser().resolve()
    records: list[tuple[Path, dict[str, str]]] = []
    errors: list[dict[str, str]] = []
    files_scanned = 0

    for path in sorted(root.rglob("*.md")):
        if any(part.startswith(".") for part in path.relative_to(root).parts):
            continue
        files_scanned += 1
        try:
            text = path.read_text(encoding="utf-8")
            fm, _ = parse_frontmatter(text)
        except (OSError, UnicodeError) as exc:
            errors.append({
                "code": "RECORD_FILE_UNREADABLE",
                "location": path.relative_to(root).as_posix(),
                "message": str(exc),
            })
            continue
        if str(fm.get("doc_type", "")).strip().lower() in PLAN_TYPES:
            continue
        if "record_id" in fm or "experiment_type" in fm:
            records.append((path, fm))

    return {
        "root": root,
        "records": records,
        "files_scanned": files_scanned,
        "files_failed": len(errors),
        "scan_complete": not errors,
        "errors": errors,
    }


def record_files(directory: Path):
    """Yield record paths and their front matter, preserving the old API."""
    yield from discover_records(directory)["records"]
