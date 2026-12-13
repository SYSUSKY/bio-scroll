"""Discover Markdown records without treating plans as records."""
from __future__ import annotations

from pathlib import Path

from bio_scroll.records.project_snapshot import load_snapshot


def discover_records(directory: Path) -> dict[str, object]:
    """Scan a project without letting one unreadable Markdown file abort the batch."""
    return load_snapshot(directory).discovery_dict()


def record_files(directory: Path):
    """Yield record paths and their front matter, preserving the old API."""
    yield from discover_records(directory)["records"]
