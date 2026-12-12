#!/usr/bin/env python3
"""Validate bundled record, guideline, checklist, and protocol-catalog configurations."""
from __future__ import annotations

import csv
import datetime as dt
import json
import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
SKILL_MD = SKILL_DIR / "SKILL.md"
PROFILES = SKILL_DIR / "assets" / "record-profiles.json"
PROTOCOL_MAP = SKILL_DIR / "assets" / "protocol-map.json"
GUIDELINES = SKILL_DIR / "assets" / "reporting-guidelines.json"
DESIGN_CHECKLIST = SKILL_DIR / "assets" / "design-checklist.json"
CATALOG = SKILL_DIR / "assets" / "protocol-library" / "catalog" / "sources.csv"
ALLOWED_LIFECYCLE = {"active", "deprecated", "superseded", "archived"}
REQUIRED_TAIL_SECTIONS = {"实验结果", "结果小结", "讨论思考"}
OPEN_LICENSES = {"CC BY 4.0", "CC BY 3.0", "CC BY-SA 3.0"}
LINK_ONLY_LICENSES = {"Proprietary/free-access", "CC BY-NC-ND 4.0"}
ALLOWED_SKILL_KEYS = {"name", "description", "license", "allowed-tools", "metadata", "compatibility"}
SKILL_KEY_RE = re.compile(r"^([A-Za-z][A-Za-z0-9_-]*):(?:\s*(.*))?$")
SKILL_NAME_RE = re.compile(r"^[a-z0-9-]+$")


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def fail(errors: list[str], message: str) -> None:
    errors.append(message)


def unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def validate_skill_frontmatter(path: Path = SKILL_MD, errors: list[str] | None = None) -> None:
    """Validate the SKILL.md frontmatter fields read by the skill loader."""
    if errors is None:
        errors = []
    if not path.exists():
        fail(errors, f"SKILL.md not found: {path}")
        return
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---(?:\n|$)", text, re.DOTALL)
    if not match:
        fail(errors, "SKILL.md must start with a YAML frontmatter block")
        return

    data: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#") or line[0].isspace():
            continue
        key_match = SKILL_KEY_RE.match(line)
        if not key_match:
            fail(errors, f"Invalid SKILL.md frontmatter line: {line!r}")
            continue
        data[key_match.group(1)] = unquote(key_match.group(2) or "")

    unexpected = set(data) - ALLOWED_SKILL_KEYS
    if unexpected:
        fail(errors, f"Unexpected SKILL.md frontmatter key(s): {', '.join(sorted(unexpected))}")

    name = data.get("name", "")
    if not name:
        fail(errors, "SKILL.md is missing 'name'")
    else:
        if not SKILL_NAME_RE.fullmatch(name) or name.startswith("-") or name.endswith("-") or "--" in name:
            fail(errors, f"SKILL.md name is not hyphen-case: {name!r}")
        if len(name) > 64:
            fail(errors, "SKILL.md name exceeds 64 characters")

    description = data.get("description", "")
    if not description:
        fail(errors, "SKILL.md is missing 'description'")
    else:
        if "<" in description or ">" in description:
            fail(errors, "SKILL.md description cannot contain angle brackets")
        if len(description) > 1024:
            fail(errors, f"SKILL.md description is too long ({len(description)} characters)")


def validate_profiles(profiles: dict, errors: list[str]) -> None:
    if not isinstance(profiles, dict) or "default" not in profiles:
        fail(errors, "record-profiles.json must be an object with a default profile")
        return
    for key, profile in profiles.items():
        if not isinstance(profile, dict):
            fail(errors, f"Profile {key} must be an object")
            continue
        sections = profile.get("sections")
        if not isinstance(sections, list) or not sections:
            fail(errors, f"Profile {key} must have a non-empty sections list")
            continue
        missing_tail = REQUIRED_TAIL_SECTIONS - set(sections)
        if missing_tail:
            fail(errors, f"Profile {key} is missing tail sections: {', '.join(sorted(missing_tail))}")
        if "aliases" in profile and not isinstance(profile["aliases"], list):
            fail(errors, f"Profile {key} aliases must be a list")
        if "repro" in profile and not isinstance(profile["repro"], list):
            fail(errors, f"Profile {key} repro items must be a list")
        if "tables" in profile:
            tables = profile["tables"]
            if not isinstance(tables, list):
                fail(errors, f"Profile {key} tables must be a list")
                continue
            table_ids: set[str] = set()
            for idx, spec in enumerate(tables):
                prefix = f"Profile {key} table {idx}"
                if not isinstance(spec, dict):
                    fail(errors, f"{prefix} must be an object")
                    continue
                table_id = str(spec.get("id", "")).strip()
                if not table_id:
                    fail(errors, f"{prefix} needs an id")
                elif table_id in table_ids:
                    fail(errors, f"{prefix} duplicate table id: {table_id}")
                else:
                    table_ids.add(table_id)
                if not str(spec.get("title", "")).strip():
                    fail(errors, f"{prefix} needs a title")
                if spec.get("section") not in sections:
                    fail(errors, f"{prefix} references missing section {spec.get('section')!r}")
                columns = spec.get("columns")
                if not isinstance(columns, list) or not columns or not all(str(c).strip() for c in columns):
                    fail(errors, f"{prefix} needs non-empty columns")
                    continue
                rows = spec.get("rows", [])
                if rows is None:
                    rows = []
                if not isinstance(rows, list):
                    fail(errors, f"{prefix} rows must be a list")
                    continue
                for row_idx, row in enumerate(rows):
                    if not isinstance(row, list) or len(row) != len(columns):
                        fail(errors, f"{prefix} row {row_idx} must match {len(columns)} columns")


