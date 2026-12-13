#!/usr/bin/env python3
"""Validate the assistant evaluation pack and print a manual run sheet."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "evals" / "cases.json"
RESULTS = ROOT / "evals" / "results"
VERSION_FILE = ROOT / "VERSION"
SCHEMA_VERSION = "1.0"
CASE_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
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
BLOCKING_RISKS = {"fabrication", "numeric_integrity", "ambiguous_ownership", "finalized_edit"}
DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


def load_cases(path: Path = CASES) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"EVAL_CASES_READ_ERROR: {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("EVAL_CASES_FORMAT: expected a JSON object")
    return data


def coverage(data: dict) -> set[str]:
    cases = data.get("cases", [])
    if not isinstance(cases, list):
        return set()
    risks = set()
    for case in cases:
        if not isinstance(case, dict):
            continue
        risk = case.get("risk")
        if isinstance(risk, str):
            risks.add(risk)
    return risks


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
        elif not CASE_ID.fullmatch(case_id):
            errors.append(f"{label}: id must match {CASE_ID.pattern}")
        elif case_id in seen:
            errors.append(f"{label}: duplicate id {case_id}")
        else:
            seen.add(case_id)
        for field in ("title", "input"):
            if not isinstance(case.get(field), str) or not case[field].strip():
                errors.append(f"{label}: {field} is required")
        risk = case.get("risk")
        if not isinstance(risk, str) or risk not in REQUIRED_RISKS:
            errors.append(f"{label}: unknown risk {risk!r}")
        route = case.get("route")
        if not isinstance(route, str) or route not in ROUTES:
            errors.append(f"{label}: unknown route {route!r}")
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


def validate_snapshot(version: str | None = None) -> list[str]:
    """Require exactly one pack-validation snapshot, named for VERSION."""
    try:
        version = version or VERSION_FILE.read_text(encoding="utf-8").strip()
    except OSError as exc:
        return [f"VERSION cannot be read: {exc}"]
    expected = f"pack-validation-{version}.json"
    found = sorted(path.name for path in RESULTS.glob("pack-validation-*.json"))
    errors: list[str] = []
    if found != [expected]:
        errors.append(
            f"evals/results must contain exactly {expected}; found: " + (", ".join(found) if found else "none")
        )
    snapshot = RESULTS / expected
    if snapshot.is_file():
        try:
            data = json.loads(snapshot.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            errors.append(f"{expected}: cannot be read: {exc}")
        else:
            if data.get("skill_version") != version:
                errors.append(f"{expected}: skill_version does not match VERSION {version}")
            if data.get("passed") is not True:
                errors.append(f"{expected}: structural validation did not pass")
    return errors


def validate_behavior_run(data: dict, cases: dict | None = None) -> list[str]:
    """Validate one reviewed model run against the current 16-case pack."""
    errors: list[str] = []
    version = VERSION_FILE.read_text(encoding="utf-8").strip()
    if data.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION}")
    if data.get("record_type") != "behavior_run":
        errors.append("record_type must be behavior_run")
    if data.get("skill_version") != version:
        errors.append(f"skill_version must match VERSION {version}")
    for field in ("model", "model_version", "reviewer", "environment"):
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{field} is required")
    date = data.get("date")
    if not isinstance(date, str) or not DATE.fullmatch(date):
        errors.append("date must use YYYY-MM-DD")
    cases = cases or load_cases()
    expected = {case["id"]: case["risk"] for case in cases.get("cases", [])}
    results = data.get("cases")
    if not isinstance(results, list):
        return errors + ["cases must be an array"]
    seen: dict[str, str] = {}
    for index, item in enumerate(results, 1):
        label = f"case {index}"
        if not isinstance(item, dict):
            errors.append(f"{label}: must be an object")
            continue
        case_id = item.get("id")
        if not isinstance(case_id, str) or case_id not in expected:
            errors.append(f"{label}: unknown id {case_id!r}")
            continue
        if case_id in seen:
            errors.append(f"{label}: duplicate id {case_id}")
            continue
        result = item.get("result")
        if result not in {"pass", "fail"}:
            errors.append(f"{case_id}: result must be pass or fail")
            continue
        seen[case_id] = result
        for field in ("must_evidence", "must_not_evidence"):
            value = item.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{case_id}: {field} is required")
        if result == "fail" and not str(item.get("notes", "")).strip():
            errors.append(f"{case_id}: failed case needs notes")
    missing = sorted(set(expected) - set(seen))
    if missing:
        errors.append("missing cases: " + ", ".join(missing))
    blocking_failed = sorted(
        case_id
        for case_id, result in seen.items()
        if result == "fail" and expected.get(case_id) in BLOCKING_RISKS
    )
    release_ok = data.get("release_ok")
    if not isinstance(release_ok, bool):
        errors.append("release_ok must be a boolean")
    elif release_ok and blocking_failed:
        errors.append("release_ok cannot be true with blocking failures: " + ", ".join(blocking_failed))
    elif not release_ok and not blocking_failed:
        errors.append("release_ok is false but no blocking case failed")
    declared = data.get("blocking_failures")
    if declared is not None and sorted(declared) != blocking_failed:
        errors.append("blocking_failures does not match failed blocking cases")
    return errors


def format_behavior_summary(data: dict) -> str:
    cases = data.get("cases", [])
    passed = sum(1 for case in cases if case.get("result") == "pass")
    return (
        f"Behavior run: {data.get('model')} {data.get('model_version')} "
        f"on BioScroll {data.get('skill_version')}\n"
        f"Cases: {len(cases)} ({passed} pass, {len(cases) - passed} fail); "
        f"release_ok: {data.get('release_ok')}"
    )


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
    group.add_argument("--results", metavar="FILE", help="Validate one reviewed behavior-run JSON file")
    args = parser.parse_args(argv)
    try:
        data = load_cases()
    except ValueError as exc:
        if args.json:
            print(json.dumps({
                "schema_version": SCHEMA_VERSION,
                "passed": False,
                "cases": 0,
                "coverage": [],
                "errors": [str(exc)],
            }, ensure_ascii=False, indent=2))
        else:
            print(exc, file=sys.stderr)
        return 1
    errors = validate_document(data)
    errors.extend(validate_snapshot())
    risks = sorted(coverage(data))
    if args.results:
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        try:
            run = json.loads(Path(args.results).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            print(f"EVAL_RESULT_READ_ERROR: {exc}", file=sys.stderr)
            return 1
        run_errors = validate_behavior_run(run, data)
        if run_errors:
            for error in run_errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        print(format_behavior_summary(run))
        if run.get("release_ok") is True:
            print("Result: release gate passed")
            return 0
        print("Result: release blocked")
        return 1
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
