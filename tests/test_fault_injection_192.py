"""1.9.2: interrupted writes do not silently produce a completed transaction."""
from __future__ import annotations

import csv
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bio_scroll.records import lifecycle, project, transactions

FIXTURES = Path(__file__).parent / "fixtures"
RID = "LAB-20261212-01"
TITLE = "20261212——示例细胞系换液与状态观察"


class FaultInjection192Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.root = self.home / "故障 项目"
        self.record = self.root / "experiments" / "sample.md"
        self.manifest = self.root / "experiments" / "data-manifest.json"
        self.ledger = self.root / "lab-ledger.csv"
        self.marker = self.record.parent / ".bioscroll" / "final" / f"{RID}.json"
        project.init_project(self.root)
        shutil.copyfile(FIXTURES / "records/good-cell-culture.md", self.record)
        shutil.copyfile(FIXTURES / "records/data-manifest.json", self.manifest)
        shutil.copytree(FIXTURES / "data", self.root / "data", dirs_exist_ok=True)
        with self.ledger.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["记录编号", "日期", "实验类型", "实验名称", "实验人", "状态", "文件路径", "备注"])
            writer.writerow([RID, "2026-12-12", "细胞培养", TITLE, "匿名记录人", "草稿",
                             "experiments/sample.md", "保留"])

    def _state(self):
        listing = transactions.list_transactions(self.root)
        return [item["state"] for item in listing["transactions"]]

    def test_record_write_failure_keeps_record_and_no_commit(self):
        before = self.record.read_bytes()
        with patch("bio_scroll.records.lifecycle.atomic_write_text", side_effect=OSError("record write failed")), self.assertRaises(OSError):
            lifecycle.finalize(self.record, "匿名维护者", "复核")
        self.assertEqual(self.record.read_bytes(), before)
        self.assertFalse(self.marker.exists())
        self.assertNotIn("committed", self._state())

    def test_marker_write_failure_rolls_back_record(self):
        before = self.record.read_bytes()
        with patch("bio_scroll.records.lifecycle.write_final_marker", side_effect=OSError("marker write failed")), self.assertRaises(OSError):
            lifecycle.finalize(self.record, "匿名维护者", "复核")
        self.assertEqual(self.record.read_bytes(), before)
        self.assertFalse(self.marker.exists())
        self.assertNotIn("committed", self._state())

    def test_ledger_sync_failure_rolls_back_amend(self):
        lifecycle.finalize(self.record, "匿名维护者", "复核")
        final_record = self.record.read_bytes()
        final_marker = self.marker.read_bytes()
        with patch("bio_scroll.records.lifecycle.sync_status", side_effect=ValueError("ledger sync failed")), self.assertRaises(ValueError):
            lifecycle.amend(self.record, "匿名维护者", "修订")
        self.assertEqual(self.record.read_bytes(), final_record)
        self.assertEqual(self.marker.read_bytes(), final_marker)
        self.assertNotIn("committed", self._state()[-1:])

    def test_transaction_commit_failure_does_not_report_committed(self):
        real_update = transactions.update_transaction_state

        def fail_commit(root, transaction_id, state, *, completed=False):
            if state == "committed":
                raise OSError("transaction state write failed")
            return real_update(root, transaction_id, state, completed=completed)

        with patch("bio_scroll.records.lifecycle.update_transaction_state", side_effect=fail_commit), self.assertRaises(OSError):
            lifecycle.finalize(self.record, "匿名维护者", "复核")
        self.assertNotIn("committed", self._state())
        self.assertIn("status: 定稿", self.record.read_text(encoding="utf-8"))
        self.assertTrue(self.marker.exists())
