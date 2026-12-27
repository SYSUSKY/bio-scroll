"""Shared, dependency-free file-set identity helpers.

Three digests are kept distinct on purpose:

- ``payload_sha256``: canonical digest of sorted (path, sha256) pairs for a
  file set, independent of OS path ordering and archives.
- ``manifest_sha256``: raw SHA-256 of a manifest file (for example
  ``agent-payload-manifest.json``) when one is present.
- ``archive_sha256``: raw SHA-256 of a ZIP/archive file, as written to
  ``.sha256`` sidecars.

Release builds and the independent bench harness both call these helpers so a
payload digest means the same thing on Windows, Linux, and macOS.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from pathlib import Path

PAYLOAD_EXCLUDED_DIRS = ("__pycache__",)
PAYLOAD_EXCLUDED_SUFFIXES = (".pyc", ".pyo")


def sha256_file(path: Path) -> str:
    """Return the lowercase SHA-256 hex digest of a file's raw bytes."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def payload_identity(entries: Iterable[object]) -> list[dict[str, str]]:
    """Normalize file entries to path-sorted ``{"path", "sha256"}`` rows."""
    identity: list[dict[str, str]] = []
    for entry in entries:
        if isinstance(entry, dict):
            path = entry.get("path", "")
            digest = entry.get("sha256", "")
        else:
            path, digest = entry  # type: ignore[misc]
        identity.append({"path": str(path), "sha256": str(digest)})
    identity.sort(key=lambda item: item["path"])
    return identity


def payload_sha256(entries: Iterable[object]) -> str:
    """Hash the canonical (path, sha256) identity of a file set."""
    encoded = json.dumps(payload_identity(entries), separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def directory_payload_sha256(root: Path, *, exclude: Iterable[str] = ()) -> str:
    """Hash every regular file under ``root`` except caches and named paths."""
    root = Path(root)
    excluded = set(exclude)
    entries: list[tuple[str, str]] = []
    for path in root.rglob("*"):
        relative = path.relative_to(root)
        if path.is_symlink() or not path.is_file():
            continue
        if any(part in PAYLOAD_EXCLUDED_DIRS for part in relative.parts):
            continue
        if path.suffix in PAYLOAD_EXCLUDED_SUFFIXES:
            continue
        posix = relative.as_posix()
        if posix in excluded:
            continue
        entries.append((posix, sha256_file(path)))
    return payload_sha256(entries)