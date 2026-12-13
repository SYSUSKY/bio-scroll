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
        skeleton = json.loads((ROOT / "evals" / "results" / "behavior-TEMPLATE.json").read_text(encoding="utf-8"))
        self.assertEqual([case["id"] for case in skeleton["cases"]], [case["id"] for case in self.data["cases"]])
        self.assertEqual(skeleton["schema_version"], "1.1")
        self.assertEqual(skeleton["skill_version"], (ROOT / "VERSION").read_text(encoding="utf-8").strip())
        self.assertEqual(skeleton["date"], "")
        self.assertTrue(all("evidence" in case for case in skeleton["cases"]))
        self.assertTrue(all("must_evidence" not in case for case in skeleton["cases"]))

    def test_snapshot_accepts_legacy_but_checks_current_integrity(self):
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        snapshot = json.loads((ROOT / "evals/results" / f"pack-validation-{version}.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            results = root / "results"
            results.mkdir()
            (root / "VERSION").write_text(version + "\n", encoding="utf-8")
            (results / f"pack-validation-{version}.json").write_text(json.dumps(snapshot), encoding="utf-8")
            (results / "pack-validation-1.4.9.json").write_text("{}", encoding="utf-8")
            with mock.patch.object(check_evals, "RESULTS", results), mock.patch.object(check_evals, "VERSION_FILE", root / "VERSION"):
                self.assertEqual(check_evals.validate_snapshot(cases=self.data), [])
                self.assertEqual(check_evals.legacy_snapshots(), ["pack-validation-1.4.9.json"])
                fake = dict(snapshot, evaluated_model="reviewed-model", model_output="answered")
                (results / f"pack-validation-{version}.json").write_text(json.dumps(fake), encoding="utf-8")
                errors = check_evals.validate_snapshot(cases=self.data)
                self.assertTrue(any("evaluated_model must be null" in error for error in errors))
                self.assertTrue(any("model_output must be not_evaluated" in error for error in errors))
                malformed = dict(snapshot, cases=15, coverage=[], record_type="behavior_run")
                (results / f"pack-validation-{version}.json").write_text(json.dumps(malformed), encoding="utf-8")
                errors = check_evals.validate_snapshot(cases=self.data)
                self.assertTrue(any("record_type must be pack_validation" in error for error in errors))
                self.assertTrue(any("cases is 15" in error for error in errors))
                self.assertTrue(any("coverage must list" in error for error in errors))
                (results / f"pack-validation-{version}.json").write_text("[]", encoding="utf-8")
                errors = check_evals.validate_snapshot(cases=self.data)
                self.assertTrue(any("must be a JSON object" in error for error in errors))

    def test_snapshot_requires_current_and_rejects_newer(self):
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            results = root / "results"
            results.mkdir()
            (root / "VERSION").write_text(version + "\n", encoding="utf-8")
            (results / "pack-validation-1.4.9.json").write_text("{}", encoding="utf-8")
            (results / "pack-validation-9.9.9.json").write_text("{}", encoding="utf-8")
            with mock.patch.object(check_evals, "RESULTS", results), mock.patch.object(check_evals, "VERSION_FILE", root / "VERSION"):
                errors = check_evals.validate_snapshot(version=version, cases=self.data)
        self.assertTrue(any("must contain" in error for error in errors))
        self.assertTrue(any("newer than VERSION" in error for error in errors))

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

    def test_behavior_run_rejects_invalid_date_and_malformed_types(self):
        payload = self.behavior_run()
        payload["date"] = "2026-99-99"
        errors = check_evals.validate_behavior_run(payload, self.data)
        self.assertTrue(any("real YYYY-MM-DD" in error for error in errors))
        self.assertEqual(check_evals.validate_behavior_run([], self.data), ["behavior run must be a JSON object"])
        payload = self.behavior_run()
        payload["blocking_failures"] = 3
        payload["release_ok"] = False
        errors = check_evals.validate_behavior_run(payload, self.data)
        self.assertTrue(any("array of case ids" in error for error in errors))

    def test_malformed_behavior_values_are_validation_errors(self):
        for key, value in (("result", []), ("result", {}), ("notes", None),
                           ("notes", 0), ("blocking_failures", None)):
            with self.subTest(key=key, value=value):
                run = self.behavior_run()
                if key == "blocking_failures":
                    run[key] = value
                else:
                    case = run["cases"][0]
                    case.update(result="fail", notes="Needs follow-up")
                    case[key] = value
                errors = check_evals.validate_behavior_run(run, self.data)
                self.assertTrue(any(key in error for error in errors), errors)

    def test_archived_pack_validation_matches_current_pack(self):
        snapshots = sorted((ROOT / "evals" / "results").glob("pack-validation-*.json"))
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        expected = [f"pack-validation-{version}.json", *check_evals.legacy_snapshots()]
        self.assertEqual([path.name for path in snapshots], sorted(expected))
        self.assertEqual(check_evals.validate_snapshot(), [])
        current = ROOT / "evals" / "results" / f"pack-validation-{version}.json"
        snapshot = json.loads(current.read_text(encoding="utf-8"))
        self.assertEqual(snapshot["skill_version"], version)
        self.assertIsNone(snapshot["evaluated_model"])
        self.assertEqual(snapshot["model_output"], "not_evaluated")
        self.assertTrue(snapshot["passed"])
        self.assertEqual(snapshot["cases"], len(self.data["cases"]))
        self.assertEqual(set(snapshot["coverage"]), check_evals.REQUIRED_RISKS)
        self.assertEqual(snapshot["errors"], [])


if __name__ == "__main__":
    unittest.main()
