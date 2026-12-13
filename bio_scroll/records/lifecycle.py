"""Record finalization, amendment, and revision-history services."""
from __future__ import annotations

import datetime as dt
import json
import shutil
from pathlib import Path

from bio_scroll.core.frontmatter import (
    RECORD_ID,
    parse_frontmatter,
    set_frontmatter_values,
)
from bio_scroll.core.lifecycle import (
    atomic_write_text,
    file_sha256,
    final_marker_path,
    read_final_marker,
    remove_final_marker,
    write_final_marker,
)
from bio_scroll.records.history import snapshot, verify_history
from bio_scroll.records.validate import check_file, load_profiles


def _read(path: Path) -> tuple[dict[str, str], str]:
    if not path.is_file():
        raise ValueError(f"FILE_NOT_FOUND: {path}")
    text = path.read_text(encoding="utf-8")
    fm, _ = parse_frontmatter(text)
    rid = fm.get("record_id", "").strip()
    if not RECORD_ID.fullmatch(rid):
        raise ValueError("VALID_RECORD_ID_REQUIRED: finalizing or amending needs a valid record_id")
    return fm, text


def _utc_now() -> str:
    return dt.datetime.now(dt.UTC).isoformat()


def finalize(path: Path, author: str, reason: str) -> Path:
    """Freeze a record after strict validation and write an edit-detection marker."""
    if not author.strip() or not reason.strip():
        raise ValueError("Specify author and reason")
    path = Path(path).expanduser()
    fm, text = _read(path)
    rid = fm["record_id"].strip()
    status = fm.get("status", "").strip()
    marker_exists = final_marker_path(path, rid).exists()
    if status == "定稿" and marker_exists:
        raise ValueError("ALREADY_FINALIZED: use 'bioscroll amend' before changing this record")

    report = check_file(path, load_profiles(), True)
    if report.errors:
        details = "\n".join(f"- [{issue.code}] {issue.message}" for issue in report.error_issues)
        raise ValueError(f"FINALIZATION_BLOCKED: strict validation failed\n{details}")

    snapshot(path, author, reason)
    finalized_at = _utc_now()
    updated = set_frontmatter_values(
        text,
        {
            "status": "定稿",
            "finalized_at": finalized_at,
            "finalized_by": author,
            "finalized_reason": reason,
        },
    )
    atomic_write_text(path, updated)
    # Keep the finalized bytes in history as well as the pre-final draft.
    snapshot(path, author, f"Finalized: {reason}")
    marker = write_final_marker(
        path,
        rid,
        {
            "schema_version": "1.0",
            "record_id": rid,
            "sha256": file_sha256(path),
            "finalized_at": finalized_at,
            "finalized_by": author,
            "finalized_reason": reason,
            "source": path.name,
        },
    )
    return marker


def amend(path: Path, author: str, reason: str, allow_drift: bool = False) -> Path:
    """Snapshot a finalized record, unlock it, and mark it for review."""
    if not author.strip() or not reason.strip():
        raise ValueError("Specify author and reason")
    path = Path(path).expanduser()
    fm, text = _read(path)
    rid = fm["record_id"].strip()
    if fm.get("status", "").strip() != "定稿":
        raise ValueError("AMEND_REQUIRES_FINAL: only a finalized record can be amended")
    marker = read_final_marker(path, rid)
    if marker is None:
        raise ValueError("FINAL_MARKER_MISSING: re-finalize the record before amending")
    if marker.get("sha256") != file_sha256(path) and not allow_drift:
        raise ValueError(
            "FINAL_HASH_MISMATCH: the record changed outside the lifecycle; "
            "review the diff, then rerun amend with --accept-drift"
        )
    snapshot(path, author, reason)
    updated = set_frontmatter_values(
        text,
        {
            "status": "待复核",
            "amended_at": _utc_now(),
            "amended_by": author,
            "amend_reason": reason,
        },
    )
    atomic_write_text(path, updated)
    remove_final_marker(path, rid)
    return path


def history_entries(path: Path) -> list[dict[str, str]]:
    """List immutable snapshots for one record, oldest first."""
    path = Path(path).expanduser()
    fm, _ = _read(path)
    rid = fm["record_id"].strip()
    root = path.parent / ".bioscroll" / "history" / rid
    if not root.is_dir():
        return []
    entries = []
    for folder in sorted(root.iterdir()):
        info_path = folder / "revision.json"
        record_path = folder / "record.md"
        if not info_path.is_file() or not record_path.is_file():
            continue
        try:
            info = json.loads(info_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        entries.append(
            {
                "version": folder.name,
                "time_utc": str(info.get("time_utc", "")),
                "author": str(info.get("author", "")),
                "reason": str(info.get("reason", "")),
                "status": str(info.get("status", "")),
                "sha256": str(info.get("sha256", "")),
                "path": str(record_path),
            }
        )
    return sorted(entries, key=lambda item: item["version"])


def restore_record(path: Path, version: str, output: Path, verify: bool = False) -> Path:
    """Copy a historical snapshot to a new path without overwriting anything."""
    if verify:
        issues = verify_history(Path(path))
        if issues:
            details = "; ".join(f"[{issue.code}] {issue.message}" for issue in issues)
            raise ValueError(f"HISTORY_VERIFICATION_FAILED: {details}")
    entries = history_entries(path)
    matches = [item for item in entries if item["version"] == version]
    if not matches:
        matches = [item for item in entries if item["version"].startswith(version)]
    if not matches:
        raise ValueError(f"HISTORY_VERSION_NOT_FOUND: {version}")
    if len(matches) > 1:
        raise ValueError(f"HISTORY_VERSION_AMBIGUOUS: {version}")
    output = Path(output).expanduser()
    if output.exists():
        raise ValueError(f"OUTPUT_EXISTS: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(matches[0]["path"], output)
    return output
