"""Safe ledger reconciliation with dry-run and conflict blocking."""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
from pathlib import Path

from bio_scroll.core.frontmatter import RECORD_ID, parse_frontmatter
from bio_scroll.core.lifecycle import atomic_write_bytes
from bio_scroll.records.project_snapshot import (
    ProjectSnapshot,
    RecordSnapshot,
    load_snapshot,
)
from bio_scroll.records.workspace import LEDGER_HEADER, LEDGER_NAME, project_lock

PROTECTED_FIELDS = {"备注"}
SYNC_FIELDS = ("日期", "实验类型", "实验人", "状态")
FIELD_TO_FM = {"日期": "date", "实验类型": "experiment_type", "实验人": "recorder", "状态": "status"}


def _newline_style(raw: bytes) -> str:
    if b"\r\n" in raw:
        return "\r\n"
    if b"\r" in raw:
        return "\r"
    return "\n"


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _read_ledger(path: Path) -> tuple[list[str], list[list[str]], bool, str]:
    if not path.is_file():
        return list(LEDGER_HEADER), [], False, "\n"
    raw = path.read_bytes()
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline="")))
    if not rows:
        return list(LEDGER_HEADER), [], raw.startswith(b"\xef\xbb\xbf"), _newline_style(raw)
    header = [value.strip() for value in rows[0]]
    return header, rows[1:], raw.startswith(b"\xef\xbb\xbf"), _newline_style(raw)


def _title(path: Path) -> str:
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                return line[2:].strip().split("——", 1)[-1].strip()
    except (OSError, UnicodeError):
        return ""
    return ""


def _record_expected(record: RecordSnapshot) -> dict[str, object]:
    fm = record.fm
    return {
        "record_id": (fm.get("record_id") or "").strip(),
        "path": record.relative_path,
        "status": str(fm.get("status", "") or ""),
        "title": record.title(),
        "date": str(fm.get("date", "") or ""),
        "experiment_type": str(fm.get("experiment_type", "") or ""),
        "recorder": str(fm.get("recorder", "") or ""),
        "manifest": str(fm.get("manifest") or fm.get("manifest_path") or ""),
        "record_sha256": _sha256_bytes(record.raw_bytes()),
    }


def _resolve(root: Path, ledger: Path, value: str) -> Path | None:
    candidate = Path(value)
    if candidate.is_absolute():
        return candidate if candidate.exists() else None
    for base in (ledger.parent, root):
        resolved = (base / candidate).resolve()
        if resolved.exists():
            return resolved
    return None


def _row_dict(header: list[str], row: list[str]) -> dict[str, str]:
    return {name: (row[index].strip() if index < len(row) else "") for index, name in enumerate(header)}


