"""Project-level integrity checks for records, lifecycle state, and manifests."""
from __future__ import annotations

import csv
import io
import re
from dataclasses import replace
from pathlib import Path

from bio_scroll.core.frontmatter import RECORD_ID, duplicate_frontmatter_keys
from bio_scroll.core.lifecycle import (
    file_sha256,
    final_marker_path,
    manifest_drift,
    read_final_marker,
)
from bio_scroll.core.validation import ValidationIssue, make_issue
from bio_scroll.records.association import scan_manifests
from bio_scroll.records.discovery import discover_records
from bio_scroll.records.history import verify_history
from bio_scroll.records.history_chain import record_chain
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
    "MANIFEST_UNREADABLE": "Check the manifest file encoding and permissions, then restore a readable JSON copy.",
    "MANIFEST_FORMAT": "Repair the manifest so it contains a record_id and an entries array.",
    "MANIFEST_ID_MISSING": "Add record_id to the manifest before linking it to a record.",
    "MANIFEST_EMPTY": "Add a raw-data entry or remove the manifest field.",
    "MANIFEST_ID_MISMATCH": "Use a manifest whose record_id matches the record.",
    "MANIFEST_UNLINKED": "Link the loose manifest with `manifest link --record <record> --manifest <file>`, or remove it after review.",
    "LEDGER_MISSING": "Run bioscroll rebuild <experiments> --out lab-ledger.csv.",
    "LEDGER_INVALID": "Restore the original header or rebuild the ledger from records.",
    "LEDGER_HEADER_INCOMPLETE": "Add the required 记录编号, 状态 and 文件路径 columns, or rebuild the ledger.",
    "LEDGER_ROW_INVALID": "Repair the row so its columns match the header, or rebuild the ledger.",
    "LEDGER_DUPLICATE_ID": "Keep one row per record_id and confirm which row is current.",
    "LEDGER_PATH_MISSING": "Point the ledger row at an existing record, or rebuild it from records.",
    "LEDGER_PATH_MISMATCH": "Align the ledger path with the record's actual path.",
    "LEDGER_PATH_ABSOLUTE": "Store project-relative paths in the ledger so the project can move.",
    "LEDGER_STATUS_MISMATCH": "Synchronize the ledger status with the record status.",
    "LEDGER_DATE_MISMATCH": "Check the ledger date against the record's experiment date.",
    "LEDGER_RECORDER_MISMATCH": "Check the ledger recorder against the record's recorder.",
    "LEDGER_READ_ERROR": "Check the ledger encoding and permissions.",
    "LEDGER_ID_MISSING": "Add the record to the ledger or rebuild it from current records.",
    "LEDGER_ID_UNKNOWN": "Remove the stale row after confirming the record no longer exists.",
    "LEDGER_MULTIPLE": "Keep one lab-ledger.csv per project.",
    "HISTORY_ORPHAN": "Remove the orphan history only after confirming the record was deleted intentionally.",
    "HISTORY_MISSING": "Finalize the record again or restore a verified history backup.",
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


def _resolve_ledger_path(root: Path, ledger: Path, value: str) -> Path | None:
    """Resolve a ledger path against both the ledger and project root."""
    candidate = Path(value)
    if candidate.is_absolute():
        return candidate
    for base in (ledger.parent, root):
        resolved = (base / candidate).resolve()
        if resolved.exists():
            return resolved
    return None


def _ledger_record(row: list[str], header: list[str]) -> dict[str, str]:
    return {name: (row[index].strip() if index < len(row) else "") for index, name in enumerate(header)}


