#!/usr/bin/env python3
"""Initialize, verify, and export a raw-data manifest.

Usage:
    python scripts/manifest.py init --record <record.md> --out data-manifest.json
    python scripts/manifest.py verify --manifest data-manifest.json
    python scripts/manifest.py export --manifest data-manifest.json --out data-manifest.csv
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

from bio_scroll.core.codes import project_error
from bio_scroll.core.frontmatter import parse_frontmatter, sample_ids
from bio_scroll.core.lifecycle import atomic_write_bytes, manifest_path
from bio_scroll.core.outputs import check_outputs, new_output
from bio_scroll.core.paths import require_record_file

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

EXT = r"(?:tiff?|fcs|xlsx?|csv|czi|lsm|nd2|lif|wsp|bmp|gel|scn|raw|ab1|fas(?:ta)?|png|jpe?g|pdf|docx|json|txt|py|r|sh|ipynb)"
EXT_END = re.compile(r"\." + EXT + r"$", re.IGNORECASE)
EXTERNAL = ("https://", "http://", "link-only:")
# Prefer explicit Markdown, quotes and whole-line paths over token guessing.
PATHS = re.compile(
    r"""(?P<q>[`"'])(?P<quoted>[^`"\n]+?)(?P=q)"""
    r'|\]\((?P<link>[^)\n]+)\)'
    r'|(?P<url>(?:https?://|link-only:)[^\s<>，。；]+)'
    r'|(?P<plain>(?:[a-z]:)?[\w./\\-]+\.' + EXT + r')(?![\w-]|\.\w)', re.IGNORECASE
)


def files_in_text(body: str) -> list[str]:
    found = {}
    for line in body.splitlines():
        candidate = re.sub(r"^[-*]\s+", "", line.strip())
        candidate = re.sub(r"^(?:原始文件|原始数据|文件|raw files?|files?)\s*[:：]\s*", "", candidate, flags=re.IGNORECASE)
        if (not re.search(r"^[^/\\]+:\s+", candidate) and EXT_END.search(candidate) and not any(c in candidate for c in ('"', "'", "`", '|', '，', ';', '；', ',','：'))
                and len(list(PATHS.finditer(candidate))) <= 1 and not candidate.startswith("#")):
            found[candidate] = None
            continue
        for match in PATHS.finditer(line):
            name = (match["quoted"] or match["link"] or match["url"] or match["plain"]).strip()
            if name.lower().startswith(EXTERNAL):
                if EXT_END.search(re.split("[?#]", name)[0]) or name.startswith("link-only:"):
                    found[name] = None
            elif EXT_END.search(name):
                found[name] = None
    return list(found)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def detect_role(name: str) -> str:
    if Path(name).suffix.lower() in {".py", ".r", ".sh", ".ipynb"}:
        return "script"
    stem = Path(name).stem.lower()
    if any(token in stem for token in ("processed", "analysis", "derived", "filter")):
        return "processed"
    if stem.startswith(("figure", "fig_", "plot", "image")):
        return "figure"
    return "raw"


def make_entry(record_id: str, sample_id: str, file_path: str, base_dir: Path) -> dict[str, object]:
    path = Path(file_path)
    local = path if path.is_absolute() else base_dir / path
    size = None
    digest = ""
    if not file_path.lower().startswith(EXTERNAL) and local.is_file():
        try:
            size = local.stat().st_size
            digest = sha256_file(local)
        except OSError:
            size = None
    return {
        "record_id": record_id,
        "sample_id": sample_id,
        "role": detect_role(path.name),
        "file_path": file_path,
        "file_type": path.suffix.lower().lstrip("."),
        "size_bytes": size,
        "sha256": digest,
        "processed_from": "",
        "software_version": "",
        "notes": "",
    }


def _check_destination(record: Path, out: Path, fm: dict, entries: list[dict]) -> None:
    """Protect the same inputs for init, forced replacement, and refresh."""
    destination = out.resolve()
    if destination == record.resolve():
        raise project_error(
            "MANIFEST_OUTPUT_INPUT_CONFLICT",
            "Choose a manifest path different from the source record",
        )
    if fm.get("status", "").strip() == "定稿" and manifest_path(record, fm) == destination:
        raise ValueError("MANIFEST_REFRESH_FINALIZED: amend the record before replacing its linked manifest")
    for row in entries:
        name = row["file_path"]
        if not name.lower().startswith(EXTERNAL) and (out.parent / name).resolve() == destination:
            raise ValueError("OUTPUT_CONFLICT: the manifest path is also a record input; choose another --out")


def build_manifest(record: Path, out: Path) -> dict[str, object]:
    """Build a candidate manifest in memory without touching the output path."""
    text = record.read_text(encoding="utf-8")
    fm, body = parse_frontmatter(text)
    record_id = fm.get("record_id", "")
    if not record_id:
        raise ValueError("RECORD_ID_MISSING: record_id is required")
    samples = sample_ids(fm.get("sample_ids", ""))
    one_sample = samples[0] if len(samples) == 1 else ""
    entries = []
    for name in files_in_text(body):
        path = Path(name)
        if not name.lower().startswith(EXTERNAL) and not path.is_absolute():
            local = record.parent.resolve() / path
            try:
                name = Path(os.path.relpath(local, out.parent.resolve())).as_posix()
            except ValueError:  # different Windows drives
                name = str(local)
        item = make_entry(record_id, one_sample, name, out.parent)
        if not one_sample:
            item["notes"] = "待确认样本归属"
        entries.append(item)
    _reject_duplicate_paths(entries, "record file list")
    _check_destination(record, out, fm, entries)
    return {"record_id": record_id, "entries": entries}


def _path_key(value: str) -> str:
    """Normalize manifest paths only for matching, never for storage."""
    return os.path.normcase(os.path.normpath(value.replace("\\", "/")))


def _duplicate_paths(entries: list[dict]) -> list[str]:
    """Return file_path values whose normalized form appears more than once."""
    seen: set[str] = set()
    duplicates: list[str] = []
    for row in entries:
        if not isinstance(row, dict):
            continue
        raw = row.get("file_path")
        if not isinstance(raw, str) or not raw.strip():
            continue
        key = _path_key(raw)
        if key in seen and raw not in duplicates:
            duplicates.append(raw)
        seen.add(key)
    return duplicates


def _reject_duplicate_paths(entries: list[dict], label: str = "manifest") -> None:
    duplicates = _duplicate_paths(entries)
    if duplicates:
        raise project_error(
            "MANIFEST_DUPLICATE_PATH",
            f"{label} has multiple entries for the same normalized path: " + ", ".join(sorted(duplicates)),
        )


def _merge_manual_entries(old: dict, new: dict) -> tuple[dict, int]:
    """Keep human-maintained fields for files that still exist in the record."""
    if old.get("record_id") != new.get("record_id"):
        raise ValueError(
            "MANIFEST_ID_MISMATCH: existing manifest belongs to "
            f"{old.get('record_id', '-')}, not {new.get('record_id', '-')}"
        )
    _reject_duplicate_paths(old.get("entries", []), "existing manifest")
    _reject_duplicate_paths(new.get("entries", []), "candidate manifest")
    old_by_path = {
        _path_key(str(row.get("file_path", ""))): row
        for row in old.get("entries", [])
        if isinstance(row, dict) and row.get("file_path")
    }
    preserved = 0
    for row in new.get("entries", []):
        previous = old_by_path.get(_path_key(str(row.get("file_path", ""))))
        if not previous:
            continue
        merged = dict(previous)
        merged.update(
            {
                "record_id": row["record_id"],
                "file_path": row["file_path"],
                "file_type": row["file_type"],
                "size_bytes": row["size_bytes"],
                "sha256": row["sha256"],
            }
        )
        # Keep an explicit sample assignment and human notes. Auto-detected
        # role/type values are refreshed only when the old value is empty.
        for field in ("sample_id", "processed_from", "software_version", "notes", "role"):
            if previous.get(field) not in (None, ""):
                merged[field] = previous[field]
            else:
                merged[field] = row.get(field, "")
        row.clear()
        row.update(merged)
        preserved += 1
    return new, preserved


DIFF_FIELDS = (
    "sample_id",
    "role",
    "file_path",
    "file_type",
    "size_bytes",
    "sha256",
    "processed_from",
    "software_version",
    "notes",
)


def diff_manifests(old: dict, new: dict) -> dict[str, object]:
    """Return a read-only row-level diff between two manifest documents."""
    _reject_duplicate_paths(old.get("entries", []), "existing manifest")
    _reject_duplicate_paths(new.get("entries", []), "candidate manifest")
    old_entries = {
        _path_key(str(row.get("file_path", ""))): row
        for row in old.get("entries", [])
        if isinstance(row, dict) and row.get("file_path")
    }
    new_entries = {
        _path_key(str(row.get("file_path", ""))): row
        for row in new.get("entries", [])
        if isinstance(row, dict) and row.get("file_path")
    }
    added: list[dict[str, object]] = []
    removed: list[dict[str, object]] = []
    changed: list[dict[str, object]] = []
    unchanged = 0

    for key, row in new_entries.items():
        if key not in old_entries:
            added.append({"file_path": str(row.get("file_path", "")), "changes": []})
            continue
        previous = old_entries[key]
        changes = []
        for field in DIFF_FIELDS:
            old_value = previous.get(field, "")
            new_value = row.get(field, "")
            if str(old_value) != str(new_value):
                changes.append({"field": field, "old": old_value, "new": new_value})
        if changes:
            changed.append({"file_path": str(row.get("file_path", "")), "changes": changes})
        else:
            unchanged += 1

    for key, row in old_entries.items():
        if key not in new_entries:
            removed.append({"file_path": str(row.get("file_path", ""))})

    return {
        "added": added,
        "removed": removed,
        "changed": changed,
        "unchanged": unchanged,
        "total": len(new_entries),
    }


def _backup_manifest(out: Path) -> Path | None:
    """Keep a byte-for-byte copy of an existing manifest before replacement."""
    if not out.is_file():
        return None
    backup_dir = out.parent / ".bioscroll" / "manifest-backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%S%fZ")
    backup = backup_dir / f"{out.name}.{stamp}.bak"
    shutil.copy2(out, backup)
    return backup


