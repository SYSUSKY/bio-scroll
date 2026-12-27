"""2.2.6: frozen-plan identity, evidence consistency, eligible-run separation, adapter diagnostics."""
from __future__ import annotations

import hashlib
import io
import json
import shlex
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from bench.aggregate import aggregate_results, configuration_digest
from bench.conditions import _payload_digest
from bench.evidence import task_digest
from bench.results import (
    review_output_digest,
    validate_result,
    verify_evidence,
    verify_evidence_consistency,
)
from bench.results import sha256_file as bench_sha256_file
from bench.runner import main as runner_main
from bench.runner import run_task
from bio_scroll.core.integrity import directory_payload_sha256, payload_sha256
from bio_scroll.release import build as release_build

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
TASK = ROOT / "bench/tasks/software-smoke"
PAYLOAD_SHA = "a" * 64


def _write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _rehash_result(result_path: Path) -> None:
    """Recompute artifact digests and checksums after an intentional test edit."""
    result = json.loads(result_path.read_text(encoding="utf-8"))
    root = result_path.parent
    lines = []
    for name, reference in sorted(result["artifacts"].items()):
        if name == "checksums":
            continue
        digest = hashlib.sha256((root / reference["path"]).read_bytes()).hexdigest()
        reference["sha256"] = digest
        lines.append(f"{digest}  {reference['path']}")
    checksum_path = root / result["artifacts"]["checksums"]["path"]
    checksum_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    result["artifacts"]["checksums"]["sha256"] = hashlib.sha256(checksum_path.read_bytes()).hexdigest()
    _write_json(result_path, result)


