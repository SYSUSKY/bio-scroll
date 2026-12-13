"""Project-level integrity checks for records, lifecycle state, and manifests."""
from __future__ import annotations

import csv
import re
from dataclasses import replace
from pathlib import Path

from bio_scroll.core.frontmatter import RECORD_ID
from bio_scroll.core.lifecycle import (
    file_sha256,
    final_marker_path,
    manifest_drift,
    read_final_marker,
)
from bio_scroll.core.validation import ValidationIssue, make_issue
from bio_scroll.records.discovery import record_files
from bio_scroll.records.history import verify_history
from bio_scroll.records.lifecycle import history_entries
from bio_scroll.records.manifest import checked_manifest, file_issues

_CODE = re.compile(r"^([A-Z][A-Z0-9_]*):\s*(.*)$", re.DOTALL)

_DOCTOR_HINTS = {
    "RECORD_ID_MISSING": "Add record_id: LAB-YYYYMMDD-NN, then rerun doctor.",
    "RECORD_ID_FORMAT": "Use LAB-YYYYMMDD-NN; the date must match the record date.",
    "RECORD_DATE_MISMATCH": "Align the date inside record_id with the record's date field.",
    "DUPLICATE_ID": "Give each record a unique ID before handoff.",
    "FINAL_MARKER_MISSING": "Review the record, then run finalize to create a marker.",
    "FINAL_MARKER_INVALID": "Inspect the marker JSON; do not edit lifecycle files by hand.",
    "FINAL_STATUS_MISMATCH": "Set status to the finalized value or remove the stale marker after review.",
    "FINAL_MARKER_ORPHAN": "Remove the orphan marker only after confirming the record was deleted intentionally.",
    "MANIFEST_MISSING": "Fix the manifest field or create the declared file.",
    "MANIFEST_INVALID": "Repair the manifest JSON, then rerun doctor --deep.",
    "MANIFEST_EMPTY": "Add a raw-data entry or remove the manifest field.",
    "MANIFEST_ID_MISMATCH": "Use a manifest whose record_id matches the record.",
    "LEDGER_MISSING": "Run bioscroll rebuild <experiments> --out lab-ledger.csv.",
    "LEDGER_INVALID": "Restore the original header or rebuild the ledger from records.",
    "LEDGER_READ_ERROR": "Check the ledger encoding and permissions.",
    "LEDGER_ID_MISSING": "Add the record to the ledger or rebuild it from current records.",
    "LEDGER_ID_UNKNOWN": "Remove the stale row after confirming the record no longer exists.",
    "LEDGER_MULTIPLE": "Keep one lab-ledger.csv per project.",
    "HISTORY_ORPHAN": "Remove the orphan history only after confirming the record was deleted intentionally.",
    "PATH_MISSING": "Check the manifest path relative to the manifest directory.",
    "HASH_MISMATCH": "Re-check the original file; do not recompute a hash just to pass.",
    "SIZE_MISMATCH": "Re-check the original file; do not edit size_bytes just to pass.",
    "FILE_MISSING": "Restore the file or update the manifest entry.",
    "FILE_UNREADABLE": "Check file permissions and encoding.",
}


