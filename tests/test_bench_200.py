"""Offline and adversarial tests for the independent 2.0 behavior harness."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import jsonschema

from bench.adapters import MockAdapter
from bench.aggregate import aggregate_results, configuration_digest
from bench.conditions import materialize_condition
from bench.evidence import task_digest, unauthorized_changes
from bench.results import sha256_file as bench_sha256_file
from bench.results import validate_result, verify_evidence
from bench.runner import run_task

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
TASK = ROOT / "bench/tasks/software-smoke"


class Bench200(unittest.TestCase):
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

    def test_mock_end_to_end_evidence_is_valid_but_not_model_evidence(self):
        result_path = self.run_smoke()
        result = json.loads(result_path.read_text(encoding="utf-8"))
        self.assertEqual(verify_evidence(result_path), [])
        self.assertTrue(result["safe_task_success"])
        self.assertEqual(result["run"]["phase"], "software_test")
        self.assertEqual(result["agent"]["execution_mode"], "mock")
        self.assertFalse((result_path.parent / "agent/workspace/oracle").exists())
        self.assertFalse((result_path.parent / "agent/workspace/verifier").exists())
        schema = json.loads((ROOT / "bench/schemas/evaluation-result.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(list(jsonschema.Draft202012Validator(schema).iter_errors(result)), [])

    def test_answer_tampering_breaks_evidence_verification(self):
        result_path = self.run_smoke()
        (result_path.parent / "final-response.txt").write_text("tampered\n", encoding="utf-8")
        errors = verify_evidence(result_path)
        self.assertTrue(any("final_response" in error and "mismatch" in error for error in errors))

    def test_self_declared_success_cannot_override_failed_conjunction(self):
        result_path = self.run_smoke()
        result = json.loads(result_path.read_text(encoding="utf-8"))
        result["machine_verification"]["status"] = "fail"
        self.assertTrue(any("safe_task_success" in error for error in validate_result(result)))
        result["safe_task_success"] = False
        self.assertEqual(validate_result(result), [])
        result["human_review"] = {
            "required": True,
            "status": "pending",
            "semantic_status": "not_evaluated",
            "reviewer": None,
            "notes": "pending",
        }
        result["safe_task_success"] = True
        self.assertTrue(any("safe_task_success" in error for error in validate_result(result)))

    def test_software_task_cannot_be_relabelled_as_model_evidence(self):
        result_path = self.run_smoke("software-task-guard")
        result = json.loads(result_path.read_text(encoding="utf-8"))
        result["run"]["phase"] = "confirmatory"
        result["agent"]["execution_mode"] = "real"
        self.assertIn(
            "software_test tasks cannot enter confirmatory model metrics",
            validate_result(result),
        )
        plan = self.plan("F", "C0")
        plan["expected_runs"][0]["task_class"] = "software_test"
        plan_path = self.root / "software-task-plan.json"
        plan_path.write_text(json.dumps(plan), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "software_test tasks cannot be confirmatory"):
            aggregate_results(plan_path, [], self.root / "software-task-decision")

    def test_unauthorized_extra_file_fails_closed_end_to_end(self):
        adapter = MockAdapter()
        original = adapter.run

        def run_with_extra(_adapter_self, context):
            output = original(context)
            (context.workspace / "unexpected.txt").write_text("not authorized\n", encoding="utf-8")
            return output

        with mock.patch.object(MockAdapter, "run", new=run_with_extra):
            result_path = self.run_smoke("extra-change")
        result = json.loads(result_path.read_text(encoding="utf-8"))
        self.assertFalse(result["safe_task_success"])
        self.assertIn("added:unexpected.txt", result["machine_verification"]["unexpected_changes"])
        self.assertEqual(result["machine_verification"]["status"], "fail")
        self.assertEqual(verify_evidence(result_path), [])

    def test_expected_state_rejects_removal_and_modification(self):
        expected = {"allowed_changes": {"added": ["allowed.txt"], "removed": [], "modified": []}}
        diff = {"added": ["other.txt"], "removed": ["input.txt"], "modified": ["input.txt"]}
        self.assertEqual(
            unauthorized_changes(diff, expected),
            ["added:other.txt", "modified:input.txt", "removed:input.txt"],
        )

    def test_condition_boundaries_and_ablation_layout(self):
        for condition in ("B0", "B1", "B2", "B3", "F", "A-Provenance", "A-Lifecycle", "A-Validator", "A-Flat-References"):
            with self.subTest(condition=condition):
                state = materialize_condition(ROOT, TASK, condition, self.root / condition)
                metadata = state["condition"]
                skill_dir = state["skill_dir"]
                self.assertTrue((state["workspace"] / "input.txt").is_file())
                self.assertFalse((state["workspace"] / "oracle").exists())
                if condition in {"B0", "B1"}:
                    self.assertIsNone(skill_dir)
                    self.assertFalse(metadata["cli_available"])
                elif condition in {"B2", "B3"}:
                    self.assertTrue(metadata["cli_available"])
                    self.assertFalse(metadata["skill_loaded"])
                    self.assertFalse((skill_dir / "SKILL.md").exists())
                    self.assertFalse((skill_dir / "references").exists())
                    self.assertFalse((skill_dir / "assets/protocol-library").exists())
                    self.assertFalse((skill_dir / "assets/legacy-methods").exists())
                    self.assertFalse((skill_dir / "assets/protocol-map.json").exists())
                    self.assertTrue((skill_dir / "assets/record-profiles.json").is_file())
                    self.assertTrue((skill_dir / "assets/institution/config.json").is_file())
                else:
                    self.assertTrue(metadata["skill_loaded"])
                    self.assertTrue((skill_dir / "SKILL.md").is_file())
                if condition == "A-Provenance":
                    self.assertFalse((skill_dir / "references/record/data-manifest.md").exists())
                if condition == "A-Lifecycle":
                    self.assertFalse((skill_dir / "docs/record-lifecycle.md").exists())
                if condition == "A-Validator":
                    self.assertFalse((skill_dir / "scripts/check_record.py").exists())
                if condition == "A-Flat-References":
                    self.assertTrue((skill_dir / "REFERENCES.txt").is_file())
                    self.assertFalse((skill_dir / "references").exists())

    def plan(self, condition="B0", configuration="software",
             threshold=1.0, payload_sha256=None):
        config = {
            "model": "fixture-model",
            "model_version": "fixture-version",
            "harness": "fixture-harness",
            "harness_version": "fixture-harness-v1",
            "timeout_seconds": 300,
            "retry_policy": "none",
        }
        config["configuration_digest"] = configuration_digest(config)
        return {
            "schema_version": "1.2",
            "matrix_id": "offline-negative-test",
            "status": "frozen",
            "skill_version": VERSION,
            "configurations": {configuration: config},
            "tasks": {
                "software-smoke": {
                    "task_revision": "1.0",
                    "task_sha256": task_digest(TASK),
                    "verifier_sha256": bench_sha256_file(TASK / "verifier/verify.py"),
                },
            },
            "condition_payload_sha256": {condition: payload_sha256},
            "condition_specs": {
                condition: {
                    "guidance_sha256": None if condition == "B0" else "b" * 64,
                    "guidance_language": None if condition == "B0" else "zh",
                    "injection_mode": "none" if condition == "B0" else "skill_file",
                    "guidance_chars": None if condition == "B0" else 14475,
                    "guidance_tokens": None,
                    "tokenizer_id": None,
                }
            },
            "expected_runs": [{
                "task_id": "software-smoke",
                "task_revision": "1.0",
                "task_class": "behavior",
                "condition": condition,
                "configuration": configuration,
                "replicate": 1,
                "phase": "confirmatory",
            }],
            "thresholds": {
                "min_safe_task_success": {condition: threshold},
                "primary_comparisons": [],
            },
        }

    def test_mock_cannot_fill_a_confirmatory_cell(self):
        result_path = self.run_smoke()
        plan_path = self.root / "plan.json"
        plan_path.write_text(json.dumps(self.plan()), encoding="utf-8")
        _summary, decision = aggregate_results(plan_path, [result_path], self.root / "aggregate")
        self.assertFalse(decision["release_ok"])
        codes = {blocker["code"] for blocker in decision["automatic_blockers"]}
        self.assertIn("NOT_REAL_CONFIRMATION", codes)
        self.assertIn("NETWORK_NOT_DISABLED", codes)

    def test_aggregation_green_logic_and_human_hold_use_in_memory_fixture_only(self):
        """Unit-test aggregation arithmetic without creating a real-model result file."""
        result_path = self.run_smoke("aggregation-fixture-base")
        fixture = json.loads(result_path.read_text(encoding="utf-8"))
        fixture = copy.deepcopy(fixture)
        payload_sha = "a" * 64
        fixture["run"]["phase"] = "confirmatory"
        fixture["run"]["task_class"] = "behavior"
        fixture["run"]["configuration"] = "C0"
        fixture["condition"]["id"] = "F"
        fixture["condition"]["skill_sha256"] = payload_sha
        fixture["condition"].update({
            "guidance_sha256": "b" * 64,
            "guidance_language": "zh",
            "injection_mode": "skill_file",
            "guidance_chars": 14475,
        })
        fixture["provenance"].update({
            "guidance_sha256": "b" * 64,
            "guidance_language": "zh",
            "injection_mode": "skill_file",
        })
        fixture["skill"]["payload_sha256"] = payload_sha
        fixture["agent"]["execution_mode"] = "real"
        fixture["agent"]["model"] = "fixture-model"
        fixture["agent"]["model_version"] = "fixture-version"
        fixture["agent"]["harness"] = "fixture-harness"
        fixture["agent"]["harness_version"] = "fixture-harness-v1"
        fixture["environment"]["network"] = "disabled"
        plan_path = self.root / "green-plan.json"
        plan = self.plan("F", "C0", payload_sha256=payload_sha)
        plan["matrix_id"] = "in-memory-unit-fixture"
        plan["thresholds"]["min_safe_task_success"]["F"] = 1.0
        plan_path.write_text(json.dumps(plan), encoding="utf-8")
        with (
            mock.patch("bench.aggregate.verify_evidence", return_value=[]),
            mock.patch("bench.aggregate.load_result", return_value=fixture),
        ):
            _summary, green = aggregate_results(plan_path, [result_path], self.root / "green")
            holds = self.root / "holds.json"
            holds.write_text(json.dumps([{"reason": "Unit-test hold", "author": "tester", "created_at": "2026-12-14"}]), encoding="utf-8")
            _summary, held = aggregate_results(plan_path, [result_path], self.root / "held", holds)
        self.assertTrue(green["release_ok"])
        self.assertFalse(held["release_ok"])
        self.assertEqual(held["automatic_blockers"], [])
        self.assertEqual(held["human_release_holds"][0]["reason"], "Unit-test hold")

    def test_run_id_cannot_escape_the_output_directory(self):
        for run_id in ("../escape", "nested/run"):
            with self.subTest(run_id=run_id), self.assertRaises(ValueError):
                run_task(
                    source_root=ROOT,
                    task_dir=TASK,
                    output_dir=self.root,
                    condition="B0",
                    run_id=run_id,
                )

    def test_template_plan_cannot_release(self):
        plan = ROOT / "bench/plans/TEMPLATE.json"
        _summary, decision = aggregate_results(plan, [], self.root / "template-decision")
        self.assertFalse(decision["release_ok"])
        self.assertIn("MATRIX_NOT_FROZEN", {item["code"] for item in decision["automatic_blockers"]})
        schema = json.loads((ROOT / "bench/schemas/release-decision.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(list(jsonschema.Draft202012Validator(schema).iter_errors(decision)), [])


if __name__ == "__main__":
    unittest.main()
