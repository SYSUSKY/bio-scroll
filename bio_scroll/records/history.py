"""Record-level revision snapshots."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import tempfile
from pathlib import Path

from bio_scroll.core.frontmatter import RECORD_ID, parse_frontmatter
from bio_scroll.core.paths import require_record_file
from bio_scroll.core.validation import ValidationIssue, make_issue


def _location(path: Path, base: Path | None) -> str:
    if base is None:
        return str(path)
    try:
        return path.relative_to(base).as_posix()
    except ValueError:
        return str(path)


def snapshot(
    path: Path,
    author: str,
    reason: str,
    *,
    manifest: bytes | None = None,
    data: bytes | None = None,
    operation: str = "snapshot",
    transaction_id: str = "",
    state: str = "committed",
) -> Path:
    """Write an immutable copy of a record and its revision metadata."""
    path = require_record_file(path)
    if not author.strip() or not reason.strip():
        raise ValueError("Specify author and reason")
    if state not in {"committed", "pending", "aborted", "recovery_required"}:
        raise ValueError("Invalid snapshot state")
    data = path.read_bytes() if data is None else data
    fm, _ = parse_frontmatter(data.decode("utf-8"))
    rid = fm.get("record_id", "")
    if not RECORD_ID.fullmatch(rid):
        raise ValueError("Valid record_id required")
    now = dt.datetime.now(dt.UTC)
    history_root = path.parent / ".bioscroll" / "history" / rid
    stamp = now.strftime("%Y%m%dT%H%M%S%fZ")
    folder = history_root / stamp
    collision = 1
    while folder.exists():
        collision += 1
        folder = history_root / f"{stamp}-{collision}"
    history_root.mkdir(parents=True, exist_ok=True)
    info = {
        "author": author,
        "reason": reason,
        "time_utc": now.isoformat(),
        "record_id": rid,
        "status": fm.get("status"),
        "source": path.name,
        "sha256": hashlib.sha256(data).hexdigest(),
        "operation": operation,
        "transaction_id": transaction_id,
        "state": state,
    }
    # Publish the revision only when its files are complete.
    with tempfile.TemporaryDirectory(dir=history_root.parent, prefix=".revision-") as temp:
        stage = Path(temp)
        (stage / "record.md").write_bytes(data)
        if manifest is not None:
            (stage / "manifest.json").write_bytes(manifest)
            info["manifest_sha256"] = hashlib.sha256(manifest).hexdigest()
        (stage / "revision.json").write_text(
            json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        stage.rename(folder)
    return folder / "record.md"


def verification_failures(issues: list[ValidationIssue]) -> list[ValidationIssue]:
    """Return issues that should block verification; info is advisory only."""
    return [issue for issue in issues if issue.severity != "info"]


def verify_history(path: Path, base: Path | None = None) -> list[ValidationIssue]:
    """Check every snapshot's bytes against the hash recorded in revision.json."""
    path = Path(path).expanduser()
    issues: list[ValidationIssue] = []
    if not path.is_file():
        return [
            make_issue(
                f"Record not found: {path}",
                code="FILE_NOT_FOUND",
                location=_location(path, base),
            )
        ]
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [
            make_issue(
                f"Cannot read record: {exc}",
                code="RECORD_READ_ERROR",
                location=_location(path, base),
            )
        ]
    fm, _ = parse_frontmatter(text)
    rid = fm.get("record_id", "").strip()
    if not RECORD_ID.fullmatch(rid):
        return [
            make_issue(
                "A valid record_id is required to verify history",
                code="HISTORY_VERIFICATION_FAILED",
                location=_location(path, base),
            )
        ]
    root = path.parent / ".bioscroll" / "history" / rid
    if not root.is_dir():
        return []

    for folder in sorted(root.iterdir()):
        if not folder.is_dir():
            continue
        location = _location(folder, base)
        info_path = folder / "revision.json"
        record_path = folder / "record.md"
        if not info_path.is_file() or not record_path.is_file():
            issues.append(
                make_issue(
                    "History snapshot is missing revision.json or record.md",
                    code="HISTORY_METADATA_MISSING",
                    location=location,
                )
            )
            continue
        try:
            info = json.loads(info_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            issues.append(
                make_issue(
                    f"History metadata cannot be read: {exc}",
                    code="HISTORY_METADATA_INVALID",
                    location=location,
                )
            )
            continue
        if not isinstance(info, dict):
            issues.append(
                make_issue(
                    "History metadata must be a JSON object",
                    code="HISTORY_METADATA_INVALID",
                    location=location,
                )
            )
            continue
        if str(info.get("record_id", "")).strip() != rid:
            issues.append(
                make_issue(
                    f"History metadata belongs to {info.get('record_id', '-')}, not {rid}",
                    code="HISTORY_ID_MISMATCH",
                    location=location,
                )
            )
        state = str(info.get("state", "committed"))
        if state not in {"committed", "pending", "aborted", "recovery_required"}:
            issues.append(
                make_issue(
                    f"History snapshot has an invalid transaction state: {state}",
                    code="HISTORY_STATE_INVALID",
                    location=location,
                )
            )
        elif state in {"pending", "recovery_required"}:
            issues.append(
                make_issue(
                    "History snapshot belongs to an unfinished transaction",
                    code="HISTORY_TRANSACTION_PENDING",
                    severity="warning",
                    location=location,
                    hint="Review the record and marker; do not treat this snapshot as a successful revision.",
                )
            )
        elif state == "aborted":
            issues.append(
                make_issue(
                    "History snapshot records an aborted transaction",
                    code="HISTORY_TRANSACTION_ABORTED",
                    severity="info",
                    location=location,
                )
            )
        expected = str(info.get("sha256", "")).strip().lower()
        if not expected:
            issues.append(
                make_issue(
                    "History metadata has no sha256",
                    code="HISTORY_HASH_MISSING",
                    location=location,
                )
            )
            continue
        try:
            actual = hashlib.sha256(record_path.read_bytes()).hexdigest()
        except OSError as exc:
            issues.append(
                make_issue(
                    f"History snapshot cannot be read: {exc}",
                    code="RECORD_READ_ERROR",
                    location=location,
                )
            )
            continue
        if actual != expected:
            issues.append(
                make_issue(
                    "History snapshot bytes do not match revision.json",
                    code="HISTORY_HASH_MISMATCH",
                    location=location,
                    hint="Do not edit files under .bioscroll/history; restore a new copy instead.",
                )
            )
        if "manifest_sha256" in info:
            try:
                digest = hashlib.sha256((folder / "manifest.json").read_bytes()).hexdigest()
            except OSError:
                digest = None
            if not digest or digest != info["manifest_sha256"]:
                issues.append(make_issue(
                    "Archived manifest is missing or differs from revision.json",
                    code="HISTORY_MANIFEST_MISMATCH", location=location,
                ))
    return issues
