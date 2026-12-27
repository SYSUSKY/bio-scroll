"""2.3.1 regression tests: review eligibility, guidance identity, review binding, resource stats."""

from __future__ import annotations

import copy
import hashlib
import json
import shlex
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import jsonschema

from bench import conditions
from bench.aggregate import aggregate_results, configuration_digest
from bench.conditions import materialize_condition
from bench.evidence import write_json
from bench.results import filesystem_snapshot_sha256, sha256_file, verify_evidence
from bench.review import attach_review, prepare_review_packet
from bench.runner import run_task

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
TASK = ROOT / "bench/tasks/software-smoke"
F_GUIDANCE = "b" * 64
B3_GUIDANCE = "d" * 64
PAYLOAD = "e" * 64
CONFIG = {
    "model": "M1",
    "model_version": "2026-01",
    "harness": "H1",
    "harness_version": "1.0",
    "timeout_seconds": 300,
    "retry_policy": "none",
}


def _spec(condition: str) -> dict[str, object]:
    if condition == "F":
        return {
            "guidance_sha256": F_GUIDANCE,
            "guidance_language": "zh",
            "injection_mode": "skill_file",
            "guidance_chars": 14475,
            "guidance_tokens": None,
            "tokenizer_id": None,
        }
    if condition == "B3":
        return {
            "guidance_sha256": B3_GUIDANCE,
            "guidance_language": "en",
            "injection_mode": "instruction_prefix",
            "guidance_chars": 8807,
            "guidance_tokens": None,
            "tokenizer_id": None,
        }
    if condition == "B0":
        return {
            "guidance_sha256": None,
            "guidance_language": None,
            "injection_mode": "none",
            "guidance_chars": None,
            "guidance_tokens": None,
            "tokenizer_id": None,
        }
    raise ValueError(condition)


