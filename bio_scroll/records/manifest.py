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
import hashlib
import json
import os
import re
import sys
from pathlib import Path

from bio_scroll.core.frontmatter import parse_frontmatter, sample_ids
from bio_scroll.core.outputs import check_outputs, new_output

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


def init_manifest(record: Path, out: Path) -> list[dict[str, object]]:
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
    manifest = {"record_id": record_id, "entries": entries}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return entries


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


def checked_manifest(path: Path, fm: dict[str, str] | None = None) -> dict:
    data = load_manifest(path)
    owner = data["record_id"]
    if fm is not None and owner != fm.get("record_id"):
        raise ValueError(f"MANIFEST_ID_MISMATCH: {owner} vs {fm.get('record_id')}")
    allowed = sample_ids(fm.get("sample_ids", "")) if fm is not None else []
    if not data["entries"]:
        raise ValueError("MANIFEST_EMPTY: no files found. Check filenames and quote paths containing spaces.")
    for i, entry in enumerate(data["entries"], 1):
        if not isinstance(entry, dict) or entry.get("record_id") != owner:
            raise ValueError(f"ENTRY_ID_MISMATCH: entry {i} does not belong to {owner}")
        name = entry.get("file_path")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"PATH_MISSING: entry {i}")
        sid = entry.get("sample_id")
        if not isinstance(sid, str) or not sid.strip():
            raise ValueError(f"SAMPLE_UNRESOLVED: entry {i} ({name}) requires an explicit sample_id")
        if fm is not None and sid not in allowed:
            raise ValueError(f"SAMPLE_MISMATCH: entry {i} ({sid}) is not listed by {owner}")
    return data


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

    p_verify = sub.add_parser("verify", help="Verify local files in the manifest")
    p_verify.add_argument("--manifest", required=True, help="Manifest JSON path")

    p_verify.add_argument("--record", help="Also check ownership against a Markdown record")
    p_export = sub.add_parser("export", help="Export the manifest to CSV")
    p_export.add_argument("--manifest", required=True, help="Manifest JSON path")
    p_export.add_argument("--out", required=True, help="CSV output path")

    args = parser.parse_args(argv)

    if args.command == "init":
        record = Path(args.record).expanduser().resolve()
        out = Path(args.out).expanduser().resolve()
        if out.exists() and not args.force:
            raise SystemExit(f"Manifest already exists: {out} (use --force to overwrite)")
        if out == record:
            raise SystemExit("Choose a manifest path different from the source record")
        entries = init_manifest(record, out)
        print(f"Created manifest: {out}")
        print(f"Entries: {len(entries)}")
        if not entries:
            raise SystemExit("MANIFEST_EMPTY: draft retained. No recognizable file paths.")
        if any(not row["sample_id"] for row in entries):
            print("[Warning] SAMPLE_UNRESOLVED: assign sample_id manually before verification or export.")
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
