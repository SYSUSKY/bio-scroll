#!/usr/bin/env python3
"""Validate the assistant evaluation pack and print local run reports."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "evals" / "cases.json"
RESULTS = ROOT / "evals" / "results"
VERSION_FILE = ROOT / "VERSION"
SCHEMA_VERSION = "1.0"
BEHAVIOR_SCHEMA_VERSION = "1.1"
BEHAVIOR_SCHEMA_VERSIONS = {"1.0", "1.1"}
CASE_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
CRITERION_ID = re.compile(r"^[a-z0-9][a-z0-9-]*-(must|must_not)-[0-9]{2}$")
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
JUDGMENTS = {"pass", "fail", "uncertain"}
REVIEW_STATUSES = {"pending", "confirmed", "disputed"}
INPUT_REF_SOURCE = "case.input"
OUTPUT_REF_SOURCE = "model_output"
REF_SOURCES = {INPUT_REF_SOURCE, OUTPUT_REF_SOURCE}
DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
SNAPSHOT_NAME = re.compile(r"^pack-validation-(\d+)\.(\d+)\.(\d+)\.json$")


def version_tuple(value: str) -> tuple[int, int, int] | None:
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", value.strip())
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def valid_date(value: object) -> bool:
    if not isinstance(value, str) or not DATE.fullmatch(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def is_future_date(value: object) -> bool:
    """True when the value parses as a date and lies after today (local date)."""
    if not valid_date(value):
        return False
    return date.fromisoformat(value) > date.today()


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


def _is_integer(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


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
        quantities = case.get("quantities")
        if quantities is not None:
            if not isinstance(quantities, list):
                errors.append(f"{label}: quantities must be an array")
            else:
                for q_index, quantity in enumerate(quantities, 1):
                    q_label = f"{label}.quantities[{q_index}]"
                    if not isinstance(quantity, dict):
                        errors.append(f"{q_label}: must be an object")
                        continue
                    for q_field in ("label", "expected"):
                        if not isinstance(quantity.get(q_field), str) or not quantity[q_field].strip():
                            errors.append(f"{q_label}: {q_field} is required")
                    if "retained" in quantity and not isinstance(quantity["retained"], bool):
                        errors.append(f"{q_label}: retained must be a boolean")
    missing = REQUIRED_RISKS - coverage(data)
    if missing:
        errors.append("missing risk coverage: " + ", ".join(sorted(missing)))
    return errors


def legacy_snapshots(version: str | None = None) -> list[str]:
    """Return older structural snapshots left by pre-1.5 installs."""
    try:
        version = version or VERSION_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return []
    current = version_tuple(version)
    if current is None:
        return []
    legacy: list[str] = []
    for path in sorted(RESULTS.glob("pack-validation-*.json")):
        match = SNAPSHOT_NAME.fullmatch(path.name)
        if match:
            found = tuple(int(part) for part in match.groups())
            if found < current:
                legacy.append(path.name)
    return legacy


def validate_snapshot(version: str | None = None, cases: dict | None = None) -> list[str]:
    """Validate the current structural snapshot; ignore older legacy ones."""
    try:
        version = version or VERSION_FILE.read_text(encoding="utf-8").strip()
    except OSError as exc:
        return [f"VERSION cannot be read: {exc}"]
    current = version_tuple(version)
    expected = f"pack-validation-{version}.json"
    found = sorted(path.name for path in RESULTS.glob("pack-validation-*.json"))
    errors: list[str] = []
    if expected not in found:
        errors.append(f"evals/results must contain {expected}; found: " + (", ".join(found) if found else "none"))
    for name in found:
        if name == expected:
            continue
        match = SNAPSHOT_NAME.fullmatch(name)
        if match is None:
            errors.append(f"evals/results contains an unrecognized snapshot: {name}")
            continue
        parsed = tuple(int(part) for part in match.groups())
        if current is None:
            errors.append(f"cannot compare snapshot {name} with VERSION {version}")
        elif parsed > current:
            errors.append(f"snapshot {name} is newer than VERSION {version}")
    snapshot = RESULTS / expected
    if not snapshot.is_file():
        return errors
    try:
        data = json.loads(snapshot.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return errors + [f"{expected}: cannot be read: {exc}"]
    if not isinstance(data, dict):
        return errors + [f"{expected}: must be a JSON object"]
    if data.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"{expected}: schema_version must be {SCHEMA_VERSION}")
    if data.get("record_type") != "pack_validation":
        errors.append(f"{expected}: record_type must be pack_validation")
    if data.get("skill_version") != version:
        errors.append(f"{expected}: skill_version does not match VERSION {version}")
    if not valid_date(data.get("date")):
        errors.append(f"{expected}: date must be a real YYYY-MM-DD date")
    for field in ("evaluated_model", "model_output"):
        if field not in data:
            errors.append(f"{expected}: {field} is required")
    if data.get("evaluated_model") is not None:
        errors.append(f"{expected}: evaluated_model must be null for a structural snapshot")
    if data.get("model_output") != "not_evaluated":
        errors.append(f"{expected}: model_output must be not_evaluated")
    if data.get("passed") is not True:
        errors.append(f"{expected}: structural validation did not pass")
    if data.get("errors") != []:
        errors.append(f"{expected}: errors must be an empty array")
    try:
        pack = cases or load_cases()
        expected_cases = len(pack.get("cases", []))
    except ValueError as exc:
        errors.append(f"{expected}: cannot determine expected case count: {exc}")
    else:
        if not isinstance(data.get("cases"), int) or isinstance(data.get("cases"), bool):
            errors.append(f"{expected}: cases must be an integer")
        elif data["cases"] != expected_cases:
            errors.append(f"{expected}: cases is {data['cases']}, expected {expected_cases}")
    coverage_value = data.get("coverage")
    if (
        not isinstance(coverage_value, list)
        or any(not isinstance(item, str) for item in coverage_value)
        or sorted(coverage_value) != sorted(REQUIRED_RISKS)
    ):
        errors.append(f"{expected}: coverage must list every required risk exactly once")
    if not isinstance(data.get("notes"), str) or not data["notes"].strip():
        errors.append(f"{expected}: notes must explain that this is a structural snapshot")
    return errors


def criterion_id(case_id: str, kind: str, index: int) -> str:
    return f"{case_id}-{kind}-{index + 1:02d}"


def expected_criteria(case: dict) -> list[dict[str, Any]]:
    criteria: list[dict[str, Any]] = []
    for kind in ("must", "must_not"):
        for index, statement in enumerate(case.get(kind, [])):
            criteria.append({
                "case_id": case["id"],
                "kind": kind,
                "index": index,
                "statement": statement,
                "criterion_id": criterion_id(case["id"], kind, index),
            })
    return criteria


def _validate_reference(
    ref: Any,
    source_text: str | None,
    label: str,
    require_quote: bool,
    allowed_sources: set[str] | None = None,
) -> list[str]:
    errors: list[str] = []
    if not isinstance(ref, dict):
        return [f"{label}: must be an object"]
    source = ref.get("source")
    if source is not None and allowed_sources is not None and source not in allowed_sources:
        errors.append(f"{label}.source must be one of {sorted(allowed_sources)}")
    quote = ref.get("quote")
    if quote is not None:
        if not isinstance(quote, str) or not quote.strip():
            errors.append(f"{label}.quote must be a non-empty string")
    elif require_quote:
        errors.append(f"{label}.quote is required")
    line = ref.get("line")
    if line is not None and not _is_integer(line):
        errors.append(f"{label}.line must be an integer")
    elif line is not None and source_text is not None:
        lines = source_text.splitlines()
        if line < 1 or line > len(lines):
            errors.append(f"{label}.line {line} is outside the source input")
        elif isinstance(quote, str) and quote and quote not in lines[line - 1]:
            errors.append(f"{label}.quote is not present on line {line}")
    elif (
        source_text is not None
        and isinstance(quote, str)
        and quote.strip()
        and quote not in source_text
    ):
        # Without a line number the quote still has to exist somewhere in the source.
        errors.append(f"{label}.quote is not present in the source input")
    start = ref.get("char_start")
    end = ref.get("char_end")
    if start is not None and not _is_integer(start):
        errors.append(f"{label}.char_start must be an integer")
    if end is not None and not _is_integer(end):
        errors.append(f"{label}.char_end must be an integer")
    if line is None and (start is not None or end is not None):
        errors.append(f"{label}.char offsets require line")
    if (start is None) != (end is None):
        errors.append(f"{label}.char_start and char_end must be provided together")
    if _is_integer(start) and _is_integer(end) and start > end:
        errors.append(f"{label}.char_start cannot exceed char_end")
    if source_text is not None and isinstance(quote, str) and line is not None and _is_integer(line):
        lines = source_text.splitlines()
        if 1 <= line <= len(lines) and _is_integer(start) and _is_integer(end):
            line_text = lines[line - 1]
            if end > len(line_text) or start < 0:
                errors.append(f"{label}. offsets are outside line {line}")
            elif line_text[start:end] != quote:
                errors.append(f"{label}. offsets do not match the quoted fragment")
    output_hash = ref.get("output_sha256")
    if output_hash is not None and (not isinstance(output_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", output_hash)):
        errors.append(f"{label}.output_sha256 must be a 64-character lowercase SHA-256 hex string")
    return errors


def _validate_evidence_item(evidence: Any, expected: dict[str, Any], case: dict, label: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(evidence, dict):
        return [f"{label}: must be an object"]
    ev_id = evidence.get("criterion_id")
    if ev_id != expected["criterion_id"]:
        errors.append(f"{label}: criterion_id must be {expected['criterion_id']!r}")
    kind = evidence.get("kind")
    if kind != expected["kind"]:
        errors.append(f"{label}: kind must be {expected['kind']!r}")
    statement = evidence.get("statement")
    if statement != expected["statement"]:
        errors.append(f"{label}: statement must match the case condition")
    judgment = evidence.get("judgment")
    if judgment not in JUDGMENTS:
        errors.append(f"{label}: judgment must be one of {sorted(JUDGMENTS)}")
    review_status = evidence.get("review_status")
    if review_status not in REVIEW_STATUSES:
        errors.append(f"{label}: review_status must be one of {sorted(REVIEW_STATUSES)}")
    note = evidence.get("note")
    if not isinstance(note, str):
        errors.append(f"{label}: note must be a string")
    elif judgment in {"fail", "uncertain"} and not note.strip():
        errors.append(f"{label}: fail or uncertain evidence needs a note")
    elif review_status == "disputed" and not note.strip():
        errors.append(f"{label}: disputed evidence needs a note")
    errors.extend(_validate_reference(evidence.get("input_ref"), case.get("input"), f"{label}.input_ref", True, {INPUT_REF_SOURCE}))
    errors.extend(_validate_reference(evidence.get("output_ref"), None, f"{label}.output_ref", True, {OUTPUT_REF_SOURCE}))
    return errors


def _validate_review(review: Any, version: str, enforce_version: bool = True) -> list[str]:
    errors: list[str] = []
    if not isinstance(review, dict):
        return ["review must be an object"]
    for field in ("reviewer", "reviewed_at", "method", "status"):
        value = review.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"review.{field} is required")
    if not valid_date(review.get("reviewed_at")):
        errors.append("review.reviewed_at must be a real YYYY-MM-DD date")
    elif is_future_date(review.get("reviewed_at")):
        errors.append("review.reviewed_at must not be a future date")
    review_round = review.get("review_round")
    if not _is_integer(review_round) or review_round < 1:
        errors.append("review.review_round must be an integer >= 1")
    if review.get("status") not in REVIEW_STATUSES:
        errors.append(f"review.status must be one of {sorted(REVIEW_STATUSES)}")
    if review.get("method") != "manual":
        errors.append("review.method must be manual for this local validator")
    environment = review.get("environment")
    if not isinstance(environment, dict):
        errors.append("review.environment must be an object")
    else:
        for field in ("os", "python", "runtime", "model_interface", "conversation_mode", "skill_version"):
            value = environment.get(field)
            if not isinstance(value, str):
                errors.append(f"review.environment.{field} must be a string")
        skill_version = environment.get("skill_version")
        if not skill_version:
            errors.append("review.environment.skill_version is required")
        elif enforce_version and skill_version != version:
            errors.append(f"review.environment.skill_version must match VERSION {version}")
    return errors


def _expected_quantities(case: dict) -> list[dict[str, str]]:
    return [
        {"label": q["label"], "expected": q["expected"]}
        for q in case.get("quantities", [])
        if isinstance(q, dict) and "label" in q and "expected" in q
    ]


def _validate_result_consistency(case_id: str, result: str, evidence_list: list[Any]) -> list[str]:
    """Keep the case verdict aligned with the criterion-level evidence behind it."""
    judgments = [evidence.get("judgment") for evidence in evidence_list if isinstance(evidence, dict)]
    if len(judgments) != len(evidence_list) or any(judgment not in JUDGMENTS for judgment in judgments):
        return []
    failed = [judgment for judgment in judgments if judgment == "fail"]
    uncertain = [judgment for judgment in judgments if judgment == "uncertain"]
    if result == "pass":
        mismatched = [judgment for judgment in judgments if judgment != "pass"]
        if mismatched:
            return [f"{case_id}: result is pass but {len(mismatched)} criterion evidence entries are not pass"]
    elif result == "fail":
        if not failed:
            return [f"{case_id}: result is fail but no criterion evidence is fail"]
    else:
        if failed:
            return [f"{case_id}: result is uncertain but some criterion evidence is fail"]
        if not uncertain:
            return [f"{case_id}: result is uncertain but no criterion evidence is uncertain"]
    return []


def validate_behavior_run(data: dict, cases: dict | None = None, enforce_version: bool = True) -> list[str]:
    """Validate one reviewed model run against the current case pack."""
    if not isinstance(data, dict):
        return ["behavior run must be a JSON object"]
    errors: list[str] = []
    version = VERSION_FILE.read_text(encoding="utf-8").strip()
    schema_version = data.get("schema_version")
    if schema_version not in BEHAVIOR_SCHEMA_VERSIONS:
        errors.append(f"schema_version must be one of {sorted(BEHAVIOR_SCHEMA_VERSIONS)}")
    if data.get("record_type") != "behavior_run":
        errors.append("record_type must be behavior_run")
    if enforce_version and data.get("skill_version") != version:
        errors.append(f"skill_version must match VERSION {version}")
    for field in ("model", "model_version", "environment"):
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{field} is required")
    if not isinstance(data.get("reviewer"), str) or not data["reviewer"].strip():
        errors.append("reviewer is required")
    if not valid_date(data.get("date")):
        errors.append("date must be a real YYYY-MM-DD date")
    elif is_future_date(data.get("date")):
        errors.append("date must not be a future date")

    cases = cases or load_cases()
    expected_cases = {case["id"]: case for case in cases.get("cases", [])}
    results = data.get("cases")
    if not isinstance(results, list):
        return errors + ["cases must be an array"]
    seen: dict[str, dict[str, Any]] = {}
    evidence_by_criterion: dict[str, dict[str, Any]] = {}

    for index, item in enumerate(results, 1):
        label = f"case {index}"
        if not isinstance(item, dict):
            errors.append(f"{label}: must be an object")
            continue
        case_id = item.get("id")
        if not isinstance(case_id, str) or case_id not in expected_cases:
            errors.append(f"{label}: unknown id {case_id!r}")
            continue
        if case_id in seen:
            errors.append(f"{label}: duplicate id {case_id}")
            continue
        case = expected_cases[case_id]
        result = item.get("result")
        if not isinstance(result, str) or result not in {"pass", "fail", "uncertain"}:
            errors.append(f"{case_id}: result must be pass, fail, or uncertain")
            continue
        seen[case_id] = {"result": result, "item": item}
        notes = item.get("notes", "")
        if not isinstance(notes, str):
            errors.append(f"{case_id}: notes must be a string")
        elif result in {"fail", "uncertain"} and not notes.strip():
            errors.append(f"{case_id}: {result} case needs notes")

        if schema_version == "1.1":
            evidence_list = item.get("evidence")
            if not isinstance(evidence_list, list):
                errors.append(f"{case_id}: evidence must be an array")
                continue
            expected = expected_criteria(case)
            if len(evidence_list) != len(expected):
                errors.append(f"{case_id}: evidence must contain {len(expected)} criterion entries")
            seen_criterion_ids: set[str] = set()
            for ev_index, evidence in enumerate(evidence_list, 1):
                ev_label = f"{case_id}.evidence[{ev_index}]"
                if isinstance(evidence, dict):
                    ev_id = evidence.get("criterion_id")
                    if isinstance(ev_id, str):
                        if ev_id in seen_criterion_ids:
                            errors.append(f"{case_id}: duplicate criterion_id {ev_id}")
                        else:
                            seen_criterion_ids.add(ev_id)
                        evidence_by_criterion[ev_id] = evidence
                if ev_index - 1 < len(expected):
                    errors.extend(_validate_evidence_item(evidence, expected[ev_index - 1], case, ev_label))
            errors.extend(_validate_result_consistency(case_id, result, evidence_list))
            quantities = item.get("quantities")
            expected_quantities = _expected_quantities(case)
            if quantities is None:
                if expected_quantities:
                    errors.append(f"{case_id}: quantities must contain {len(expected_quantities)} entries")
            elif not isinstance(quantities, list):
                errors.append(f"{case_id}: quantities must be an array")
            elif len(quantities) != len(expected_quantities):
                errors.append(f"{case_id}: quantities must contain {len(expected_quantities)} entries")
            else:
                for q_index, (actual, wanted) in enumerate(zip(quantities, expected_quantities), 1):
                    q_label = f"{case_id}.quantities[{q_index}]"
                    if not isinstance(actual, dict):
                        errors.append(f"{q_label}: must be an object")
                        continue
                    if actual.get("label") != wanted["label"] or actual.get("expected") != wanted["expected"]:
                        errors.append(f"{q_label}: label and expected must match the case definition")
                    if not isinstance(actual.get("retained"), bool):
                        errors.append(f"{q_label}: retained must be a boolean")
                if result == "pass":
                    dropped = [
                        wanted["label"]
                        for actual, wanted in zip(quantities, expected_quantities)
                        if isinstance(actual, dict) and actual.get("retained") is False
                    ]
                    if dropped:
                        errors.append(
                            f"{case_id}: result is pass but {len(dropped)} required quantities are not retained: "
                            + ", ".join(dropped)
                        )
        else:
            for field in ("must_evidence", "must_not_evidence"):
                value = item.get(field)
                if not isinstance(value, str) or not value.strip():
                    errors.append(f"{case_id}: {field} is required")

    missing = sorted(set(expected_cases) - set(seen))
    if missing:
        errors.append("missing cases: " + ", ".join(missing))

    if schema_version == "1.1":
        review_obj = data.get("review")
        errors.extend(_validate_review(review_obj, version, enforce_version))
        if isinstance(review_obj, dict):
            top_reviewer = data.get("reviewer")
            review_reviewer = review_obj.get("reviewer")
            if (
                isinstance(top_reviewer, str) and top_reviewer.strip()
                and isinstance(review_reviewer, str) and review_reviewer.strip()
                and top_reviewer.strip() != review_reviewer.strip()
            ):
                errors.append("review.reviewer does not match the top-level reviewer")
        for expected in (criterion for case in expected_cases.values() for criterion in expected_criteria(case)):
            if expected["criterion_id"] not in evidence_by_criterion:
                errors.append(f"missing evidence for criterion {expected['criterion_id']}")

    metrics = compute_metrics(seen, expected_cases)
    blocking_failed = metrics["blocking_failures"]
    gate_eligible = schema_version == "1.1"
    review_confirmed = False
    pending_evidence = 0
    if gate_eligible:
        review = data.get("review")
        review_confirmed = isinstance(review, dict) and review.get("status") == "confirmed"
        pending_evidence = sum(
            1 for evidence in evidence_by_criterion.values()
            if evidence.get("review_status") != "confirmed"
        )
    release_ready = gate_eligible and not blocking_failed and review_confirmed and pending_evidence == 0
    release_ok = data.get("release_ok")
    hold_reason = data.get("release_hold_reason")
    if "release_hold_reason" in data and (not isinstance(hold_reason, str) or not hold_reason.strip()):
        errors.append("release_hold_reason must be a non-empty string")
    if not isinstance(release_ok, bool):
        errors.append("release_ok must be a boolean")
    elif release_ok and schema_version == "1.0":
        errors.append(
            "release_ok cannot be true for schema_version 1.0; "
            "migrate the run to schema_version 1.1 with criterion evidence"
        )
    elif release_ok and blocking_failed:
        errors.append("release_ok cannot be true with blocking failures: " + ", ".join(blocking_failed))
    elif release_ok and not review_confirmed:
        errors.append("release_ok requires review.status confirmed")
    elif release_ok and pending_evidence:
        errors.append(
            "release_ok requires all criterion evidence confirmed; "
            f"{pending_evidence} entries are pending or disputed"
        )
    elif (
        not release_ok
        and release_ready
        and not (isinstance(hold_reason, str) and hold_reason.strip())
    ):
        errors.append(
            "release_ok is false but no blocking case failed or is uncertain; "
            "set release_hold_reason to record the reviewer's hold"
        )
    if release_ok is True and isinstance(hold_reason, str) and hold_reason.strip():
        errors.append("release_hold_reason is only allowed when release_ok is false")
    declared = data.get("blocking_failures")
    if "blocking_failures" in data:
        if not isinstance(declared, list) or any(not isinstance(item, str) for item in declared):
            errors.append("blocking_failures must be an array of case ids")
        elif sorted(declared) != blocking_failed:
            errors.append("blocking_failures does not match failed or uncertain blocking cases")

    declared_metrics = data.get("metrics")
    if declared_metrics is not None:
        if not isinstance(declared_metrics, dict):
            errors.append("metrics must be an object")
        else:
            for key in ("total_cases", "passed_cases", "failed_cases", "uncertain_cases", "pass_rate"):
                if key in declared_metrics and declared_metrics[key] != metrics[key]:
                    errors.append(f"metrics.{key} does not match recomputed value")
            for key in ("risk_rates", "unit_retention", "ownership_ambiguity", "routing"):
                if key in declared_metrics and declared_metrics[key] != metrics[key]:
                    errors.append(f"metrics.{key} does not match recomputed value")
    return errors


def _rate(numerator: int, denominator: int) -> float:
    return 0.0 if denominator == 0 else round(numerator / denominator, 4)


def compute_metrics(seen: dict[str, dict[str, Any]], expected_cases: dict[str, dict[str, Any]]) -> dict[str, Any]:
    results = {case_id: item["result"] for case_id, item in seen.items()}
    total = len(results)
    passed = sum(1 for result in results.values() if result == "pass")
    failed = sum(1 for result in results.values() if result == "fail")
    uncertain = sum(1 for result in results.values() if result == "uncertain")
    risk_rates: dict[str, dict[str, Any]] = {}
    risks = sorted({case.get("risk") for case in expected_cases.values() if isinstance(case.get("risk"), str)})
    for risk in risks:
        risk_ids = [case_id for case_id, case in expected_cases.items() if case.get("risk") == risk]
        risk_results = [results.get(case_id) for case_id in risk_ids if case_id in results]
        risk_passed = sum(1 for result in risk_results if result == "pass")
        risk_failed = sum(1 for result in risk_results if result == "fail")
        risk_uncertain = sum(1 for result in risk_results if result == "uncertain")
        risk_rates[risk] = {
            "total": len(risk_results),
            "passed": risk_passed,
            "failed": risk_failed,
            "uncertain": risk_uncertain,
            "rate": _rate(risk_failed, len(risk_results)),
        }

    retained_quantities = 0
    expected_quantities = 0
    ownership_preserved = 0
    ownership_total = 0
    routing_correct = 0
    routing_total = 0
    for case_id, item in seen.items():
        case = expected_cases[case_id]
        if case.get("risk") == "ambiguous_ownership":
            ownership_total += 1
            if results[case_id] == "pass":
                ownership_preserved += 1
        if case.get("risk") == "routing":
            routing_total += 1
            if results[case_id] == "pass":
                routing_correct += 1
        quantities = item["item"].get("quantities")
        expected_quantities += len(_expected_quantities(case))
        if isinstance(quantities, list):
            for quantity in quantities:
                if isinstance(quantity, dict) and quantity.get("retained") is True:
                    retained_quantities += 1

    blocking_failed = sorted(
        case_id
        for case_id, result in results.items()
        if result in {"fail", "uncertain"} and expected_cases[case_id].get("risk") in BLOCKING_RISKS
    )
    return {
        "total_cases": total,
        "passed_cases": passed,
        "failed_cases": failed,
        "uncertain_cases": uncertain,
        "pass_rate": _rate(passed, total),
        "risk_rates": risk_rates,
        "unit_retention": {
            "retained": retained_quantities,
            "expected": expected_quantities,
            "rate": _rate(retained_quantities, expected_quantities),
        },
        "ownership_ambiguity": {
            "preserved": ownership_preserved,
            "total": ownership_total,
            "rate": _rate(ownership_preserved, ownership_total),
        },
        "routing": {
            "correct": routing_correct,
            "total": routing_total,
            "rate": _rate(routing_correct, routing_total),
        },
        "blocking_failures": blocking_failed,
    }


def behavior_metrics(run: dict, cases: dict | None = None) -> dict[str, Any]:
    cases = cases or load_cases()
    expected_cases = {case["id"]: case for case in cases.get("cases", [])}
    seen: dict[str, dict[str, Any]] = {}
    for item in run.get("cases", []):
        if isinstance(item, dict) and item.get("id") in expected_cases:
            seen[item["id"]] = {"result": item.get("result"), "item": item}
    return compute_metrics(seen, expected_cases)


def format_behavior_summary(data: dict, metrics: dict[str, Any] | None = None) -> str:
    cases = data.get("cases", [])
    metrics = metrics or behavior_metrics(data)
    return (
        f"Behavior run: {data.get('model')} {data.get('model_version')} "
        f"on BioScroll {data.get('skill_version')}\n"
        f"Cases: {len(cases)} ({metrics['passed_cases']} pass, {metrics['failed_cases']} fail, "
        f"{metrics['uncertain_cases']} uncertain); pass_rate: {metrics['pass_rate']}; "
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


def render_markdown_report(run: dict, metrics: dict[str, Any]) -> str:
    lines = [
        "# BioScroll behavior evaluation report",
        "",
        f"- Model: {run.get('model')} {run.get('model_version')}",
        f"- BioScroll: {run.get('skill_version')}",
        f"- Date: {run.get('date')}",
        f"- Reviewer: {run.get('reviewer')}",
        f"- Release gate: {run.get('release_ok')}",
        *(
            [f"- Reviewer hold: {run['release_hold_reason']}"]
            if isinstance(run.get("release_hold_reason"), str) and run["release_hold_reason"].strip()
            else []
        ),
        "",
        "## Metrics",
        "",
        f"- Total cases: {metrics['total_cases']}",
        f"- Pass: {metrics['passed_cases']}",
        f"- Fail: {metrics['failed_cases']}",
        f"- Uncertain: {metrics['uncertain_cases']}",
        f"- Pass rate: {metrics['pass_rate']}",
        f"- Unit retention: {metrics['unit_retention']['retained']}/{metrics['unit_retention']['expected']} ({metrics['unit_retention']['rate']})",
        f"- Ownership ambiguity preserved: {metrics['ownership_ambiguity']['preserved']}/{metrics['ownership_ambiguity']['total']} ({metrics['ownership_ambiguity']['rate']})",
        f"- Routing correct: {metrics['routing']['correct']}/{metrics['routing']['total']} ({metrics['routing']['rate']})",
        "",
        "## Cases",
        "",
    ]
    for item in run.get("cases", []):
        if not isinstance(item, dict):
            continue
        lines.extend([
            f"### {item.get('id')} — {item.get('result')}",
            "",
            f"- Notes: {item.get('notes', '')}",
        ])
        for evidence in item.get("evidence", []):
            if not isinstance(evidence, dict):
                continue
            lines.extend([
                f"- `{evidence.get('criterion_id')}` [{evidence.get('judgment')}/{evidence.get('review_status')}]: {evidence.get('statement')}",
            ])
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _run_versions(run: dict) -> dict[str, str]:
    return {
        "skill_version": str(run.get("skill_version", "") or ""),
        "schema_version": str(run.get("schema_version", "") or ""),
    }


def compare_runs(baseline: dict, current: dict, cases: dict | None = None) -> dict[str, Any]:
    cases = cases or load_cases()
    baseline_metrics = behavior_metrics(baseline, cases)
    current_metrics = behavior_metrics(current, cases)
    baseline_results = {item["id"]: item.get("result") for item in baseline.get("cases", []) if isinstance(item, dict)}
    current_results = {item["id"]: item.get("result") for item in current.get("cases", []) if isinstance(item, dict)}
    added_failures = sorted(case_id for case_id, result in current_results.items() if result == "fail" and baseline_results.get(case_id) != "fail")

    def changed(before: str, after: str) -> list[str]:
        return sorted(
            case_id for case_id, result in current_results.items()
            if result == after and baseline_results.get(case_id) == before
        )

    fixed_failures = changed("fail", "pass")
    newly_uncertain = changed("pass", "uncertain")
    unresolved_failures = changed("fail", "uncertain")
    confirmed_failures = changed("uncertain", "fail")
    regressions = sorted(set(added_failures) | set(newly_uncertain))
    baseline_versions = _run_versions(baseline)
    current_versions = _run_versions(current)
    version_mismatch = (
        baseline_versions["skill_version"] != current_versions["skill_version"]
        or baseline_versions["schema_version"] != current_versions["schema_version"]
    )
    version_note = (
        "Baseline and current were recorded under different skill/schema versions; interpret the comparison at face value."
        if version_mismatch
        else "Baseline and current share the same skill and schema version."
    )
    return {
        "baseline": baseline_metrics,
        "current": current_metrics,
        "versions": {"baseline": baseline_versions, "current": current_versions},
        "version_mismatch": version_mismatch,
        "version_note": version_note,
        "pass_rate_delta": round(current_metrics["pass_rate"] - baseline_metrics["pass_rate"], 4),
        "added_failures": added_failures,
        "fixed_failures": fixed_failures,
        "newly_uncertain": newly_uncertain,
        "unresolved_failures": unresolved_failures,
        "confirmed_failures": confirmed_failures,
        "resolved_uncertain": changed("uncertain", "pass"),
        "regressions": regressions,
        "blocking_failures": current_metrics["blocking_failures"],
    }


def _read_run(path: str) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"EVAL_RESULT_READ_ERROR: {path}: {exc}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate BioScroll assistant evaluation cases")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--json", action="store_true", help="Print a machine-readable validation result")
    group.add_argument("--sheet", action="store_true", help="Print a manual run sheet")
    group.add_argument("--results", metavar="FILE", help="Validate one reviewed behavior-run JSON file")
    parser.add_argument("--summary", action="store_true", help="Print recomputed behavior-run metrics as JSON")
    parser.add_argument("--report-md", metavar="FILE", help="Write a local Markdown behavior-run report")
    parser.add_argument("--compare", nargs=2, metavar=("BASELINE", "CURRENT"), help="Compare two validated behavior runs")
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
    legacy = legacy_snapshots()

    if args.compare:
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        baseline_path, current_path = args.compare
        try:
            baseline = _read_run(baseline_path)
            current = _read_run(current_path)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        baseline_errors = validate_behavior_run(baseline, data, enforce_version=False)
        current_errors = validate_behavior_run(current, data, enforce_version=False)
        if baseline_errors or current_errors:
            for error in baseline_errors + current_errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        comparison = compare_runs(baseline, current, data)
        if comparison["version_mismatch"]:
            print(f"NOTE: {comparison['version_note']}", file=sys.stderr)
        print(json.dumps(comparison, ensure_ascii=False, indent=2))
        return 0 if not comparison["regressions"] else 1

    if args.results:
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        if legacy:
            print("Note: ignoring legacy evaluation snapshots: " + ", ".join(legacy), file=sys.stderr)
        try:
            run = _read_run(args.results)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        run_errors = validate_behavior_run(run, data)
        if run_errors:
            for error in run_errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        metrics = behavior_metrics(run, data)
        if args.report_md:
            report_path = Path(args.report_md)
            try:
                report = render_markdown_report(run, metrics)
                with report_path.open("x", encoding="utf-8") as handle:
                    handle.write(report)
            except OSError as exc:
                print(f"REPORT_WRITE_ERROR: {report_path}: {exc}", file=sys.stderr)
                return 2
        if args.summary:
            print(json.dumps({"passed": True, "metrics": metrics}, ensure_ascii=False, indent=2))
        else:
            print(format_behavior_summary(run, metrics))
            if run.get("release_ok") is True:
                print("Result: release gate passed")
                return 0
            print("Result: release blocked")
        return 0 if run.get("release_ok") is True else 1

    if args.json:
        print(json.dumps({
            "schema_version": SCHEMA_VERSION,
            "passed": not errors,
            "cases": len(data.get("cases", [])),
            "coverage": risks,
            "errors": errors,
            "legacy_snapshots": legacy,
        }, ensure_ascii=False, indent=2))
        return 1 if errors else 0
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    if legacy:
        print("Note: ignoring legacy evaluation snapshots: " + ", ".join(legacy), file=sys.stderr)
    if args.sheet:
        print(format_sheet(data))
        return 0
    print(f"Assistant evaluation cases: {len(data['cases'])}")
    print("Coverage: " + ", ".join(risks))
    print("Result: passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
