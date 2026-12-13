#!/usr/bin/env python3
"""Compatibility entry point for the BioScroll package."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bio_scroll.release.config_check import *  # noqa: F401,F403
from bio_scroll.release.config_check import main
from bio_scroll.release.config_check import __name__ as _impl_name  # noqa: F401

if __name__ != "__main__":
    sys.modules[__name__] = sys.modules[_impl_name]


if __name__ == "__main__":
    sys.exit(main())
