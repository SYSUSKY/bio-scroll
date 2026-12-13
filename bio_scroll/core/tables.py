"""Markdown table parsing."""
from __future__ import annotations


def parse_tables(text: str) -> list[tuple[list[str], list[list[str]]]]:
    """Parse pipe tables into header and body rows."""
    lines = text.splitlines()
    tables = []
    i = 0
    while i < len(lines):
        if lines[i].strip().startswith("|"):
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i].strip())
                i += 1
            if len(block) < 2:
                continue
            rows = []
            for ln in block:
                s = ln[1:] if ln.startswith("|") else ln
                s = s[:-1] if s.endswith("|") else s
                rows.append([c.strip() for c in s.split("|")])
            sep = [c.replace(":", "").replace("-", "").strip() for c in rows[1]]
            if any(sep):
                continue
            tables.append((rows[0], rows[2:]))
        else:
            i += 1
    return tables
