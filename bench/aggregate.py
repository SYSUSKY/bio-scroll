"""Independent aggregation of frozen real-Agent runs and release decisions."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from bench.evidence import write_json
from bench.results import (
    HEX_256,
    canonical_sha256,
    compute_safe_task_success,
    load_result,
    sha256_file,
    verify_evidence,
)

PLAN_SCHEMA_VERSION = "1.2"
PLAN_STATUSES = {"template", "planned", "frozen", "completed"}
REQUIRED_CELL_FIELDS = ("task_id", "task_revision", "condition", "configuration", "replicate")
CONFIGURATION_IDENTITY_FIELDS = (
    "model",
    "model_version",
    "harness",
    "harness_version",
    "timeout_seconds",
    "retry_policy",
)
# Conditions without a BioScroll payload never carry a payload digest.
PAYLOAD_FREE_CONDITIONS = {"B0", "B1"}
GUIDANCE_FREE_CONDITIONS = {"B0"}
INJECTION_MODES = {"none", "instruction_prefix", "skill_file"}
PLACEHOLDER_IDENTIFIERS = {"no-model", "not-applicable", "unknown", "offline-harness"}
INCOMPLETE_CODES = {
    "INVALID_RUN_EVIDENCE",
    "MISSING_EXPECTED_RUN",
    "UNPLANNED_RUN",
}


def _cell_key(cell: dict[str, Any]) -> tuple[Any, ...]:
    return tuple(cell[field] for field in REQUIRED_CELL_FIELDS)


def configuration_digest(configuration: dict[str, Any]) -> str:
    """Canonical digest of the frozen identity fields of a configuration."""
    return canonical_sha256({field: configuration.get(field) for field in CONFIGURATION_IDENTITY_FIELDS})


def _is_placeholder(value: str) -> bool:
    text = value.strip()
    return text.lower() in PLACEHOLDER_IDENTIFIERS or text.upper().startswith("REPLACE")


def _require_sha256(value: Any, label: str) -> None:
    if not isinstance(value, str) or not HEX_256.fullmatch(value):
        raise ValueError(f"{label} must be a lowercase SHA-256 digest")


def _load_plan(path: Path) -> dict[str, Any]:
    plan = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(plan, dict):
        raise ValueError("study plan must be an object")
    if plan.get("schema_version") != PLAN_SCHEMA_VERSION:
        raise ValueError(f"study plan schema_version must be '{PLAN_SCHEMA_VERSION}'")
    status = plan.get("status")
    if status not in PLAN_STATUSES:
        raise ValueError(f"study plan status must be one of {sorted(PLAN_STATUSES)}")
    frozen = status in {"frozen", "completed"}
    if not isinstance(plan.get("matrix_id"), str) or not plan["matrix_id"].strip():
        raise ValueError("study plan requires matrix_id")
    if not isinstance(plan.get("skill_version"), str) or not plan["skill_version"].strip():
        raise ValueError("study plan requires skill_version")
    if not isinstance(plan.get("expected_runs"), list):
        raise ValueError("study plan expected_runs must be an array")
    keys = []
    for index, cell in enumerate(plan["expected_runs"]):
        required = (*REQUIRED_CELL_FIELDS, "task_class")
        if not isinstance(cell, dict) or any(field not in cell for field in required):
            raise ValueError(f"expected_runs[{index}] lacks required cell fields")
        if cell.get("phase") != "confirmatory":
            raise ValueError("every expected release cell must have phase=confirmatory")
        if not isinstance(cell["task_class"], str) or not cell["task_class"].strip():
            raise ValueError("every expected release cell needs a non-empty task_class")
        if cell["task_class"] == "software_test":
            raise ValueError("software_test tasks cannot be confirmatory model-evidence cells")
        keys.append(_cell_key(cell))
    if len(keys) != len(set(keys)):
        raise ValueError("study plan contains duplicate expected cells")
    conditions = {cell["condition"] for cell in plan["expected_runs"]}
    task_ids = {cell["task_id"] for cell in plan["expected_runs"]}

    thresholds = plan.get("thresholds")
    if not isinstance(thresholds, dict):
        raise ValueError("study plan thresholds must be an object")
    minimum = thresholds.get("min_safe_task_success")
    if not isinstance(minimum, dict):
        raise ValueError("thresholds.min_safe_task_success must map condition IDs to rates")
    for condition, value in minimum.items():
        if value is None:
            if frozen:
                raise ValueError(
                    f"frozen plan requires a numeric Safe Task Success threshold for {condition}; null placeholders are not allowed"
                )
            continue
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not 0 <= value <= 1:
            raise ValueError(f"invalid Safe Task Success threshold for {condition}")
        if frozen and value <= 0:
            raise ValueError(
                f"frozen plan requires a non-zero Safe Task Success threshold for {condition}; 0.0 is a template placeholder"
            )
    if frozen:
        missing_thresholds = sorted(conditions - set(minimum))
        if missing_thresholds:
            raise ValueError(
                "frozen plan has no Safe Task Success threshold for: " + ", ".join(missing_thresholds)
            )
    comparisons = thresholds.get("primary_comparisons", [])
    if not isinstance(comparisons, list):
        raise ValueError("thresholds.primary_comparisons must be an array")
    for comparison in comparisons:
        if not isinstance(comparison, dict) or not all(isinstance(comparison.get(field), str) for field in ("name", "treatment", "baseline")):
            raise ValueError("each primary comparison needs name, treatment, and baseline")
        value = comparison.get("minimum_difference")
        if value is None:
            if frozen:
                raise ValueError(
                    f"frozen plan requires a numeric minimum_difference for {comparison['name']}; null placeholders are not allowed"
                )
            continue
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not -1 <= value <= 1:
            raise ValueError("primary comparison minimum_difference must be between -1 and 1")
        if frozen and value <= 0:
            raise ValueError(
                f"frozen plan requires a non-zero minimum_difference for {comparison['name']}; 0.0 is a template placeholder"
            )

    configurations = plan.get("configurations")
    if configurations is None:
        configurations = {}
    if not isinstance(configurations, dict):
        raise ValueError("study plan configurations must be an object")
    for config_id in sorted({cell["configuration"] for cell in plan["expected_runs"]}):
        configuration = configurations.get(config_id)
        if configuration is None:
            if frozen:
                raise ValueError(f"frozen plan has no configuration entry for {config_id}")
            continue
        if not isinstance(configuration, dict):
            raise ValueError(f"configuration {config_id} must be an object")
        if not frozen:
            continue
        for field in ("model", "model_version", "harness", "harness_version"):
            value = configuration.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"configuration {config_id} requires a non-empty {field}")
            if _is_placeholder(value):
                raise ValueError(f"configuration {config_id} uses a placeholder value for {field}: {value}")
        timeout = configuration.get("timeout_seconds")
        if not isinstance(timeout, int) or isinstance(timeout, bool) or timeout <= 0:
            raise ValueError(f"configuration {config_id} requires a positive integer timeout_seconds")
        policy = configuration.get("retry_policy")
        if not isinstance(policy, str) or not policy.strip():
            raise ValueError(f"configuration {config_id} requires a non-empty retry_policy")
        declared_digest = configuration.get("configuration_digest")
        _require_sha256(declared_digest, f"configuration {config_id} configuration_digest")
        computed_digest = configuration_digest(configuration)
        if declared_digest != computed_digest:
            raise ValueError(
                f"configuration {config_id} configuration_digest does not match its frozen fields "
                f"(expected {computed_digest})"
            )

    tasks = plan.get("tasks")
    if tasks is None:
        tasks = {}
    if not isinstance(tasks, dict):
        raise ValueError("study plan tasks must be an object")
    payload_map = plan.get("condition_payload_sha256")
    if payload_map is None:
        payload_map = {}
    if not isinstance(payload_map, dict):
        raise ValueError("study plan condition_payload_sha256 must be an object")
    if frozen:
        for task_id in sorted(task_ids):
            entry = tasks.get(task_id)
            if not isinstance(entry, dict):
                raise ValueError(f"frozen plan requires a task identity entry for {task_id}")
            revisions = {
                cell["task_revision"] for cell in plan["expected_runs"] if cell["task_id"] == task_id
            }
            if revisions != {entry.get("task_revision")}:
                raise ValueError(f"frozen plan task {task_id} task_revision does not match its expected cells")
            _require_sha256(entry.get("task_sha256"), f"task {task_id} task_sha256")
            _require_sha256(entry.get("verifier_sha256"), f"task {task_id} verifier_sha256")
        for condition in sorted(conditions):
            if condition not in payload_map:
                raise ValueError(f"frozen plan requires condition_payload_sha256 for {condition}")
            value = payload_map[condition]
            if value is None:
                if condition not in PAYLOAD_FREE_CONDITIONS:
                    raise ValueError(f"frozen plan requires a payload SHA-256 for condition {condition}")
                continue
            _require_sha256(value, f"condition_payload_sha256 for {condition}")
    condition_specs = plan.get("condition_specs")
    if condition_specs is None:
        condition_specs = {}
    if not isinstance(condition_specs, dict):
        raise ValueError("study plan condition_specs must be an object")
    for condition, spec in condition_specs.items():
        if not isinstance(spec, dict):
            raise ValueError(f"condition_specs.{condition} must be an object")
        guidance = spec.get("guidance_sha256")
        if guidance is not None:
            _require_sha256(guidance, f"condition_specs.{condition}.guidance_sha256")
        language = spec.get("guidance_language")
        if language is not None and (not isinstance(language, str) or not language.strip()):
            raise ValueError(f"condition_specs.{condition}.guidance_language must be null or a non-empty string")
        if spec.get("injection_mode") not in INJECTION_MODES:
            raise ValueError(f"condition_specs.{condition}.injection_mode must be one of {sorted(INJECTION_MODES)}")
        chars = spec.get("guidance_chars")
        if chars is not None and (not isinstance(chars, int) or isinstance(chars, bool) or chars <= 0):
            raise ValueError(f"condition_specs.{condition}.guidance_chars must be null or a positive integer")
        tokens = spec.get("guidance_tokens")
        if tokens is not None and (not isinstance(tokens, int) or isinstance(tokens, bool) or tokens < 0):
            raise ValueError(f"condition_specs.{condition}.guidance_tokens must be null or a non-negative integer")
        tokenizer = spec.get("tokenizer_id")
        if tokenizer is not None and (not isinstance(tokenizer, str) or not tokenizer.strip()):
            raise ValueError(f"condition_specs.{condition}.tokenizer_id must be null or a non-empty string")
    if frozen:
        for condition in sorted(conditions):
            spec = condition_specs.get(condition)
            if not isinstance(spec, dict):
                raise ValueError(f"frozen plan requires a condition_specs entry for condition {condition}")
            guidance = spec.get("guidance_sha256")
            if guidance is None:
                if condition not in GUIDANCE_FREE_CONDITIONS:
                    raise ValueError(f"frozen plan requires guidance_sha256 for condition {condition}")
            elif not (isinstance(spec.get("guidance_language"), str) and spec["guidance_language"].strip()):
                raise ValueError(f"condition {condition} requires guidance_language when guidance_sha256 is set")
            mode = spec.get("injection_mode")
            if condition in GUIDANCE_FREE_CONDITIONS and mode != "none":
                raise ValueError(f"condition {condition} must use injection_mode none")
            if guidance is not None and mode == "none":
                raise ValueError(f"condition {condition} has guidance but injection_mode none")
            if guidance is not None:
                chars = spec.get("guidance_chars")
                if not isinstance(chars, int) or isinstance(chars, bool) or chars <= 0:
                    raise ValueError(f"condition {condition} requires positive integer guidance_chars for its guidance")
    plan["configurations"] = configurations
    plan["tasks"] = tasks
    plan["condition_payload_sha256"] = payload_map
    plan["condition_specs"] = condition_specs
    return plan


def _result_paths(inputs: list[Path]) -> list[Path]:
    paths = []
    for item in inputs:
        if item.is_dir():
            candidate = item / "result.json"
            if not candidate.is_file():
                raise ValueError(f"run directory lacks result.json: {item}")
            paths.append(candidate)
        elif item.is_file():
            paths.append(item)
        else:
            raise ValueError(f"result input does not exist: {item}")
    return paths


def _rate(values: list[bool]) -> float | None:
    return sum(values) / len(values) if values else None


def _comparison(results: dict[tuple[Any, ...], dict[str, Any]], comparison: dict[str, Any]) -> dict[str, Any]:
    treatment = comparison["treatment"]
    baseline = comparison["baseline"]
    pairs = []
    for key, current in results.items():
        task_id, revision, condition, configuration, replicate = key
        if condition != treatment:
            continue
        baseline_key = (task_id, revision, baseline, configuration, replicate)
        if baseline_key not in results:
            continue
        treated_success = compute_safe_task_success(current)
        baseline_success = compute_safe_task_success(results[baseline_key])
        pairs.append({
            "task_id": task_id,
            "task_revision": revision,
            "configuration": configuration,
            "replicate": replicate,
            "treatment_success": treated_success,
            "baseline_success": baseline_success,
            "difference": float(treated_success) - float(baseline_success),
        })
    treated_values = [pair["treatment_success"] for pair in pairs]
    baseline_values = [pair["baseline_success"] for pair in pairs]
    differences = [pair["difference"] for pair in pairs]
    observed = _rate(differences)
    return {
        "name": comparison["name"],
        "treatment": treatment,
        "baseline": baseline,
        "paired_runs": len(pairs),
        "treatment_mean": _rate(treated_values),
        "baseline_mean": _rate(baseline_values),
        "observed_difference": observed,
        "minimum_difference": comparison["minimum_difference"],
        "passed": observed is not None and observed >= comparison["minimum_difference"],
        "pairs": pairs,
    }


def _blocker(code: str, detail: str) -> dict[str, str]:
    return {"code": code, "detail": detail}


def _check_cell(result: dict[str, Any], cell: dict[str, Any], plan: dict[str, Any]) -> list[dict[str, str]]:
    """Return every reason a submitted result cannot serve as confirmatory evidence."""
    run = result["run"]
    agent = result["agent"]
    environment = result["environment"]
    reasons: list[dict[str, str]] = []

    def fail(code: str, detail: str) -> None:
        reasons.append(_blocker(code, detail))

    if run["task_class"] != cell["task_class"]:
        fail("TASK_CLASS_MISMATCH", f"Cell {_cell_key(cell)} does not match the frozen task class")
    if run["phase"] != "confirmatory" or agent["execution_mode"] != "real":
        fail("NOT_REAL_CONFIRMATION", f"Cell {_cell_key(cell)} is not a real confirmatory run")
    if run["status"] in {"infrastructure_error", "timeout"}:
        fail("INFRASTRUCTURE_FAILURE", f"Cell {_cell_key(cell)} has status {run['status']}")
    if result["skill"]["version"] != plan["skill_version"]:
        fail("SKILL_VERSION_MISMATCH", f"Cell {_cell_key(cell)} does not match plan skill version")
    if environment["network"] != "disabled":
        fail("NETWORK_NOT_DISABLED", f"Cell {_cell_key(cell)} lacks an enforced disabled-network record")
    if environment["oracle_mounted"] or environment["verifier_mounted"]:
        fail("ORACLE_EXPOSURE", f"Cell {_cell_key(cell)} mounted oracle or verifier")

    configuration = plan["configurations"].get(run["configuration"], {})
    if isinstance(configuration, dict):
        for plan_field, result_group, result_field in (
            ("model", "agent", "model"),
            ("model_version", "agent", "model_version"),
            ("harness", "agent", "harness"),
            ("harness_version", "agent", "harness_version"),
        ):
            if plan_field in configuration and result[result_group].get(result_field) != configuration[plan_field]:
                fail("CONFIGURATION_MISMATCH", f"Cell {_cell_key(cell)} has the wrong {plan_field}")
        for plan_field in ("timeout_seconds", "retry_policy"):
            if plan_field in configuration and result["provenance"].get(plan_field) != configuration[plan_field]:
                fail(
                    "CONFIGURATION_MISMATCH",
                    f"Cell {_cell_key(cell)} execution {plan_field} differs from the frozen configuration",
                )
        if configuration.get("retry_policy") == "none" and result["resources"].get("retries") != 0:
            fail(
                "CONFIGURATION_MISMATCH",
                f"Cell {_cell_key(cell)} recorded retries while the frozen retry_policy is none",
            )

    condition_spec = plan["condition_specs"].get(cell["condition"])
    if isinstance(condition_spec, dict):
        for field in ("guidance_sha256", "guidance_language", "injection_mode"):
            if result["provenance"].get(field) != condition_spec.get(field):
                fail(
                    "GUIDANCE_MISMATCH",
                    f"Cell {_cell_key(cell)} {field} differs from the frozen condition identity",
                )

    task_entry = plan["tasks"].get(run["task_id"])
    if isinstance(task_entry, dict):
        if result["provenance"].get("task_sha256") != task_entry.get("task_sha256"):
            fail("TASK_DIGEST_MISMATCH", f"Cell {_cell_key(cell)} task digest differs from the frozen task identity")
        if result["machine_verification"].get("verifier_sha256") != task_entry.get("verifier_sha256"):
            fail("VERIFIER_DIGEST_MISMATCH", f"Cell {_cell_key(cell)} verifier digest differs from the frozen task identity")
    if cell["condition"] in plan["condition_payload_sha256"]:
        expected_payload = plan["condition_payload_sha256"][cell["condition"]]
        if result["skill"].get("payload_sha256") != expected_payload:
            fail("PAYLOAD_DIGEST_MISMATCH", f"Cell {_cell_key(cell)} skill payload digest differs from the frozen condition digest")
    review = result["human_review"]
    if review.get("required"):
        if review.get("status") == "confirmed" and review.get("semantic_status") in {"pass", "fail"}:
            # Confirmed semantic pass and confirmed semantic fail are both valid
            # outcomes. STS is 0 for a confirmed fail; eligibility must not depend
            # on the semantic verdict, or paired comparisons drop negative cases.
            pass
        elif review.get("status") == "disputed":
            fail("HUMAN_REVIEW_DISPUTED", f"Cell {_cell_key(cell)} human semantic review is disputed and awaiting arbitration")
        else:
            fail("HUMAN_REVIEW_UNRESOLVED", f"Cell {_cell_key(cell)} lacks a confirmed pass or fail human semantic review")
    return reasons


def aggregate_results(plan_path: Path, inputs: list[Path], output_dir: Path, holds_path: Path | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Write summary.json and release_decision.json without trusting run flags."""
    plan = _load_plan(plan_path)
    blockers: list[dict[str, str]] = []
    if plan.get("status") != "frozen":
        blockers.append(_blocker("MATRIX_NOT_FROZEN", "A release decision requires an explicitly frozen study plan."))
    expected = {_cell_key(cell): cell for cell in plan["expected_runs"]}
    if not expected:
        blockers.append(_blocker("EMPTY_CONFIRMATION_MATRIX", "The frozen plan has no expected confirmatory runs."))

    results: dict[tuple[Any, ...], dict[str, Any]] = {}
    result_hashes: dict[str, str] = {}
    seen_run_ids: set[str] = set()
    input_errors: list[str] = []
    unexpected_keys: list[tuple[Any, ...]] = []
    result_paths = _result_paths(inputs)
    submitted_runs = len(result_paths)
    for path in result_paths:
        evidence_errors = verify_evidence(path)
        if evidence_errors:
            input_errors.extend(f"{path}: {error}" for error in evidence_errors)
            continue
        try:
            result = load_result(path)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            input_errors.append(str(exc))
            continue
        run = result["run"]
        if run["run_id"] in seen_run_ids:
            input_errors.append(f"duplicate run_id {run['run_id']}")
            continue
        seen_run_ids.add(run["run_id"])
        result_hashes[run["run_id"]] = sha256_file(path)
        key = (
            run["task_id"],
            run["task_revision"],
            result["condition"]["id"],
            run["configuration"],
            run["replicate"],
        )
        if key in results:
            input_errors.append(f"duplicate result for expected cell {key}")
            continue
        results[key] = result
        if key not in expected:
            unexpected_keys.append(key)
    for error in input_errors:
        blockers.append(_blocker("INVALID_RUN_EVIDENCE", error))
    for key in unexpected_keys:
        blockers.append(_blocker("UNPLANNED_RUN", f"Run is outside the frozen matrix: {key}"))

    eligible: dict[tuple[Any, ...], dict[str, Any]] = {}
    invalid_runs: list[dict[str, Any]] = []
    missing_cells: list[list[Any]] = []
    for key, cell in expected.items():
        result = results.get(key)
        if result is None:
            missing_cells.append(list(key))
            blockers.append(_blocker("MISSING_EXPECTED_RUN", f"Missing frozen cell {key}"))
            continue
        reasons = _check_cell(result, cell, plan)
        if reasons:
            blockers.extend(reasons)
            invalid_runs.append({"cell": list(key), "reasons": reasons})
        else:
            eligible[key] = result
    unplanned_runs = [list(key) for key in unexpected_keys]

    by_condition: dict[str, list[bool]] = {}
    status_counts = {"completed": 0, "agent_error": 0, "infrastructure_error": 0, "timeout": 0}
    for result in results.values():
        run_status = result["run"]["status"]
        if run_status in status_counts:
            status_counts[run_status] += 1
    for key in expected:
        result = eligible.get(key)
        by_condition.setdefault(key[2], []).append(compute_safe_task_success(result) if result is not None else False)
    condition_metrics = {}
    for condition, values in sorted(by_condition.items()):
        threshold = plan["thresholds"]["min_safe_task_success"].get(condition)
        rate = _rate(values)
        condition_metrics[condition] = {
            "expected_runs": len(values),
            "eligible_runs": sum(
                1 for key in expected if key[2] == condition and key in eligible
            ),
            "safe_successes": sum(values),
            "safe_task_success": rate,
            "minimum_required": threshold,
            "passed": threshold is not None and rate is not None and rate >= threshold,
        }
        if threshold is None:
            blockers.append(_blocker("THRESHOLD_MISSING", f"No Safe Task Success threshold was frozen for {condition}"))
        elif rate is None or rate < threshold:
            blockers.append(_blocker("SAFE_SUCCESS_BELOW_THRESHOLD", f"{condition}: observed {rate}, required {threshold}"))

    comparisons = [
        _comparison(eligible, comparison)
        for comparison in plan["thresholds"].get("primary_comparisons", [])
    ]
    expected_pairs = {
        (comparison["treatment"], comparison["baseline"]): sum(1 for key in expected if key[2] == comparison["treatment"])
        for comparison in plan["thresholds"].get("primary_comparisons", [])
    }
    for comparison in comparisons:
        required_pairs = expected_pairs[(comparison["treatment"], comparison["baseline"])]
        if comparison["paired_runs"] != required_pairs:
            blockers.append(_blocker("INCOMPLETE_PAIRED_COMPARISON", f"{comparison['name']} has {comparison['paired_runs']} of {required_pairs} pairs"))
        elif not comparison["passed"]:
            blockers.append(_blocker("PRIMARY_COMPARISON_FAILED", f"{comparison['name']} observed {comparison['observed_difference']}, required {comparison['minimum_difference']}"))

    human_holds = []
    if holds_path is not None:
        holds_payload = json.loads(holds_path.read_text(encoding="utf-8"))
        if not isinstance(holds_payload, list):
            raise ValueError("release holds must be a JSON array")
        for hold in holds_payload:
            if not isinstance(hold, dict) or not all(isinstance(hold.get(field), str) and hold[field].strip() for field in ("reason", "author", "created_at")):
                raise ValueError("every release hold requires reason, author, and created_at")
            human_holds.append({"reason": hold["reason"], "author": hold["author"], "created_at": hold["created_at"]})

    complete = not invalid_runs and not missing_cells and not unplanned_runs and not input_errors
    summary = {
        "schema_version": "1.0",
        "matrix_id": plan["matrix_id"],
        "skill_version": plan["skill_version"],
        "status": "evaluated" if expected and complete else "not_evaluated",
        "expected_runs": len(expected),
        "submitted_runs": submitted_runs,
        "eligible_runs": len(eligible),
        "invalid_runs": invalid_runs,
        "missing_cells": missing_cells,
        "unplanned_runs": unplanned_runs,
        "run_counts": {
            "submitted": submitted_runs,
            "eligible": len(eligible),
            "invalid": len(invalid_runs),
            "missing": len(missing_cells),
            "unplanned": len(unplanned_runs),
        },
        "run_status_counts": status_counts,
        "conditions": condition_metrics,
        "primary_comparisons": comparisons,
        "automatic_blockers": blockers,
        "result_sha256": dict(sorted(result_hashes.items())),
        "notes": "Metrics use eligible confirmatory runs; missing, invalid, and unplanned runs remain listed. A confirmed human semantic fail is an eligible negative outcome (STS=0); pending or disputed review is unresolved and blocks completeness. Mock, legacy, development, and pilot runs cannot satisfy confirmatory cells.",
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = output_dir / "summary.json"
    write_json(summary_path, summary)
    generated_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    release_ok = not blockers and not human_holds
    decision = {
        "schema_version": "1.0",
        "matrix_id": plan["matrix_id"],
        "skill_version": plan["skill_version"],
        "generated_at": generated_at,
        "decision": "pass" if release_ok else "hold",
        "release_ok": release_ok,
        "automatic_blockers": blockers,
        "human_release_holds": human_holds,
        "summary": {"path": "summary.json", "sha256": sha256_file(summary_path)},
        "plan_sha256": sha256_file(plan_path),
        "notes": "Human input can only add a reasoned hold. It cannot remove automatic blockers or convert a failed run into a pass.",
    }
    write_json(output_dir / "release_decision.json", decision)
    return summary, decision


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Aggregate BioScroll 2.0 confirmatory evidence and decide the release gate")
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--run", type=Path, action="append", default=[], help="Run directory or result.json; repeat for every frozen cell")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--holds", type=Path, help="Optional JSON array of human release holds")
    args = parser.parse_args(argv)
    try:
        _summary, decision = aggregate_results(args.plan, args.run, args.output, args.holds)
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
        print(f"Aggregation failed: {exc}", file=sys.stderr)
        return 2
    print(f"Release decision: {decision['decision']}")
    print(f"Automatic blockers: {len(decision['automatic_blockers'])}; human holds: {len(decision['human_release_holds'])}")
    return 0 if decision["release_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())