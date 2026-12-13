"""Snapshot reuse tests for BioScroll 1.7.0."""
from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from bio_scroll.records.project_snapshot import load_snapshot

RECORD = """---
record_id: LAB-20261212-01
date: 2026-12-12
experiment_type: Western blot
status: 草稿
recorder: Tester
---
# Snapshot title

Western blot signal.
"""

PLAN = """---
doc_type: experiment-plan
experiment_type: Western blot
---
# Plan
"""


class ProjectSnapshot170Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.experiments = self.root / "experiments"
        self.experiments.mkdir()
        self.record = self.experiments / "record.md"
        self.record.write_text(RECORD, encoding="utf-8")
        (self.root / "plans").mkdir()
        (self.root / "plans" / "plan.md").write_text(PLAN, encoding="utf-8")
        dot_dir = self.root / ".bioscroll"
        dot_dir.mkdir()
        (dot_dir / "hidden.md").write_text(RECORD, encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_plans_and_dot_directories_are_excluded(self):
        snapshot = load_snapshot(self.root)
        self.assertEqual(len(snapshot.records), 1)
        self.assertEqual(snapshot.records[0].relative_path, "experiments/record.md")

    def test_metadata_policy_lazily_caches_text_and_bytes(self):
        snapshot = load_snapshot(self.root, body_policy="metadata")
        record = snapshot.records[0]
        self.assertIsNone(record._text)

        first_text = record.text()
        second_text = record.text()
        self.assertEqual(first_text, second_text)
        self.assertEqual(snapshot.text_reads, 1)

        record.raw_bytes()
        record.raw_bytes()
        self.assertEqual(snapshot.bytes_reads, snapshot.files_scanned + 1)
        self.assertEqual(record.title(), "Snapshot title")

    def test_crlf_raw_hash_and_decoded_text_are_separate(self):
        crlf = RECORD.replace("\n", "\r\n").encode("utf-8")
        self.record.write_bytes(crlf)
        snapshot = load_snapshot(self.root, body_policy="bytes")
        record = snapshot.records[0]
        self.assertEqual(record.raw_bytes(), crlf)
        self.assertEqual(hashlib.sha256(crlf).hexdigest(), hashlib.sha256(record.raw_bytes()).hexdigest())
        self.assertIn("Western blot signal.", record.text())

    def test_history_count_tolerates_missing_record_id(self):
        invalid = self.experiments / "invalid.md"
        invalid.write_text("---\nrecord_id: BAD\n---\n# No history\n", encoding="utf-8")
        snapshot = load_snapshot(self.root, body_policy="text")
        record = next(
            item for item in snapshot.records if item.relative_path == "experiments/invalid.md"
        )
        self.assertEqual(record.history_count(), 0)


if __name__ == "__main__":
    unittest.main()