def write_manifest(out: Path, manifest: dict, *, preserve_existing: bool = True) -> Path | None:
    """Atomically write a manifest, optionally backing up the old bytes first."""
    out.parent.mkdir(parents=True, exist_ok=True)
    backup = _backup_manifest(out) if preserve_existing else None
    payload = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    atomic_write_bytes(out, payload.encode("utf-8"))
    return backup


def init_manifest(
    record: Path,
    out: Path,
    *,
    merge_existing: bool = True,
    allow_empty: bool = False,
) -> list[dict[str, object]]:
    """Build and write a manifest without ever truncating an existing file on failure."""
    candidate = build_manifest(record, out)
    entries = candidate["entries"]
    if not entries and not allow_empty:
        raise ValueError(
            "MANIFEST_EMPTY: no recognizable file paths; the existing manifest was not changed"
        )
    if out.is_file():
        old = load_manifest(out)
        if merge_existing:
            candidate, _ = _merge_manual_entries(old, candidate)
        elif old["record_id"] != candidate["record_id"]:
            raise ValueError("MANIFEST_ID_MISMATCH: existing manifest belongs to another record")
    write_manifest(out, candidate)
    return entries


MANUAL_PROTECTED_FIELDS = ("sample_id", "role", "processed_from", "software_version", "notes")