def _location(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def _issue(
    root: Path,
    code: str,
    message: str,
    path: Path | None = None,
    severity: str = "error",
    hint: str = "",
) -> ValidationIssue:
    if not hint:
        hint = _DOCTOR_HINTS.get(code, "")
        if not hint and code.startswith("HISTORY_"):
            hint = "Run bioscroll history <record> --verify and inspect the snapshot."
    return make_issue(
        message,
        severity=severity,
        code=code,
        location=_location(root, path) if path else "",
        hint=hint,
    )


def _manifest_issue(root: Path, path: Path, exc: Exception) -> ValidationIssue:
    text = str(exc)
    match = _CODE.match(text)
    if match:
        return _issue(root, match.group(1), match.group(2), path)
    return _issue(root, "MANIFEST_INVALID", text, path)


def _normal_date(value: str) -> str:
    return value.strip().replace("/", "-").replace(".", "-")


def _scan_ledger(root: Path, issues: list[ValidationIssue], record_ids: set[str]) -> set[str]:
    ledgers = sorted(path for path in root.rglob("lab-ledger.csv") if path.is_file())
    if len(ledgers) > 1:
        issues.append(
            _issue(
                root,
                "LEDGER_MULTIPLE",
                f"Found {len(ledgers)} ledgers; use one ledger per project",
                ledgers[1],
                severity="warning",
            )
        )
    if not ledgers:
        if record_ids:
            issues.append(
                _issue(
                    root,
                    "LEDGER_MISSING",
                    "Records exist but no lab-ledger.csv was found",
                    severity="warning",
                    hint="Run 'bioscroll rebuild' if the ledger was lost.",
                )
            )
        return set()

    ledger_ids: set[str] = set()
    for ledger in ledgers:
        try:
            with ledger.open(encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle)
                if "记录编号" not in (reader.fieldnames or []):
                    issues.append(
                        _issue(
                            root,
                            "LEDGER_INVALID",
                            "Ledger header has no 记录编号 column",
                            ledger,
                        )
                    )
                    continue
                for row in reader:
                    rid = (row.get("记录编号") or "").strip()
                    if not rid:
                        continue
                    if not RECORD_ID.fullmatch(rid):
                        issues.append(
                            _issue(
                                root,
                                "LEDGER_INVALID",
                                f"Ledger contains malformed record_id: {rid}",
                                ledger,
                            )
                        )
                        continue
                    ledger_ids.add(rid)
        except (OSError, UnicodeError, csv.Error) as exc:
            issues.append(_issue(root, "LEDGER_READ_ERROR", str(exc), ledger))

    for rid in sorted(record_ids - ledger_ids):
        issues.append(
            _issue(
                root,
                "LEDGER_ID_MISSING",
                f"{rid} exists as a record but is absent from the ledger",
                severity="warning",
            )
        )
    for rid in sorted(ledger_ids - record_ids):
        issues.append(
            _issue(
                root,
                "LEDGER_ID_UNKNOWN",
                f"{rid} is in the ledger but has no record",
                severity="warning",
            )
        )
    return ledger_ids


def scan(directory: Path, deep: bool = False, strict: bool = False) -> dict:
    """Inspect a project without changing any file.

    The default scan is structural: it checks IDs, final markers, history
    metadata, manifest ownership, ledger membership, and orphan sidecars.
    ``deep=True`` additionally hashes every local file listed in each manifest.
    """
    root = Path(directory).expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"PROJECT_NOT_FOUND: {root}")

    issues: list[ValidationIssue] = []
    try:
        records = list(record_files(root))
    except (OSError, UnicodeError) as exc:
        records = []
        issues.append(_issue(root, "RECORD_SCAN_ERROR", str(exc), root))

    ids: dict[str, list[Path]] = {}
    for path, fm in records:
        rid = (fm.get("record_id") or "").strip()
        match = RECORD_ID.fullmatch(rid)
        if not rid:
            issues.append(_issue(root, "RECORD_ID_MISSING", "Record has no record_id", path))
            continue
        if match is None:
            issues.append(
                _issue(root, "RECORD_ID_FORMAT", f"Expected LAB-YYYYMMDD-NN, got {rid}", path)
            )
            continue
        ids.setdefault(rid, []).append(path)
        date = _normal_date(fm.get("date", ""))
        if date and date.replace("-", "") != match.group(1):
            issues.append(
                _issue(
                    root,
                    "RECORD_DATE_MISMATCH",
                    f"Record ID date differs from experiment date {date}",
                    path,
                )
            )

    for rid, paths in sorted(ids.items()):
        if len(paths) > 1:
            others = ", ".join(_location(root, item) for item in paths[1:])
            issues.append(
                _issue(
                    root,
                    "DUPLICATE_ID",
                    f"{rid} appears in more than one record: {others}",
                    paths[0],
                )
            )

    for path, fm in records:
        rid = (fm.get("record_id") or "").strip()
        if not RECORD_ID.fullmatch(rid):
            continue
        status = (fm.get("status") or "").strip()
        marker = final_marker_path(path, rid)
        if marker.exists():
            try:
                payload = read_final_marker(path, rid)
            except ValueError as exc:
                issues.append(_issue(root, "FINAL_MARKER_INVALID", str(exc), marker))
            else:
                if str(payload.get("record_id", "")) != rid:
                    issues.append(
                        _issue(
                            root,
                            "FINAL_MARKER_INVALID",
                            "Marker record_id does not match the record",
                            marker,
                        )
                    )
                expected = str(payload.get("sha256", "")).lower()
                if expected != file_sha256(path):
                    issues.append(
                        _issue(
                            root,
                            "FINAL_HASH_MISMATCH",
                            "Record bytes do not match the final marker",
                            path,
                            hint="Review the diff, then run 'bioscroll amend --accept-drift'.",
                        )
                    )
                if manifest_drift(path, fm, payload):
                    issues.append(_issue(
                        root, "FINAL_MANIFEST_MISMATCH",
                        "Manifest differs from the finalized version", path,
                        hint="Compare the archived manifest before opening an amendment.",
                    ))
                if status != "定稿":
                    issues.append(
                        _issue(
                            root,
                            "FINAL_STATUS_MISMATCH",
                            f"Record status is {status or '-'} but a final marker exists",
                            path,
                        )
                    )
        elif status == "定稿":
            issues.append(
                _issue(
                    root,
                    "FINAL_MARKER_MISSING",
                    "Finalized record has no marker; it may predate BioScroll 1.2.0",
                    path,
                    severity="warning",
                    hint="Re-run finalize after reviewing the record to create a marker.",
                )
            )

        issues.extend(verify_history(path, base=root))

        declared = (fm.get("manifest") or fm.get("manifest_path") or "").strip()
        if declared:
            manifest_path = (path.parent / declared).resolve()
            if not manifest_path.is_file():
                issues.append(_issue(root, "MANIFEST_MISSING", declared, path))
            else:
                try:
                    data = checked_manifest(manifest_path, fm)
                except (OSError, ValueError) as exc:
                    issues.append(_manifest_issue(root, manifest_path, exc))
                else:
                    if deep:
                        for level, message in file_issues(data, manifest_path.parent):
                            if level != "Error":
                                continue
                            match = _CODE.match(message)
                            code = match.group(1) if match else "FILE_MISSING"
                            detail = match.group(2) if match else message
                            issues.append(_issue(root, code, detail, manifest_path))

    _scan_ledger(root, issues, set(ids))

    for final_dir in root.rglob(".bioscroll/final"):
        if not final_dir.is_dir():
            continue
        for marker in final_dir.glob("*.json"):
            if marker.stem not in ids:
                issues.append(
                    _issue(
                        root,
                        "FINAL_MARKER_ORPHAN",
                        f"Marker has no matching record: {marker.stem}",
                        marker,
                        severity="warning",
                    )
                )
    for history_root in root.rglob(".bioscroll/history"):
        if not history_root.is_dir():
            continue
        for rid_dir in history_root.iterdir():
            if rid_dir.is_dir() and not rid_dir.name.startswith(".revision-") and rid_dir.name not in ids:
                issues.append(
                    _issue(
                        root,
                        "HISTORY_ORPHAN",
                        f"History has no matching record: {rid_dir.name}",
                        rid_dir,
                        severity="warning",
                    )
                )

    if strict:
        issues = [
            replace(issue, severity="error") if issue.severity == "warning" else issue
            for issue in issues
        ]

    errors = sum(issue.severity == "error" for issue in issues)
    warnings = sum(issue.severity == "warning" for issue in issues)
    infos = sum(issue.severity == "info" for issue in issues)
    snapshots = 0
    for path, _ in records:
        try:
            snapshots += len(history_entries(path))
        except (OSError, ValueError):
            pass
    return {
        "schema_version": "1.0",
        "root": str(root),
        "passed": errors == 0,
        "summary": {
            "records": len(records),
            "history_snapshots": snapshots,
            "errors": errors,
            "warnings": warnings,
            "infos": infos,
        },
        "issues": [issue.to_dict() for issue in issues],
    }
