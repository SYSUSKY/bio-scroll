#!/usr/bin/env python3
"""Shared helpers for BioScroll regression modules."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "scripts"))
PY = sys.executable


def run(args: list[str], cwd: Path = SKILL_DIR) -> subprocess.CompletedProcess[str]:
    """Run a command with UTF-8 capture."""
    return subprocess.run([PY, *args], cwd=cwd, text=True, encoding="utf-8", capture_output=True, check=False)