def plan_reconcile(
    root: Path,
    *,
    snapshot: ProjectSnapshot | None = None,
    sync_record_fields: bool = False,
) -> dict[str, object]:
    """Build a reconciliation plan without writing the ledger."""
    root = root.expanduser().resolve()
    ledger = root / LEDGER_NAME
    if snapshot is None:
        snapshot = load_snapshot(root)
    conflicts: list[dict[str, object]] = [
        {**error, "record_id": ""} for error in snapshot.errors
    ]
    records: dict[str, RecordSnapshot] = {}
    duplicates: set[str] = set()
    for rid, matches in snapshot.records_by_id.items():
        if not RECORD_ID.fullmatch(rid):
            continue
        if len(matches) > 1:
            duplicates.add(rid)
            paths = [record.relative_path for record in matches]
            conflicts.append({
                "code": "LEDGER_DUPLICATE_ID", "record_id": rid,
                "message": f"Duplicate record ID {rid}: " + ", ".join(paths),
                "location": paths[0], "paths": paths,
            })
            continue
        record = matches[0]
        records[rid] = record

    header, rows, has_bom, newline = _read_ledger(ledger)
    ledger_bytes = ledger.read_bytes() if ledger.is_file() else b""
    index = {name: pos for pos, name in enumerate(header)}
    required = ("记录编号", "状态", "文件路径")
    missing_header = [name for name in required if name not in index]
    duplicate_header = sorted({name for name in header if header.count(name) > 1})

    changes: list[dict[str, object]] = []
    unknown_rows: list[dict[str, str]] = []
    ledger_ids: set[str] = set()
    seen: set[str] = set()

    for row_number, row in enumerate(rows, 2):
        if len(row) != len(header):
            conflicts.append({
                "code": "LEDGER_ROW_INVALID",
                "record_id": "",
                "message": f"Row {row_number} has {len(row)} columns; header has {len(header)}",
                "location": str(ledger),
            })
            continue
        values = _row_dict(header, row)
        rid = values.get("记录编号", "").strip()
        if not rid:
            conflicts.append({
                "code": "LEDGER_ID_MISSING",
                "record_id": "",
                "message": f"Row {row_number} has no record ID",
                "location": str(ledger),
            })
            continue
        if not RECORD_ID.fullmatch(rid):
            conflicts.append({
                "code": "LEDGER_INVALID",
                "record_id": rid,
                "message": f"Malformed record ID: {rid}",
                "location": str(ledger),
            })
            continue
        if rid in seen:
            conflicts.append({
                "code": "LEDGER_DUPLICATE_ID",
                "record_id": rid,
                "message": f"Duplicate ledger row for {rid}",
                "location": str(ledger),
            })
            continue
        seen.add(rid)
        ledger_ids.add(rid)

        if rid in duplicates:
            continue
        if rid not in records:
            unknown_rows.append({"record_id": rid, "row": row_number, "status": values.get("状态", "")})
            if values.get("状态", "").strip() != "取消":
                conflicts.append({
                    "code": "LEDGER_ID_UNKNOWN",
                    "record_id": rid,
                    "message": "Ledger row has no matching record",
                    "location": str(ledger),
                })
            continue

        record = records[rid]
        record_path, fm = record.path, record.fm
        raw_path = values.get("文件路径", "")
        resolved = _resolve(root, ledger, raw_path)
        if resolved is not None and resolved.resolve() != record_path.resolve():
            conflicts.append({
                "code": "LEDGER_PATH_CONFLICT",
                "record_id": rid,
                "message": f"Ledger path points to another file: {raw_path}",
                "location": str(ledger),
            })
        elif resolved is None:
            changes.append({
                "type": "path",
                "record_id": rid,
                "field": "文件路径",
                "old": raw_path,
                "new": record_path.relative_to(root).as_posix(),
                "safe": True,
            })

        for field in SYNC_FIELDS:
            old = values.get(field, "")
            new = str(fm.get(FIELD_TO_FM[field], "") or "")
            if old != new:
                if sync_record_fields:
                    changes.append({"type": "sync", "record_id": rid, "field": field, "old": old, "new": new, "safe": True})
                else:
                    conflicts.append({
                        "code": "LEDGER_FIELD_CONFLICT",
                        "record_id": rid,
                        "message": f"{field} differs: ledger={old!r}, record={new!r}",
                        "location": str(ledger),
                    })

    for rid, (record_path, fm) in sorted(records.items()):
        if rid not in ledger_ids:
            changes.append({
                "type": "add",
                "record_id": rid,
                "field": "record",
                "old": "",
                "new": record_path.relative_to(root).as_posix(),
                "safe": True,
            })

    if missing_header:
        conflicts.append({
            "code": "LEDGER_HEADER_INCOMPLETE",
            "record_id": "",
            "message": "Missing required columns: " + ", ".join(missing_header),
            "location": str(ledger),
        })
    if duplicate_header:
        conflicts.append({
            "code": "LEDGER_HEADER_DUPLICATE",
            "record_id": "",
            "message": "Duplicate header columns: " + ", ".join(duplicate_header),
            "location": str(ledger),
        })

    return {
        "root": str(root),
        "ledger": str(ledger),
        "ledger_sha256": _sha256_bytes(ledger_bytes),
        "ledger_newline": newline,
        "sync_record_fields": sync_record_fields,
        "changes": changes,
        "conflicts": conflicts,
        "unknown_rows": unknown_rows,
        "custom_columns": [name for name in header if name not in LEDGER_HEADER],
        "preserved_notes": True,
        "has_bom": has_bom,
        "records": [_record_expected(record) for record in sorted(records.values(), key=lambda item: item.relative_path)],
    }


