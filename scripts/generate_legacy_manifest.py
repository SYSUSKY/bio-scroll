#!/usr/bin/env python3
"""Generate a hash manifest for an official pre-2.0 release archive.

The 1.x release archives did not include an install inventory.  A 2.0 update
therefore cannot tell an untouched official development file from a local
file that merely happens to share the same path.  This script records the
official bytes once, so later updaters can classify an old installation
without deleting user edits.

Usage:
    python scripts/generate_legacy_manifest.py \
        --zip /path/to/bio-scroll-v1.10.1-release.zip \
        --output bio_scroll/release/legacy-1.10.1.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
import zipfile
from pathlib import Path

SKIP_PARTS = {"__pycache__", ".bioscroll"}
SKIP_SUFFIXES = {".pyc", ".pyo"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def archive_sha256(path: Path) -> str:
    return sha256_file(path)


def extract_skill_root(archive_path: Path, destination: Path) -> Path:
    with zipfile.ZipFile(archive_path) as archive:
        root = destination.resolve()
        for member in archive.infolist():
            target = (destination / member.filename).resolve()
            if target != root and root not in target.parents:
                raise SystemExit(f"unsafe archive member: {member.filename}")
        archive.extractall(destination)
    for candidate in destination.rglob("SKILL.md"):
        return candidate.parent
    raise SystemExit("archive does not contain SKILL.md")


def should_skip(relative: Path) -> bool:
    return (
        any(part in SKIP_PARTS for part in relative.parts)
        or relative.suffix in SKIP_SUFFIXES
    )


def build_manifest(archive_path: Path, version: str | None) -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="bio-scroll-legacy-") as temporary:
        root = extract_skill_root(archive_path, Path(temporary))
        version_file = root / "VERSION"
        if not version_file.is_file():
            raise SystemExit("archive does not contain VERSION")
        actual_version = version_file.read_text(encoding="utf-8").strip()
        if version and version != actual_version:
            raise SystemExit(f"archive VERSION is {actual_version}, not {version}")
        files = {}
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(root)
            if should_skip(relative):
                continue
            files[relative.as_posix()] = sha256_file(path)
    return {
        "schema_version": "1.0",
        "version": actual_version,
        "release_asset": {
            "name": archive_path.name,
            "sha256": archive_sha256(archive_path),
        },
        "files": files,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate a legacy official-file hash manifest")
    parser.add_argument("--zip", required=True, type=Path, help="official pre-2.0 release archive")
    parser.add_argument("--version", help="expected VERSION (verified when supplied)")
    parser.add_argument("--output", required=True, type=Path, help="manifest JSON path")
    args = parser.parse_args(argv)

    manifest = build_manifest(args.zip.expanduser().resolve(), args.version)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {args.output} ({len(manifest['files'])} files, version {manifest['version']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())