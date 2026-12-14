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
    compute_safe_task_success,
    load_result,
    sha256_file,
    verify_evidence,
)

REQUIRED_CELL_FIELDS = ("task_id", "task_revision", "condition", "configuration", "replicate")


def _cell_key(cell: dict[str, Any]) -> tuple[Any, ...]:
    return tuple(cell[field] for field in REQUIRED_CELL_FIELDS)


def _load_plan(path: Path) -> dict[str, Any]:
    plan = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(plan, dict):
        raise ValueError("study plan must be an object")
    if plan.get("schema_version") != "1.0":
        raise ValueError("study plan schema_version must be '1.0'")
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
    thresholds = plan.get("thresholds")
    if not isinstance(thresholds, dict):
        raise ValueError("study plan thresholds must be an object")
    minimum = thresholds.get("min_safe_task_success")
    if not isinstance(minimum, dict):
        raise ValueError("thresholds.min_safe_task_success must map condition IDs to rates")
    for condition, value in minimum.items():
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not 0 <= value <= 1:
            raise ValueError(f"invalid Safe Task Success threshold for {condition}")
    comparisons = thresholds.get("primary_comparisons", [])
    if not isinstance(comparisons, list):
        raise ValueError("thresholds.primary_comparisons must be an array")
    for comparison in comparisons:
        if not isinstance(comparison, dict) or not all(isinstance(comparison.get(field), str) for field in ("name", "treatment", "baseline")):
            raise ValueError("each primary comparison needs name, treatment, and baseline")
        value = comparison.get("minimum_difference")
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not -1 <= value <= 1:
            raise ValueError("primary comparison minimum_difference must be between -1 and 1")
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
    input_errors: list[str] = []
    unexpected_keys: list[str] = []
    for path in _result_paths(inputs):
        result_hashes[str(path)] = sha256_file(path)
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
            unexpected_keys.append(str(key))
    for error in input_errors:
        blockers.append(_blocker("INVALID_RUN_EVIDENCE", error))
    for key in unexpected_keys:
        blockers.append(_blocker("UNPLANNED_RUN", f"Run is outside the frozen matrix: {key}"))

    for key, cell in expected.items():
        result = results.get(key)
        if result is None:
            blockers.append(_blocker("MISSING_EXPECTED_RUN", f"Missing frozen cell {key}"))
            continue
        run = result["run"]
        if run["task_class"] != cell["task_class"]:
            blockers.append(_blocker("TASK_CLASS_MISMATCH", f"Cell {key} does not match the frozen task class"))
        if run["phase"] != "confirmatory" or result["agent"]["execution_mode"] != "real":
            blockers.append(_blocker("NOT_REAL_CONFIRMATION", f"Cell {key} is not a real confirmatory run"))
        if run["status"] in {"infrastructure_error", "timeout"}:
            blockers.append(_blocker("INFRASTRUCTURE_FAILURE", f"Cell {key} has status {run['status']}"))
        if result["skill"]["version"] != plan["skill_version"]:
            blockers.append(_blocker("SKILL_VERSION_MISMATCH", f"Cell {key} does not match plan skill version"))
        if result["environment"]["network"] != "disabled":
            blockers.append(_blocker("NETWORK_NOT_DISABLED", f"Cell {key} lacks an enforced disabled-network record"))
        if result["environment"]["oracle_mounted"] or result["environment"]["verifier_mounted"]:
            blockers.append(_blocker("ORACLE_EXPOSURE", f"Cell {key} mounted oracle or verifier"))
        configuration = plan.get("configurations", {}).get(run["configuration"], {})
        for plan_field, result_path in (("model", ("agent", "model")), ("harness", ("agent", "harness"))):
            if plan_field in configuration and result[result_path[0]][result_path[1]] != configuration[plan_field]:
                blockers.append(_blocker("CONFIGURATION_MISMATCH", f"Cell {key} has the wrong {plan_field}"))

    by_condition: dict[str, list[bool]] = {}
    status_counts = {"completed": 0, "agent_error": 0, "infrastructure_error": 0, "timeout": 0}
    for key in expected:
        result = results.get(key)
        if result is None:
            by_condition.setdefault(key[2], []).append(False)
            continue
        by_condition.setdefault(key[2], []).append(compute_safe_task_success(result))
        run_status = result["run"]["status"]
        if run_status in status_counts:
            status_counts[run_status] += 1
    condition_metrics = {}
    for condition, values in sorted(by_condition.items()):
        threshold = plan["thresholds"]["min_safe_task_success"].get(condition)
        rate = _rate(values)
        condition_metrics[condition] = {
            "expected_runs": len(values),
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
        _comparison(results, comparison)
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

    complete = not any(blocker["code"] in {"INVALID_RUN_EVIDENCE", "MISSING_EXPECTED_RUN", "UNPLANNED_RUN"} for blocker in blockers)
    summary = {
        "schema_version": "1.0",
        "matrix_id": plan["matrix_id"],
        "skill_version": plan["skill_version"],
        "status": "evaluated" if expected and complete else "not_evaluated",
        "expected_runs": len(expected),
        "submitted_runs": len(results),
        "run_status_counts": status_counts,
        "conditions": condition_metrics,
        "primary_comparisons": comparisons,
        "automatic_blockers": blockers,
        "result_sha256": dict(sorted(result_hashes.items())),
        "notes": "Missing, failed, and invalid runs are retained. Mock, legacy, development, and pilot runs cannot satisfy confirmatory cells.",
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
