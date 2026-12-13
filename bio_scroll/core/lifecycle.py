"""Small, dependency-free helpers for finalized-record markers."""
from __future__ import annotations

import hashlib
import json
import os
import stat
import tempfile
from pathlib import Path
from typing import Any

FINAL_DIR = ".bioscroll/final"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_sha256(path: Path) -> str:
    """Hash a record exactly as stored, including its line endings."""
    return sha256_bytes(path.read_bytes())


def final_marker_path(record_path: Path, record_id: str) -> Path:
    """Return the sidecar marker used to detect edits after finalization."""
    if not record_id or any(part in record_id for part in ("/", "\\", "..")):
        raise ValueError("A valid record_id is required for the final marker")
    return record_path.parent / FINAL_DIR / f"{record_id}.json"


def read_final_marker(record_path: Path, record_id: str) -> dict[str, Any] | None:
    """Read a final marker, returning None when the record predates finalization."""
    marker = final_marker_path(record_path, record_id)
    if not marker.exists():
        return None
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"FINAL_MARKER_INVALID: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("FINAL_MARKER_INVALID: marker must be a JSON object")
    return data


def manifest_path(record: Path, fm: dict[str, str]) -> Path | None:
    declared = (fm.get("manifest") or fm.get("manifest_path") or "").strip()
    return (record.parent / declared).resolve() if declared else None


def manifest_drift(record: Path, fm: dict[str, str], marker: dict) -> bool:
    """Old markers certify only the Markdown and remain readable."""
    if "manifest_sha256" not in marker:
        return False
    linked = manifest_path(record, fm)
    try:
        return linked is None or file_sha256(linked) != marker["manifest_sha256"]
    except OSError:
        return True


def atomic_write_text(path: Path, text: str) -> None:
    """Replace a UTF-8 text file without exposing a partially written record."""
    original = path.read_bytes() if path.exists() else b""
    prefix = b"\xef\xbb\xbf" if original.startswith(b"\xef\xbb\xbf") else b""
    atomic_write_bytes(path, prefix + text.removeprefix("\ufeff").encode("utf-8"))


def atomic_write_bytes(path: Path, payload: bytes) -> None:
    """Commit exactly these bytes, preserving the original file mode."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temp = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        if path.exists():
            os.chmod(temp, stat.S_IMODE(path.stat().st_mode))
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


def write_final_marker(record_path: Path, record_id: str, payload: dict[str, Any]) -> Path:
    marker = final_marker_path(record_path, record_id)
    marker.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(marker, json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return marker


def remove_final_marker(record_path: Path, record_id: str) -> None:
    marker = final_marker_path(record_path, record_id)
    try:
        marker.unlink()
    except FileNotFoundError:
        return