def _scan_ledger(
    root: Path,
    issues: list[ValidationIssue],
    record_ids: set[str],
    record_info: dict[str, tuple[Path, dict]],
) -> set[str]:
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
    seen_ids: dict[str, Path] = {}
    required = ("记录编号", "状态", "文件路径")
    for ledger in ledgers:
        try:
            raw = ledger.read_bytes()
            rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline="")))
        except (OSError, UnicodeError, csv.Error) as exc:
            issues.append(_issue(root, "LEDGER_READ_ERROR", str(exc), ledger))
            continue
        if not rows:
            issues.append(_issue(root, "LEDGER_INVALID", "Ledger is empty", ledger))
            continue
        header = [value.strip() for value in rows[0]]
        missing = [name for name in required if name not in header]
        if missing:
            issues.append(
                _issue(
                    root,
                    "LEDGER_HEADER_INCOMPLETE",
                    "Ledger is missing required columns: " + ", ".join(missing),
                    ledger,
                )
            )
            continue
        for line_number, row in enumerate(rows[1:], 2):
            if not row or all(not value.strip() for value in row):
                continue
            if len(row) > len(header) and any(value.strip() for value in row[len(header):]):
                issues.append(
                    _issue(
                        root,
                        "LEDGER_ROW_INVALID",
                        f"Row {line_number} has more values than the header",
                        ledger,
                    )
                )
                continue
            values = _ledger_record(row, header)
            rid = values.get("记录编号", "").strip()
            if not rid:
                issues.append(
                    _issue(
                        root,
                        "LEDGER_ID_MISSING",
                        f"Row {line_number} has no 记录编号",
                        ledger,
                    )
                )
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
            if rid in seen_ids:
                issues.append(
                    _issue(
                        root,
                        "LEDGER_DUPLICATE_ID",
                        f"{rid} appears more than once in the ledger",
                        ledger,
                    )
                )
            else:
                seen_ids[rid] = ledger
            ledger_ids.add(rid)

            if rid not in record_info:
                continue
            record_path, fm = record_info[rid]
            status = values.get("状态", "").strip()
            record_status = (fm.get("status") or "").strip()
            if not status:
                issues.append(
                    _issue(
                        root,
                        "LEDGER_STATUS_MISMATCH",
                        f"{rid} has no ledger status",
                        ledger,
                        severity="warning",
                    )
                )
            elif record_status and status != record_status:
                issues.append(
                    _issue(
                        root,
                        "LEDGER_STATUS_MISMATCH",
                        f"{rid} ledger status is {status}, record status is {record_status}",
                        ledger,
                    )
                )
            date = _normal_date(values.get("日期", ""))
            record_date = _normal_date(fm.get("date", ""))
            if not date:
                issues.append(
                    _issue(
                        root,
                        "LEDGER_DATE_MISMATCH",
                        f"{rid} has no ledger date",
                        ledger,
                        severity="warning",
                    )
                )
            elif record_date and date != record_date:
                issues.append(
                    _issue(
                        root,
                        "LEDGER_DATE_MISMATCH",
                        f"{rid} ledger date is {date}, record date is {record_date}",
                        ledger,
                        severity="warning",
                    )
                )
            recorder = values.get("实验人", "").strip()
            record_recorder = (fm.get("recorder") or "").strip()
            if recorder and record_recorder and recorder != record_recorder:
                issues.append(
                    _issue(
                        root,
                        "LEDGER_RECORDER_MISMATCH",
                        f"{rid} ledger recorder is {recorder}, record recorder is {record_recorder}",
                        ledger,
                        severity="warning",
                    )
                )
            raw_path = values.get("文件路径", "").strip()
            if not raw_path:
                issues.append(
                    _issue(
                        root,
                        "LEDGER_PATH_MISSING",
                        f"{rid} has no record path",
                        ledger,
                    )
                )
                continue
            if Path(raw_path).is_absolute():
                issues.append(
                    _issue(
                        root,
                        "LEDGER_PATH_ABSOLUTE",
                        f"{rid} stores an absolute path",
                        ledger,
                        severity="warning",
                    )
                )
            resolved = _resolve_ledger_path(root, ledger, raw_path)
            if resolved is None or not resolved.is_file():
                issues.append(
                    _issue(
                        root,
                        "LEDGER_PATH_MISSING",
                        f"{rid} points to a missing record: {raw_path}",
                        ledger,
                    )
                )
            elif resolved != record_path.resolve():
                issues.append(
                    _issue(
                        root,
                        "LEDGER_PATH_MISMATCH",
                        f"{rid} points to {raw_path}, but the record is at "
                        f"{record_path.relative_to(root).as_posix()}",
                        ledger,
                    )
                )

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
    discovery = discover_records(root)
    records = discovery["records"]
    for error in discovery["errors"]:
        issues.append(
            _issue(
                root,
                error["code"],
                error["message"],
                Path(error["location"]),
            )
        )

    ids: dict[str, list[Path]] = {}
    record_info: dict[str, tuple[Path, dict]] = {}
    for path, fm in records:
        rid = (fm.get("record_id") or "").strip()
        try:
            record_text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            record_text = ""
        for key in duplicate_frontmatter_keys(record_text):
            issues.append(
                _issue(
                    root,
                    "FRONTMATTER_DUPLICATE_KEY",
                    f"Record has duplicate front-matter key: {key}",
                    path,
                )
            )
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
        record_info.setdefault(rid, (path, fm))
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
        if deep:
            chain = record_chain(path, root)
            known = {(item.code, item.location, item.message) for item in issues}
            for item in chain["issues"]:
                if item.get("code") not in {"HISTORY_MARKER_UNLINKED", "HISTORY_MISSING_INTERMEDIATE"}:
                    continue
                key = (str(item.get("code", "")), str(item.get("location", "")), str(item.get("message", "")))
                if key in known:
                    continue
                known.add(key)
                issues.append(
                    ValidationIssue(
                        code=str(item.get("code", "")),
                        message=str(item.get("message", "")),
                        severity=str(item.get("severity", "warning")),
                        field=str(item.get("field", "")),
                        location=str(item.get("location", "")),
                        hint=str(item.get("hint", "")),
                    )
                )
        history_root = path.parent / ".bioscroll" / "history" / rid
        if status == "定稿" and not history_root.is_dir():
            issues.append(
                _issue(
                    root,
                    "HISTORY_MISSING",
                    "Finalized record has no history directory",
                    path,
                    severity="warning",
                )
            )
        elif status == "定稿":
            try:
                history_empty = not any(history_root.iterdir())
            except OSError:
                history_empty = False
            if history_empty:
                issues.append(
                    _issue(
                        root,
                        "HISTORY_MISSING",
                        "Finalized record has an empty history directory",
                        path,
                        severity="warning",
                    )
                )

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

    _scan_ledger(root, issues, set(ids), record_info)

    manifests = scan_manifests(root)
    for loose in manifests["loose"]:
        candidate = f" (candidate record: {loose['record_path']})" if loose["record_path"] else ""
        issues.append(
            _issue(
                root,
                "MANIFEST_UNLINKED",
                f"Manifest {loose['record_id']} is not linked from a record{candidate}",
                Path(loose["path"]),
                severity="warning",
            )
        )
    for invalid_manifest in manifests["invalid"]:
        issues.append(
            _issue(
                root,
                str(invalid_manifest["code"]),
                str(invalid_manifest["message"]),
                Path(invalid_manifest["path"]),
            )
        )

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
            snapshots += sum(
                1 for entry in history_entries(path)
                if entry.get("state", "committed") == "committed"
            )
        except (OSError, ValueError):
            pass
    return {
        "schema_version": "1.0",
        "root": str(root),
        "passed": errors == 0,
        "summary": {
            "records": len(records),
            "history_snapshots": snapshots,
            "files_scanned": discovery["files_scanned"],
            "files_failed": discovery["files_failed"],
            "scan_complete": discovery["scan_complete"],
            "errors": errors,
            "warnings": warnings,
            "infos": infos,
        },
        "issues": [issue.to_dict() for issue in issues],
    }
