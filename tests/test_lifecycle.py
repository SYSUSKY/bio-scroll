"""Regression tests for record finalization and revision history."""
from __future__ import annotations

import io
import json
import shutil
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import TestCase

from bio_scroll import cli
from bio_scroll.core.frontmatter import parse_frontmatter
from bio_scroll.core.lifecycle import final_marker_path, read_final_marker
from bio_scroll.records import lifecycle
from bio_scroll.records.history import snapshot
from bio_scroll.records.validate import check_file, load_profiles

FIXTURES = Path(__file__).parent / "fixtures"


class LifecycleTests(TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        shutil.copytree(FIXTURES, self.root / "fixtures")
        self.record = self.root / "fixtures" / "records" / "good-cell-culture.md"

    def tearDown(self):
        self.temp.cleanup()

    def _status(self) -> str:
        return parse_frontmatter(self.record.read_text(encoding="utf-8"))[0].get("status", "")

    def test_finalize_writes_marker_and_snapshot(self):
        marker = lifecycle.finalize(self.record, "Tester", "Complete review")
        self.assertTrue(marker.is_file())
        self.assertEqual(self._status(), "定稿")
        payload = read_final_marker(self.record, "LAB-20261212-01")
        self.assertIsNotNone(payload)
        self.assertEqual(payload["record_id"], "LAB-20261212-01")
        self.assertEqual(len(payload["sha256"]), 64)
        entries = lifecycle.history_entries(self.record)
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[0]["status"], "草稿")
        self.assertEqual(entries[1]["status"], "定稿")
        self.assertEqual(check_file(self.record, load_profiles(), True).error_issues, [])


    def test_finalize_refuses_invalid_record(self):
        invalid = self.root / "fixtures" / "records" / "missing-resource-wb.md"
        with self.assertRaisesRegex(ValueError, "FINALIZATION_BLOCKED"):
            lifecycle.finalize(invalid, "Tester", "Not ready")
        self.assertEqual(lifecycle.history_entries(invalid), [])

    def test_finalize_twice_is_rejected(self):
        lifecycle.finalize(self.record, "Tester", "Complete review")
        with self.assertRaisesRegex(ValueError, "ALREADY_FINALIZED"):
            lifecycle.finalize(self.record, "Tester", "Second attempt")

    def test_post_final_edit_is_detected(self):
        lifecycle.finalize(self.record, "Tester", "Complete review")
        self.record.write_bytes(self.record.read_bytes() + b"\nchanged\n")
        codes = {issue.code for issue in check_file(self.record, load_profiles(), True).error_issues}
        self.assertIn("FINAL_HASH_MISMATCH", codes)


    def test_amend_can_accept_reviewed_drift(self):
        lifecycle.finalize(self.record, "Tester", "Complete review")
        self.record.write_bytes(self.record.read_bytes() + b"\nreviewed edit\n")
        with self.assertRaisesRegex(ValueError, "FINAL_HASH_MISMATCH"):
            lifecycle.amend(self.record, "Tester", "Accept reviewed edit")
        lifecycle.amend(self.record, "Tester", "Accept reviewed edit", allow_drift=True)
        self.assertEqual(self._status(), "待复核")

    def test_amend_unlocks_and_restore_copies_old_version(self):
        original = self.record.read_bytes()
        lifecycle.finalize(self.record, "Tester", "Complete review")
        lifecycle.amend(self.record, "Tester", "Correct a typo")
        self.assertEqual(self._status(), "待复核")
        self.assertFalse(final_marker_path(self.record, "LAB-20261212-01").exists())
        entries = lifecycle.history_entries(self.record)
        self.assertEqual(len(entries), 3)
        self.assertEqual(entries[0]["status"], "草稿")
        restored = self.root / "fixtures" / "records" / "restored.md"
        lifecycle.restore_record(self.record, entries[0]["version"], restored)
        self.assertEqual(restored.read_bytes(), original)
        self.assertEqual(check_file(restored, load_profiles(), True).error_issues, [])

    def test_history_verification_detects_tamper(self):
        lifecycle.finalize(self.record, "Tester", "Complete review")
        self.assertEqual(lifecycle.verify_history(self.record), [])
        entries = lifecycle.history_entries(self.record)
        Path(entries[0]["path"]).write_bytes(b"tampered")
        issues = lifecycle.verify_history(self.record)
        self.assertIn("HISTORY_HASH_MISMATCH", {issue.code for issue in issues})
        with self.assertRaisesRegex(ValueError, "HISTORY_VERIFICATION_FAILED"):
            lifecycle.restore_record(
                self.record,
                entries[1]["version"],
                self.root / "restored.md",
                verify=True,
            )

    def test_history_cli_verify_json(self):
        lifecycle.finalize(self.record, "Tester", "Complete review")
        output = io.StringIO()
        with redirect_stdout(output):
            status = cli.run(["history", str(self.record), "--verify", "--json"])
        self.assertEqual(status, 0)
        payload = json.loads(output.getvalue())
        self.assertTrue(payload["passed"])
        self.assertEqual(len(payload["revisions"]), 2)
        self.assertEqual(payload["issues"], [])

    def test_aborted_snapshot_is_advisory_for_verify_and_restore(self):
        snapshot(self.record, "Tester", "Failed run", state="aborted")
        output = io.StringIO()
        with redirect_stdout(output):
            status = cli.run(["history", str(self.record), "--verify", "--json"])
        self.assertEqual(status, 0)
        payload = json.loads(output.getvalue())
        self.assertTrue(payload["passed"])
        self.assertEqual(payload["issues"][0]["code"], "HISTORY_TRANSACTION_ABORTED")
        self.assertEqual(payload["issues"][0]["severity"], "info")
        entry = lifecycle.history_entries(self.record)[0]
        restored = self.root / "fixtures" / "records" / "aborted-restored.md"
        lifecycle.restore_record(
            self.record,
            entry["version"],
            restored,
            verify=True,
        )
        self.assertEqual(restored.read_bytes(), self.record.read_bytes())