def apply_reconcile(root: Path, plan: dict[str, object], *, backup: bool = True) -> Path | None:
    """Recheck both sides of a plan with the project write lock held."""
    root = root.expanduser().resolve()
    with project_lock(root):
        if plan["conflicts"]:
            raise ValueError("LEDGER_RECONCILE_CONFLICT: resolve conflicts before applying the ledger")
        current = plan_reconcile(root, sync_record_fields=bool(plan["sync_record_fields"]))
        if current != plan:
            raise ValueError("LEDGER_RECONCILE_STALE: the ledger or records changed after planning")
        return _write_ledger(root, current, backup=backup)


def _write_ledger(root: Path, plan: dict[str, object], *, backup: bool) -> Path | None:
    if not plan["changes"]:
        return None
    ledger = Path(plan["ledger"])
    current_bytes = ledger.read_bytes() if ledger.is_file() else b""
    if str(plan.get("ledger_sha256", "")) != _sha256_bytes(current_bytes):
        raise ValueError("LEDGER_RECONCILE_STALE: the ledger changed after the plan was built; rebuild the plan")
    header, rows, has_bom, newline = _read_ledger(ledger)
    index = {name: pos for pos, name in enumerate(header)}
    by_id: dict[str, list[str]] = {}
    for row in rows:
        if len(row) != len(header):
            raise ValueError("LEDGER_ROW_INVALID: repair the ledger width before applying")
        values = _row_dict(header, row)
        rid = values.get("记录编号", "").strip()
        if rid:
            by_id[rid] = row

    records = {item["record_id"]: item for item in plan["records"]}
    new_ids: list[str] = []
    for change in plan["changes"]:
        rid = change["record_id"]
        field = change["field"]
        if change["type"] == "add":
            new_row = [""] * len(header)
            record = records[rid]
            fm_path = root / record["path"]
            fm, _ = parse_frontmatter(fm_path.read_text(encoding="utf-8"))
            values = {
                "记录编号": rid,
                "日期": str(fm.get("date", "") or ""),
                "实验类型": str(fm.get("experiment_type", "") or ""),
                "实验名称": _title(fm_path),
                "实验人": str(fm.get("recorder", "") or ""),
                "状态": record["status"],
                "文件路径": record["path"],
                "备注": "",
            }
            for name, value in values.items():
                if name in index:
                    new_row[index[name]] = value
            by_id[rid] = new_row
            new_ids.append(rid)
            continue
        row = by_id.get(rid)
        if row is None:
            continue
        while len(row) < len(header):
            row.append("")
        if field in index:
            row[index[field]] = str(change["new"])

    # Keep existing rows in their original order; append new rows at the end.
    plan_ids = {item["record_id"] for item in plan["records"]}
    ordered: list[list[str]] = []
    emitted: set[str] = set()
    for row in rows:
        values = _row_dict(header, row)
        rid = values.get("记录编号", "").strip()
        if rid and rid in by_id and rid in plan_ids and rid not in emitted:
            ordered.append(by_id[rid])
            emitted.add(rid)
        else:
            ordered.append(row)
    for rid in sorted(new_ids):
        ordered.append(by_id[rid])

    backup_path = None
    if backup and ledger.is_file():
        backup_dir = root / ".bioscroll" / "ledger-backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%S%fZ")
        backup_path = backup_dir / f"{stamp}.csv"
        atomic_write_bytes(backup_path, current_bytes)

    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator=newline)
    writer.writerow(header)
    writer.writerows(ordered)
    encoding = "utf-8-sig" if has_bom else "utf-8"
    atomic_write_bytes(ledger, output.getvalue().encode(encoding))
    return backup_path
