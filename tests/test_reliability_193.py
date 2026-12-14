"""1.9.3: freshness, transaction recovery, and manifest migration boundary checks."""
from __future__ import annotations

import csv
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from bio_scroll.records import ledger_reconcile, lifecycle, manifest, transactions
from bio_scroll.records.project import init_project

FIXTURES = Path(__file__).parent / "fixtures"
RID = "LAB-20261212-01"


class LedgerFreshness193Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "project"
        self.root.mkdir()
        shutil.copytree(FIXTURES / "records", self.root / "records")
        for path in (self.root / "records").iterdir():
            if path.suffix == ".md" and path.name != "good-cell-culture.md":
                path.unlink()
        shutil.copytree(FIXTURES / "data", self.root / "data", dirs_exist_ok=True)
        self.record = self.root / "records" / "good-cell-culture.md"
        self._write_ledger()

    def _write_ledger(self) -> None:
        header = ["记录编号", "日期", "实验类型", "实验名称", "实验人", "状态", "文件路径", "备注"]
        row = [RID, "2026-12-12", "细胞培养", "示例细胞系换液", "匿名记录人", "草稿",
               "records/good-cell-culture.md", "人工备注"]
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(header)
        writer.writerow(row)
        (self.root / "lab-ledger.csv").write_bytes(output.getvalue().encode("utf-8"))

    def test_plan_locks_record_title(self):
        plan = ledger_reconcile.plan_reconcile(self.root)
        text = self.record.read_text(encoding="utf-8").replace(
            "# 20261212——示例细胞系换液与状态观察",
            "# 20261212——变更后的标题",
        )
        self.record.write_text(text, encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "LEDGER_RECONCILE_STALE"):
            ledger_reconcile.apply_reconcile(self.root, plan)

    def test_plan_locks_date_and_recorder(self):
        plan = ledger_reconcile.plan_reconcile(self.root)
        text = self.record.read_text(encoding="utf-8")
        text = text.replace("date: 2026-12-12", "date: 2026-12-13")
        text = text.replace("recorder: 匿名记录人", "recorder: 复核人")
        self.record.write_text(text, encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "LEDGER_RECONCILE_STALE"):
            ledger_reconcile.apply_reconcile(self.root, plan)

    def test_plan_locks_record_bytes_when_body_changes(self):
        plan = ledger_reconcile.plan_reconcile(self.root)
        text = self.record.read_text(encoding="utf-8") + "\n正文补充：一次独立复核记录。\n"
        self.record.write_text(text, encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "LEDGER_RECONCILE_STALE"):
            ledger_reconcile.apply_reconcile(self.root, plan)

    def test_reapply_unchanged_plan_succeeds(self):
        plan = ledger_reconcile.plan_reconcile(self.root)
        ledger_reconcile.apply_reconcile(self.root, plan)
        rebuilt = ledger_reconcile.plan_reconcile(self.root)
        self.assertIsNone(ledger_reconcile.apply_reconcile(self.root, rebuilt))

    def test_plan_captures_manifest_link_and_digest(self):
        plan = ledger_reconcile.plan_reconcile(self.root)
        entry = plan["records"][0]
        self.assertEqual(entry["record_id"], RID)
        self.assertEqual(entry["manifest"], "data-manifest.json")
        self.assertTrue(entry["record_sha256"])


