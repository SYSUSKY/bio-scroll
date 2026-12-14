"""Filesystem locations and record-target guards used by BioScroll."""
from __future__ import annotations

from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2]


def require_record_file(path: Path) -> Path:
    """Return a record path, rejecting directory targets with a stable code.

    A missing path is left to the downstream reader so it keeps raising
    ``FILE_NOT_FOUND``; only the "directory where a record is required" case
    carries ``RECORD_REQUIRED``.
    """
    value = Path(path).expanduser()
    if value.is_dir():
        raise ValueError(f"RECORD_REQUIRED: expected a record file, got a directory: {value}")
    return value
