#!/usr/bin/env python3
"""Validate bundled record, guideline, checklist, and protocol-catalog configurations."""
from __future__ import annotations

import csv
import datetime as dt
import json
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
PROFILES = SKILL_DIR / "assets" / "record-profiles.json"
GUIDELINES = SKILL_DIR / "assets" / "reporting-guidelines.json"
DESIGN_CHECKLIST = SKILL_DIR / "assets" / "design-checklist.json"
CATALOG = SKILL_DIR / "assets" / "protocol-library" / "catalog" / "sources.csv"
ALLOWED_LIFECYCLE = {"active", "deprecated", "superseded", "archived"}


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def fail(errors: list[str], message: str) -> None:
    errors.append(message)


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
        if "aliases" in profile and not isinstance(profile["aliases"], list):
            fail(errors, f"Profile {key} aliases must be a list")
        if "repro" in profile and not isinstance(profile["repro"], list):
            fail(errors, f"Profile {key} repro items must be a list")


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


def validate_catalog(errors: list[str]) -> None:
    if not CATALOG.exists():
        fail(errors, f"Protocol catalog not found: {CATALOG}")
        return
    required = {"id", "category", "title", "license", "github_action", "lifecycle_status", "next_review_date"}
    with CATALOG.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
        if not rows:
            fail(errors, "Protocol catalog has no rows")
            return
        missing = required - set(rows[0].keys())
        if missing:
            fail(errors, f"Protocol catalog missing columns: {', '.join(sorted(missing))}")
            return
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


def main() -> int:
    errors: list[str] = []
    try:
        profiles = load_json(PROFILES)
        guidelines = load_json(GUIDELINES)
        checklist = load_json(DESIGN_CHECKLIST)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error loading configuration: {exc}")
        return 1

    validate_profiles(profiles, errors)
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