class Bench231(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    # --- P0-01 human review eligibility --------------------------------

    def _fixture_result(self, task_id: str, condition: str, semantic_status: str = "pass") -> dict:
        spec = _spec(condition)
        status = "confirmed"
        review = {
            "run_id": f"{task_id}-{condition}",
            "required": True,
            "status": status,
            "semantic_status": semantic_status,
            "reviewer": "tester",
            "notes": "fixture",
            "reviewed_at": "2026-12-27T00:00:00Z",
            "attached_at": "2026-12-27T00:00:00Z",
            "output_sha256": "0" * 64,
        }
        return {
            "schema_version": "2.0",
            "run": {
                "run_id": f"{task_id}-{condition}",
                "task_id": task_id,
                "task_revision": "1.0",
                "task_class": "behavior",
                "configuration": "C0",
                "replicate": 1,
                "phase": "confirmatory",
                "status": "completed",
                "started_at": "2026-12-27T00:00:00Z",
                "ended_at": "2026-12-27T00:00:01Z",
                "evidence_dir": ".",
            },
            "condition": {
                "id": condition,
                "skill_loaded": condition == "F",
                "cli_available": True,
                "references_available": condition == "F",
                "skill_sha256": PAYLOAD,
                "guidance_sha256": spec["guidance_sha256"],
                "guidance_language": spec["guidance_language"],
                "injection_mode": spec["injection_mode"],
                "guidance_chars": spec["guidance_chars"],
                "instruction_sha256": "1" * 64,
            },
            "agent": {
                "name": "AgentX",
                "model": "M1",
                "model_version": "2026-01",
                "harness": "H1",
                "harness_version": "1.0",
                "adapter": "external-command-v1",
                "execution_mode": "real",
            },
            "skill": {"version": VERSION, "payload_sha256": PAYLOAD},
            "environment": {
                "os": "linux",
                "python": "3.12",
                "network": "disabled",
                "workspace_isolation": True,
                "oracle_mounted": False,
                "verifier_mounted": False,
            },
            "machine_verification": {
                "status": "pass",
                "required_artifacts_complete": True,
                "critical_violations": 0,
                "unexpected_changes": [],
                "checks": [],
                "verifier_id": f"{task_id}-verifier",
                "verifier_sha256": "c" * 64,
            },
            "human_review": review,
            "resources": {
                "wall_time_seconds": 1.0,
                "input_tokens": None,
                "output_tokens": None,
                "tool_calls": None,
                "retries": 0,
            },
            "provenance": {
                "task_sha256": ("a" if task_id == "task-1" else "b") * 64,
                "result_created_by": "fixture",
                "legacy_source": None,
                "notes": "fixture",
                "guidance_sha256": spec["guidance_sha256"],
                "guidance_language": spec["guidance_language"],
                "injection_mode": spec["injection_mode"],
                "timeout_seconds": 300,
                "retry_policy": "none",
            },
            "safe_task_success": semantic_status == "pass",
        }

    def _pair_plan(self) -> dict:
        config = dict(CONFIG)
        config["configuration_digest"] = configuration_digest(config)
        expected = []
        for task_id in ("task-1", "task-2"):
            for condition in ("F", "B3"):
                expected.append({
                    "task_id": task_id,
                    "task_revision": "1.0",
                    "task_class": "behavior",
                    "condition": condition,
                    "configuration": "C0",
                    "replicate": 1,
                    "phase": "confirmatory",
                })
        return {
            "schema_version": "1.2",
            "matrix_id": "review-eligibility-fixture",
            "status": "frozen",
            "skill_version": VERSION,
            "configurations": {"C0": config},
            "tasks": {
                "task-1": {"task_revision": "1.0", "task_sha256": "a" * 64, "verifier_sha256": "c" * 64},
                "task-2": {"task_revision": "1.0", "task_sha256": "b" * 64, "verifier_sha256": "c" * 64},
            },
            "condition_payload_sha256": {"F": PAYLOAD, "B3": PAYLOAD},
            "condition_specs": {"F": _spec("F"), "B3": _spec("B3")},
            "expected_runs": expected,
            "thresholds": {
                "min_safe_task_success": {"F": 1.0, "B3": 0.5},
                "primary_comparisons": [{
                    "name": "F_vs_B3",
                    "treatment": "F",
                    "baseline": "B3",
                    "minimum_difference": 0.4,
                }],
            },
        }

    def test_confirmed_semantic_fail_is_eligible_and_counts_as_failure(self):
        results = [
            self._fixture_result("task-1", "F", "pass"),
            self._fixture_result("task-1", "B3", "pass"),
            self._fixture_result("task-2", "F", "pass"),
            self._fixture_result("task-2", "B3", "fail"),
        ]
        paths = {self.root / f"{item['run']['run_id']}.json": item for item in results}
        for path, item in paths.items():
            write_json(path, item)
        plan_path = self.root / "plan.json"
        write_json(plan_path, self._pair_plan())
        with (
            mock.patch("bench.aggregate.verify_evidence", return_value=[]),
            mock.patch("bench.aggregate.load_result", side_effect=lambda p, paths=paths: copy.deepcopy(paths[p])),
        ):
            summary, decision = aggregate_results(plan_path, list(paths), self.root / "out")
        self.assertEqual(summary["run_counts"]["eligible"], 4)
        self.assertEqual(summary["run_counts"]["invalid"], 0)
        self.assertEqual(summary["conditions"]["F"]["safe_task_success"], 1.0)
        self.assertEqual(summary["conditions"]["B3"]["safe_task_success"], 0.5)
        comparison = summary["primary_comparisons"][0]
        self.assertEqual(comparison["paired_runs"], 2)
        self.assertAlmostEqual(comparison["observed_difference"], 0.5)
        self.assertTrue(decision["release_ok"], decision["automatic_blockers"])

    def test_unresolved_or_disputed_review_blocks_completeness(self):
        for status, semantic, code in (
            ("pending", "not_evaluated", "HUMAN_REVIEW_UNRESOLVED"),
            ("disputed", "not_evaluated", "HUMAN_REVIEW_DISPUTED"),
        ):
            with self.subTest(status=status):
                results = [
                    self._fixture_result("task-1", "F", "pass"),
                    self._fixture_result("task-1", "B3", "pass"),
                    self._fixture_result("task-2", "F", "pass"),
                    self._fixture_result("task-2", "B3", "pass"),
                ]
                target = results[3]["human_review"]
                target.update({"status": status, "semantic_status": semantic, "reviewer": None, "reviewed_at": None, "attached_at": None, "output_sha256": None})
                paths = {self.root / f"{status}-{item['run']['run_id']}.json": item for item in results}
                for path, item in paths.items():
                    write_json(path, item)
                plan_path = self.root / f"plan-{status}.json"
                write_json(plan_path, self._pair_plan())
                with (
                    mock.patch("bench.aggregate.verify_evidence", return_value=[]),
                    mock.patch("bench.aggregate.load_result", side_effect=lambda p, paths=paths: copy.deepcopy(paths[p])),
                ):
                    summary, decision = aggregate_results(plan_path, list(paths), self.root / f"out-{status}")
                self.assertEqual(summary["run_counts"]["eligible"], 3)
                self.assertEqual(summary["run_counts"]["invalid"], 1)
                self.assertEqual(summary["status"], "not_evaluated")
                self.assertIn(code, {item["code"] for item in decision["automatic_blockers"]})
                self.assertIn("INCOMPLETE_PAIRED_COMPARISON", {item["code"] for item in decision["automatic_blockers"]})

    def test_guidance_timeout_and_retry_mismatches_are_rejected(self):
        cases = []
        result = self._fixture_result("task-1", "F", "pass")
        result["provenance"]["guidance_sha256"] = "f" * 64
        cases.append((result, "GUIDANCE_MISMATCH"))
        result = self._fixture_result("task-1", "F", "pass")
        result["provenance"]["timeout_seconds"] = 301
        cases.append((result, "CONFIGURATION_MISMATCH"))
        result = self._fixture_result("task-1", "F", "pass")
        result["provenance"]["retry_policy"] = "manual"
        cases.append((result, "CONFIGURATION_MISMATCH"))
        result = self._fixture_result("task-1", "F", "pass")
        result["resources"]["retries"] = 1
        cases.append((result, "CONFIGURATION_MISMATCH"))
        for result, code in cases:
            with self.subTest(code=code):
                plan = self._pair_plan()
                plan["expected_runs"] = [plan["expected_runs"][0]]
                plan["thresholds"]["min_safe_task_success"] = {"F": 0.5}
                plan["thresholds"]["primary_comparisons"] = []
                plan_path = self.root / f"plan-{code}-{len(list(self.root.glob('plan-*.json')))}.json"
                write_json(plan_path, plan)
                result_path = self.root / f"result-{code}-{len(list(self.root.glob('result-*.json')))}.json"
                write_json(result_path, result)
                with (
                    mock.patch("bench.aggregate.verify_evidence", return_value=[]),
                    mock.patch("bench.aggregate.load_result", return_value=copy.deepcopy(result)),
                ):
                    summary, decision = aggregate_results(plan_path, [result_path], self.root / f"out-{code}-{len(list(self.root.glob('out-*')))}")
                self.assertEqual(summary["eligible_runs"], 0)
                self.assertIn(code, {item["code"] for item in decision["automatic_blockers"]})

    # --- P0-02 / P0-03 condition identity -------------------------------

    def test_condition_guidance_identity_changes_with_prompt_content(self):
        original = conditions.GENERIC_GUIDANCE_PATH
        temp_guidance = self.root / "generic-reliability.md"
        temp_guidance.write_text(original.read_text(encoding="utf-8") + "\nExtra line.\n", encoding="utf-8")
        baseline = materialize_condition(ROOT, TASK, "B3", self.root / "b3-a")
        with mock.patch.object(conditions, "GENERIC_GUIDANCE_PATH", temp_guidance):
            changed = materialize_condition(ROOT, TASK, "B3", self.root / "b3-b")
        self.assertNotEqual(baseline["condition"]["guidance_sha256"], changed["condition"]["guidance_sha256"])
        self.assertEqual(baseline["condition"]["skill_sha256"], changed["condition"]["skill_sha256"])
        self.assertEqual(baseline["condition"]["guidance_language"], "en")
        self.assertEqual(baseline["condition"]["injection_mode"], "instruction_prefix")
        expected_b3_guidance = (conditions.B2_PROMPT + "\n" + conditions.generic_reliability_guidance()).strip()
        self.assertEqual(baseline["condition"]["guidance_chars"], len(expected_b3_guidance))
        self.assertEqual(
            baseline["condition"]["guidance_sha256"],
            hashlib.sha256(expected_b3_guidance.encode("utf-8")).hexdigest(),
        )
        self.assertEqual(
            baseline["condition"]["instruction_sha256"],
            sha256_file(baseline["instruction_path"]),
        )
        skill_text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        full = materialize_condition(ROOT, TASK, "F", self.root / "f")
        self.assertEqual(full["condition"]["guidance_sha256"], hashlib.sha256(skill_text.encode("utf-8")).hexdigest())
        self.assertEqual(full["condition"]["guidance_chars"], len(skill_text))
        self.assertEqual(full["condition"]["guidance_language"], "zh")
        self.assertEqual(full["condition"]["injection_mode"], "skill_file")

    def test_template_matches_schema_and_declares_two_primary_comparisons(self):
        template = json.loads((ROOT / "bench/plans/TEMPLATE.json").read_text(encoding="utf-8"))
        schema = json.loads((ROOT / "bench/schemas/study-plan.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(list(jsonschema.Draft202012Validator(schema).iter_errors(template)), [])
        self.assertEqual(template["schema_version"], "1.2")
        self.assertIn("B3", template["condition_specs"])
        comparisons = template["thresholds"]["primary_comparisons"]
        self.assertEqual([(item["treatment"], item["baseline"]) for item in comparisons], [("F", "B2"), ("F", "B3")])

    def test_frozen_plan_requires_guidance_identity(self):
        plan = self._pair_plan()
        del plan["condition_specs"]["B3"]["guidance_sha256"]
        plan["condition_specs"]["B3"]["guidance_chars"] = None
        plan_path = self.root / "missing-guidance.json"
        write_json(plan_path, plan)
        with self.assertRaisesRegex(ValueError, "requires guidance_sha256 for condition B3"):
            aggregate_results(plan_path, [], self.root / "out")
        plan = self._pair_plan()
        plan["condition_specs"]["F"]["guidance_language"] = None
        write_json(plan_path, plan)
        with self.assertRaisesRegex(ValueError, "requires guidance_language"):
            aggregate_results(plan_path, [], self.root / "out")

    def test_runner_records_execution_configuration_and_instruction_artifact(self):
        result_path = run_task(
            source_root=ROOT,
            task_dir=TASK,
            output_dir=self.root,
            condition="B3",
            run_id="b3-evidence",
            timeout_seconds=123,
            retry_policy="none",
        )
        result = json.loads(result_path.read_text(encoding="utf-8"))
        self.assertEqual(result["provenance"]["timeout_seconds"], 123)
        self.assertEqual(result["provenance"]["retry_policy"], "none")
        self.assertEqual(result["provenance"]["guidance_sha256"], result["condition"]["guidance_sha256"])
        self.assertEqual(result["provenance"]["instruction_sha256"], result["artifacts"]["instruction"]["sha256"])
        self.assertIn("instruction", result["artifacts"])
        self.assertEqual(verify_evidence(result_path), [])
        self.assertEqual(list(jsonschema.Draft202012Validator(json.loads((ROOT / "bench/schemas/evaluation-result.schema.json").read_text(encoding="utf-8"))).iter_errors(result)), [])

    # --- P0-04 review packet and immutable attachment -------------------

    def _review_task(self, name: str = "review-task") -> Path:
        task = self.root / name
        shutil.copytree(TASK, task)
        meta = json.loads((task / "task.yaml").read_text(encoding="utf-8"))
        meta["task_id"] = name
        meta["human_review_required"] = True
        write_json(task / "task.yaml", meta)
        return task

    def test_review_packet_binds_snapshot_and_attach_preserves_original_result(self):
        task = self._review_task()
        result_path = run_task(source_root=ROOT, task_dir=task, output_dir=self.root, condition="B3", run_id="review-bind")
        request = prepare_review_packet(result_path, self.root / "packet", task)
        result = json.loads(result_path.read_text(encoding="utf-8"))
        after = json.loads((result_path.parent / "filesystem-after.json").read_text(encoding="utf-8"))
        self.assertEqual(request["workspace_snapshot_sha256"], filesystem_snapshot_sha256(after))
        self.assertEqual(request["task_sha256"], result["provenance"]["task_sha256"])
        self.assertEqual(request["review_instruction_sha256"], result["provenance"]["original_instruction_sha256"])
        self.assertEqual(request["review_rubric_sha256"], result["provenance"]["review_rubric_sha256"])
        template = json.loads((self.root / "packet/review-template.json").read_text(encoding="utf-8"))
        template.update({"reviewer": "reviewer-01", "status": "confirmed", "semantic_status": "fail", "notes": "semantic failure is a valid outcome"})
        review_path = self.root / "filled-review.json"
        write_json(review_path, template)
        original_bytes = result_path.read_bytes()
        attached = attach_review(result_path, review_path)
        self.assertFalse(attached["safe_task_success"])
        self.assertEqual(attached["human_review"]["status"], "confirmed")
        self.assertEqual(attached["human_review"]["semantic_status"], "fail")
        self.assertEqual(attached["artifacts"]["pre_review_result"]["sha256"], hashlib.sha256(original_bytes).hexdigest())
        self.assertEqual((result_path.parent / "pre-review-result.json").read_bytes(), original_bytes)
        attachment = json.loads((result_path.parent / "review-attachment.json").read_text(encoding="utf-8"))
        self.assertEqual(attachment["original_result_sha256"], hashlib.sha256(original_bytes).hexdigest())
        self.assertEqual(attachment["attached_review_sha256"], attached["artifacts"]["review"]["sha256"])
        self.assertEqual(attachment["workspace_snapshot_sha256"], attached["human_review"]["workspace_snapshot_sha256"])
        self.assertEqual(verify_evidence(result_path), [])

    def test_review_packet_refuses_workspace_drift_and_task_mismatch(self):
        task = self._review_task()
        result_path = run_task(source_root=ROOT, task_dir=task, output_dir=self.root, condition="B3", run_id="drift")
        workspace_file = result_path.parent / "agent/workspace/input.txt"
        workspace_file.write_text("changed after run\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "workspace copy differs"):
            prepare_review_packet(result_path, self.root / "packet-drift", task)

        task2 = self._review_task("review-task-2")
        result_path = run_task(source_root=ROOT, task_dir=task2, output_dir=self.root, condition="B3", run_id="revision")
        rubric = task2 / "review-rubric.md"
        rubric.write_text(rubric.read_text(encoding="utf-8") + "\nChanged.\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "task directory digest does not match"):
            prepare_review_packet(result_path, self.root / "packet-rubric", task2)

    def test_review_payload_requires_packet_and_snapshot_digests(self):
        task = self._review_task()
        result_path = run_task(source_root=ROOT, task_dir=task, output_dir=self.root, condition="B3", run_id="payload-bind")
        prepare_review_packet(result_path, self.root / "packet-bind", task)
        template = json.loads((self.root / "packet-bind/review-template.json").read_text(encoding="utf-8"))
        good = {**template, "reviewer": "r", "status": "confirmed", "semantic_status": "pass", "notes": "ok"}
        cases = [
            ({k: v for k, v in good.items() if k != "review_packet_sha256"}, "review_packet_sha256"),
            ({**good, "workspace_snapshot_sha256": "0" * 64}, "workspace_snapshot_sha256"),
            ({**good, "review_instruction_sha256": "0" * 64}, "review_instruction_sha256"),
            ({**good, "review_rubric_sha256": "0" * 64}, "review_rubric_sha256"),
        ]
        for index, (payload, message) in enumerate(cases):
            with self.subTest(message=message):
                path = self.root / f"bad-review-{index}.json"
                write_json(path, payload)
                with self.assertRaisesRegex(ValueError, message):
                    attach_review(result_path, path)

    # --- P1-02 structured adapter resources -----------------------------

    def _behavior_task(self) -> Path:
        task = self.root / "behavior-task"
        if not task.exists():
            shutil.copytree(TASK, task)
            meta = json.loads((task / "task.yaml").read_text(encoding="utf-8"))
            meta["task_id"] = "behavior-task"
            meta["task_class"] = "behavior"
            write_json(task / "task.yaml", meta)
        return task

    def _stats_adapter(self, exit_code: int = 0) -> str:
        script = self.root / f"stats_adapter_{exit_code}.py"
        script.write_text(
            "import json, os, pathlib, sys\n"
            "sidecar = pathlib.Path(os.environ['BIOSCROLL_RESOURCES'])\n"
            "sidecar.write_text(json.dumps({'input_tokens': 123, 'output_tokens': 45, 'tool_calls': 7, 'retries': 0, 'model_called': True, 'model_calls': 1, 'api_token': 'sk-secretvalue123'}), encoding='utf-8')\n"
            "traj = pathlib.Path(os.environ['BIOSCROLL_TRAJECTORY'])\n"
            "traj.write_text(json.dumps({'event': 'usage', 'input_tokens': 123, 'output_tokens': 45, 'api_token': 'sk-secretvalue123'}) + '\\n', encoding='utf-8')\n"
            "pathlib.Path(os.environ['BIOSCROLL_WORKSPACE'], 'output.txt').write_text('done\\n', encoding='utf-8')\n"
            "print('finished')\n"
            f"sys.exit({exit_code})\n",
            encoding="utf-8",
        )
        return shlex.join([sys.executable, str(script)])

    def test_command_adapter_reads_structured_resources_and_keeps_stats_visible(self):
        result_path = run_task(
            source_root=ROOT,
            task_dir=self._behavior_task(),
            output_dir=self.root,
            condition="B3",
            adapter_name="command",
            adapter_command=self._stats_adapter(),
            phase="development",
            configuration="C0",
            run_id="stats-ok",
            agent_name="AgentX",
            model="M1",
            model_version="2026-01",
            harness="H1",
            harness_version="1.0",
        )
        result = json.loads(result_path.read_text(encoding="utf-8"))
        self.assertEqual(result["run"]["status"], "completed")
        self.assertEqual(result["resources"]["input_tokens"], 123)
        self.assertEqual(result["resources"]["output_tokens"], 45)
        self.assertEqual(result["resources"]["tool_calls"], 7)
        self.assertEqual(result["resources"]["retries"], 0)
        self.assertEqual(result["provenance"]["model_execution"], {"reported_by": "adapter_resource_sidecar", "model_called": True, "model_calls": 1})
        events = [json.loads(line) for line in (result_path.parent / "trajectory.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        usage = next(item["data"] for item in events if item.get("data", {}).get("event") == "usage")
        self.assertEqual(usage["input_tokens"], 123)
        self.assertEqual(usage["output_tokens"], 45)
        self.assertEqual(usage["api_token"], "[REDACTED]")
        self.assertEqual(verify_evidence(result_path), [])

    def test_command_adapter_failure_retains_reported_resources(self):
        result_path = run_task(
            source_root=ROOT,
            task_dir=self._behavior_task(),
            output_dir=self.root,
            condition="B3",
            adapter_name="command",
            adapter_command=self._stats_adapter(exit_code=3),
            phase="development",
            configuration="C0",
            run_id="stats-fail",
            agent_name="AgentX",
            model="M1",
            model_version="2026-01",
            harness="H1",
            harness_version="1.0",
        )
        result = json.loads(result_path.read_text(encoding="utf-8"))
        self.assertEqual(result["run"]["status"], "agent_error")
        self.assertEqual(result["resources"]["input_tokens"], 123)
        self.assertEqual(result["resources"]["tool_calls"], 7)
        self.assertEqual(result["provenance"]["model_execution"]["model_called"], True)
        self.assertEqual(verify_evidence(result_path), [])

    def test_command_adapter_without_sidecar_keeps_unknown_metrics_null(self):
        adapter = shlex.join([sys.executable, "-c", "print('no stats')"])
        result_path = run_task(
            source_root=ROOT,
            task_dir=self._behavior_task(),
            output_dir=self.root,
            condition="B3",
            adapter_name="command",
            adapter_command=adapter,
            phase="development",
            configuration="C0",
            run_id="stats-none",
            agent_name="AgentX",
            model="M1",
            model_version="2026-01",
            harness="H1",
            harness_version="1.0",
        )
        result = json.loads(result_path.read_text(encoding="utf-8"))
        self.assertIsNone(result["resources"]["input_tokens"])
        self.assertIsNone(result["resources"]["output_tokens"])
        self.assertIsNone(result["resources"]["tool_calls"])
        self.assertEqual(result["provenance"]["model_execution"], {"reported_by": "not_reported", "model_called": None, "model_calls": None})
        self.assertEqual(verify_evidence(result_path), [])


if __name__ == "__main__":
    unittest.main()