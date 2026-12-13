"""Tests for project-level doctor checks."""
from __future__ import annotations

import csv
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shutil
import tempfile
from unittest import TestCase

from bio_scroll import cli
from bio_scroll.records import doctor
from bio_scroll.records.create import LEDGER_HEADER
from bio_scroll.records.lifecycle import finalize, history_entries


FIXTURES = Path(__file__).parent / "fixtures"


class DoctorTests(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        (self.root / "experiments").mkdir(parents=True)
        (self.root / "data").mkdir()
        shutil.copyfile(
            FIXTURES / "records" / "good-cell-culture.md",
            self.root / "experiments" / "good-cell-culture.md",
        )
        shutil.copyfile(
            FIXTURES / "records" / "data-manifest.json",
            self.root / "experiments" / "data-manifest.json",
        )
        shutil.copyfile(
            FIXTURES / "data" / "example-cell-culture.tif",
            self.root / "data" / "example-cell-culture.tif",
        )
        self.record = self.root / "experiments" / "good-cell-culture.md"
        with (self.root / "lab-ledger.csv").open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(LEDGER_HEADER)
            writer.writerow([
                "LAB-20261212-01",
                "2026-12-12",
                "细胞培养",
                "示例",
                "匿名记录人",
                "草稿",
                "experiments/good-cell-culture.md",
                "",
            ])

    def _codes(self, report: dict) -> set[str]:
        return {item["code"] for item in report["issues"]}

    def test_clean_project_passes(self):
        report = doctor.scan(self.root)
        self.assertTrue(report["passed"])
        self.assertEqual(report["summary"]["records"], 1)
        self.assertEqual(report["summary"]["errors"], 0)
        self.assertNotIn("LEDGER_MISSING", self._codes(report))
        self.assertTrue(doctor.scan(self.root, deep=True)["passed"])

    def test_duplicate_ids_are_errors(self):
        shutil.copyfile(self.record, self.record.with_name("duplicate.md"))
        report = doctor.scan(self.root)
        self.assertFalse(report["passed"])
        self.assertIn("DUPLICATE_ID", self._codes(report))

    def test_history_tamper_is_an_error(self):
        finalize(self.record, "Tester", "Complete review")
        self.assertTrue(doctor.scan(self.root)["passed"])
        entries = history_entries(self.record)
        Path(entries[0]["path"]).write_bytes(b"tampered")
        report = doctor.scan(self.root)
        self.assertFalse(report["passed"])
        self.assertIn("HISTORY_HASH_MISMATCH", self._codes(report))

    def test_post_final_edit_is_an_error(self):
        finalize(self.record, "Tester", "Complete review")
        self.record.write_bytes(self.record.read_bytes() + b"\nchanged\n")
        report = doctor.scan(self.root)
        self.assertFalse(report["passed"])
        self.assertIn("FINAL_HASH_MISMATCH", self._codes(report))

    def test_status_mismatch_is_an_error(self):
        finalize(self.record, "Tester", "Complete review")
        text = self.record.read_text(encoding="utf-8")
        self.record.write_text(text.replace("status: 定稿", "status: 草稿"), encoding="utf-8")
        report = doctor.scan(self.root)
        self.assertFalse(report["passed"])
        self.assertIn("FINAL_STATUS_MISMATCH", self._codes(report))

    def test_deep_manifest_check_detects_data_change(self):
        self.assertTrue(doctor.scan(self.root)["passed"])
        (self.root / "data" / "example-cell-culture.tif").write_bytes(b"changed")
        self.assertTrue(doctor.scan(self.root)["passed"])
        report = doctor.scan(self.root, deep=True)
        self.assertFalse(report["passed"])
        self.assertIn("HASH_MISMATCH", self._codes(report))

    def test_orphan_history_is_a_warning_and_strict_fails(self):
        orphan = self.root / "experiments" / ".bioscroll" / "history" / "LAB-19990101-01" / "old"
        orphan.mkdir(parents=True)
        report = doctor.scan(self.root)
        self.assertIn("HISTORY_ORPHAN", self._codes(report))
        self.assertTrue(report["passed"])
        self.assertFalse(doctor.scan(self.root, strict=True)["passed"])

    def test_doctor_cli_human_groups_and_hints(self):
        shutil.copyfile(self.record, self.record.with_name("duplicate.md"))
        (self.root / "lab-ledger.csv").unlink()
        output = io.StringIO()
        with redirect_stdout(output):
            status = cli.run(["doctor", str(self.root)])
        self.assertEqual(status, 1)
        text = output.getvalue()
        self.assertIn("Summary: 2 records, 1 error, 1 warning, 0 info", text)
        self.assertIn("Record:", text)
        self.assertIn("Ledger", text)
        self.assertIn("hint:", text)
        self.assertIn("next:", text)
        self.assertLess(text.index("[Error] DUPLICATE_ID"), text.index("[Warning] LEDGER_MISSING"))

    def test_doctor_cli_json(self):
        output = io.StringIO()
        with redirect_stdout(output):
            status = cli.run(["doctor", str(self.root), "--json"])
        self.assertEqual(status, 0)
        payload = json.loads(output.getvalue())
        self.assertTrue(payload["passed"])
        self.assertEqual(payload["summary"]["records"], 1)
