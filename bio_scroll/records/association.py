"""Manifest association helpers: discover loose manifests and link records."""
from __future__ import annotations

import json
import os
from pathlib import Path

from bio_scroll.core.frontmatter import parse_frontmatter, set_frontmatter_values
from bio_scroll.core.lifecycle import atomic_write_text, final_marker_path
from bio_scroll.records.manifest import checked_manifest
from bio_scroll.records.project_snapshot import ProjectSnapshot, load_snapshot


def _relative(base: Path, target: Path) -> str:
    try:
        return os.path.relpath(target, base).replace("\\", "/")
    except ValueError:
        return target.as_posix()


def _looks_like_manifest(path: Path) -> bool:
    name = path.name.lower()
    return "manifest" in name or name.endswith("-manifest.json")


def scan_manifests(
    root: Path,
    *,
    snapshot: ProjectSnapshot | None = None,
) -> dict[str, list[dict[str, object]]]:
    """Return associated, loose, and invalid manifest JSON files under a project."""
    root = root.expanduser().resolve()
    if snapshot is None:
        snapshot = load_snapshot(root)
    declared: set[Path] = set()
    records: dict[str, tuple[Path, dict[str, str]]] = {}
    for record in snapshot.records:
        rid = (record.fm.get("record_id") or "").strip()
        records[rid] = (record.path, record.fm)
        declared_value = (record.fm.get("manifest") or record.fm.get("manifest_path") or "").strip()
        if declared_value:
            declared.add((record.path.parent / declared_value).resolve())

    associated: list[dict[str, object]] = []
    loose: list[dict[str, object]] = []
    invalid: list[dict[str, object]] = []
    for path in sorted(root.rglob("*.json")):
        if any(part.startswith(".") for part in path.relative_to(root).parts):
            continue
        rel = path.relative_to(root).as_posix()
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            if _looks_like_manifest(path):
                invalid.append({
                    "path": rel,
                    "record_id": "",
                    "code": "MANIFEST_UNREADABLE",
                    "message": str(exc),
                })
            continue
        if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
            if _looks_like_manifest(path):
                invalid.append({
                    "path": rel,
                    "record_id": "",
                    "code": "MANIFEST_FORMAT",
                    "message": "manifest must contain an entries array",
                })
            continue
        rid = str(data.get("record_id", "")).strip()
        if not rid:
            if _looks_like_manifest(path):
                invalid.append({
                    "path": rel,
                    "record_id": "",
                    "code": "MANIFEST_ID_MISSING",
                    "message": "manifest record_id is missing",
                })
            continue
        record_path = records[rid][0].relative_to(root).as_posix() if rid in records else ""
        item = {
            "path": rel,
            "record_id": rid,
            "entries": len(data["entries"]),
            "record_path": record_path,
        }
        if path.resolve() in declared:
            associated.append(item)
        else:
            loose.append(item)
    return {"associated": associated, "loose": loose, "invalid": invalid}


def link_manifest(record_path: Path, manifest_path: Path, *, dry_run: bool = False) -> dict[str, object]:
    """Link a record to a manifest after ownership and finalized-record checks."""
    record = record_path.expanduser().resolve()
    manifest = manifest_path.expanduser().resolve()
    text = record.read_text(encoding="utf-8")
    fm, _ = parse_frontmatter(text)
    rid = (fm.get("record_id") or "").strip()
    if not rid:
        raise ValueError("RECORD_ID_MISSING: a record_id is required before linking a manifest")

    data = checked_manifest(manifest, fm)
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
