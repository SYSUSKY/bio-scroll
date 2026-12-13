#!/usr/bin/env python3
"""Compatibility entry point for the BioScroll package."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bio_scroll.core.frontmatter import RECORD_ID, parse_frontmatter, sample_ids, split_sections
from bio_scroll.core.profiles import resolve_profile
from bio_scroll.core.tables import parse_tables
from bio_scroll.records.discovery import record_files
