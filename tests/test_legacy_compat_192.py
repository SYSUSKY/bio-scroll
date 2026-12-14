"""1.9.2: anonymous legacy-style project remains readable, editable and recoverable."""
from __future__ import annotations

import csv
import hashlib
import shutil
import tempfile
import unittest
from pathlib import Path

from bio_scroll.records import doctor, history, lifecycle, project

FIXTURES = Path(__file__).parent / "fixtures"
RID = "LAB-20261212-01"
TITLE = "20261212——示例细胞系换液与状态观察"


class LegacyCompat192Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.root = self.home / "旧项目 副本"
        self.record = self.root / "experiments" / "中文 记录.md"
        self.manifest = self.root / "experiments" / "data-manifest.json"
        self.ledger = self.root / "lab-ledger.csv"
        project.init_project(self.root)
        self.record.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FIXTURES / "records/good-cell-culture.md", self.record)
        shutil.copyfile(FIXTURES / "records/data-manifest.json", self.manifest)
        shutil.copytree(FIXTURES / "data", self.root / "data", dirs_exist_ok=True)
        text = self.record.read_text(encoding="utf-8").replace(
            "manifest: data-manifest.json", "manifest_path: data-manifest.json"
        )
        self.record.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
        self._write_ledger()

    def _write_ledger(self):
        header = ["记录编号", "日期", "实验类型", "实验名称", "实验人", "状态", "文件路径", "备注", "自定义列"]
        row = [RID, "2026-12-12", "细胞培养", TITLE, "匿名记录人", "草稿",
               "experiments/中文 记录.md", "旧版人工备注", "旧版自定义值"]
        with self.ledger.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(header)
            writer.writerow(row)

    def test_legacy_record_can_finalize_amend_and_restore(self):
        original = self.record.read_bytes()
        history.snapshot(self.record, "旧版作者", "旧版修订")
        self.assertTrue(doctor.scan(self.root, deep=True, strict=True)["passed"])

        marker = lifecycle.finalize(self.record, "匿名维护者", "候选版复核")
        self.assertTrue(marker.is_file())
        self.assertIn("status: 定稿", self.record.read_text(encoding="utf-8"))
        self.assertTrue(doctor.scan(self.root, deep=True, strict=True)["passed"])

        lifecycle.amend(self.record, "匿名维护者", "候选版修订")
        self.assertIn("status: 待复核", self.record.read_text(encoding="utf-8"))
        entries = lifecycle.history_entries(self.record)
        self.assertGreaterEqual(len(entries), 3)
        pre = next(item for item in entries if item["sha256"] == hashlib.sha256(original).hexdigest())
        restored = self.home / "legacy-restored.md"
        lifecycle.restore_record(self.record, pre["version"], output=restored, verify=True)
        self.assertEqual(restored.read_bytes(), original)

        with self.ledger.open(encoding="utf-8-sig", newline="") as handle:
            row = next(csv.DictReader(handle))
        self.assertEqual(row["备注"], "旧版人工备注")
        self.assertEqual(row["自定义列"], "旧版自定义值")