def refresh_manifest(
    record: Path,
    out: Path | None = None,
    *,
    dry_run: bool = False,
    apply: bool = False,
    allow_unresolved: bool = False,
) -> dict[str, object]:
    """Safely refresh an existing manifest while preserving manual fields."""
    record = record.expanduser().resolve()
    raw_record = record.read_bytes()
    text = raw_record.decode("utf-8")
    fm, _ = parse_frontmatter(text)
    rid = (fm.get("record_id") or "").strip()
    if not rid:
        raise ValueError("RECORD_ID_MISSING: record_id is required before refreshing a manifest")

    if fm.get("status", "").strip() == "定稿":
        raise ValueError("MANIFEST_REFRESH_FINALIZED: amend the finalized record before refreshing its manifest")

    declared = (fm.get("manifest") or fm.get("manifest_path") or "").strip()
    target = out.expanduser().resolve() if out else (record.parent / declared).resolve() if declared else None
    if target is None:
        raise ValueError("MANIFEST_REFRESH_TARGET: provide --out or link an existing manifest first")

    candidate = build_manifest(record, target)
    old: dict[str, object] | None = None
    diff: dict[str, object] | None = None
    preserved = 0
    conflicts: list[dict[str, object]] = []

    if target.is_file():
        old = load_manifest(target)
        candidate, preserved = _merge_manual_entries(old, candidate)
        diff = diff_manifests(old, candidate)
        for changed in diff.get("changed", []):
            for change in changed.get("changes", []):
                if change["field"] in MANUAL_PROTECTED_FIELDS and str(change.get("old", "")).strip() and str(change.get("new", "")).strip():
                    conflicts.append({
                        "file_path": changed["file_path"],
                        "field": change["field"],
                        "old": change["old"],
                        "new": change["new"],
                    })

    unresolved = [row["file_path"] for row in candidate["entries"] if not str(row.get("sample_id", "")).strip()]
    missing_files: list[str] = []
    external_links: list[str] = []
    for row in candidate["entries"]:
        name = str(row.get("file_path", ""))
        if name.lower().startswith(EXTERNAL):
            external_links.append(name)
        elif not (target.parent / name).is_file():
            missing_files.append(name)
    validation_errors: list[str] = []
    try:
        validate_manifest(
            candidate,
            fm,
            allow_unresolved=allow_unresolved and not conflicts,
        )
    except ValueError as exc:
        validation_errors.append(str(exc))

    if conflicts and apply:
        raise ValueError("MANIFEST_MANUAL_CONFLICT: review manual fields before applying the manifest refresh")
    if apply and validation_errors:
        if unresolved and not allow_unresolved:
            raise ValueError("MANIFEST_UNRESOLVED: assign sample_id before applying the manifest refresh")
        raise ValueError("MANIFEST_INVALID: " + validation_errors[0])

    backup = None
    if apply:
        # Snapshot first: a manifest change must never be left without a revision.
        from bio_scroll.records.history import snapshot

        snapshot(
            record,
            "manifest-refresh",
            "Refresh raw-data manifest",
            manifest=target.read_bytes() if target.is_file() else None,
            data=raw_record,
            operation="manifest_refresh",
            state="committed",
        )
        backup = write_manifest(target, candidate)

    return {
        "record": str(record),
        "target": str(target),
        "entries": len(candidate["entries"]),
        "preserved": preserved,
        "diff": diff,
        "conflicts": conflicts,
        "missing_files": missing_files,
        "external_links": external_links,
        "unresolved_sample_ids": unresolved,
        "validation_errors": validation_errors,
        "allow_unresolved": allow_unresolved,
        "backup": str(backup) if backup else None,
        "applied": apply,
        "dry_run": dry_run,
    }


