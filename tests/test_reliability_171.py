"""Reliability regression tests for BioScroll 1.7.1 patch work."""
from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from bio_scroll.records.project import rebuild
from bio_scroll.records.project_snapshot import load_snapshot
from bio_scroll.release.update import prune_stale_pack_snapshots

RECORD = """---
record_id: LAB-20261212-01
date: 2026-12-12
experiment_type: Western blot
status: 草稿
recorder: Tester
---
# Snapshot ledger title

Western blot signal.
"""


class Reliability171Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.experiments = self.root / "experiments"
        self.experiments.mkdir(parents=True)
        self.record = self.experiments / "record.md"
        self.record.write_text(RECORD, encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_rebuild_reuses_snapshot_title_without_reparsing(self):
        snapshot = load_snapshot(self.root)
        output = self.root / "rebuilt-ledger.csv"
        rebuild(self.root, snapshot.records, output)

        with output.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.reader(handle))

        self.assertEqual(rows[0], [
            "记录编号", "日期", "实验类型", "实验名称", "实验人", "状态", "文件路径", "备注"
        ])
        self.assertEqual(rows[1][:4], [
            "LAB-20261212-01", "2026-12-12", "Western blot", "Snapshot ledger title"
        ])
        self.assertEqual(rows[1][6], "experiments/record.md")

    def test_rebuild_keeps_legacy_tuple_input(self):
        records = [(self.record, {
            "record_id": "LAB-20261212-01",
            "date": "2026-12-12",
            "experiment_type": "Western blot",
            "recorder": "Tester",
            "status": "草稿",
        })]
        output = self.root / "legacy-ledger.csv"
        rebuild(self.root, records, output)

        with output.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.reader(handle))

        self.assertEqual(rows[1][3], "Snapshot ledger title")

    def test_install_stage_keeps_only_current_pack_snapshot(self):
        results = self.root / "evals" / "results"
        results.mkdir(parents=True)
        current = results / "pack-validation-1.7.1.json"
        old = results / "pack-validation-1.7.0.json"
        current.write_text("{}", encoding="utf-8")
        old.write_text("{}", encoding="utf-8")

        prune_stale_pack_snapshots(self.root, "1.7.1")

        self.assertTrue(current.exists())
        self.assertFalse(old.exists())


if __name__ == "__main__":
    unittest.main()