class TransactionRecovery193Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "project"
        init_project(self.root)
        records = self.root / "records"
        records.mkdir(parents=True, exist_ok=True)
        self.record = records / "good-cell-culture.md"
        shutil.copyfile(FIXTURES / "records/good-cell-culture.md", self.record)
        shutil.copyfile(FIXTURES / "records/data-manifest.json", records / "data-manifest.json")
        shutil.copytree(FIXTURES / "data", self.root / "data", dirs_exist_ok=True)
        lifecycle.finalize(self.record, "Tester", "Complete review")
        self.txn_id = transactions.list_transactions(self.root)["transactions"][0]["transaction_id"]

    def _manifest(self) -> dict:
        path = transactions.txn_directory(self.root) / f"{self.txn_id}.json"
        return json.loads(path.read_text(encoding="utf-8-sig"))

    def _snapshot_path(self, inspection: dict, role: str) -> Path:
        version = next(ref["version"] for ref in self._manifest()["snapshots"] if ref["role"] == role)
        entry = next(item for item in inspection["snapshots"] if item["version"] == version)
        return Path(entry["path"])

    def test_missing_post_snapshot_blocks_complete_but_keeps_rollback(self):
        inspection = transactions.inspect_transaction(self.record, self.txn_id)
        post_path = self._snapshot_path(inspection, "post")
        post_path.unlink()
        (post_path.parent / "revision.json").unlink()

        recovered = transactions.inspect_transaction(self.record, self.txn_id)
        self.assertFalse(recovered["complete_possible"])
        self.assertTrue(recovered["rollback_possible"])
        self.assertIn("TRANSACTION_CONFLICT", {issue["code"] for issue in recovered["issues"]})

    def test_corrupt_pre_snapshot_blocks_rollback(self):
        inspection = transactions.inspect_transaction(self.record, self.txn_id)
        pre_path = self._snapshot_path(inspection, "pre")
        (pre_path.parent / "revision.json").write_text("{invalid", encoding="utf-8")

        recovered = transactions.inspect_transaction(self.record, self.txn_id)
        self.assertFalse(recovered["rollback_possible"])
        self.assertTrue(recovered["complete_possible"])
        self.assertIn("TRANSACTION_CONFLICT", {issue["code"] for issue in recovered["issues"]})

    def test_inspect_does_not_mutate_live_files(self):
        inspection = transactions.inspect_transaction(self.record, self.txn_id)
        files = [self.record]
        marker = self.record.parent / ".bioscroll" / f"{RID}-final.json"
        if marker.exists():
            files.append(marker)
        linked = self.root / "data-manifest.json"
        if linked.exists():
            files.append(linked)
        before = {path: path.read_bytes() for path in files}

        transactions.inspect_transaction(self.record, self.txn_id)
        transactions.inspect_transaction(self.record, self.txn_id)

        for path, raw in before.items():
            self.assertEqual(path.read_bytes(), raw)
        self.assertEqual(inspection["state"], "committed")


class ManifestMigration193Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "project"
        self.root.mkdir()
        shutil.copytree(FIXTURES / "records", self.root / "records")
        for path in (self.root / "records").iterdir():
            if path.suffix == ".md" and path.name != "good-cell-culture.md":
                path.unlink()
        shutil.copytree(FIXTURES / "data", self.root / "data", dirs_exist_ok=True)
        self.record = self.root / "records" / "good-cell-culture.md"

    def test_shared_raw_path_keeps_per_record_manifest_ownership(self):
        record2 = self.root / "records" / "second-record.md"
        text = self.record.read_text(encoding="utf-8").replace(RID, "LAB-20261212-02").replace("S-01", "S-02")
        record2.write_text(text, encoding="utf-8")

        old = {
            "record_id": RID,
            "entries": [{
                "record_id": RID,
                "sample_id": "S-01",
                "role": "raw",
                "file_path": "example-cell-culture.tif",
                "file_type": "tif",
                "size_bytes": 166,
                "sha256": "b02ffd57e632affc1f73fb3edd342d6b3a7b24f5a7957a1fbc9d62564e9aabae",
                "processed_from": "",
                "software_version": "",
                "notes": "记录A人工备注",
            }],
        }
        candidate2 = manifest.build_manifest(record2, record2.parent / "manifest-two.json")
        diff = manifest.diff_manifests(old, candidate2)
        self.assertEqual(diff["total"], 1)
        self.assertEqual(diff["changed"][0]["file_path"], "example-cell-culture.tif")
        changed_fields = {change["field"] for change in diff["changed"][0]["changes"]}
        self.assertIn("sample_id", changed_fields)
        self.assertIn("notes", changed_fields)
        self.assertEqual(old["entries"][0]["sample_id"], "S-01")
        self.assertEqual(old["entries"][0]["notes"], "记录A人工备注")
        self.assertEqual(candidate2["record_id"], "LAB-20261212-02")

    def test_manifest_entries_are_recognized_after_chinese_space_layout(self):
        moved = self.root / "实验 记录" / "中文 记录.md"
        moved.parent.mkdir(parents=True)
        shutil.copyfile(self.record, moved)
        linked = moved.parent / "data-manifest.json"
        shutil.copyfile(self.root / "records" / "data-manifest.json", linked)

        candidate = manifest.build_manifest(moved, linked)
        self.assertEqual(len(candidate["entries"]), 1)
        entry = candidate["entries"][0]
        self.assertEqual(entry["file_path"], "example-cell-culture.tif")
        self.assertEqual(entry["record_id"], RID)


if __name__ == "__main__":
    unittest.main()