def load_manifest(path: Path) -> dict[str, object]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"MANIFEST_READ_ERROR: {path}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        raise ValueError("MANIFEST_FORMAT: expected an entries array")
    if not isinstance(data.get("record_id"), str) or not data["record_id"].strip():
        raise ValueError("MANIFEST_ID_MISSING: missing record_id")
    return data


def validate_manifest(data: dict, fm: dict[str, str] | None = None, *, allow_unresolved: bool = False) -> dict:
    """Validate a manifest document in memory, optionally against a record."""
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        raise ValueError("MANIFEST_FORMAT: expected an entries array")
    owner = data.get("record_id")
    if not isinstance(owner, str) or not owner.strip():
        raise ValueError("MANIFEST_ID_MISSING: missing record_id")
    if fm is not None and owner != fm.get("record_id"):
        raise ValueError(f"MANIFEST_ID_MISMATCH: {owner} vs {fm.get('record_id')}")
    allowed = sample_ids(fm.get("sample_ids", "")) if fm is not None else []
    if not data["entries"]:
        raise ValueError("MANIFEST_EMPTY: no files found. Check filenames and quote paths containing spaces.")
    _reject_duplicate_paths(data["entries"])
    for i, entry in enumerate(data["entries"], 1):
        if not isinstance(entry, dict) or entry.get("record_id") != owner:
            raise ValueError(f"ENTRY_ID_MISMATCH: entry {i} does not belong to {owner}")
        name = entry.get("file_path")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"PATH_MISSING: entry {i}")
        sid = entry.get("sample_id")
        if not isinstance(sid, str) or (not sid.strip() and not allow_unresolved):
            raise ValueError(f"SAMPLE_UNRESOLVED: entry {i} ({name}) requires an explicit sample_id")
        if fm is not None and sid and sid not in allowed:
            raise ValueError(f"SAMPLE_MISMATCH: entry {i} ({sid}) is not listed by {owner}")
    return data


def checked_manifest(path: Path, fm: dict[str, str] | None = None) -> dict:
    return validate_manifest(load_manifest(path), fm)