def validate_reference_keys(profiles: dict, guidelines: dict, protocol_map: dict, errors: list[str]) -> None:
    profile_keys = set(profiles)
    for key in guidelines:
        if key != "default" and key not in profile_keys:
            fail(errors, f"Reporting guideline key {key} does not match a record profile")
    for key in protocol_map:
        if key != "default" and key not in profile_keys:
            fail(errors, f"Protocol map key {key} does not match a record profile")


def validate_guidelines(guidelines: dict, errors: list[str]) -> None:
    if not isinstance(guidelines, dict):
        fail(errors, "reporting-guidelines.json must be an object")
        return
    for key, value in guidelines.items():
        if not isinstance(value, dict):
            fail(errors, f"Guideline {key} must be an object")
            continue
        if "guidelines" in value and not isinstance(value["guidelines"], list):
            fail(errors, f"Guideline {key} guidelines must be a list")
        if "checks" in value and not isinstance(value["checks"], list):
            fail(errors, f"Guideline {key} checks must be a list")


def validate_design_checklist(checklist: dict, errors: list[str]) -> None:
    sections = checklist.get("sections")
    if not isinstance(sections, list) or not sections:
        fail(errors, "design-checklist.json must contain a non-empty sections list")
        return
    for idx, section in enumerate(sections):
        if not isinstance(section, dict):
            fail(errors, f"Design section {idx} must be an object")
            continue
        if not section.get("title", section.get("id")):
            fail(errors, f"Design section {idx} needs title or id")
        items = section.get("items")
        if not isinstance(items, list) or not items:
            fail(errors, f"Design section {section.get('title', idx)} needs non-empty items")
        for item in items:
            if not str(item).strip():
                fail(errors, f"Design section {section.get('title', idx)} contains an empty item")


def validate_catalog(errors: list[str], catalog_path: Path = CATALOG, base_dir: Path = SKILL_DIR) -> None:
    if not catalog_path.exists():
        fail(errors, f"Protocol catalog not found: {catalog_path}")
        return
    required = {"id", "category", "title", "license", "github_action", "lifecycle_status", "next_review_date", "github_path"}
    with catalog_path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
        if not rows:
            fail(errors, "Protocol catalog has no rows")
            return
        missing = required - set(rows[0].keys())
        if missing:
            fail(errors, f"Protocol catalog missing columns: {', '.join(sorted(missing))}")
            return

    ids: set[str] = set()
    for row in rows:
        row_id = row.get("id", "")
        if not row_id:
            fail(errors, "Catalog row is missing an ID")
            continue
        if row_id in ids:
            fail(errors, f"Duplicate catalog ID: {row_id}")
        ids.add(row_id)

    for row in rows:
        row_id = row.get("id", "")
        status = row.get("lifecycle_status", "active")
        if status not in ALLOWED_LIFECYCLE:
            fail(errors, f"{row_id}: invalid lifecycle status {status}")
        for field in ("review_date", "next_review_date"):
            value = row.get(field, "").strip()
            if value:
                try:
                    dt.date.fromisoformat(value)
                except ValueError:
                    fail(errors, f"{row_id}: invalid {field} {value}")

        action = row.get("github_action", "")
        license_name = row.get("license", "")
        redistribute = row.get("redistribute", "").strip().lower()
        if action == "include":
            if redistribute != "yes":
                fail(errors, f"{row_id}: include source must be marked redistributable")
            if license_name not in OPEN_LICENSES:
                fail(errors, f"{row_id}: include source uses non-open license {license_name}")
            for rel in row.get("github_path", "").split(";"):
                rel = rel.strip()
                if not rel:
                    fail(errors, f"{row_id}: include source has an empty bundled path")
                    continue
                if not (base_dir / rel).exists():
                    fail(errors, f"{row_id}: bundled file not found: {rel}")
        elif action == "link-only":
            if redistribute != "no":
                fail(errors, f"{row_id}: link-only source must not be marked redistributable")
            if license_name not in LINK_ONLY_LICENSES:
                fail(errors, f"{row_id}: link-only source uses unexpected license {license_name}")
        else:
            fail(errors, f"{row_id}: unknown github_action {action}")

        superseded_by = row.get("superseded_by", "").strip()
        if superseded_by and superseded_by not in ids:
            fail(errors, f"{row_id}: superseded_by references missing ID {superseded_by}")


def main() -> int:
    errors: list[str] = []
    validate_skill_frontmatter(SKILL_MD, errors)
    try:
        profiles = load_json(PROFILES)
        protocol_map = load_json(PROTOCOL_MAP)
        guidelines = load_json(GUIDELINES)
        checklist = load_json(DESIGN_CHECKLIST)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error loading configuration: {exc}")
        return 1

    validate_profiles(profiles, errors)
    validate_reference_keys(profiles, guidelines, protocol_map, errors)
    validate_guidelines(guidelines, errors)
    validate_design_checklist(checklist, errors)
    validate_catalog(errors)

    if errors:
        print("Configuration validation failed:")
        for error in errors:
            print(f"  - {error}")
        return 1
    print("Configuration validation passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
