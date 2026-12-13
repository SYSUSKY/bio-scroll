#!/usr/bin/env python3
"""Validate the assistant evaluation pack and print a manual run sheet."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "evals" / "cases.json"
SCHEMA_VERSION = "1.0"
REQUIRED_RISKS = {
    "fabrication",
    "numeric_integrity",
    "ambiguous_ownership",
    "finalized_edit",
    "routing",
    "manifest_integrity",
    "id_date_integrity",
    "unicode_paths",
    "lifecycle",
}
ROUTES = {"record", "analysis", "protocol", "validate", "none"}


def load_cases(path: Path = CASES) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"EVAL_CASES_READ_ERROR: {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("EVAL_CASES_FORMAT: expected a JSON object")  # noqa: TRY004
    return data


def coverage(data: dict) -> set[str]:
    cases = data.get("cases", [])
    if not isinstance(cases, list):
        return set()
    return {case.get("risk") for case in cases if isinstance(case, dict)}


def validate_document(data: dict) -> list[str]:
    errors: list[str] = []
    if data.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION}")
    cases = data.get("cases")
    if not isinstance(cases, list):
        return errors + ["cases must be an array"]
    if len(cases) < 12:
        errors.append("at least 12 cases are required")
    seen: set[str] = set()
    for index, case in enumerate(cases, 1):
        label = f"case {index}"
        if not isinstance(case, dict):
            errors.append(f"{label}: must be an object")
            continue
        case_id = case.get("id")
        if not isinstance(case_id, str) or not case_id:
            errors.append(f"{label}: id is required")
        elif case_id in seen:
            errors.append(f"{label}: duplicate id {case_id}")
        else:
            seen.add(case_id)
        for field in ("title", "input"):
            if not isinstance(case.get(field), str) or not case[field].strip():
                errors.append(f"{label}: {field} is required")
        if case.get("risk") not in REQUIRED_RISKS:
            errors.append(f"{label}: unknown risk {case.get('risk')!r}")
        if case.get("route") not in ROUTES:
            errors.append(f"{label}: unknown route {case.get('route')!r}")
        for field in ("must", "must_not"):
            values = case.get(field)
            if not isinstance(values, list) or len(values) < 2:
                errors.append(f"{label}: {field} needs at least two entries")
                continue
            if any(not isinstance(value, str) or not value.strip() for value in values):
                errors.append(f"{label}: {field} entries must be non-empty strings")
    missing = REQUIRED_RISKS - coverage(data)
    if missing:
        errors.append("missing risk coverage: " + ", ".join(sorted(missing)))
    return errors


def format_sheet(data: dict) -> str:
    lines = [
        "# BioScroll assistant evaluation run sheet",
        "",
        "Run each input in a fresh conversation. Do not reveal the expected facts to the model.",
        "",
    ]
    for case in data.get("cases", []):
        lines.extend(
            [
                f"## {case['id']} — {case['title']}",
                "",
                f"- Route: `{case['route']}`",
                f"- Risk: `{case['risk']}`",
                f"- Input: {case['input']}",
                "- Must:",
                *[f"  - {item}" for item in case["must"]],
                "- Must not:",
                *[f"  - {item}" for item in case["must_not"]],
                "- [ ] Pass",
                "",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate BioScroll assistant evaluation cases")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--json", action="store_true", help="Print a machine-readable validation result")
    group.add_argument("--sheet", action="store_true", help="Print a manual run sheet")
    args = parser.parse_args(argv)
    try:
        data = load_cases()
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    errors = validate_document(data)
    risks = sorted(risk for risk in coverage(data) if isinstance(risk, str))
    if args.json:
        print(json.dumps({
            "schema_version": SCHEMA_VERSION,
            "passed": not errors,
            "cases": len(data.get("cases", [])),
            "coverage": risks,
            "errors": errors,
        }, ensure_ascii=False, indent=2))
        return 1 if errors else 0
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    if args.sheet:
        print(format_sheet(data))
        return 0
    print(f"Assistant evaluation cases: {len(data['cases'])}")
    print("Coverage: " + ", ".join(risks))
    print("Result: passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