def file_issues(data: dict, base: Path):
    for entry in data["entries"]:
        name = entry["file_path"]
        if name.lower().startswith(EXTERNAL):
            yield "Info", f"External link, not checked locally: {name}"
            continue
        local = base / name
        try:
            if not local.is_file():
                yield "Error", f"FILE_MISSING: {name}"
                continue
            if entry.get("size_bytes") != local.stat().st_size:
                yield "Error", f"SIZE_MISMATCH: {name}"
            if not entry.get("sha256"):
                yield "Error", f"HASH_MISSING: {name}"
            elif entry["sha256"] != sha256_file(local):
                yield "Error", f"HASH_MISMATCH: {name}"
        except OSError as exc:
            yield "Error", f"FILE_UNREADABLE: {name}: {exc}"


def verify_manifest(manifest: Path, fm=None) -> tuple[int, int, int]:
    data = checked_manifest(manifest, fm)
    errors = infos = 0
    for kind, message in file_issues(data, manifest.parent):
        print(f"  [{kind}] {message}")
        errors += kind == "Error"
        infos += kind == "Info"
    print(f"Verification complete: {len(data['entries'])} entries; {errors} errors, 0 warnings, {infos} info")
    return errors, 0, infos


def manifest_inputs(manifest: Path, data: dict) -> set[Path]:
    """Include local paths even if the referenced file is currently missing."""
    return {manifest} | {
        manifest.parent / row["file_path"] for row in data["entries"]
        if not row["file_path"].lower().startswith(EXTERNAL)
    }


