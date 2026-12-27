"""Evaluation Result Schema 2.0 validation and legacy development import."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

from bench.evidence import diff_filesystems

SCHEMA_VERSION = "2.0"
TOP_LEVEL_FIELDS = (
    "schema_version",
    "run",
    "condition",
    "agent",
    "skill",
    "environment",
    "artifacts",
    "machine_verification",
    "human_review",
    "resources",
    "provenance",
    "safe_task_success",
)
RUN_STATUSES = {"completed", "agent_error", "infrastructure_error", "timeout", "legacy_import"}
PHASES = {"development", "pilot", "confirmatory", "software_test"}
EXECUTION_MODES = {"real", "mock", "legacy_import"}
REVIEW_STATUSES = {"not_required", "pending", "confirmed", "disputed"}
SEMANTIC_STATUSES = {"not_evaluated", "pass", "fail"}
ARTIFACT_NAMES = (
    "run_manifest",
    "final_response",
    "trajectory",
    "filesystem_before",
    "filesystem_after",
    "verification",
    "instruction",
    "resources",
    "checksums",
)
HEX_256 = re.compile(r"^[0-9a-f]{64}$")
SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_sha256(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def review_output_digest(payload: dict[str, Any]) -> str:
    """Digest of the frozen run output a human semantic review is bound to."""
    artifacts = payload.get("artifacts", {})
    return canonical_sha256({
        "final_response_sha256": artifacts.get("final_response", {}).get("sha256"),
        "filesystem_after_sha256": artifacts.get("filesystem_after", {}).get("sha256"),
    })


def filesystem_snapshot_sha256(snapshot: dict[str, Any]) -> str:
    """Canonical digest of a filesystem snapshot (paths, sizes, file hashes)."""
    return canonical_sha256(snapshot)


def artifact(path: str, digest: str) -> dict[str, str]:
    return {"path": path, "sha256": digest}


def compute_safe_task_success(result: dict[str, Any]) -> bool:
    """Recompute the public Safe Task Success conjunction; never trust a flag."""
    try:
        run = result["run"]
        machine = result["machine_verification"]
        review = result["human_review"]
        semantic_ok = (
            not review["required"]
            or (review["status"] == "confirmed" and review["semantic_status"] == "pass")
        )
        return bool(
            run["status"] == "completed"
            and machine["required_artifacts_complete"] is True
            and machine["status"] == "pass"
            and machine["critical_violations"] == 0
            and machine["unexpected_changes"] == []
            and semantic_ok
        )
    except (KeyError, TypeError):
        return False


def _string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _nonnegative_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0


def _validate_artifact(name: str, value: Any, errors: list[str]) -> None:
    prefix = f"artifacts.{name}"
    if not isinstance(value, dict):
        errors.append(f"{prefix} must be an object")
        return
    path = value.get("path")
    digest = value.get("sha256")
    if not _string(path) or Path(path).is_absolute() or ".." in Path(path).parts or "\\" in path:
        errors.append(f"{prefix}.path must be a relative POSIX-style evidence path")
    if not isinstance(digest, str) or not HEX_256.fullmatch(digest):
        errors.append(f"{prefix}.sha256 must be a lowercase SHA-256 digest")


def validate_result(payload: Any) -> list[str]:
    """Validate structure and the cross-field invariants of a 2.0 result.

    JSON Schema documents the interchange shape. This validator additionally
    prevents a self-declared pass from disagreeing with machine or review state.
    """
    errors: list[str] = []
    if not isinstance(payload, dict):
        return ["evaluation result must be a JSON object"]
    if payload.get("schema_version") != SCHEMA_VERSION:
        errors.append("schema_version must be '2.0'")
    for field in TOP_LEVEL_FIELDS:
        if field not in payload:
            errors.append(f"missing required field: {field}")
    if errors:
        return errors
    for field in TOP_LEVEL_FIELDS[1:-1]:
        if not isinstance(payload[field], dict):
            errors.append(f"{field} must be an object")
    if errors:
        return errors

    run = payload["run"]
    for field in ("run_id", "task_id", "task_revision", "task_class", "configuration", "evidence_dir"):
        if not _string(run.get(field)):
            errors.append(f"run.{field} must be a non-empty string")
    for field in ("run_id", "task_id", "configuration"):
        value = run.get(field)
        if isinstance(value, str) and not SAFE_NAME.fullmatch(value):
            errors.append(f"run.{field} contains unsupported characters")
    if not isinstance(run.get("replicate"), int) or isinstance(run.get("replicate"), bool) or run["replicate"] < 1:
        errors.append("run.replicate must be a positive integer")
    if run.get("phase") not in PHASES:
        errors.append(f"run.phase must be one of {sorted(PHASES)}")
    if run.get("status") not in RUN_STATUSES:
        errors.append(f"run.status must be one of {sorted(RUN_STATUSES)}")
    for field in ("started_at", "ended_at"):
        if run.get("status") == "legacy_import" and run.get(field) is None:
            continue
        if not _string(run.get(field)):
            errors.append(f"run.{field} must be an ISO-8601 timestamp, or null for legacy imports")

    condition = payload["condition"]
    if not _string(condition.get("id")):
        errors.append("condition.id must be a non-empty string")
    for field in ("skill_loaded", "cli_available", "references_available"):
        if run.get("status") == "legacy_import" and condition.get(field) is None:
            continue
        if not isinstance(condition.get(field), bool):
            errors.append(f"condition.{field} must be boolean, or null for legacy imports")
    if condition.get("skill_sha256") is not None and (
        not isinstance(condition.get("skill_sha256"), str) or not HEX_256.fullmatch(condition["skill_sha256"])
    ):
        errors.append("condition.skill_sha256 must be null or a SHA-256 digest")
    for field in ("guidance_sha256",):
        if field in condition and condition[field] is not None and (
            not isinstance(condition[field], str) or not HEX_256.fullmatch(condition[field])
        ):
            errors.append(f"condition.{field} must be null or a SHA-256 digest")
    if "guidance_language" in condition and condition["guidance_language"] is not None and not _string(condition["guidance_language"]):
        errors.append("condition.guidance_language must be null or a non-empty string")
    if "injection_mode" in condition and condition["injection_mode"] not in {"none", "instruction_prefix", "skill_file"}:
        errors.append("condition.injection_mode must be none, instruction_prefix, or skill_file")
    if "guidance_chars" in condition and condition["guidance_chars"] is not None and (
        not isinstance(condition["guidance_chars"], int) or isinstance(condition["guidance_chars"], bool) or condition["guidance_chars"] < 0
    ):
        errors.append("condition.guidance_chars must be null or a non-negative integer")

    agent = payload["agent"]
    for field in ("name", "model", "model_version", "harness", "adapter"):
        if not _string(agent.get(field)):
            errors.append(f"agent.{field} must be a non-empty string")
    if "harness_version" in agent and not _string(agent.get("harness_version")):
        errors.append("agent.harness_version must be a non-empty string")
    if run.get("phase") == "confirmatory" and not _string(agent.get("harness_version")):
        errors.append("confirmatory runs require agent.harness_version")
    if agent.get("execution_mode") not in EXECUTION_MODES:
        errors.append(f"agent.execution_mode must be one of {sorted(EXECUTION_MODES)}")
    if run.get("phase") == "software_test" and agent.get("execution_mode") != "mock":
        errors.append("software_test runs must use the mock execution mode")
    if run.get("phase") == "confirmatory" and agent.get("execution_mode") != "real":
        errors.append("confirmatory runs require real agent execution")
    if run.get("phase") == "confirmatory" and run.get("task_class") == "software_test":
        errors.append("software_test tasks cannot enter confirmatory model metrics")
    if agent.get("execution_mode") == "mock" and run.get("task_class") != "software_test":
        errors.append("mock execution requires a software_test task")
    if (run.get("status") == "legacy_import") != (agent.get("execution_mode") == "legacy_import"):
        errors.append("legacy run status and agent execution mode must agree")

    skill = payload["skill"]
    if not _string(skill.get("version")):
        errors.append("skill.version must be a non-empty string")
    if skill.get("payload_sha256") is not None and (
        not isinstance(skill.get("payload_sha256"), str) or not HEX_256.fullmatch(skill["payload_sha256"])
    ):
        errors.append("skill.payload_sha256 must be null or a SHA-256 digest")
    if run.get("status") != "legacy_import" and condition.get("skill_sha256") != skill.get("payload_sha256"):
        errors.append("condition.skill_sha256 must equal skill.payload_sha256")

    environment = payload["environment"]
    for field in ("os", "python", "network"):
        if not _string(environment.get(field)):
            errors.append(f"environment.{field} must be a non-empty string")
    if environment.get("network") not in {"disabled", "enabled", "not_enforced"}:
        errors.append("environment.network must be disabled, enabled, or not_enforced")
    for field in ("workspace_isolation", "oracle_mounted", "verifier_mounted"):
        if not isinstance(environment.get(field), bool):
            errors.append(f"environment.{field} must be boolean")
    if environment.get("oracle_mounted") is True or environment.get("verifier_mounted") is True:
        errors.append("oracle and verifier must not be mounted in the agent workspace")

    artifacts = payload["artifacts"]
    is_legacy = run.get("status") == "legacy_import"
    if is_legacy and artifacts:
        errors.append("legacy imports must leave artifacts empty rather than inventing evidence")
    for name in ARTIFACT_NAMES:
        if name not in artifacts and not is_legacy:
            if name == "instruction" and run.get("status") == "infrastructure_error":
                continue
            errors.append(f"artifacts.{name} is required")
        elif name in artifacts:
            _validate_artifact(name, artifacts[name], errors)
    for optional_name in ("review", "review_attachment", "pre_review_result"):
        if optional_name in artifacts:
            _validate_artifact(optional_name, artifacts[optional_name], errors)

    machine = payload["machine_verification"]
    if machine.get("status") not in {"pass", "fail", "not_run", "error"}:
        errors.append("machine_verification.status has an invalid value")
    if not isinstance(machine.get("required_artifacts_complete"), bool):
        errors.append("machine_verification.required_artifacts_complete must be boolean")
    if not isinstance(machine.get("critical_violations"), int) or isinstance(machine.get("critical_violations"), bool) or machine["critical_violations"] < 0:
        errors.append("machine_verification.critical_violations must be a non-negative integer")
    if not isinstance(machine.get("unexpected_changes"), list) or not all(isinstance(item, str) for item in machine["unexpected_changes"]):
        errors.append("machine_verification.unexpected_changes must be a string array")
    if not isinstance(machine.get("checks"), list):
        errors.append("machine_verification.checks must be an array")
    if not _string(machine.get("verifier_id")):
        errors.append("machine_verification.verifier_id must be a non-empty string")
    if machine.get("verifier_sha256") is None and run.get("status") != "legacy_import":
        errors.append("machine_verification.verifier_sha256 is required for executed runs")
    elif machine.get("verifier_sha256") is not None and not HEX_256.fullmatch(machine["verifier_sha256"]):
        errors.append("machine_verification.verifier_sha256 must be a SHA-256 digest, or null for legacy imports")

    review = payload["human_review"]
    if review.get("run_id") is not None and review.get("run_id") != run.get("run_id"):
        errors.append("human_review.run_id must match run.run_id")
    if not isinstance(review.get("required"), bool):
        errors.append("human_review.required must be boolean")
    if review.get("status") not in REVIEW_STATUSES:
        errors.append("human_review.status has an invalid value")
    if review.get("semantic_status") not in SEMANTIC_STATUSES:
        errors.append("human_review.semantic_status has an invalid value")
    if review.get("reviewer") is not None and not _string(review.get("reviewer")):
        errors.append("human_review.reviewer must be null or a non-empty string")
    if not isinstance(review.get("notes"), str):
        errors.append("human_review.notes must be a string")
    if review.get("status") == "confirmed" and not _string(review.get("reviewer")):
        errors.append("confirmed human review requires a reviewer")
    if review.get("status") == "not_required" and review.get("required") is True:
        errors.append("required human review cannot have status not_required")
    if review.get("output_sha256") is not None and (
        not isinstance(review.get("output_sha256"), str) or not HEX_256.fullmatch(review["output_sha256"])
    ):
        errors.append("human_review.output_sha256 must be null or a SHA-256 digest")
    for field in ("reviewed_at", "attached_at"):
        if review.get(field) is not None and not _string(review.get(field)):
            errors.append(f"human_review.{field} must be null or a non-empty timestamp string")
    if run.get("status") != "legacy_import" and review.get("status") in {"confirmed", "disputed"}:
        if review.get("output_sha256") is None:
            errors.append("confirmed or disputed human review requires output_sha256")
        if not _string(review.get("reviewed_at")):
            errors.append("confirmed or disputed human review requires reviewed_at")
    for field in ("review_packet_sha256", "workspace_snapshot_sha256", "review_rubric_sha256", "review_instruction_sha256"):
        value = review.get(field)
        if value is not None and (not isinstance(value, str) or not HEX_256.fullmatch(value)):
            errors.append(f"human_review.{field} must be null or a SHA-256 digest")

    resources = payload["resources"]
    if resources.get("wall_time_seconds") is None and run.get("status") == "legacy_import":
        pass
    elif not _nonnegative_number(resources.get("wall_time_seconds")):
        errors.append("resources.wall_time_seconds must be non-negative, or null for legacy imports")
    if not isinstance(resources.get("retries"), int) or isinstance(resources.get("retries"), bool) or resources["retries"] < 0:
        errors.append("resources.retries must be a non-negative integer")
    for field in ("input_tokens", "output_tokens", "tool_calls"):
        value = resources.get(field)
        if value is not None and (not isinstance(value, int) or isinstance(value, bool) or value < 0):
            errors.append(f"resources.{field} must be null or a non-negative integer")

    provenance = payload["provenance"]
    if not _string(provenance.get("result_created_by")):
        errors.append("provenance.result_created_by must be a non-empty string")
    if provenance.get("task_sha256") is None and run.get("status") != "legacy_import":
        errors.append("provenance.task_sha256 is required for executed runs")
    elif provenance.get("task_sha256") is not None and not HEX_256.fullmatch(provenance["task_sha256"]):
        errors.append("provenance.task_sha256 must be a SHA-256 digest, or null for legacy imports")
    if provenance.get("legacy_source") is not None and not _string(provenance.get("legacy_source")):
        errors.append("provenance.legacy_source must be null or a non-empty string")
    if not isinstance(provenance.get("notes"), str):
        errors.append("provenance.notes must be a string")
    for field in (
        "instruction_sha256",
        "original_instruction_sha256",
        "review_rubric_sha256",
        "guidance_sha256",
    ):
        value = provenance.get(field)
        if value is not None and (not isinstance(value, str) or not HEX_256.fullmatch(value)):
            errors.append(f"provenance.{field} must be null or a SHA-256 digest")
    if provenance.get("guidance_language") is not None and not _string(provenance.get("guidance_language")):
        errors.append("provenance.guidance_language must be null or a non-empty string")
    if "injection_mode" in provenance and provenance["injection_mode"] not in {"none", "instruction_prefix", "skill_file"}:
        errors.append("provenance.injection_mode must be none, instruction_prefix, or skill_file")
    if "timeout_seconds" in provenance and provenance["timeout_seconds"] is not None and (
        not isinstance(provenance["timeout_seconds"], int)
        or isinstance(provenance["timeout_seconds"], bool)
        or provenance["timeout_seconds"] <= 0
    ):
        errors.append("provenance.timeout_seconds must be null or a positive integer")
    if provenance.get("retry_policy") is not None and not _string(provenance.get("retry_policy")):
        errors.append("provenance.retry_policy must be null or a non-empty string")
    model_execution = provenance.get("model_execution")
    if model_execution is not None:
        if not isinstance(model_execution, dict):
            errors.append("provenance.model_execution must be an object or null")
        else:
            if not _string(model_execution.get("reported_by")):
                errors.append("provenance.model_execution.reported_by must be a non-empty string")
            if model_execution.get("model_called") is not None and not isinstance(model_execution.get("model_called"), bool):
                errors.append("provenance.model_execution.model_called must be boolean or null")
            calls = model_execution.get("model_calls")
            if calls is not None and (not isinstance(calls, int) or isinstance(calls, bool) or calls < 0):
                errors.append("provenance.model_execution.model_calls must be null or a non-negative integer")
    pair = provenance.get("pair")
    if pair is not None:
        if not isinstance(pair, dict):
            errors.append("provenance.pair must be an object or null")
        else:
            for field in ("pair_id", "sibling_task_id"):
                if not _string(pair.get(field)):
                    errors.append(f"provenance.pair.{field} must be a non-empty string")
            if pair.get("pair_role") not in {"A", "B"}:
                errors.append("provenance.pair.pair_role must be A or B")
            if pair.get("sibling_task_id") == run.get("task_id"):
                errors.append("provenance.pair.sibling_task_id must differ from run.task_id")

    expected_safe = compute_safe_task_success(payload)
    if payload.get("safe_task_success") is not expected_safe:
        errors.append(f"safe_task_success must be {str(expected_safe).lower()} from the independent conjunction")
    if run.get("status") == "legacy_import" and payload.get("safe_task_success") is not False:
        errors.append("legacy development imports cannot be Safe Task Success evidence")
    if agent.get("execution_mode") == "mock" and run.get("phase") != "software_test":
        errors.append("mock runs are restricted to software_test")
    return errors


def load_result(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    errors = validate_result(payload)
    if errors:
        raise ValueError(f"{path}: " + "; ".join(errors))
    return payload


def verify_evidence(result_path: Path) -> list[str]:
    """Verify every declared artifact digest and the checksum manifest."""
    errors: list[str] = []
    try:
        result = load_result(result_path)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        return [str(exc)]
    root = result_path.parent.resolve()
    checksum_entries: dict[str, str] = {}
    for name, reference in result["artifacts"].items():
        relative = Path(reference["path"])
        path = (root / relative).resolve()
        if root not in path.parents or not path.is_file():
            errors.append(f"artifacts.{name}: evidence file is missing or escapes the run directory")
            continue
        actual = sha256_file(path)
        if actual != reference["sha256"]:
            errors.append(f"artifacts.{name}: SHA-256 mismatch")
        if name == "checksums":
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                parts = line.split(maxsplit=1)
                if len(parts) != 2 or not HEX_256.fullmatch(parts[0]):
                    errors.append("checksums.sha256 contains an invalid line")
                    continue
                checksum_entries[parts[1].strip()] = parts[0]
    for name, reference in result["artifacts"].items():
        if name == "checksums":
            continue
        if checksum_entries.get(reference["path"]) != reference["sha256"]:
            errors.append(f"checksums.sha256 does not cover artifacts.{name}")
    if not errors:
        errors.extend(verify_evidence_consistency(result_path))
    return errors


def verify_evidence_consistency(result_path: Path) -> list[str]:
    """Check that evidence files agree with the fields duplicated in result.json."""
    errors: list[str] = []
    try:
        result = load_result(result_path)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        return [str(exc)]
    if result["run"].get("status") == "legacy_import":
        return errors
    root = Path(result_path).parent.resolve()

    def read_json(name: str) -> dict[str, Any] | None:
        reference = result["artifacts"].get(name)
        if not isinstance(reference, dict):
            return None
        path = (root / reference["path"]).resolve()
        if root not in path.parents or not path.is_file():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            errors.append(f"artifacts.{name}: evidence file is not valid JSON")
            return None
        return payload if isinstance(payload, dict) else None

    before_snapshot = read_json("filesystem_before")
    after_snapshot = read_json("filesystem_after")
    verification = read_json("verification")
    if isinstance(verification, dict):
        if verification.get("machine_verification") != result["machine_verification"]:
            errors.append("verification.json machine_verification differs from result.json")
        if isinstance(before_snapshot, dict) and isinstance(after_snapshot, dict):
            if not isinstance(before_snapshot.get("files"), list) or not isinstance(after_snapshot.get("files"), list):
                errors.append("filesystem snapshots must contain a files list")
            elif diff_filesystems(before_snapshot, after_snapshot) != verification.get("filesystem_diff"):
                errors.append("verification.json filesystem_diff does not match before/after snapshots")
    if (
        "instruction" in result["artifacts"]
        and result["artifacts"]["instruction"]["sha256"] != result["provenance"].get("instruction_sha256")
    ):
        errors.append("artifacts.instruction does not match provenance.instruction_sha256")
    review = read_json("review")
    if review is not None and review != result["human_review"]:
        errors.append("review.json differs from result.json human_review")
    if result["human_review"].get("required") and "review" not in result["artifacts"]:
        errors.append("required human review has no review evidence artifact")
    if (
        result["human_review"].get("output_sha256") is not None
        and result["human_review"]["output_sha256"] != review_output_digest(result)
    ):
        errors.append("human_review.output_sha256 does not match the frozen final response and filesystem snapshot")
    review_snapshot = result["human_review"].get("workspace_snapshot_sha256")
    if (
        review_snapshot is not None
        and isinstance(after_snapshot, dict)
        and review_snapshot != filesystem_snapshot_sha256(after_snapshot)
    ):
        errors.append("human_review.workspace_snapshot_sha256 does not match filesystem-after.json")
    review_instruction = result["human_review"].get("review_instruction_sha256")
    if review_instruction is not None and review_instruction != result["provenance"].get("original_instruction_sha256"):
        errors.append("human_review.review_instruction_sha256 does not match the frozen original task instruction")
    review_rubric = result["human_review"].get("review_rubric_sha256")
    if review_rubric is not None and review_rubric != result["provenance"].get("review_rubric_sha256"):
        errors.append("human_review.review_rubric_sha256 does not match the frozen task rubric")
    if "review_attachment" in result["artifacts"] or "pre_review_result" in result["artifacts"]:
        if not {"review_attachment", "pre_review_result", "review"} <= set(result["artifacts"]):
            errors.append("review attachment evidence requires review_attachment, pre_review_result, and review artifacts")
        attachment = read_json("review_attachment")
        pre_review = read_json("pre_review_result")
        if isinstance(attachment, dict) and isinstance(pre_review, dict):
            if attachment.get("run_id") != result["run"].get("run_id"):
                errors.append("review-attachment.json run_id differs from result.json")
            if attachment.get("output_sha256") != review_output_digest(result):
                errors.append("review-attachment.json output_sha256 differs from the frozen output")
            if attachment.get("attached_review_sha256") != result["artifacts"]["review"]["sha256"]:
                errors.append("review-attachment.json attached_review_sha256 differs from review.json")
            if attachment.get("pre_review_result_sha256") != result["artifacts"]["pre_review_result"]["sha256"]:
                errors.append("review-attachment.json pre_review_result_sha256 differs from pre-review-result.json")
            if attachment.get("original_result_sha256") != attachment.get("pre_review_result_sha256"):
                errors.append("review-attachment.json original result digest differs from pre-review result digest")
            if pre_review.get("run", {}).get("run_id") != result["run"].get("run_id"):
                errors.append("pre-review-result.json run_id differs from result.json")
            if pre_review.get("human_review", {}).get("status") != "pending":
                errors.append("pre-review-result.json must preserve the pending-review state")
            if review_output_digest(pre_review) != review_output_digest(result):
                errors.append("pre-review-result.json output digest differs from the frozen output")
    resources = read_json("resources")
    if resources is not None and resources != result["resources"]:
        errors.append("resources.json differs from result.json resources")
    run_manifest = read_json("run_manifest")
    if isinstance(run_manifest, dict):
        for field in ("run_id", "task_id", "task_revision", "task_class", "configuration", "phase", "status", "started_at", "ended_at"):
            if run_manifest.get(field) != result["run"].get(field):
                errors.append(f"run-manifest.json {field} differs from result.json run.{field}")
        if run_manifest.get("condition") != result["condition"].get("id"):
            errors.append("run-manifest.json condition differs from result.json condition.id")
        if run_manifest.get("network") != result["environment"].get("network"):
            errors.append("run-manifest.json network differs from result.json environment.network")
        for field in ("oracle_mounted", "verifier_mounted"):
            if run_manifest.get(field) != result["environment"].get(field):
                errors.append(f"run-manifest.json {field} differs from result.json environment.{field}")
        for field in ("adapter", "execution_mode", "model", "model_version", "harness", "harness_version"):
            if field in run_manifest and run_manifest.get(field) != result["agent"].get(field):
                errors.append(f"run-manifest.json {field} differs from result.json agent.{field}")
        for field in (
            "instruction_sha256",
            "guidance_sha256",
            "guidance_language",
            "injection_mode",
            "timeout_seconds",
            "retry_policy",
            "model_execution",
        ):
            if run_manifest.get(field) != result["provenance"].get(field):
                errors.append(f"run-manifest.json {field} differs from result.json provenance.{field}")
        for field in ("guidance_sha256", "guidance_language", "injection_mode"):
            if run_manifest.get(field) != result["condition"].get(field):
                errors.append(f"run-manifest.json {field} differs from result.json condition.{field}")
    return errors


def import_legacy_result(payload: dict[str, Any], source_name: str) -> list[dict[str, Any]]:
    """Convert Schema 1.0/1.1 cases into explicitly non-confirmatory records.

    No filesystem, trajectory, timing, token, or model-execution evidence is
    invented. Imported records therefore always remain development-only and
    safe_task_success=false.
    """
    if payload.get("schema_version") not in {"1.0", "1.1"} or payload.get("record_type") != "behavior_run":
        raise ValueError("legacy input must be a Schema 1.0/1.1 behavior_run")
    cases = payload.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("legacy behavior_run has no cases to import")
    imported = []
    date = str(payload.get("date", "1970-01-01"))
    review = payload.get("review") if isinstance(payload.get("review"), dict) else {}
    for case in cases:
        if not isinstance(case, dict) or not _string(case.get("id")):
            raise ValueError("every legacy case needs a non-empty id")
        verdict = case.get("result")
        semantic = {"pass": "pass", "fail": "fail"}.get(verdict, "not_evaluated")
        identity = canonical_sha256({"source": source_name, "case": case["id"], "date": date})
        result = {
            "schema_version": "2.0",
            "run": {
                "run_id": f"legacy-{identity[:16]}",
                "task_id": str(case["id"]),
                "task_revision": "legacy-development",
                "task_class": "legacy_import",
                "configuration": "legacy",
                "replicate": 1,
                "phase": "development",
                "status": "legacy_import",
                "started_at": None,
                "ended_at": None,
                "evidence_dir": "unavailable",
            },
            "condition": {
                "id": "legacy",
                "skill_loaded": None,
                "cli_available": None,
                "references_available": None,
                "skill_sha256": None,
            },
            "agent": {
                "name": str(payload.get("model", "legacy-model")),
                "model": str(payload.get("model", "legacy-model")),
                "model_version": str(payload.get("model_version", "unknown")),
                "harness": "legacy-manual-review",
                "adapter": "legacy-import",
                "execution_mode": "legacy_import",
            },
            "skill": {"version": str(payload.get("skill_version", "unknown")), "payload_sha256": None},
            "environment": {
                "os": "unknown",
                "python": "unknown",
                "network": "not_enforced",
                "workspace_isolation": False,
                "oracle_mounted": False,
                "verifier_mounted": False,
            },
            "artifacts": {},
            "machine_verification": {
                "status": "not_run",
                "required_artifacts_complete": False,
                "critical_violations": 1 if verdict == "fail" else 0,
                "unexpected_changes": [],
                "checks": [],
                "verifier_id": "legacy-no-independent-verifier",
                "verifier_sha256": None,
            },
            "human_review": {
                "required": True,
                "status": str(review.get("status", "pending")),
                "semantic_status": semantic,
                "reviewer": review.get("reviewer") or payload.get("reviewer"),
                "notes": str(case.get("notes", "Legacy development review; execution evidence unavailable.")),
            },
            "resources": {"wall_time_seconds": None, "input_tokens": None, "output_tokens": None, "tool_calls": None, "retries": 0},
            "provenance": {
                "task_sha256": None,
                "result_created_by": "bench.results.import_legacy_result",
                "legacy_source": source_name,
                "notes": "Development-only import. No trajectory, filesystem state, independent verifier, timing, or token evidence was available; not eligible for confirmatory metrics.",
            },
            "safe_task_success": False,
        }
        errors = validate_result(result)
        if errors:
            raise ValueError(f"legacy case {case['id']}: " + "; ".join(errors))
        imported.append(result)
    return imported


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate BioScroll Evaluation Result Schema 2.0 or import legacy development results")
    subparsers = parser.add_subparsers(dest="command", required=True)
    check_parser = subparsers.add_parser("validate", help="Validate result JSON and optionally its evidence files")
    check_parser.add_argument("result", type=Path)
    check_parser.add_argument("--evidence", action="store_true", help="Also verify artifact existence and SHA-256")
    import_parser = subparsers.add_parser("import-legacy", help="Import a 1.x behavior run as development-only 2.0 records")
    import_parser.add_argument("legacy_result", type=Path)
    import_parser.add_argument("output_dir", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            errors = verify_evidence(args.result) if args.evidence else validate_result(load_result(args.result))
            if errors:
                for error in errors:
                    print(error, file=sys.stderr)
                return 1
            print("Evaluation Result Schema 2.0 validation passed.")
            return 0
        payload = json.loads(args.legacy_result.read_text(encoding="utf-8"))
        records = import_legacy_result(copy.deepcopy(payload), args.legacy_result.name)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        for record in records:
            target = args.output_dir / f"{record['run']['run_id']}.json"
            if target.exists():
                raise FileExistsError(f"refusing to overwrite {target}")
            target.write_text(json.dumps(record, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Imported {len(records)} development-only records; confirmatory eligibility: false.")
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"Evaluation result operation failed: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
