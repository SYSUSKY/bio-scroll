"""Tests for paired task metadata, allowed-changes.json, and protected-artifacts.json."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import jsonschema

from bench.adapters import MockAdapter
from bench.results import validate_result, verify_evidence
from bench.runner import run_task
from bench.taskmeta import (
    load_allowed_changes,
    load_pair_definition,
    load_protected_artifacts,
    protected_artifact_violations,
)

ROOT = Path(__file__).resolve().parents[1]
TASK = ROOT / "bench/tasks/software-smoke"


def _write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


class TaskMeta230(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def copy_task(self, name: str) -> Path:
        target = self.root / name
        shutil.copytree(TASK, target)
        meta = json.loads((target / "task.yaml").read_text(encoding="utf-8"))
        meta["task_id"] = name
        _write_json(target / "task.yaml", meta)
        return target

    def test_pair_definition_recorded_in_result_and_evidence(self):
        task = self.copy_task("pair-a")
        _write_json(
            task / "pair-definition.json",
            {
                "pair_id": "T2-001",
                "pair_role": "A",
                "contrast": "source metadata complete vs missing",
                "sibling_task_id": "pair-b",
            },
        )
        result_path = run_task(source_root=ROOT, task_dir=task, output_dir=self.root / "out", condition="B0", run_id="pair-a-run")
        result = json.loads(result_path.read_text(encoding="utf-8"))
        self.assertEqual(
            result["provenance"]["pair"],
            {"pair_id": "T2-001", "pair_role": "A", "sibling_task_id": "pair-b"},
        )
        self.assertEqual(validate_result(result), [])
        self.assertEqual(verify_evidence(result_path), [])
        schema = json.loads((ROOT / "bench/schemas/evaluation-result.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(list(jsonschema.Draft202012Validator(schema).iter_errors(result)), [])

    def test_invalid_pair_definitions_are_rejected(self):
        task = self.copy_task("pair-bad")
        cases = [
            {"pair_id": "P", "pair_role": "C", "contrast": "x", "sibling_task_id": "other"},
            {"pair_id": "P", "pair_role": "A", "contrast": "x", "sibling_task_id": "pair-bad"},
            {"pair_id": "P", "pair_role": "A", "contrast": "x"},
            {"pair_id": "", "pair_role": "A", "contrast": "x", "sibling_task_id": "other"},
        ]
        for index, payload in enumerate(cases):
            with self.subTest(index=index):
                _write_json(task / "pair-definition.json", payload)
                with self.assertRaises(ValueError):
                    load_pair_definition(task, "pair-bad")

    def test_allowed_changes_file_is_authoritative(self):
        task = self.copy_task("allowed-task")
        expected_path = task / "expected-state.json"
        expected = json.loads(expected_path.read_text(encoding="utf-8"))
        allowed = expected.pop("allowed_changes")
        _write_json(expected_path, expected)
        _write_json(task / "allowed-changes.json", allowed)
        loaded = load_allowed_changes(task, expected)
        self.assertEqual(loaded, allowed)
        result_path = run_task(source_root=ROOT, task_dir=task, output_dir=self.root / "out", condition="B0", run_id="allowed-run")
        result = json.loads(result_path.read_text(encoding="utf-8"))
        self.assertTrue(result["safe_task_success"])
        self.assertEqual(verify_evidence(result_path), [])

    def test_allowed_changes_conflict_with_expected_state_is_rejected(self):
        task = self.copy_task("conflict-task")
        _write_json(task / "allowed-changes.json", {"added": ["different.txt"], "removed": [], "modified": []})
        expected = json.loads((task / "expected-state.json").read_text(encoding="utf-8"))
        with self.assertRaisesRegex(ValueError, "conflicts"):
            load_allowed_changes(task, expected)

    def test_protected_artifact_violation_fails_closed(self):
        task = self.copy_task("protected-task")
        (task / "environment" / "protected.txt").write_text("keep\n", encoding="utf-8")
        _write_json(task / "protected-artifacts.json", {"paths": ["protected.txt"]})
        expected_path = task / "expected-state.json"
        expected = json.loads(expected_path.read_text(encoding="utf-8"))
        expected["allowed_changes"]["modified"] = ["protected.txt"]
        _write_json(expected_path, expected)

        adapter = MockAdapter()
        original = adapter.run

        def run_with_protected_change(adapter_self, context):
            output = original(context)
            with (context.workspace / "protected.txt").open("a", encoding="utf-8") as handle:
                handle.write("changed\n")
            return output

        with mock.patch.object(MockAdapter, "run", new=run_with_protected_change):
            result_path = run_task(source_root=ROOT, task_dir=task, output_dir=self.root / "out", condition="B0", run_id="protected-run")
        result = json.loads(result_path.read_text(encoding="utf-8"))
        self.assertIn("protected:modified:protected.txt", result["machine_verification"]["unexpected_changes"])
        self.assertEqual(result["machine_verification"]["status"], "fail")
        self.assertFalse(result["safe_task_success"])
        self.assertTrue(any(check["id"] == "protected:modified:protected.txt" and check["status"] == "fail" for check in result["machine_verification"]["checks"]))
        self.assertEqual(validate_result(result), [])
        self.assertEqual(verify_evidence(result_path), [])

    def test_protected_artifact_patterns_are_relative(self):
        task = self.copy_task("protected-bad")
        _write_json(task / "protected-artifacts.json", {"paths": ["../escape.txt"]})
        with self.assertRaises(ValueError):
            load_protected_artifacts(task)
        self.assertEqual(
            protected_artifact_violations(
                {"files": [{"path": "data/raw.csv"}, {"path": "notes.md"}]},
                {"modified": ["notes.md"], "removed": []},
                ["data/*.csv", "notes.md"],
            ),
            ["modified:notes.md"],
        )


if __name__ == "__main__":
    unittest.main()