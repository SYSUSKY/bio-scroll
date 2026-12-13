"""Front matter and section parsing for Markdown records."""
from __future__ import annotations

import re

RECORD_ID = re.compile(r"LAB-(\d{8})-(\d{2})")


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Parse scalar YAML-like front matter and return the remaining body."""
    text = text.removeprefix("\ufeff")
    match = re.match(r"^---\r?\n(.*?)\r?\n---(?:\r?\n|$)", text, re.DOTALL)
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


def duplicate_frontmatter_keys(text: str) -> list[str]:
    """Return duplicate scalar keys inside the opening front-matter block."""
    source = text.removeprefix("\ufeff")
    match = re.match(r"^---\r?\n(.*?)\r?\n---(?:\r?\n|$)", source, re.DOTALL)
    if not match:
        return []
    seen: set[str] = set()
    duplicated: list[str] = []
    for line in match[1].splitlines():
        if not line or line[0].isspace() or line.startswith("#") or ":" not in line:
            continue
        key = line.split(":", 1)[0].strip()
        if key in seen and key not in duplicated:
            duplicated.append(key)
        seen.add(key)
    return duplicated


def sample_ids(value: str) -> list[str]:
    """Return unique sample identifiers from a comma-separated value."""
    return list(dict.fromkeys(x.strip() for x in re.split("[,;，；]", value) if x.strip()))


def split_sections(body: str) -> list[dict[str, str]]:
    """Split a Markdown body on level-two headings."""
    parts = re.split(r"^##\s+(.+?)\s*$", body, flags=re.MULTILINE)
    sections = []
    for i in range(1, len(parts), 2):
        sections.append({
            "heading": parts[i].strip(),
            "content": parts[i + 1] if i + 1 < len(parts) else "",
        })
    return sections


def frontmatter_scalar(value: str) -> str:
    """Format a single-line scalar without requiring a YAML dependency."""
    text = str(value).replace("\r", " ").replace("\n", " ").strip()
    if not text:
        return '""'
    needs_quotes = (
        text != str(value)
        or any(char in text for char in ':#"\'{}[]&*!|>%@`')
        or text.lower() in {"true", "false", "null", "yes", "no", "~"}
        or text[0] in "-?"
    )
    if not needs_quotes:
        return text
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def set_frontmatter_values(text: str, updates: dict[str, str]) -> str:
    """Update scalar front-matter keys while leaving the body byte-for-byte intact."""
    bom = "\ufeff" if text.startswith("\ufeff") else ""
    source = text[len(bom):]
    match = re.match(r"^---(\r?\n)(.*?)\r?\n---(?:\r?\n|$)", source, re.DOTALL)
    if not match:
        raise ValueError("FRONTMATTER_MISSING: cannot update a record without front matter")
    duplicates = duplicate_frontmatter_keys(text)
    if duplicates:
        raise ValueError(
            "FRONTMATTER_DUPLICATE_KEY: refusing to update duplicate keys: "
            + ", ".join(duplicates)
        )
    newline = match.group(1)
    lines = match.group(2).splitlines()
    for key, value in updates.items():
        replacement = f"{key}: {frontmatter_scalar(value)}"
        pattern = re.compile(rf"^\s*{re.escape(key)}\s*:")
        for index, line in enumerate(lines):
            if pattern.match(line):
                lines[index] = replacement
                break
        else:
            lines.append(replacement)
    body = source[match.end():]
    return f"{bom}---{newline}{newline.join(lines)}{newline}---{newline}{body}"
