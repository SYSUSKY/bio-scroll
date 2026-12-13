"""Shared record parsing and identity rules. Only scalar front matter is supported."""
from __future__ import annotations

import re
from pathlib import Path

RECORD_ID = re.compile(r"LAB-(\d{8})-(\d{2})")


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    text = text.removeprefix("\ufeff")
    match = re.match(r"^---\r?\n(.*?)\r?\n---(?:\r?\n|$)", text, re.S)
    if not match:
        return {}, text
    data = {}
    for line in match[1].splitlines():
        if not line or line[0].isspace() or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            # Older Windows paths use literal backslashes, including \t and \n.
            value = value[1:-1].replace(r'\"', '"') if value[0] == '"' else value[1:-1].replace("''", "'")
        data[key.strip()] = value
    return data, text[match.end():]


def sample_ids(value: str) -> list[str]:
    return list(dict.fromkeys(x.strip() for x in re.split("[,;，；]", value) if x.strip()))


def record_files(directory: Path):
    for path in sorted(directory.rglob("*.md")):
        if any(s.startswith(".") for s in path.relative_to(directory).parts):
            continue
        fm, _ = parse_frontmatter(path.read_text(encoding="utf-8"))
        if fm.get("doc_type", "").strip().lower() in {"experiment-plan", "plan"}:
            continue
        if "record_id" in fm or "experiment_type" in fm:
            yield path, fm


def resolve_profile(profiles: dict, type_name: str) -> tuple[str, dict]:
    if not type_name.strip():
        return "default", profiles.get("default", {})
    if type_name in profiles:
        return type_name, profiles[type_name]
    low = type_name.strip().lower()
    for key, prof in profiles.items():
        if key.lower() == low:
            return key, prof
        for alias in prof.get("aliases", []):
            if alias.lower() == low:
                return key, prof
    for key, prof in profiles.items():
        if key != "default" and (key in type_name or type_name in key):
            return key, prof
    return "default", profiles.get("default", {"sections": []})


def split_sections(body: str) -> list[dict[str, str]]:
    parts = re.split(r"^##\s+(.+?)\s*$", body, flags=re.M)
    sections = []
    for i in range(1, len(parts), 2):
        sections.append({
            "heading": parts[i].strip(),
            "content": parts[i + 1] if i + 1 < len(parts) else "",
        })
    return sections


def parse_tables(text: str) -> list[tuple[list[str], list[list[str]]]]:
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
