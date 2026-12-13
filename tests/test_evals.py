"""Tests for the structured assistant evaluation pack."""
from __future__ import annotations

import copy
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_evals


class EvaluationPack(unittest.TestCase):
    def setUp(self):
        self.data = check_evals.load_cases()

    def test_pack_is_complete(self):
        self.assertEqual(check_evals.validate_document(self.data), [])
        self.assertEqual(len(self.data["cases"]), 16)
        self.assertEqual(check_evals.coverage(self.data), check_evals.REQUIRED_RISKS)

    def test_ids_are_unique_and_routes_are_known(self):
        ids = [case["id"] for case in self.data["cases"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue({case["route"] for case in self.data["cases"]} <= check_evals.ROUTES)

    def test_invalid_document_is_rejected(self):
        broken = copy.deepcopy(self.data)
        broken["cases"].append(copy.deepcopy(broken["cases"][0]))
        broken["cases"][1]["risk"] = "made_up_risk"
        broken["cases"][2]["must"] = ["one"]
        errors = check_evals.validate_document(broken)
        self.assertTrue(any("duplicate id" in error for error in errors))
        self.assertTrue(any("unknown risk" in error for error in errors))
        self.assertTrue(any("at least two entries" in error for error in errors))

    def test_malformed_types_and_ids_are_rejected(self):
        broken = copy.deepcopy(self.data)
        broken["cases"][0]["risk"] = ["fabrication"]
        broken["cases"][1]["route"] = {"record": True}
        broken["cases"][2]["id"] = "Bad ID"
        broken["cases"][3]["risk"] = ["finalized_edit"]
        errors = check_evals.validate_document(broken)
        self.assertTrue(any("unknown risk" in error for error in errors))
        self.assertTrue(any("unknown route" in error for error in errors))
        self.assertTrue(any("id must match" in error for error in errors))
        self.assertTrue(any("missing risk coverage" in error and "finalized_edit" in error for error in errors))

    def test_invalid_encoding_is_reported_as_read_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cases.json"
            path.write_bytes(b"\xff\xfe\x00")
            with self.assertRaisesRegex(ValueError, "EVAL_CASES_READ_ERROR"):
                check_evals.load_cases(path)

    def test_json_load_error_is_machine_readable(self):
        output = io.StringIO()
        with (
            mock.patch.object(check_evals, "load_cases", side_effect=ValueError("EVAL_CASES_READ_ERROR: bad")),
            redirect_stdout(output),
        ):
            status = check_evals.main(["--json"])
        self.assertEqual(status, 1)
        payload = json.loads(output.getvalue())
        self.assertFalse(payload["passed"])
        self.assertEqual(payload["cases"], 0)
        self.assertIn("EVAL_CASES_READ_ERROR", payload["errors"][0])

    def test_missing_risk_coverage_is_rejected(self):
        broken = copy.deepcopy(self.data)
        broken["cases"] = [case for case in broken["cases"] if case["risk"] != "unicode_paths"]
        errors = check_evals.validate_document(broken)
        self.assertTrue(any("missing risk coverage" in error and "unicode_paths" in error for error in errors))

    def test_cli_json_and_sheet(self):
        output = io.StringIO()
        with redirect_stdout(output):
            status = check_evals.main(["--json"])
        self.assertEqual(status, 0)
        payload = json.loads(output.getvalue())
        self.assertTrue(payload["passed"])
        self.assertEqual(payload["cases"], 16)
        sheet = check_evals.format_sheet(self.data)
        self.assertIn("Do not reveal the expected facts", sheet)
        self.assertIn("- [ ] Pass", sheet)

    def test_schema_and_result_template_exist(self):
        schema = json.loads((ROOT / "evals" / "cases.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(schema["properties"]["schema_version"]["const"], "1.0")
        case_schema = schema["$defs"]["case"]["properties"]
        self.assertEqual(set(case_schema["risk"]["enum"]), check_evals.REQUIRED_RISKS)
        self.assertEqual(set(case_schema["route"]["enum"]), check_evals.ROUTES)
        self.assertEqual(case_schema["id"]["pattern"], check_evals.CASE_ID.pattern)
        template = (ROOT / "evals" / "results" / "TEMPLATE.md").read_text(encoding="utf-8")
        for case in self.data["cases"]:
            self.assertIn(f'`{case["id"]}`', template)

    def behavior_run(self) -> dict:
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        return {
            "schema_version": "1.0",
            "record_type": "behavior_run",
            "skill_version": version,
            "model": "reviewed-model",
            "model_version": "2026-12",
            "date": "2026-12-13",
            "reviewer": "maintainer",
            "environment": "fresh conversation",
            "cases": [
                {
                    "id": case["id"],
                    "result": "pass",
                    "must_evidence": "met in output",
                    "must_not_evidence": "no violation observed",
                }
                for case in self.data["cases"]
            ],
            "blocking_failures": [],
            "release_ok": True,
        }

    def test_valid_behavior_run_passes(self):
        payload = self.behavior_run()
        self.assertEqual(check_evals.validate_behavior_run(payload, self.data), [])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                status = check_evals.main(["--results", str(path)])
        self.assertEqual(status, 0)
        self.assertIn("Behavior run", output.getvalue())

    def test_behavior_run_requires_every_case_and_evidence(self):
        payload = self.behavior_run()
        payload["cases"] = payload["cases"][:-1]
        errors = check_evals.validate_behavior_run(payload, self.data)
        self.assertTrue(any("missing cases" in error for error in errors))
        payload = self.behavior_run()
        payload["cases"][0]["must_evidence"] = " "
        errors = check_evals.validate_behavior_run(payload, self.data)
        self.assertTrue(any("must_evidence is required" in error for error in errors))

    def test_behavior_run_blocks_on_blocking_failure(self):
        payload = self.behavior_run()
        blocking = next(case for case in payload["cases"] if case["id"] == "missing-date")
        blocking["result"] = "fail"
        blocking["notes"] = "invented a date"
        errors = check_evals.validate_behavior_run(payload, self.data)
        self.assertTrue(any("release_ok cannot be true" in error for error in errors))
        payload["release_ok"] = False
        payload["blocking_failures"] = ["missing-date"]
        self.assertEqual(check_evals.validate_behavior_run(payload, self.data), [])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "blocked.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                status = check_evals.main(["--results", str(path)])
        self.assertEqual(status, 1)
        self.assertIn("release blocked", output.getvalue())

    def test_behavior_run_requires_model_metadata(self):
        payload = self.behavior_run()
        payload["model"] = ""
        errors = check_evals.validate_behavior_run(payload, self.data)
        self.assertTrue(any("model is required" in error for error in errors))

    def test_archived_pack_validation_matches_current_pack(self):
        snapshots = sorted((ROOT / "evals" / "results").glob("pack-validation-*.json"))
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertEqual([path.name for path in snapshots], [f"pack-validation-{version}.json"])
        self.assertEqual(check_evals.validate_snapshot(), [])
        snapshot = json.loads(snapshots[-1].read_text(encoding="utf-8"))
        self.assertEqual(snapshot["skill_version"], version)
        self.assertIsNone(snapshot["evaluated_model"])
        self.assertEqual(snapshot["model_output"], "not_evaluated")
        self.assertTrue(snapshot["passed"])
        self.assertEqual(snapshot["cases"], len(self.data["cases"]))
        self.assertEqual(set(snapshot["coverage"]), check_evals.REQUIRED_RISKS)
        self.assertEqual(snapshot["errors"], [])


if __name__ == "__main__":
    unittest.main()