def export_csv(manifest: Path, out: Path) -> None:
    data = checked_manifest(manifest)
    fields = ["record_id", "sample_id", "role", "file_path", "file_type", "size_bytes", "sha256", "processed_from", "software_version", "notes"]
    check_outputs([out], manifest_inputs(manifest, data))
    with new_output(out) as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for entry in data.get("entries", []):
            writer.writerow({field: entry.get(field, "") for field in fields})


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Raw-data manifest tool")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Extract files from a record and create a manifest")
    p_init.add_argument("--record", required=True, help="Record Markdown file")
    p_init.add_argument("--out", default="data-manifest.json", help="Manifest output path")
    p_init.add_argument("--force", action="store_true", help="Overwrite an existing manifest")
    p_init.add_argument("--dry-run", action="store_true", help="Show the candidate without writing")

    p_verify = sub.add_parser("verify", help="Verify local files in the manifest")
    p_verify.add_argument("--manifest", required=True, help="Manifest JSON path")

    p_verify.add_argument("--record", help="Also check ownership against a Markdown record")
    p_export = sub.add_parser("export", help="Export the manifest to CSV")
    p_export.add_argument("--manifest", required=True, help="Manifest JSON path")
    p_export.add_argument("--out", required=True, help="CSV output path")

    p_refresh = sub.add_parser("refresh", help="Refresh an existing manifest while preserving manual fields")
    p_refresh.add_argument("--record", required=True, help="Record Markdown file")
    p_refresh.add_argument("--out", help="Manifest path; defaults to the linked manifest")
    refresh_mode = p_refresh.add_mutually_exclusive_group()
    refresh_mode.add_argument("--dry-run", action="store_true", help="Show the refresh plan without writing")
    refresh_mode.add_argument("--apply", action="store_true", help="Apply the safe refresh after reviewing conflicts")
    p_refresh.add_argument("--json", action="store_true", help="Print the refresh plan as JSON")
    p_refresh.add_argument("--allow-unresolved", action="store_true", help="Allow entries that still need a sample_id")

    p_link = sub.add_parser("link", help="Link a record to a manifest")
    p_link.add_argument("--record", required=True, help="Record Markdown file")
    p_link.add_argument("--manifest", required=True, help="Manifest JSON path")
    p_link.add_argument("--dry-run", action="store_true", help="Show the association without writing")

    args = parser.parse_args(argv)

    if getattr(args, "record", None) and args.command in {"init", "refresh", "link", "verify"}:
        require_record_file(Path(args.record)).expanduser()

    if args.command == "init":
        record = Path(args.record).expanduser().resolve()
        out = Path(args.out).expanduser().resolve()
        if out == record:
            raise project_error(
                "MANIFEST_OUTPUT_INPUT_CONFLICT",
                "Choose a manifest path different from the source record",
            )
        if out.exists() and not args.force:
            raise project_error(
                "MANIFEST_EXISTS",
                f"Manifest already exists: {out} (use --force to overwrite)",
            )
        try:
            candidate = build_manifest(record, out)
        except ValueError as exc:
            if str(exc).startswith("OUTPUT_CONFLICT:"):
                raise SystemExit(str(exc)) from exc
            raise
        entries = candidate["entries"]
        if not entries:
            raise SystemExit(
                "MANIFEST_EMPTY: no recognizable file paths; the existing manifest was not changed"
            )
        old = load_manifest(out) if out.is_file() else None
        preserved = 0
        removed: list[str] = []
        preview_diff: dict[str, object] | None = None
        if old is not None:
            preview_diff = diff_manifests(old, candidate)
            removed = [row["file_path"] for row in preview_diff["removed"]]
            candidate, preserved = _merge_manual_entries(old, candidate)

        print(f"Candidate manifest: {out}")
        print(f"Entries: {len(entries)}")
        print(f"Preserved manual entries: {preserved}")
        if preview_diff is not None:
            print(
                "Diff: "
                f"added {len(preview_diff['added'])}, "
                f"removed {len(preview_diff['removed'])}, "
                f"changed {len(preview_diff['changed'])}, "
                f"unchanged {preview_diff['unchanged']}"
            )
            for row in preview_diff["added"]:
                print(f"  add: {row['file_path']}")
            for row in preview_diff["removed"]:
                print(f"  remove: {row['file_path']}")
            for row in preview_diff["changed"]:
                fields = ", ".join(change["field"] for change in row["changes"])
                print(f"  change: {row['file_path']} ({fields})")
        if removed:
            print(f"Entries no longer linked: {len(removed)} (not retained)")
        if args.dry_run:
            print("Dry run: no files were written")
            return
        backup = write_manifest(out, candidate)
        if backup:
            print(f"Previous manifest backed up: {backup}")
        print(f"Created manifest: {out}")
        if any(not row["sample_id"] for row in entries):
            print("[Warning] SAMPLE_UNRESOLVED: assign sample_id manually before verification or export.")
    if args.command == "refresh":
        record = Path(args.record).expanduser().resolve()
        out = Path(args.out).expanduser().resolve() if args.out else None
        result = refresh_manifest(
            record,
            out,
            dry_run=args.dry_run,
            apply=args.apply,
            allow_unresolved=args.allow_unresolved,
        )
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return
        print(f"Manifest refresh: {result['target']}")
        print(f"Entries: {result['entries']}; preserved manual fields: {result['preserved']}")
        if result["diff"] is not None:
            diff = result["diff"]
            print(
                "Diff: "
                f"added {len(diff['added'])}, removed {len(diff['removed'])}, "
                f"changed {len(diff['changed'])}, unchanged {diff['unchanged']}"
            )
        if result["conflicts"]:
            print(f"Manual conflicts: {len(result['conflicts'])}")
            for conflict in result["conflicts"]:
                print(f"  conflict: {conflict['file_path']} {conflict['field']}")
        if result["unresolved_sample_ids"]:
            print(f"Unresolved sample IDs: {len(result['unresolved_sample_ids'])}")
        for error in result.get("validation_errors", []):
            print(f"[Error] {error}")
        if not args.apply:
            print("Dry run: no files were written")
        elif result["backup"]:
            print(f"Previous manifest backed up: {result['backup']}")
    if args.command == "link":
        from bio_scroll.records.association import link_manifest

        record = Path(args.record).expanduser().resolve()
        manifest = Path(args.manifest).expanduser().resolve()
        result = link_manifest(record, manifest, dry_run=args.dry_run)
        if args.dry_run:
            print(f"Dry run: would link {result['record_id']} to {result['target']}")
            print(f"Entries: {result['entries']}")
            return
        print(f"Linked manifest: {result['target']}")
        print(f"Record: {result['record']}")
    elif args.command == "verify":
        manifest = Path(args.manifest).expanduser().resolve()
        fm = parse_frontmatter(Path(args.record).read_text(encoding="utf-8"))[0] if args.record else None
        errors, _, _ = verify_manifest(manifest, fm)
        sys.exit(1 if errors else 0)
    elif args.command == "export":
        manifest = Path(args.manifest).expanduser().resolve()
        export_csv(manifest, Path(args.out).expanduser().resolve())
        print(f"Exported CSV: {args.out}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc))
