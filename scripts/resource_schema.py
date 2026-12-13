#!/usr/bin/env python3
"""Compatibility entry point for the BioScroll package."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import sys as _sys

from bio_scroll.core import resources as _impl
from bio_scroll.core.resources import *

if __name__ != "__main__":
    _sys.modules[__name__] = _impl
