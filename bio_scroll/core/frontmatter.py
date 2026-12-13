"""Front matter and section parsing for Markdown records."""
from __future__ import annotations

import re

RECORD_ID = re.compile(r"LAB-(\d{8})-(\d{2})")


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Parse scalar YAML-like front matter and return the remaining body."""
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
    """Return unique sample identifiers from a comma-separated value."""
    return list(dict.fromkeys(x.strip() for x in re.split("[,;，；]", value) if x.strip()))


def split_sections(body: str) -> list[dict[str, str]]:
    """Split a Markdown body on level-two headings."""
    parts = re.split(r"^##\s+(.+?)\s*$", body, flags=re.M)
    sections = []
    for i in range(1, len(parts), 2):
        sections.append({
            "heading": parts[i].strip(),
            "content": parts[i + 1] if i + 1 < len(parts) else "",
        })
    return sections
