#!/usr/bin/env python3
"""Compatibility entry point for the BioScroll package."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Compatibility re-exports retained for older script callers.
from bio_scroll.core.frontmatter import (  # noqa: F401
    RECORD_ID,
    parse_frontmatter,
    sample_ids,
    split_sections,
)
from bio_scroll.core.profiles import resolve_profile  # noqa: F401
from bio_scroll.core.tables import parse_tables  # noqa: F401
from bio_scroll.records.discovery import record_files  # noqa: F401