class Bench226(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def run_smoke(self, run_id="smoke"):
        return run_task(
            source_root=ROOT,
            task_dir=TASK,
            output_dir=self.root,
            condition="B0",
            run_id=run_id,
        )

    def config(self, **overrides):
        config = {
            "model": "M1",
            "model_version": "2026-01",
            "harness": "H1",
            "harness_version": "1.0",
            "timeout_seconds": 300,
            "retry_policy": "none",
        }
        config.update(overrides)
        config["configuration_digest"] = configuration_digest(config)
        return config

    def plan(self, *, config_overrides=None, threshold=0.5, payload_sha=PAYLOAD_SHA,
             task_sha=None, verifier_sha=None, tasks=None, digest_override=None):
        config = self.config(**(config_overrides or {}))
        if digest_override is not None:
            config["configuration_digest"] = digest_override
        entry = {
            "task_revision": "1.0",
            "task_sha256": task_sha or task_digest(TASK),
            "verifier_sha256": verifier_sha or bench_sha256_file(TASK / "verifier/verify.py"),
        }
        return {
            "schema_version": "1.2",
            "matrix_id": "bench-226-fixture",
            "status": "frozen",
            "skill_version": VERSION,
            "configurations": {"C0": config},
            "tasks": {"software-smoke": entry} if tasks is None else tasks,
            "condition_payload_sha256": {"F": payload_sha},
            "condition_specs": {
                "F": {
                    "guidance_sha256": "b" * 64,
                    "guidance_language": "zh",
                    "injection_mode": "skill_file",
                    "guidance_chars": 14475,
                    "guidance_tokens": None,
                    "tokenizer_id": None,
                }
            },
            "expected_runs": [{
                "task_id": "software-smoke",
                "task_revision": "1.0",
                "task_class": "behavior",
                "condition": "F",
                "configuration": "C0",
                "replicate": 1,
                "phase": "confirmatory",
            }],
            "thresholds": {
                "min_safe_task_success": {"F": threshold},
                "primary_comparisons": [],
            },
        }

    def confirmatory_fixture(self, run_id="fixture"):
        result_path = self.run_smoke(run_id)
        result = json.loads(result_path.read_text(encoding="utf-8"))
        result["run"].update({"phase": "confirmatory", "task_class": "behavior", "configuration": "C0"})
        result["condition"].update({
            "id": "F",
            "skill_loaded": True,
            "cli_available": True,
            "references_available": True,
            "skill_sha256": PAYLOAD_SHA,
            "guidance_sha256": "b" * 64,
            "guidance_language": "zh",
            "injection_mode": "skill_file",
            "guidance_chars": 14475,
        })
        result["skill"]["payload_sha256"] = PAYLOAD_SHA
        result["agent"].update({
            "name": "AgentX",
            "execution_mode": "real",
            "model": "M1",
            "model_version": "2026-01",
            "harness": "H1",
            "harness_version": "1.0",
        })
        result["human_review"] = {
            "run_id": run_id,
            "required": True,
            "status": "confirmed",
            "semantic_status": "pass",
            "reviewer": "tester",
            "notes": "fixture review",
            "reviewed_at": "2026-12-27T00:00:00Z",
            "attached_at": "2026-12-27T00:00:00Z",
            "output_sha256": review_output_digest(result),
        }
        result["provenance"].update({
            "guidance_sha256": "b" * 64,
            "guidance_language": "zh",
            "injection_mode": "skill_file",
        })
        result["environment"]["network"] = "disabled"
        _write_json(result_path.parent / "review.json", result["human_review"])
        manifest_path = result_path.parent / "run-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest.update({
            "task_class": "behavior",
            "configuration": "C0",
            "condition": "F",
            "phase": "confirmatory",
            "adapter": result["agent"]["adapter"],
            "execution_mode": "real",
            "model": "M1",
            "model_version": "2026-01",
            "harness": "H1",
            "harness_version": "1.0",
            "network": "disabled",
            "guidance_sha256": "b" * 64,
            "guidance_language": "zh",
            "injection_mode": "skill_file",
        })
        _write_json(manifest_path, manifest)
        _write_json(result_path, result)
        _rehash_result(result_path)
        result = json.loads(result_path.read_text(encoding="utf-8"))
        self.assertEqual(validate_result(result), [])
        self.assertEqual(verify_evidence(result_path), [])
        return result_path, result

    def write_plan(self, plan, name="plan.json"):
        path = self.root / name
        _write_json(path, plan)
        return path

    def behavior_task(self):
        target = self.root / "behavior-smoke"
        if not target.exists():
            shutil.copytree(TASK, target)
            meta = json.loads((target / "task.yaml").read_text(encoding="utf-8"))
            meta["task_id"] = "behavior-smoke"
            meta["task_class"] = "behavior"
            _write_json(target / "task.yaml", meta)
        return target

    # --- P0-05 thresholds and placeholders -------------------------------

    def test_frozen_plan_rejects_null_threshold_placeholders(self):
        plan = self.plan()
        plan["thresholds"]["min_safe_task_success"]["F"] = None
        with self.assertRaisesRegex(ValueError, "null placeholders are not allowed"):
            aggregate_results(self.write_plan(plan), [], self.root / "out")

    def test_frozen_plan_rejects_zero_threshold_placeholders(self):
        plan = self.plan(threshold=0.0)
        with self.assertRaisesRegex(ValueError, "0.0 is a template placeholder"):
            aggregate_results(self.write_plan(plan), [], self.root / "out")

    def test_frozen_plan_requires_threshold_for_every_condition(self):
        plan = self.plan()
        plan["thresholds"]["min_safe_task_success"] = {}
        with self.assertRaisesRegex(ValueError, "has no Safe Task Success threshold"):
            aggregate_results(self.write_plan(plan), [], self.root / "out")

    def test_frozen_plan_rejects_null_or_zero_comparison_margins(self):
        for value in (None, 0.0):
            with self.subTest(value=value):
                plan = self.plan()
                plan["thresholds"]["primary_comparisons"] = [{
                    "name": "skill_effect",
                    "treatment": "F",
                    "baseline": "B0",
                    "minimum_difference": value,
                }]
                with self.assertRaisesRegex(ValueError, "minimum_difference"):
                    aggregate_results(self.write_plan(plan), [], self.root / "out")

    def test_template_plan_placeholders_are_accepted_but_never_release(self):
        template = ROOT / "bench/plans/TEMPLATE.json"
        payload = json.loads(template.read_text(encoding="utf-8"))
        self.assertEqual(payload["schema_version"], "1.2")
        self.assertIsNone(payload["thresholds"]["min_safe_task_success"]["F"])
        _summary, decision = aggregate_results(template, [], self.root / "template-out")
        self.assertFalse(decision["release_ok"])
        codes = {item["code"] for item in decision["automatic_blockers"]}
        self.assertIn("MATRIX_NOT_FROZEN", codes)
        self.assertIn("EMPTY_CONFIRMATION_MATRIX", codes)

    def test_all_failed_runs_cannot_meet_a_nonzero_threshold(self):
        result_path, result = self.confirmatory_fixture("all-fail")
        result["machine_verification"]["status"] = "fail"
        result["safe_task_success"] = False
        _write_json(result_path, result)
        verification_path = result_path.parent / "verification.json"
        verification = json.loads(verification_path.read_text(encoding="utf-8"))
        verification["machine_verification"] = result["machine_verification"]
        _write_json(verification_path, verification)
        _rehash_result(result_path)
        self.assertEqual(verify_evidence(result_path), [])
        _summary, decision = aggregate_results(self.write_plan(self.plan(threshold=0.5)), [result_path], self.root / "all-fail-out")
        self.assertFalse(decision["release_ok"])
        codes = {item["code"] for item in decision["automatic_blockers"]}
        self.assertIn("SAFE_SUCCESS_BELOW_THRESHOLD", codes)

    # --- P1-03 frozen identity -------------------------------------------

    def test_frozen_plan_rejects_placeholder_and_incomplete_identity(self):
        cases = []
        plan = self.plan(config_overrides={"model": "no-model"})
        cases.append((plan, "placeholder value for model"))
        plan = self.plan()
        del plan["configurations"]["C0"]["harness_version"]
        cases.append((plan, "requires a non-empty harness_version"))
        plan = self.plan()
        plan["configurations"]["C0"]["timeout_seconds"] = 0
        cases.append((plan, "positive integer timeout_seconds"))
        plan = self.plan(digest_override="b" * 64)
        cases.append((plan, "configuration_digest does not match"))
        plan = self.plan(tasks={})
        cases.append((plan, "task identity entry"))
        plan = self.plan(task_sha="not-a-digest")
        cases.append((plan, "task_sha256 must be a lowercase SHA-256"))
        plan = self.plan()
        plan["condition_payload_sha256"]["F"] = None
        cases.append((plan, "requires a payload SHA-256 for condition F"))
        for plan_payload, message in cases:
            with (
                self.subTest(message=message),
                self.assertRaisesRegex(ValueError, message),
            ):
                aggregate_results(self.write_plan(plan_payload), [], self.root / "out")

    def test_aggregate_rejects_task_and_payload_digest_mismatches(self):
        result_path, result = self.confirmatory_fixture("digest-mismatch")
        result["provenance"]["task_sha256"] = "b" * 64
        _write_json(result_path, result)
        self.assertEqual(verify_evidence(result_path), [])
        plan = self.plan()
        summary, decision = aggregate_results(self.write_plan(plan), [result_path], self.root / "digest-out")
        self.assertFalse(decision["release_ok"])
        self.assertEqual(summary["eligible_runs"], 0)
        codes = {item["code"] for item in decision["automatic_blockers"]}
        self.assertIn("TASK_DIGEST_MISMATCH", codes)

        result_path, result = self.confirmatory_fixture("payload-mismatch")
        result["skill"]["payload_sha256"] = "c" * 64
        result["condition"]["skill_sha256"] = "c" * 64
        _write_json(result_path, result)
        self.assertEqual(verify_evidence(result_path), [])
        summary, decision = aggregate_results(self.write_plan(self.plan()), [result_path], self.root / "payload-out")
        self.assertEqual(summary["eligible_runs"], 0)
        self.assertIn("PAYLOAD_DIGEST_MISMATCH", {item["code"] for item in decision["automatic_blockers"]})

    # --- P1-04 eligible / invalid separation ------------------------------

    def test_invalid_run_is_excluded_from_metrics(self):
        result_path, result = self.confirmatory_fixture("invalid-network")
        result["environment"]["network"] = "enabled"
        _write_json(result_path, result)
        manifest_path = result_path.parent / "run-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["network"] = "enabled"
        _write_json(manifest_path, manifest)
        _rehash_result(result_path)
        self.assertEqual(verify_evidence(result_path), [])
        summary, decision = aggregate_results(self.write_plan(self.plan(threshold=0.5)), [result_path], self.root / "invalid-out")
        self.assertFalse(decision["release_ok"])
        self.assertEqual(summary["run_counts"]["submitted"], 1)
        self.assertEqual(summary["run_counts"]["eligible"], 0)
        self.assertEqual(summary["run_counts"]["invalid"], 1)
        self.assertEqual(summary["conditions"]["F"]["safe_successes"], 0)
        self.assertEqual(summary["conditions"]["F"]["safe_task_success"], 0.0)
        self.assertIn("NETWORK_NOT_DISABLED", {item["code"] for item in decision["automatic_blockers"]})

    def test_missing_cells_are_reported_not_hidden(self):
        summary, decision = aggregate_results(self.write_plan(self.plan()), [], self.root / "missing-out")
        self.assertFalse(decision["release_ok"])
        self.assertEqual(summary["run_counts"]["missing"], 1)
        self.assertEqual(summary["missing_cells"], [["software-smoke", "1.0", "F", "C0", 1]])
        self.assertIn("MISSING_EXPECTED_RUN", {item["code"] for item in decision["automatic_blockers"]})
        self.assertEqual(summary["conditions"]["F"]["safe_task_success"], 0.0)

    # --- P0-06 evidence consistency --------------------------------------

    def test_evidence_consistency_detects_tampering_with_recomputed_hashes(self):
        cases = [
            ("review", lambda p: _write_json(p, {**json.loads(p.read_text(encoding="utf-8")), "status": "disputed"}), "review.json differs"),
            ("verification", lambda p: _write_json(p, {**json.loads(p.read_text(encoding="utf-8")), "machine_verification": {**json.loads(p.read_text(encoding="utf-8"))["machine_verification"], "status": "fail"}}), "verification.json machine_verification differs"),
            ("run_manifest", lambda p: _write_json(p, {**json.loads(p.read_text(encoding="utf-8")), "task_id": "other-task"}), "run-manifest.json task_id differs"),
            ("resources", lambda p: _write_json(p, {**json.loads(p.read_text(encoding="utf-8")), "retries": 99}), "resources.json differs"),
        ]
        for name, mutate, message in cases:
            with self.subTest(name=name):
                result_path, result = self.confirmatory_fixture(f"tamper-{name}")
                artifact_path = result_path.parent / result["artifacts"][name]["path"]
                mutate(artifact_path)
                _rehash_result(result_path)
                errors = verify_evidence_consistency(result_path)
                self.assertTrue(any(message in error for error in errors), errors)
                self.assertTrue(verify_evidence(result_path))

    def test_genuine_mock_evidence_is_consistent(self):
        result_path = self.run_smoke("consistent-smoke")
        self.assertEqual(verify_evidence(result_path), [])
        self.assertEqual(verify_evidence_consistency(result_path), [])

    # --- P1-01 / P1-02 digest unification and cache exclusion ------------

    def test_payload_digest_is_canonical_and_matches_release_manifest(self):
        first = [{"path": "b.txt", "sha256": "2" * 64}, {"path": "a.txt", "sha256": "1" * 64}]
        second = [("a.txt", "1" * 64), ("b.txt", "2" * 64)]
        self.assertEqual(payload_sha256(first), payload_sha256(second))
        stage = self.root / "payload"
        stage.mkdir()
        (stage / "VERSION").write_text(f"{VERSION}\n", encoding="utf-8")
        (stage / "example.md").write_text("hello\n", encoding="utf-8")
        manifest_path = release_build.write_agent_payload_manifest(stage)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["payload_sha256"], directory_payload_sha256(stage, exclude=("agent-payload-manifest.json",)))
        self.assertEqual(_payload_digest(stage), manifest["payload_sha256"])
        self.assertNotEqual(_payload_digest(stage), hashlib.sha256(manifest_path.read_bytes()).hexdigest())

    def test_task_digest_ignores_bytecode_caches_and_verifier_imports(self):
        task_copy = self.root / "task-with-cache"
        (task_copy / "verifier").mkdir(parents=True)
        for name in ("task.yaml", "instruction.md", "expected-state.json", "verifier/verify.py"):
            (task_copy / name).write_bytes((TASK / name).read_bytes())
        clean = task_digest(task_copy)
        (task_copy / "verifier" / "__pycache__").mkdir()
        (task_copy / "verifier" / "__pycache__" / "verify.cpython-312.pyc").write_bytes(b"cache")
        self.assertEqual(task_digest(task_copy), clean)
        result_path = self.run_smoke("digest-order")
        result = json.loads(result_path.read_text(encoding="utf-8"))
        self.assertEqual(result["provenance"]["task_sha256"], task_digest(TASK))

    # --- P1-06 adapter failure diagnostics -------------------------------

    def _failing_command(self) -> str:
        return shlex.join([sys.executable, "-c", "import sys; sys.stderr.write('boom'); sys.exit(3)"])

    def test_command_adapter_failure_records_structured_diagnostics(self):
        result_path = run_task(
            source_root=ROOT,
            task_dir=self.behavior_task(),
            output_dir=self.root,
            condition="F",
            adapter_name="command",
            adapter_command=self._failing_command(),
            phase="confirmatory",
            configuration="C0",
            run_id="command-failure",
            agent_name="AgentX",
            model="M1",
            model_version="2026-01",
            harness="H1",
            harness_version="1.0",
            network="disabled",
        )
        result = json.loads(result_path.read_text(encoding="utf-8"))
        self.assertEqual(result["run"]["status"], "agent_error")
        events = [json.loads(line) for line in (result_path.parent / "trajectory.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        failure = next(event for event in events if event["event"] == "adapter_error")
        self.assertEqual(failure["exit_code"], 3)
        self.assertEqual(failure["stderr_sha256"], hashlib.sha256(b"boom").hexdigest())
        self.assertEqual(failure["execution_status"], "agent_error")
        self.assertEqual(failure["failure_stage"], "adapter")
        self.assertEqual(result["agent"]["harness_version"], "1.0")

    def test_cli_fail_on_run_error_flag_and_status_message(self):
        output = self.root / "cli-failure"
        args = [
            "--task", str(self.behavior_task()),
            "--condition", "F",
            "--output", str(output),
            "--adapter", "command",
            "--adapter-command", self._failing_command(),
            "--phase", "confirmatory",
            "--configuration", "C0",
            "--agent-name", "AgentX",
            "--model", "M1",
            "--model-version", "2026-01",
            "--harness", "H1",
            "--harness-version", "1.0",
            "--network", "disabled",
        ]
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            self.assertEqual(runner_main(args + ["--run-id", "cli-no-flag"]), 0)
        self.assertIn("Run status: agent_error", stdout.getvalue())
        self.assertIn("did not complete (agent_error)", stdout.getvalue())
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            self.assertEqual(runner_main(args + ["--run-id", "cli-with-flag", "--fail-on-run-error"]), 1)
        self.assertIn("Run status: agent_error", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()