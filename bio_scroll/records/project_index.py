"""Build a stable project index for list, search, and automation."""
from __future__ import annotations

from pathlib import Path

from bio_scroll.records.project_snapshot import ProjectSnapshot, load_snapshot

SCHEMA_VERSION = "1.0"
EXCERPT_LIMIT = 320


def _relative(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def _manifest(root: Path, record: Path, declared: str) -> tuple[str, bool]:
    if not declared:
        return "", False
    path = Path(declared).expanduser()
    if not path.is_absolute():
        path = record.parent / path
    path = path.resolve()
    return _relative(root, path), path.is_file()


def _entry(root: Path, record) -> dict:
    declared = (record.fm.get("manifest") or record.fm.get("manifest_path") or "").strip()
    manifest, manifest_exists = _manifest(root, record.path, declared)
    status = (record.fm.get("status") or "").strip()
    return {
        "record_id": (record.fm.get("record_id") or "").strip(),
        "date": (record.fm.get("date") or "").strip(),
        "experiment_type": (record.fm.get("experiment_type") or "").strip(),
        "status": status,
        "recorder": (record.fm.get("recorder") or "").strip(),
        "title": record.title(),
        "path": record.relative_path,
        "manifest": manifest,
        "manifest_exists": manifest_exists,
        "finalized": status == "定稿",
        "history_count": record.history_count(),
    }


def build_index(
    directory: Path,
    *,
    snapshot: ProjectSnapshot | None = None,
    body_policy: str = "metadata",
) -> dict:
    """Return a read-only, project-relative index of discovered records."""
    root = Path(directory).expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"PROJECT_NOT_FOUND: {root}")
    if snapshot is None:
        snapshot = load_snapshot(root, body_policy=body_policy)
    entries = [_entry(root, record) for record in snapshot.records]
    entries.sort(key=lambda entry: entry["path"])
    draft = sum(entry["status"] == "草稿" for entry in entries)
    finalized = sum(entry["finalized"] for entry in entries)
    return {
        "schema_version": SCHEMA_VERSION,
        "root": str(root),
        "summary": {
            "records": len(entries),
            "files_scanned": snapshot.files_scanned,
            "files_failed": snapshot.files_failed,
            "scan_complete": snapshot.scan_complete,
            "draft": draft,
            "finalized": finalized,
            "other": len(entries) - draft - finalized,
            "manifests": sum(bool(entry["manifest"]) for entry in entries),
            "history_snapshots": sum(entry["history_count"] for entry in entries),
        },
        "records": entries,
    }


def _trimmed_line(line: str) -> str:
    return " ".join(line.strip().split())


def _excerpt(line: str, start: int, end: int) -> str:
    if len(line) <= EXCERPT_LIMIT:
        return _trimmed_line(line)
    left = max(0, start - 40)
    right = min(len(line), end + 40)
    excerpt = line[left:right]
    if left > 0:
        excerpt = "…" + excerpt
    if right < len(line):
        excerpt = excerpt + "…"
    return _trimmed_line(excerpt)


def _match_line(
    lines: list[str],
    folded: str,
    *,
    case_sensitive: bool,
) -> tuple[int, int, int, int]:
    for number, line in enumerate(lines, 1):
        haystack = line if case_sensitive else line.casefold()
        start = haystack.find(folded)
        if start >= 0:
            end = start + len(folded)
            return number, start, end, sum(
                1 for item in lines if folded in (item if case_sensitive else item.casefold())
            )
    return 0, 0, 0, 0


def search_project(
    directory: Path,
    query: str,
    *,
    snapshot: ProjectSnapshot | None = None,
    context_lines: int = 1,
    limit: int = 20,
    case_sensitive: bool = False,
) -> dict:
    """Search Markdown content; return one stable result per record."""
    needle = query.strip()
    if not needle:
        raise ValueError("SEARCH_QUERY_EMPTY: provide a non-empty query")
    root = Path(directory).expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"PROJECT_NOT_FOUND: {root}")
    if context_lines < 0:
        raise ValueError("SEARCH_CONTEXT_INVALID: context lines must not be negative")
    if limit < 1:
        raise ValueError("SEARCH_LIMIT_INVALID: limit must be at least 1")

    if snapshot is None:
        snapshot = load_snapshot(root, body_policy="text")
    index = build_index(root, snapshot=snapshot, body_policy="text")
    folded = needle if case_sensitive else needle.casefold()
    matches = []

    for entry in index["records"]:
        record = snapshot.record_by_path(root / entry["path"])
        if record is None:
            continue
        lines = record.text().splitlines()
        line_number, start, end, match_count = _match_line(
            lines,
            folded,
            case_sensitive=case_sensitive,
        )
        if not line_number:
            continue
        matched_text = lines[line_number - 1][start:end]
        before_index = line_number - 1 - context_lines
        after_index = line_number - 1 + context_lines
        matches.append(
            {
                "record_id": entry["record_id"],
                "date": entry["date"],
                "experiment_type": entry["experiment_type"],
                "status": entry["status"],
                "path": entry["path"],
                "title": entry["title"],
                "line": line_number,
                "excerpt": _excerpt(lines[line_number - 1], start, end),
                "match_count": match_count,
                "matched_text": matched_text,
                "match_start": start,
                "match_end": end,
                "context_before": _trimmed_line(lines[before_index]) if before_index >= 0 else "",
                "context_after": _trimmed_line(lines[after_index]) if after_index < len(lines) else "",
            }
        )
        if len(matches) >= limit:
            break

    return {
        "schema_version": SCHEMA_VERSION,
        "root": str(root),
        "query": needle,
        "summary": {"records": index["summary"]["records"], "matches": len(matches)},
        "matches": matches,
    }
