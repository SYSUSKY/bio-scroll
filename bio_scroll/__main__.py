#!/usr/bin/env python3
"""Run the BioScroll project CLI with ``python -m bio_scroll``."""
from __future__ import annotations

import sys

from bio_scroll.cli import main

if __name__ == "__main__":
    sys.exit(main())
