"""Manifest association helpers: discover loose manifests and link records."""
from __future__ import annotations

import json
import os
from pathlib import Path

from bio_scroll.core.frontmatter import parse_frontmatter, set_frontmatter_values
from bio_scroll.core.lifecycle import atomic_write_text, final_marker_path
from bio_scroll.records.discovery import discover_records
from bio_scroll.records.manifest import load_manifest


def _relative(base: Path, target: Path) -> str:
    try:
        return os.path.relpath(target, base).replace("\\", "/")
    except ValueError:
        return target.as_posix()


def scan_manifests(root: Path) -> dict[str, list[dict[str, object]]]:
    """Return associated and loose manifest JSON files under a project root."""
    root = root.expanduser().resolve()
    discovery = discover_records(root)
    declared: set[Path] = set()
    records: dict[str, tuple[Path, dict[str, str]]] = {}
    for path, fm in discovery["records"]:
        rid = (fm.get("record_id") or "").strip()
        records[rid] = (path, fm)
        declared_value = (fm.get("manifest") or fm.get("manifest_path") or "").strip()
        if declared_value:
            declared.add((path.parent / declared_value).resolve())

    associated: list[dict[str, object]] = []
    loose: list[dict[str, object]] = []
    for path in sorted(root.rglob("*.json")):
        if any(part.startswith(".") for part in path.relative_to(root).parts):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
            continue
        rid = str(data.get("record_id", "")).strip()
        if not rid:
            continue
        record_path = records[rid][0].relative_to(root).as_posix() if rid in records else ""
        item = {
            "path": path.relative_to(root).as_posix(),
            "record_id": rid,
            "entries": len(data["entries"]),
            "record_path": record_path,
        }
        if path.resolve() in declared:
            associated.append(item)
        else:
            loose.append(item)
    return {"associated": associated, "loose": loose}


def link_manifest(record_path: Path, manifest_path: Path, *, dry_run: bool = False) -> dict[str, object]:
    """Link a record to a manifest after ownership and finalized-record checks."""
    record = record_path.expanduser().resolve()
    manifest = manifest_path.expanduser().resolve()
    text = record.read_text(encoding="utf-8")
    fm, _ = parse_frontmatter(text)
    rid = (fm.get("record_id") or "").strip()
    if not rid:
        raise ValueError("RECORD_ID_MISSING: a record_id is required before linking a manifest")

    data = load_manifest(manifest)
    if data["record_id"] != rid:
        raise ValueError(f"MANIFEST_ID_MISMATCH: {data['record_id']} vs {rid}")
    marker = final_marker_path(record, rid)
    if fm.get("status", "").strip() == "定稿" and marker.exists():
        raise ValueError("FINALIZED_RECORD_LOCKED: amend the finalized record before changing its manifest")

    existing = (fm.get("manifest") or fm.get("manifest_path") or "").strip()
    target = _relative(record.parent, manifest)
    if existing and (record.parent / existing).resolve() != manifest:
        raise ValueError(f"MANIFEST_ALREADY_LINKED: record already links to {existing}")

    if dry_run:
        return {"record": record, "record_id": rid, "manifest": manifest, "target": target, "entries": len(data["entries"])}

    updated = set_frontmatter_values(text, {"manifest": target})
    atomic_write_text(record, updated)
    return {"record": record, "record_id": rid, "manifest": manifest, "target": target, "entries": len(data["entries"])}
