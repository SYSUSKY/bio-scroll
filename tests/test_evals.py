"""Tests for the structured assistant evaluation pack."""
from __future__ import annotations

import copy
import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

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
        template = (ROOT / "evals" / "results" / "TEMPLATE.md").read_text(encoding="utf-8")
        for case in self.data["cases"]:
            self.assertIn(f'`{case["id"]}`', template)


if __name__ == "__main__":
    unittest.main()
