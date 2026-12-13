"""Tests for the first-run quickstart command."""
from __future__ import annotations

import io
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from bio_scroll import cli
from bio_scroll.records import doctor, quickstart, validate


class QuickstartTests(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_creates_isolated_demo_project(self):
        target = self.root / "中文 路径" / "demo"
        output = io.StringIO()
        with redirect_stdout(output):
            status = cli.run(["quickstart", str(target)])
        self.assertEqual(status, 0)
        self.assertIn("Created:", output.getvalue())
        self.assertTrue((target / "experiments" / "example-record.md").is_file())
        self.assertTrue((target / "experiments" / "data-manifest.json").is_file())
        self.assertTrue((target / "data" / "example-cell-culture.tif").is_file())
        self.assertTrue((target / "example-record.docx").is_file())
        self.assertTrue((target / "lab-ledger.csv").is_file())
        for name in ("experiments", "plans", "data", "analysis"):
            self.assertTrue((target / name).is_dir())

        record = target / "experiments" / "example-record.md"
        report = validate.check_file(record, validate.load_profiles(), True)
        self.assertEqual(report.error_issues, [])
        self.assertTrue(doctor.scan(target, deep=True)["passed"])

        next_lines = [line for line in output.getvalue().splitlines() if "bio_scroll" in line]
        self.assertEqual(2, len(next_lines))
        self.assertTrue(all('"' in line for line in next_lines))

    def test_demo_data_hash_is_verified(self):
        target = self.root / "demo"
        quickstart.create(target)
        data = target / "data" / "example-cell-culture.tif"
        data.write_bytes(b"changed")
        report = doctor.scan(target, deep=True)
        self.assertFalse(report["passed"])
        self.assertIn("HASH_MISMATCH", {issue["code"] for issue in report["issues"]})

    def test_cleans_target_when_word_export_fails(self):
        target = self.root / "demo"
        with patch.object(
            quickstart.docx_exporter,
            "build_single",
            side_effect=RuntimeError("python-docx missing"),
        ):
            with self.assertRaisesRegex(ValueError, "QUICKSTART_WORD_FAILED"):
                quickstart.create(target)
        self.assertFalse(target.exists())

    def test_refuses_existing_target(self):
        target = self.root / "demo"
        target.mkdir()
        with self.assertRaisesRegex(ValueError, "QUICKSTART_TARGET_EXISTS"):
            quickstart.create(target)

    def test_refuses_path_inside_skill(self):
        target = quickstart.SKILL_DIR / "quickstart-should-not-exist"
        with self.assertRaisesRegex(ValueError, "QUICKSTART_INSIDE_SKILL"):
            quickstart.create(target)
        self.assertFalse(target.exists())
