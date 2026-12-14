"""Record-level and project-level revision chain analysis."""
from __future__ import annotations

import hashlib
from pathlib import Path

from bio_scroll.core.frontmatter import RECORD_ID, parse_frontmatter
from bio_scroll.core.lifecycle import final_marker_path, read_final_marker
from bio_scroll.core.paths import require_record_file
from bio_scroll.core.validation import ValidationIssue, make_issue
from bio_scroll.records.history import verify_history
from bio_scroll.records.project_snapshot import ProjectSnapshot, load_snapshot
from bio_scroll.records.workspace import project_root


def _relative(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def record_chain(
    record: Path,
    root: Path | None = None,
    *,
    snapshot: ProjectSnapshot | None = None,
) -> dict[str, object]:
    """Build a read-only revision chain for one live record."""
    record = require_record_file(record).expanduser().resolve()
    root = root or record.parent
    root = root.expanduser().resolve()
    issues: list[ValidationIssue] = []
    cached = snapshot.record_by_path(record) if snapshot is not None else None

    if cached is not None:
        text = cached.text()
        fm = dict(cached.fm)
    else:
        try:
            text = record.read_text(encoding="utf-8")
            fm, _ = parse_frontmatter(text)
        except (OSError, UnicodeError) as exc:
            return {
                "schema_version": "1.0",
                "path": _relative(root, record),
                "issues": [make_issue(str(exc), code="RECORD_READ_ERROR", location=_relative(root, record)).to_dict()],
                "snapshots": [],
            }

    rid = (fm.get("record_id") or "").strip()
    if not RECORD_ID.fullmatch(rid):
        issues.append(make_issue("Record history needs a valid record_id", code="RECORD_ID_MISSING", location=_relative(root, record)))
        return {"schema_version": "1.0", "path": _relative(root, record), "record_id": rid, "issues": [issue.to_dict() for issue in issues], "snapshots": []}

    marker = final_marker_path(record, rid)
    marker_payload = read_final_marker(record, rid) if marker.exists() else None
    declared = (fm.get("manifest") or fm.get("manifest_path") or "").strip()
    manifest = (record.parent / declared).resolve() if declared else None
    manifest_sha = hashlib.sha256(manifest.read_bytes()).hexdigest() if manifest and manifest.is_file() else ""

    entries: list[dict] = cached.history_entries() if cached is not None else list(history_entries(record))
    entries.sort(key=lambda entry: str(entry.get("version", "")))
    for index, entry in enumerate(entries):
        entry["previous_version"] = entries[index - 1]["version"] if index else ""
        entry["next_version"] = entries[index + 1]["version"] if index + 1 < len(entries) else ""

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

    grouped: dict[str, list[dict]] = {}
    for entry in entries:
        transaction_id = str(entry.get("transaction_id", "")).strip()
        if transaction_id:
            grouped.setdefault(transaction_id, []).append(entry)
    flagged: set[str] = set()
    for transaction_id, group in sorted(grouped.items()):
        operations = {str(item.get("operation", "")) for item in group}
        # A finalize transaction writes both pre- and post-state snapshots.
        # Amend intentionally writes only its pre-state snapshot; the live
        # record is the post-state until the next finalize.
        if "finalize" in operations and len(group) < 2:
            flagged.add(transaction_id)
            issues.append(
                make_issue(
                    f"Transaction {transaction_id} is missing its pre- or post-state snapshot",
                    code="HISTORY_MISSING_INTERMEDIATE",
                    severity="warning",
                    location=_relative(root, record),
                    hint="Restore the missing snapshot from a verified backup; do not rewrite history.",
                )
            )

    for transaction_id, version in _missing_transaction_snapshots(root, record, entries):
        if transaction_id in flagged:
            continue
        issues.append(
            make_issue(
                f"Transaction {transaction_id} references a snapshot that is missing: {version}",
                code="HISTORY_MISSING_INTERMEDIATE",
                severity="warning",
                location=_relative(root, record),
                hint="Restore the missing snapshot from a verified backup; do not rewrite history.",
            )
        )

    return {
        "schema_version": "1.0",
        "record_id": rid,
        "path": _relative(root, record),
        "status": str(fm.get("status", "")),
        "live_sha256": hashlib.sha256(
            cached.raw_bytes() if cached is not None else record.read_bytes()
        ).hexdigest(),
        "marker_sha256": marker_sha,
        "manifest_sha256": manifest_sha,
        "marker_linked_version": linked_version,
        "snapshots": entries,
        "issues": [issue.to_dict() for issue in issues],
    }


def _missing_transaction_snapshots(
    root: Path,
    record: Path,
    entries: list[dict],
) -> list[tuple[str, str]]:
    """Return committed transaction snapshots whose history file is gone."""
    import json

    from bio_scroll.records.transactions import txn_directory

    project = project_root(record.parent)
    txn_dir = txn_directory(project)
    if not txn_dir.is_dir():
        return []
    record_relative = _relative(project, record)
    existing = {str(entry.get("version", "")) for entry in entries}
    missing: list[tuple[str, str]] = []
    for path in sorted(txn_dir.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        if not isinstance(payload, dict):
            continue
        if str(payload.get("record_path", "")).replace("\\", "/") != record_relative:
            continue
        if str(payload.get("state", "")) != "committed":
            continue
        transaction_id = str(payload.get("transaction_id", path.stem))
        for item in payload.get("snapshots", []):
            if not isinstance(item, dict):
                continue
            version = str(item.get("version", ""))
            if version and version not in existing:
                missing.append((transaction_id, version))
    return missing


def history_entries(record: Path) -> list[dict[str, object]]:
    """Import history entries without creating a circular lifecycle dependency."""
    from bio_scroll.records.lifecycle import history_entries as entries

    return entries(record)


def project_chain(
    directory: Path,
    *,
    snapshot: ProjectSnapshot | None = None,
) -> dict[str, object]:
    """Analyze all live records and orphan history directories in a project."""
    root = directory.expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"PROJECT_NOT_FOUND: {root}")
    if snapshot is None:
        snapshot = load_snapshot(root)
    records: list[dict[str, object]] = []
    record_ids: set[str] = set()
    issues: list[dict[str, object]] = []

    for cached in snapshot.records:
        rid = (cached.fm.get("record_id") or "").strip()
        record_ids.add(rid)
        chain = record_chain(cached.path, root, snapshot=snapshot)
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
        "schema_version": "1.0",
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
