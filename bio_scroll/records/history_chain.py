"""Record-level and project-level revision chain analysis."""
from __future__ import annotations

import hashlib
from pathlib import Path

from bio_scroll.core.frontmatter import RECORD_ID, parse_frontmatter
from bio_scroll.core.lifecycle import final_marker_path, read_final_marker
from bio_scroll.core.validation import ValidationIssue, make_issue
from bio_scroll.records.discovery import discover_records
from bio_scroll.records.history import verify_history


def _relative(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def record_chain(record: Path, root: Path | None = None) -> dict[str, object]:
    """Build a read-only revision chain for one live record."""
    record = record.expanduser().resolve()
    root = root or record.parent
    root = root.expanduser().resolve()
    issues: list[ValidationIssue] = []

    try:
        text = record.read_text(encoding="utf-8")
        fm, _ = parse_frontmatter(text)
    except (OSError, UnicodeError) as exc:
        return {
            "path": _relative(root, record),
            "issues": [make_issue(str(exc), code="RECORD_READ_ERROR", location=_relative(root, record)).to_dict()],
            "snapshots": [],
        }

    rid = (fm.get("record_id") or "").strip()
    if not RECORD_ID.fullmatch(rid):
        issues.append(make_issue("Record history needs a valid record_id", code="RECORD_ID_MISSING", location=_relative(root, record)))
        return {"path": _relative(root, record), "record_id": rid, "issues": [issue.to_dict() for issue in issues], "snapshots": []}

    marker = final_marker_path(record, rid)
    marker_payload = read_final_marker(record, rid) if marker.exists() else None
    declared = (fm.get("manifest") or fm.get("manifest_path") or "").strip()
    manifest = (record.parent / declared).resolve() if declared else None
    manifest_sha = hashlib.sha256(manifest.read_bytes()).hexdigest() if manifest and manifest.is_file() else ""

    entries: list[dict] = list(history_entries(record))

    committed = [entry for entry in entries if entry.get("state") == "committed"]
    marker_sha = str(marker_payload.get("sha256", "")) if marker_payload else ""
    linked_version = ""
    if marker_sha:
        matches = [entry["version"] for entry in committed if entry.get("sha256") == marker_sha]
        if matches:
            linked_version = matches[0]
        elif marker_payload is not None:
            issues.append(
                make_issue(
                    "Final marker hash is not linked to any committed snapshot",
                    code="HISTORY_MARKER_UNLINKED",
                    severity="error",
                    location=_relative(root, record),
                    hint="Review the final marker and history snapshots; do not rewrite immutable snapshots.",
                )
            )

    verify_issues = verify_history(record, base=root)
    issues.extend(verify_issues)

    operations = {entry.get("operation", "") for entry in entries}
    if "finalize" in operations and len(entries) < 2:
        issues.append(
            make_issue(
                "Finalization transaction is missing its pre- or post-finalization snapshot",
                code="HISTORY_MISSING_INTERMEDIATE",
                severity="warning",
                location=_relative(root, record),
            )
        )

    return {
        "record_id": rid,
        "path": _relative(root, record),
        "status": str(fm.get("status", "")),
        "live_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "marker_sha256": marker_sha,
        "manifest_sha256": manifest_sha,
        "marker_linked_version": linked_version,
        "snapshots": entries,
        "issues": [issue.to_dict() for issue in issues],
    }


def history_entries(record: Path) -> list[dict[str, object]]:
    """Import history entries without creating a circular lifecycle dependency."""
    from bio_scroll.records.lifecycle import history_entries as entries

    return entries(record)


def project_chain(directory: Path) -> dict[str, object]:
    """Analyze all live records and orphan history directories in a project."""
    root = directory.expanduser().resolve()
    discovery = discover_records(root)
    records: list[dict[str, object]] = []
    record_ids: set[str] = set()
    issues: list[dict[str, object]] = []

    for path, fm in discovery["records"]:
        rid = (fm.get("record_id") or "").strip()
        record_ids.add(rid)
        chain = record_chain(path, root)
        records.append(chain)
        issues.extend(chain.get("issues", []))

    orphan_dirs: list[str] = []
    history_dirs: list[Path] = []
    for history_root in (path for path in root.rglob(".bioscroll/history") if path.is_dir()):
        history_dirs.extend(path for path in history_root.iterdir() if path.is_dir())
    for record_dir in sorted(history_dirs):
        if record_dir.name not in record_ids:
            orphan_dirs.append(record_dir.name)
            issues.append(
                make_issue(
                    f"History directory has no matching live record: {record_dir.name}",
                    code="HISTORY_ORPHAN",
                    severity="warning",
                    location=_relative(root, record_dir),
                ).to_dict()
            )

    return {
        "root": str(root),
        "summary": {
            "records": len(records),
            "snapshots": sum(len(entry.get("snapshots", [])) for entry in records),
            "orphan_history_dirs": len(orphan_dirs),
            "issues": len(issues),
        },
        "records": records,
        "orphan_history_dirs": orphan_dirs,
        "issues": issues,
    }
