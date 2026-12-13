"""Build a stable project index for list, search, and automation."""
from __future__ import annotations

from pathlib import Path

from bio_scroll.records.discovery import discover_records
from bio_scroll.records.lifecycle import history_entries

SCHEMA_VERSION = "1.0"


def _relative(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def _title(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return ""
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip().split("——", 1)[-1].strip()
    return ""


def _manifest(root: Path, record: Path, declared: str) -> tuple[str, bool]:
    if not declared:
        return "", False
    path = Path(declared).expanduser()
    if not path.is_absolute():
        path = record.parent / path
    path = path.resolve()
    return _relative(root, path), path.is_file()


def _history_count(path: Path) -> int:
    try:
        return sum(
            entry.get("state", "committed") == "committed"
            for entry in history_entries(path)
        )
    except (OSError, ValueError):
        return 0


def _entry(root: Path, path: Path, fm: dict[str, str]) -> dict:
    declared = (fm.get("manifest") or fm.get("manifest_path") or "").strip()
    manifest, manifest_exists = _manifest(root, path, declared)
    status = (fm.get("status") or "").strip()
    return {
        "record_id": (fm.get("record_id") or "").strip(),
        "date": (fm.get("date") or "").strip(),
        "experiment_type": (fm.get("experiment_type") or "").strip(),
        "status": status,
        "recorder": (fm.get("recorder") or "").strip(),
        "title": _title(path),
        "path": _relative(root, path),
        "manifest": manifest,
        "manifest_exists": manifest_exists,
        "finalized": status == "定稿",
        "history_count": _history_count(path),
    }


def build_index(directory: Path) -> dict:
    """Return a read-only, project-relative index of discovered records."""
    root = Path(directory).expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"PROJECT_NOT_FOUND: {root}")
    discovery = discover_records(root)
    entries = [_entry(root, path, fm) for path, fm in discovery["records"]]
    entries.sort(key=lambda entry: entry["path"])
    draft = sum(entry["status"] == "草稿" for entry in entries)
    finalized = sum(entry["finalized"] for entry in entries)
    return {
        "schema_version": SCHEMA_VERSION,
        "root": str(root),
        "summary": {
            "records": len(entries),
            "files_scanned": discovery["files_scanned"],
            "files_failed": discovery["files_failed"],
            "scan_complete": discovery["scan_complete"],
            "draft": draft,
            "finalized": finalized,
            "other": len(entries) - draft - finalized,
            "manifests": sum(bool(entry["manifest"]) for entry in entries),
            "history_snapshots": sum(entry["history_count"] for entry in entries),
        },
        "records": entries,
    }


def search_project(directory: Path, query: str) -> dict:
    """Search Markdown content; return one stable result per record."""
    needle = query.strip()
    if not needle:
        raise ValueError("SEARCH_QUERY_EMPTY: provide a non-empty query")
    index = build_index(directory)
    root = Path(index["root"])
    folded = needle.casefold()
    matches = []
    for entry in index["records"]:
        path = root / entry["path"]
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as exc:
            raise ValueError(f"PROJECT_SCAN_ERROR: {exc}") from exc
        line_number = 0
        excerpt = ""
        for number, line in enumerate(text.splitlines(), 1):
            if folded in line.casefold():
                line_number = number
                excerpt = " ".join(line.strip().split())[:240]
                break
        if not line_number:
            continue
        matches.append(
            {
                "record_id": entry["record_id"],
                "date": entry["date"],
                "experiment_type": entry["experiment_type"],
                "status": entry["status"],
                "path": entry["path"],
                "title": entry["title"],
                "line": line_number,
                "excerpt": excerpt,
            }
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "root": index["root"],
        "query": needle,
        "summary": {"records": index["summary"]["records"], "matches": len(matches)},
        "matches": matches,
    }
