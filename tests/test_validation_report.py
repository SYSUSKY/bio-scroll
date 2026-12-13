"""Regression tests for structured validation reports."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path
from unittest import TestCase, mock

from bio_scroll.core.validation import CODE_FIELDS, make_issue
from bio_scroll.records import validate

FIXTURES = Path(__file__).parent / "fixtures" / "records"


class StructuredReportTests(TestCase):
    def test_issue_codes_and_fields_are_stable(self):
        report = validate.check_file(FIXTURES / "missing-resource-wb.md", validate.load_profiles(), True)
        self.assertTrue(report.error_issues)
        by_code = {issue.code: issue for issue in report.error_issues}
        self.assertEqual(by_code["RESOURCE_FIELDS_MISSING"].field, "resources")
        self.assertEqual(by_code["PROFILE_ITEM_MISSING"].field, "profile")
        self.assertTrue(all(issue.severity == "error" for issue in report.error_issues))
        self.assertTrue(all(issue.code != "RECORD_VALIDATION" for issue in report.error_issues))

    def test_json_contract_has_schema_and_summary(self):
        with (
            mock.patch("sys.stdout", new_callable=io.StringIO) as output,
            mock.patch.object(sys, "argv", [
                "check_record.py", str(FIXTURES / "missing-resource-wb.md"), "--strict", "--json",
            ]),
            self.assertRaises(SystemExit) as caught,
        ):
            validate.main()
        self.assertEqual(caught.exception.code, 1)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["schema_version"], "1.0")
        self.assertEqual(payload["summary"]["records"], 1)
        self.assertGreater(payload["summary"]["errors"], 0)
        first = payload["records"][0]
        self.assertIn("path", first)
        self.assertIn("record_id", first)
        self.assertEqual(first["passed"], False)
        issue = first["errors"][0]
        self.assertEqual(set(issue), {"code", "severity", "field", "message"})
        self.assertEqual(issue["severity"], "error")

    def test_manifest_and_lifecycle_codes_have_fields(self):
        expected = {
            "HASH_MISSING": "manifest.entries.sha256",
            "FILE_UNREADABLE": "manifest.entries.file_path",
            "MANIFEST_EMPTY": "manifest.entries",
            "MANIFEST_FORMAT": "manifest",
            "HISTORY_HASH_MISMATCH": "history.sha256",
            "HISTORY_ORPHAN": "history.record_id",
            "FINAL_MARKER_MISSING": "status",
            "LEDGER_ID_MISSING": "ledger.record_id",
        }
        for code, field in expected.items():
            self.assertEqual(CODE_FIELDS.get(code), field)
            self.assertEqual(
                make_issue("test", code=code).field,
                field,
            )
