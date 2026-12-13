"""Record finalization, amendment, and revision-history services."""
from __future__ import annotations

import datetime as dt
import json
import shutil
import uuid
from contextlib import contextmanager
from pathlib import Path

from bio_scroll.core.frontmatter import (
    RECORD_ID,
    parse_frontmatter,
    set_frontmatter_values,
)
from bio_scroll.core.lifecycle import (
    atomic_write_bytes,
    atomic_write_text,
    file_sha256,
    final_marker_path,
    manifest_drift,
    manifest_path,
    read_final_marker,
    remove_final_marker,
    sha256_bytes,
    write_final_marker,
)
from bio_scroll.records.history import snapshot, verification_failures, verify_history
from bio_scroll.records.validate import check_file, load_profiles
from bio_scroll.records.workspace import project_lock, project_root, sync_status


def _read(path: Path) -> tuple[dict[str, str], str]:
    if not path.is_file():
        raise ValueError(f"FILE_NOT_FOUND: {path}")
    text = path.read_bytes().decode("utf-8")
    fm, _ = parse_frontmatter(text)
    rid = fm.get("record_id", "").strip()
    if not RECORD_ID.fullmatch(rid):
        raise ValueError("VALID_RECORD_ID_REQUIRED: finalizing or amending needs a valid record_id")
    return fm, text


def _utc_now() -> str:
    return dt.datetime.now(dt.UTC).isoformat()


def _mark_snapshot(record_path: Path, state: str) -> None:
    """Best-effort transaction state update on a snapshot's metadata."""
    info_path = Path(record_path).parent / "revision.json"
    if not info_path.is_file():
        return
    try:
        info = json.loads(info_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return
    if not isinstance(info, dict):
        return
    info["state"] = state
    try:
        atomic_write_text(
            info_path,
            json.dumps(info, ensure_ascii=False, indent=2) + "\n",
        )
    except OSError:
        pass


def _mark_snapshots(paths: list[Path], state: str) -> None:
    for path in paths:
        _mark_snapshot(path, state)


@contextmanager
def _transition(path: Path, rid: str, original: str, updated: str, status: str):
    """Roll back live files if a snapshot, marker or ledger operation fails."""
    marker = final_marker_path(path, rid)
    previous = marker.read_bytes() if marker.exists() else None
    before = original.encode("utf-8")
    if path.read_bytes() != before:
        raise ValueError("RECORD_CHANGED: retry after reviewing the current file")
    atomic_write_text(path, updated)
    try:
        yield
        sync_status(project_root(path.parent), rid, status)
    except BaseException:
        atomic_write_bytes(path, before)
        if previous is None:
            marker.unlink(missing_ok=True)
        elif not marker.exists() or marker.read_bytes() != previous:
            atomic_write_bytes(marker, previous)
        raise


def finalize(path: Path, author: str, reason: str) -> Path:
    path = Path(path).expanduser()
    with project_lock(project_root(path.parent)):
        return _finalize(path, author, reason)


def _finalize(path: Path, author: str, reason: str) -> Path:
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

    linked = manifest_path(path, fm)
    manifest = linked.read_bytes() if linked and linked.is_file() else None
    report = check_file(path, load_profiles(), True)
    if report.errors:
        details = "\n".join(f"- [{issue.code}] {issue.message}" for issue in report.error_issues)
        raise ValueError(f"FINALIZATION_BLOCKED: strict validation failed\n{details}")

    if linked and (manifest is None or linked.read_bytes() != manifest):
        raise ValueError("MANIFEST_CHANGED: retry after reviewing the manifest")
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
    transaction_id = uuid.uuid4().hex
    snapshots: list[Path] = []
    try:
        snapshots.append(
            snapshot(
                path, author, reason,
                data=text.encode("utf-8"),
                operation="finalize",
                transaction_id=transaction_id,
                state="pending",
            )
        )
        snapshots.append(
            snapshot(
                path, author, f"Finalized: {reason}",
                manifest=manifest,
                data=updated.encode("utf-8"),
                operation="finalize",
                transaction_id=transaction_id,
                state="pending",
            )
        )
        with _transition(path, rid, text, updated, "定稿"):
            payload = {
                "schema_version": "1.0",
                "record_id": rid,
                "sha256": file_sha256(path),
                "finalized_at": finalized_at,
                "finalized_by": author,
                "finalized_reason": reason,
                "source": path.name,
            }
            if manifest is not None:
                payload["manifest_sha256"] = sha256_bytes(manifest)
            if manifest_drift(path, fm, payload):
                raise ValueError("MANIFEST_CHANGED: retry after reviewing the manifest")
            marker = write_final_marker(path, rid, payload)
        _mark_snapshots(snapshots, "committed")
    except BaseException:
        _mark_snapshots(snapshots, "aborted")
        raise
    return marker


def amend(path: Path, author: str, reason: str, allow_drift: bool = False) -> Path:
    path = Path(path).expanduser()
    with project_lock(project_root(path.parent)):
        return _amend(path, author, reason, allow_drift)


def _amend(path: Path, author: str, reason: str, allow_drift: bool) -> Path:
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
    if manifest_drift(path, fm, marker) and not allow_drift:
        raise ValueError("FINAL_MANIFEST_MISMATCH: review the manifest before amend --accept-drift")
    linked = manifest_path(path, fm)
    manifest = linked.read_bytes() if linked and linked.is_file() else None
    updated = set_frontmatter_values(
        text,
        {
            "status": "待复核",
            "amended_at": _utc_now(),
            "amended_by": author,
            "amend_reason": reason,
        },
    )
    transaction_id = uuid.uuid4().hex
    snapshots: list[Path] = []
    try:
        snapshots.append(
            snapshot(
                path, author, reason,
                manifest=manifest,
                data=text.encode("utf-8"),
                operation="amend",
                transaction_id=transaction_id,
                state="pending",
            )
        )
        with _transition(path, rid, text, updated, "待复核"):
            remove_final_marker(path, rid)
        _mark_snapshots(snapshots, "committed")
    except BaseException:
        _mark_snapshots(snapshots, "aborted")
        raise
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
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        if not isinstance(info, dict):
            continue
        entries.append(
            {
                "version": folder.name,
                "time_utc": str(info.get("time_utc", "")),
                "author": str(info.get("author", "")),
                "reason": str(info.get("reason", "")),
                "status": str(info.get("status", "")),
                "sha256": str(info.get("sha256", "")),
                "operation": str(info.get("operation", "")),
                "transaction_id": str(info.get("transaction_id", "")),
                "state": str(info.get("state", "committed")),
                "path": str(record_path),
            }
        )
    return sorted(entries, key=lambda item: item["version"])


def restore_record(path: Path, version: str, output: Path | None = None, verify: bool = False) -> Path:
    """Copy a historical snapshot to a new path without overwriting anything."""
    if verify:
        issues = verification_failures(verify_history(Path(path)))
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
    source = Path(matches[0]["path"])
    if output is None:
        # Keep comparison copies outside project discovery, with no live marker.
        output = source.parents[3] / "restored" / source.parent.parent.name / source.parent.name / path.name
    output = Path(output).expanduser()
    if output.exists():
        raise ValueError(f"OUTPUT_EXISTS: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as handle, output.open("xb") as dest:
        shutil.copyfileobj(handle, dest)
    return output
