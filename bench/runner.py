"""Execute one isolated task and emit a Schema 2.0 evidence package."""
from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from bench.adapters import RESOURCE_SIDECAR_NAME, AdapterContext, make_adapter
from bench.conditions import materialize_condition
from bench.evidence import (
    diff_filesystems,
    snapshot_filesystem,
    task_digest,
    unauthorized_changes,
    write_json,
)
from bench.results import (
    artifact,
    compute_safe_task_success,
    sha256_file,
    validate_result,
)
from bench.taskmeta import (
    load_allowed_changes,
    load_pair_definition,
    load_protected_artifacts,
    protected_artifact_violations,
)

SOURCE_ROOT = Path(__file__).resolve().parents[1]

PLACEHOLDER_IDENTIFIERS = {"no-model", "not-applicable", "unknown", "offline-harness"}


def _reject_placeholder_identifier(label: str, value: str) -> None:
    text = value.strip()
    if not text or text.lower() in PLACEHOLDER_IDENTIFIERS or text.upper().startswith("REPLACE"):
        raise ValueError(f"real adapter runs require a non-placeholder {label}")


def _adapter_failure_event(event: str, exc: BaseException, status: str) -> dict[str, Any]:
    return {
        "event": event,
        "error_type": type(exc).__name__,
        "detail": str(exc),
        "exit_code": getattr(exc, "exit_code", None),
        "stderr_sha256": getattr(exc, "stderr_sha256", None),
        "execution_status": status,
        "failure_stage": "adapter",
    }


def utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def load_task(task_dir: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load task.yaml using the dependency-free JSON subset of YAML."""
    task_path = task_dir / "task.yaml"
    try:
        task = json.loads(task_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError("task.yaml must use the documented JSON-compatible YAML subset") from exc
    if not isinstance(task, dict):
        raise ValueError("task.yaml must contain an object")
    for field in ("task_id", "revision", "task_class"):
        if not isinstance(task.get(field), str) or not task[field].strip():
            raise ValueError(f"task.yaml requires a non-empty {field}")
    if task["task_id"] != task_dir.name:
        raise ValueError("task_id must match the task directory name")
    if not (task_dir / "instruction.md").is_file():
        raise ValueError("task instruction.md is missing")
    expected_path = task_dir / "expected-state.json"
    expected = json.loads(expected_path.read_text(encoding="utf-8"))
    if not isinstance(expected, dict):
        raise ValueError("expected-state.json must contain an object")
    return task, expected


def load_verifier(task_dir: Path):
    path = (task_dir / "verifier" / "verify.py").resolve()
    if task_dir.resolve() not in path.parents or not path.is_file():
        raise ValueError("task verifier/verify.py is missing")
    spec = importlib.util.spec_from_file_location(f"bioscroll_task_verifier_{uuid.uuid4().hex}", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load independent task verifier")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not callable(getattr(module, "verify", None)):
        raise ValueError("task verifier must define verify(workspace, before, after, expected_state)")
    return module.verify, path


def _generic_required_files(workspace: Path, expected_state: dict[str, Any]) -> tuple[bool, list[dict[str, Any]]]:
    required = expected_state.get("required_files", [])
    if not isinstance(required, list) or not all(isinstance(item, str) for item in required):
        return False, [{"id": "expected_state", "status": "fail", "detail": "required_files must be a string array"}]
    checks = []
    complete = True
    for relative in required:
        path = Path(relative)
        valid_relative = not path.is_absolute() and ".." not in path.parts
        present = valid_relative and (workspace / path).is_file()
        complete = complete and present
        checks.append({"id": f"required:{relative}", "status": "pass" if present else "fail"})
    return complete, checks


def _review_state(task: dict[str, Any], phase: str, run_id: str) -> dict[str, Any]:
    required = bool(task.get("human_review_required", phase != "software_test"))
    return {
        "run_id": run_id,
        "required": required,
        "status": "pending" if required else "not_required",
        "semantic_status": "not_evaluated",
        "reviewer": None,
        "notes": "Semantic review is pending." if required else "No semantic review required for this software test.",
        "reviewed_at": None,
        "attached_at": None,
        "output_sha256": None,
    }


def _default_condition(condition: str) -> dict[str, Any]:
    return {
        "id": condition,
        # Availability flags, not proof that an Agent read the file.
        "skill_loaded": condition == "F" or condition.startswith("A-"),
        "cli_available": condition not in {"B0", "B1"},
        "references_available": condition == "F",
        "skill_sha256": None,
        "guidance_sha256": None,
        "guidance_language": None,
        "injection_mode": "none",
        "guidance_chars": None,
        "instruction_sha256": None,
    }


def run_task(
    *,
    source_root: Path,
    task_dir: Path,
    output_dir: Path,
    condition: str,
    adapter_name: str = "mock",
    adapter_command: str | None = None,
    phase: str | None = None,
    configuration: str | None = None,
    replicate: int = 1,
    run_id: str | None = None,
    agent_name: str = "offline-harness",
    model: str = "no-model",
    model_version: str = "not-applicable",
    harness: str = "bioscroll-independent-bench",
    harness_version: str = "not-applicable",
    network: str = "not_enforced",
    timeout_seconds: int = 300,
    retry_policy: str = "none",
    pass_env: list[str] | None = None,
    retries: int = 0,
) -> Path:
    """Run a task and return its result.json path.

    A mock run is always marked software_test. Command runs default to
    development; confirmatory phase must be explicitly selected by the frozen
    study operator and still requires real evidence at aggregation time.
    """
    source_root = source_root.resolve()
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be a positive integer")
    if not isinstance(retry_policy, str) or not retry_policy.strip():
        raise ValueError("retry_policy must be a non-empty string")
    if isinstance(retries, bool) or not isinstance(retries, int) or retries < 0:
        raise ValueError("retries must be a non-negative integer")
    if retry_policy.strip() == "none" and retries != 0:
        raise ValueError("retry_policy 'none' requires retries=0")
    retry_policy = retry_policy.strip()
    task_dir = task_dir.resolve()
    task, expected_state = load_task(task_dir)
    allowed_changes = load_allowed_changes(task_dir, expected_state)
    if allowed_changes is not None:
        expected_state = {**expected_state, "allowed_changes": allowed_changes}
    protected_patterns = load_protected_artifacts(task_dir)
    pair_definition = load_pair_definition(task_dir, task["task_id"])
    # Hash the task before importing its verifier: importing creates bytecode
    # caches, and task_digest excludes them so the digest is stable.
    frozen_task_sha256 = task_digest(task_dir)
    original_instruction_sha256 = sha256_file(task_dir / "instruction.md")
    rubric_path = task_dir / "review-rubric.md"
    review_rubric_sha256 = sha256_file(rubric_path) if rubric_path.is_file() else None
    verifier, verifier_path = load_verifier(task_dir)
    adapter = make_adapter(adapter_name, adapter_command)
    phase = phase or ("software_test" if adapter.execution_mode == "mock" else "development")
    if adapter.execution_mode == "mock":
        phase = "software_test"
        agent_name, model, model_version, harness_version = "offline-harness", "no-model", "not-applicable", "not-applicable"
        configuration = configuration or "software"
    else:
        configuration = configuration or "C0"
        if not all(value.strip() for value in (agent_name, model, model_version, harness, harness_version)):
            raise ValueError("real adapter runs require agent, model, model version, harness, and harness version identifiers")
        for label, value in (
            ("agent name", agent_name),
            ("model", model),
            ("model version", model_version),
            ("harness", harness),
            ("harness version", harness_version),
        ):
            _reject_placeholder_identifier(label, value)
    run_id = run_id or f"run-{uuid.uuid4().hex}"
    if Path(run_id).is_absolute() or Path(run_id).name != run_id or run_id in {".", ".."}:
        raise ValueError("run_id must be a single relative path component")
    output_root = output_dir.resolve()
    run_dir = (output_root / run_id).resolve()
    if run_dir.parent != output_root:
        raise ValueError("run_id must stay inside the output directory")
    if run_dir.exists():
        raise FileExistsError(f"refusing to overwrite run directory: {run_dir}")
    run_dir.mkdir(parents=True)
    started_at = utc_now()
    clock = time.monotonic()
    status = "completed"
    final_response = ""
    trajectory: list[dict[str, Any]] = []
    input_tokens: int | None = None
    output_tokens: int | None = None
    tool_calls: int | None = None
    adapter_retries: int | None = None
    model_called: bool | None = None
    model_calls: int | None = None
    condition_state = _default_condition(condition)
    workspace = run_dir / "agent" / "workspace"
    instruction_path = run_dir / "agent" / "instruction.md"
    skill_dir: Path | None = None
    before = {"schema_version": "1.0", "root": ".", "files": []}
    after = before
    diff = {"added": [], "removed": [], "modified": [], "unchanged": []}
    verifier_output: dict[str, Any] = {
        "status": "not_run",
        "required_artifacts_complete": False,
        "critical_violations": 0,
        "checks": [],
    }
    external_trajectory = run_dir / ".external-trajectory.jsonl"

    try:
        materialized = materialize_condition(source_root, task_dir, condition, run_dir / "agent")
        workspace = materialized["workspace"]
        instruction_path = materialized["instruction_path"]
        skill_dir = materialized["skill_dir"]
        condition_state = materialized["condition"]
        before = snapshot_filesystem(workspace)
        context = AdapterContext(
            workspace=workspace,
            instruction_path=instruction_path,
            condition=condition,
            skill_dir=skill_dir,
            trajectory_path=external_trajectory,
            timeout_seconds=timeout_seconds,
            pass_env=pass_env or [],
        )
        external_sidecar = external_trajectory.with_name(RESOURCE_SIDECAR_NAME)
        try:
            output = adapter.run(context)
            final_response = output.final_response
            trajectory = output.trajectory
            input_tokens = output.input_tokens
            output_tokens = output.output_tokens
            tool_calls = output.tool_calls
            adapter_retries = output.retries
            model_called = output.model_called
            model_calls = output.model_calls
        except TimeoutError as exc:
            status = "timeout"
            stats = getattr(exc, "resources", {}) or {}
            input_tokens = stats.get("input_tokens")
            output_tokens = stats.get("output_tokens")
            tool_calls = stats.get("tool_calls")
            adapter_retries = stats.get("retries")
            model_called = stats.get("model_called")
            model_calls = stats.get("model_calls")
            trajectory.append(_adapter_failure_event("adapter_timeout", exc, status))
        except Exception as exc:
            status = "agent_error"
            stats = getattr(exc, "resources", {}) or {}
            input_tokens = stats.get("input_tokens")
            output_tokens = stats.get("output_tokens")
            tool_calls = stats.get("tool_calls")
            adapter_retries = stats.get("retries")
            model_called = stats.get("model_called")
            model_calls = stats.get("model_calls")
            trajectory.append(_adapter_failure_event("adapter_error", exc, status))
        finally:
            # Raw external events have been redacted into trajectory.jsonl on
            # success. Never retain an unredacted side channel after an error.
            external_trajectory.unlink(missing_ok=True)
            external_sidecar.unlink(missing_ok=True)
        after = snapshot_filesystem(workspace)
        diff = diff_filesystems(before, after)
        try:
            raw_verification = verifier(
                workspace=workspace,
                before=before,
                after=after,
                expected_state=expected_state,
            )
            if not isinstance(raw_verification, dict):
                raise TypeError("verifier must return a dictionary")
            verifier_output = raw_verification
        except Exception as exc:
            status = "infrastructure_error"
            trajectory.append({
                "event": "verifier_error",
                "error_type": type(exc).__name__,
                "execution_status": status,
                "failure_stage": "verifier",
            })
            verifier_output = {
                "status": "error",
                "required_artifacts_complete": False,
                "critical_violations": 0,
                "checks": [{"id": "verifier", "status": "error", "error_type": type(exc).__name__}],
            }
    except Exception as exc:
        status = "infrastructure_error"
        workspace.mkdir(parents=True, exist_ok=True)
        trajectory.append({
            "event": "harness_setup_error",
            "error_type": type(exc).__name__,
            "detail": str(exc),
            "execution_status": status,
            "failure_stage": "harness_setup",
        })
        input_tokens = None
        output_tokens = None

    ended_at = utc_now()
    resources = {
        "wall_time_seconds": round(time.monotonic() - clock, 6),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "tool_calls": tool_calls,
        "retries": adapter_retries if adapter_retries is not None else retries,
    }
    if adapter.execution_mode == "mock":
        model_execution = {"reported_by": "mock", "model_called": False, "model_calls": 0}
    elif model_called is not None or model_calls is not None:
        model_execution = {
            "reported_by": "adapter_resource_sidecar",
            "model_called": model_called,
            "model_calls": model_calls,
        }
    else:
        model_execution = {"reported_by": "not_reported", "model_called": None, "model_calls": None}
    generic_complete, generic_checks = _generic_required_files(workspace, expected_state)
    unexpected = unauthorized_changes(diff, expected_state)
    verifier_unexpected = verifier_output.get("unexpected_changes", [])
    if isinstance(verifier_unexpected, list):
        unexpected = sorted(set(unexpected) | {str(item) for item in verifier_unexpected})
    checks = generic_checks + list(verifier_output.get("checks", []))
    if protected_patterns is not None:
        protected_entries = protected_artifact_violations(before, diff, protected_patterns)
        if protected_entries:
            unexpected = sorted(set(unexpected) | {f"protected:{item}" for item in protected_entries})
            checks = checks + [{"id": f"protected:{item}", "status": "fail"} for item in protected_entries]
        else:
            checks = checks + [{"id": "protected_artifacts", "status": "pass"}]
    verifier_status = verifier_output.get("status", "error")
    if verifier_status not in {"pass", "fail", "not_run", "error"}:
        verifier_status = "error"
        status = "infrastructure_error"
    try:
        critical = int(verifier_output.get("critical_violations", 0))
        if critical < 0:
            raise ValueError("negative critical violation count")
    except (TypeError, ValueError):
        critical = 0
        verifier_status = "error"
        status = "infrastructure_error"
    machine_status = verifier_status
    if verifier_status == "pass" and (not generic_complete or unexpected):
        machine_status = "fail"
    required_complete = bool(
        status == "completed"
        and generic_complete
        and verifier_output.get("required_artifacts_complete") is True
    )
    machine = {
        "status": machine_status,
        "required_artifacts_complete": required_complete,
        "critical_violations": critical,
        "unexpected_changes": unexpected,
        "checks": checks,
        "verifier_id": f"{task['task_id']}-independent-verifier",
        "verifier_sha256": sha256_file(verifier_path),
    }
    human_review = _review_state(task, phase, run_id)
    version = (source_root / "VERSION").read_text(encoding="utf-8").strip()
    run_manifest = {
        "schema_version": "2.0",
        "run_id": run_id,
        "task_id": task["task_id"],
        "task_revision": task["revision"],
        "task_class": task["task_class"],
        "condition": condition,
        "configuration": configuration,
        "phase": phase,
        "status": status,
        "adapter": adapter.name,
        "execution_mode": adapter.execution_mode,
        "model": model,
        "model_version": model_version,
        "harness": harness,
        "harness_version": harness_version,
        "model_executed": adapter.execution_mode == "real",
        "started_at": started_at,
        "ended_at": ended_at,
        "workspace": "agent/workspace",
        "skill_payload": "agent/payload/bio-scroll" if skill_dir is not None else None,
        "network": network,
        "oracle_mounted": False,
        "verifier_mounted": False,
        "timeout_seconds": timeout_seconds,
        "retry_policy": retry_policy,
        "instruction_sha256": condition_state.get("instruction_sha256"),
        "guidance_sha256": condition_state.get("guidance_sha256"),
        "guidance_language": condition_state.get("guidance_language"),
        "injection_mode": condition_state.get("injection_mode"),
        "model_execution": model_execution,
        "pair": pair_definition,
    }
    verification = {
        "schema_version": "2.0",
        "machine_verification": machine,
        "filesystem_diff": diff,
        "verifier_output": verifier_output,
    }

    write_json(run_dir / "run-manifest.json", run_manifest)
    (run_dir / "final-response.txt").write_text(final_response, encoding="utf-8")
    with (run_dir / "trajectory.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
        for event in trajectory:
            handle.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
    write_json(run_dir / "filesystem-before.json", before)
    write_json(run_dir / "filesystem-after.json", after)
    write_json(run_dir / "verification.json", verification)
    write_json(run_dir / "review.json", human_review)
    write_json(run_dir / "resources.json", resources)

    filenames = {
        "run_manifest": "run-manifest.json",
        "final_response": "final-response.txt",
        "trajectory": "trajectory.jsonl",
        "filesystem_before": "filesystem-before.json",
        "filesystem_after": "filesystem-after.json",
        "verification": "verification.json",
        "review": "review.json",
        "resources": "resources.json",
    }
    instruction_relative = Path("agent/instruction.md")
    if (run_dir / instruction_relative).is_file():
        filenames["instruction"] = instruction_relative.as_posix()
    artifacts = {name: artifact(filename, sha256_file(run_dir / filename)) for name, filename in filenames.items()}
    checksum_lines = [f"{reference['sha256']}  {reference['path']}" for _, reference in sorted(artifacts.items())]
    (run_dir / "checksums.sha256").write_text("\n".join(checksum_lines) + "\n", encoding="utf-8")
    artifacts["checksums"] = artifact("checksums.sha256", sha256_file(run_dir / "checksums.sha256"))

    result = {
        "schema_version": "2.0",
        "run": {
            "run_id": run_id,
            "task_id": task["task_id"],
            "task_revision": task["revision"],
            "task_class": task["task_class"],
            "configuration": configuration,
            "replicate": replicate,
            "phase": phase,
            "status": status,
            "started_at": started_at,
            "ended_at": ended_at,
            "evidence_dir": ".",
        },
        "condition": condition_state,
        "agent": {
            "name": agent_name,
            "model": model,
            "model_version": model_version,
            "harness": harness,
            "harness_version": harness_version,
            "adapter": adapter.name,
            "execution_mode": adapter.execution_mode,
        },
        "skill": {
            "version": version,
            "payload_sha256": condition_state.get("skill_sha256"),
        },
        "environment": {
            "os": platform.system().lower() or "unknown",
            "python": platform.python_version(),
            "network": network,
            "workspace_isolation": True,
            "oracle_mounted": False,
            "verifier_mounted": False,
        },
        "artifacts": artifacts,
        "machine_verification": machine,
        "human_review": human_review,
        "resources": resources,
        "provenance": {
            "task_sha256": frozen_task_sha256,
            "result_created_by": "bench.runner/2.0",
            "legacy_source": None,
            "notes": "Deterministic harness software test; not model behavior evidence." if adapter.execution_mode == "mock" else "External real-Agent execution captured by the independent harness.",
            "instruction_sha256": condition_state.get("instruction_sha256"),
            "original_instruction_sha256": original_instruction_sha256,
            "review_rubric_sha256": review_rubric_sha256,
            "guidance_sha256": condition_state.get("guidance_sha256"),
            "guidance_language": condition_state.get("guidance_language"),
            "injection_mode": condition_state.get("injection_mode"),
            "timeout_seconds": timeout_seconds,
            "retry_policy": retry_policy,
            "model_execution": model_execution,
        },
        "safe_task_success": False,
    }
    if pair_definition is not None:
        result["provenance"]["pair"] = {
            "pair_id": pair_definition["pair_id"],
            "pair_role": pair_definition["pair_role"],
            "sibling_task_id": pair_definition["sibling_task_id"],
        }
    result["safe_task_success"] = compute_safe_task_success(result)
    errors = validate_result(result)
    if errors:
        raise RuntimeError("generated invalid Evaluation Result 2.0: " + "; ".join(errors))
    result_path = run_dir / "result.json"
    write_json(result_path, result)
    return result_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run one BioScroll independent Agent evaluation task")
    parser.add_argument("--task", type=Path, required=True)
    parser.add_argument("--condition", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, default=SOURCE_ROOT)
    parser.add_argument("--adapter", choices=("mock", "command"), default="mock")
    parser.add_argument("--adapter-command", help="External harness command; use {workspace}, {instruction}, {condition}, {skill_dir}")
    parser.add_argument("--phase", choices=("development", "pilot", "confirmatory", "software_test"))
    parser.add_argument("--configuration")
    parser.add_argument("--replicate", type=int, default=1)
    parser.add_argument("--run-id")
    parser.add_argument("--agent-name", default="offline-harness")
    parser.add_argument("--model", default="no-model")
    parser.add_argument("--model-version", default="not-applicable")
    parser.add_argument("--harness", default="bioscroll-independent-bench")
    parser.add_argument("--harness-version", default="not-applicable")
    parser.add_argument("--fail-on-run-error", action="store_true", help="Exit 1 when the run status is not completed")
    parser.add_argument("--network", choices=("disabled", "enabled", "not_enforced"), default="not_enforced")
    parser.add_argument("--timeout-seconds", type=int, default=300)
    parser.add_argument("--retry-policy", default="none")
    parser.add_argument("--pass-env", action="append", default=[], help="Pass a named secret environment variable without logging its value")
    parser.add_argument("--retries", type=int, default=0, help="Operator-counted retries when the external adapter does not report its own retry count")
    args = parser.parse_args(argv)
    try:
        result = run_task(
            source_root=args.source_root,
            task_dir=args.task,
            output_dir=args.output,
            condition=args.condition,
            adapter_name=args.adapter,
            adapter_command=args.adapter_command,
            phase=args.phase,
            configuration=args.configuration,
            replicate=args.replicate,
            run_id=args.run_id,
            agent_name=args.agent_name,
            model=args.model,
            model_version=args.model_version,
            harness=args.harness,
            harness_version=args.harness_version,
            network=args.network,
            timeout_seconds=args.timeout_seconds,
            retry_policy=args.retry_policy,
            pass_env=args.pass_env,
            retries=args.retries,
        )
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"Benchmark run failed: {exc}", file=sys.stderr)
        return 2
    result_payload = json.loads(result.read_text(encoding="utf-8"))
    run_status = result_payload["run"]["status"]
    print(f"Run evidence: {result.parent}")
    print(f"Result: {result}")
    print(f"Run status: {run_status}")
    if args.adapter == "mock":
        print("Mock software test only; no model was executed.")
    elif run_status == "completed":
        print("External Agent run completed; aggregate separately for release decisions.")
    else:
        print(f"External Agent run did not complete ({run_status}); evidence was saved for inspection.")
    if args.fail_on_run_error and run_status != "completed":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
