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
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SKILL_DIR = Path(__file__).resolve().parent.parent
FILE_EXT_RE = re.compile(
    r"[A-Za-z0-9_./\\-]+\.(?:tif|tiff|fcs|xlsx|xls|csv|czi|lsm|nd2|lif|wsp|bmp|gel|scn|raw|ab1|fas|fasta|png|jpg|jpeg|pdf|docx|json|txt)",
    re.I,
)
ROLE_HINTS = (
    ("script", ("script", "code", ".py", ".R", ".sh", ".ipynb")),
    ("processed", ("processed", "analysis", "derived", "filter")),
    ("figure", ("figure", "plot", "fig", "image")),
    ("raw", ("raw", "原始")),
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        return {}, text
    data: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            key, value = line.split(":", 1)
            data[key.strip()] = value.strip().strip("\"'")
    return data, text[m.end():]


def detect_role(name: str) -> str:
    low = name.lower()
    for role, hints in ROLE_HINTS:
        if any(hint.lower() in low for hint in hints):
            return role
    return "raw"


def make_entry(record_id: str, sample_id: str, file_path: str, base_dir: Path) -> dict[str, object]:
    path = Path(file_path)
    local = path if path.is_absolute() else base_dir / path
    size = None
    digest = ""
    if local.exists():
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
    sample_ids = [x for x in re.split(r"[;,]", fm.get("sample_ids", "")) if x.strip()]
    base_dir = record.parent.resolve()
    files = []
    for match in FILE_EXT_RE.findall(body):
        name = match.strip().strip("()（）[]【】")
        if name and name not in files:
            files.append(name)
    entries = [make_entry(record_id, sample_ids[0] if sample_ids else "", file, base_dir) for file in files]
    manifest = {"record_id": record_id, "entries": entries}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return entries


def load_manifest(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def verify_manifest(manifest: Path) -> tuple[int, int, int]:
    data = load_manifest(manifest)
    entries = data.get("entries", [])
    errors = warnings = infos = 0
    base = manifest.parent
    for entry in entries:
        file_path = str(entry.get("file_path", ""))
        if not file_path:
            warnings += 1
            print("  [Warning] An entry has an empty file path")
            continue
        if file_path.startswith(("http://", "https://", "link-only:")):
            infos += 1
            print(f"  [Info] External or link-only file, not verified locally: {file_path}")
            continue
        local = Path(file_path)
        if not local.is_absolute():
            local = base / local
        if not local.exists():
            errors += 1
            print(f"  [Error] Raw file not found: {file_path}")
            continue
        recorded_size = entry.get("size_bytes")
        actual_size = local.stat().st_size
        if recorded_size is not None and recorded_size != actual_size:
            errors += 1
            print(f"  [Error] File size mismatch: {file_path} (recorded {recorded_size}, actual {actual_size})")
        recorded_hash = str(entry.get("sha256", ""))
        if recorded_hash:
            actual_hash = sha256_file(local)
            if recorded_hash != actual_hash:
                errors += 1
                print(f"  [Error] SHA-256 mismatch: {file_path}")
        else:
            infos += 1
            print(f"  [Info] Local file has no recorded hash: {file_path}")
    print(f"Verification complete: {len(entries)} entries; {errors} errors, {warnings} warnings, {infos} info")
    return errors, warnings, infos


def export_csv(manifest: Path, out: Path) -> None:
    data = load_manifest(manifest)
    fields = ["record_id", "sample_id", "role", "file_path", "file_type", "size_bytes", "sha256", "processed_from", "software_version", "notes"]
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for entry in data.get("entries", []):
            writer.writerow({field: entry.get(field, "") for field in fields})


def main() -> None:
    parser = argparse.ArgumentParser(description="Raw-data manifest tool")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Extract files from a record and create a manifest")
    p_init.add_argument("--record", required=True, help="Record Markdown file")
    p_init.add_argument("--out", default="data-manifest.json", help="Manifest output path")
    p_init.add_argument("--force", action="store_true", help="Overwrite an existing manifest")

    p_verify = sub.add_parser("verify", help="Verify local files in the manifest")
    p_verify.add_argument("--manifest", required=True, help="Manifest JSON path")

    p_export = sub.add_parser("export", help="Export the manifest to CSV")
    p_export.add_argument("--manifest", required=True, help="Manifest JSON path")
    p_export.add_argument("--out", required=True, help="CSV output path")

    args = parser.parse_args()

    if args.command == "init":
        record = Path(args.record).expanduser().resolve()
        out = Path(args.out).expanduser().resolve()
        if out.exists() and not args.force:
            raise SystemExit(f"Manifest already exists: {out} (use --force to overwrite)")
        entries = init_manifest(record, out)
        print(f"Created manifest: {out}")
        print(f"Entries: {len(entries)}")
    elif args.command == "verify":
        manifest = Path(args.manifest).expanduser().resolve()
        errors, _, _ = verify_manifest(manifest)
        sys.exit(1 if errors else 0)
    elif args.command == "export":
        manifest = Path(args.manifest).expanduser().resolve()
        export_csv(manifest, Path(args.out).expanduser().resolve())
        print(f"Exported CSV: {args.out}")


if __name__ == "__main__":
    main()
