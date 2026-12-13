"""Reliability regression tests for BioScroll 1.6.0 traceability work."""
from __future__ import annotations

import csv
import io
import json
import shutil
import tempfile
from pathlib import Path
from unittest import TestCase

from bio_scroll.records import ledger_reconcile, lifecycle, transactions
from bio_scroll.records import manifest as manifest_tool
from bio_scroll.records.handoff import build_report
from bio_scroll.records.history import snapshot
from bio_scroll.records.history_chain import project_chain, record_chain

FIXTURES = Path(__file__).parent / "fixtures"
RECORD_ID = "LAB-20261212-01"


class Traceability160Tests(TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.project = self.root / "project"
        self.project.mkdir()
        shutil.copytree(FIXTURES / "records", self.project / "records")
        for path in (self.project / "records").iterdir():
            if path.suffix == ".md" and path.name != "good-cell-culture.md":
                path.unlink()
        shutil.copytree(FIXTURES / "data", self.project / "data")
        self.record = self.project / "records" / "good-cell-culture.md"
        self._write_ledger([
            [RECORD_ID, "2026-12-12", "细胞培养", "示例细胞系换液", "匿名记录人", "草稿", "records/good-cell-culture.md", "人工备注", "人工列"],
        ])

    def tearDown(self):
        self.temp.cleanup()

    def _write_ledger(self, rows: list[list[str]]) -> None:
        header = ["记录编号", "日期", "实验类型", "实验名称", "实验人", "状态", "文件路径", "备注", "人工列"]
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(header)
        writer.writerows(rows)
        (self.project / "lab-ledger.csv").write_text(output.getvalue(), encoding="utf-8")

    def test_transaction_finalize_completes_and_can_inspect(self):
        lifecycle.finalize(self.record, "Tester", "Complete review")
        listing = transactions.list_transactions(self.project)
        self.assertEqual(len(listing["transactions"]), 1)
        txn_id = listing["transactions"][0]["transaction_id"]
        inspection = transactions.inspect_transaction(self.record, txn_id)
        self.assertEqual(inspection["state"], "committed")
        self.assertTrue(inspection["complete_possible"])
        self.assertEqual(inspection["issues"], [])

    def test_transaction_rollback_restores_pre_state(self):
        lifecycle.finalize(self.record, "Tester", "Complete review")
        txn_id = transactions.list_transactions(self.project)["transactions"][0]["transaction_id"]
        result = transactions.rollback_transaction(self.record, txn_id, apply=True)
        self.assertEqual(result["state"], "aborted")
        marker = self.project / "records" / ".bioscroll" / f"{RECORD_ID}-final.json"
        self.assertFalse(marker.exists())
        self.assertIn("草稿", self.record.read_text(encoding="utf-8"))

    def test_legacy_snapshot_only_transaction_cannot_apply(self):
        txn_id = "legacy-transaction-id"
        snapshot(self.record, "Tester", "Legacy", transaction_id=txn_id, state="pending")
        inspection = transactions.inspect_transaction(self.record, txn_id)
        self.assertEqual(inspection["source"], "snapshot")
        self.assertFalse(inspection["rollback_possible"])
        self.assertFalse(inspection["complete_possible"])
        with self.assertRaisesRegex(ValueError, "TRANSACTION_MANIFEST_MISSING"):
            transactions.complete_transaction(self.record, txn_id, apply=True)

    def test_history_chain_links_marker_and_detects_orphan(self):
        lifecycle.finalize(self.record, "Tester", "Complete review")
        chain = record_chain(self.record, self.project)
        self.assertEqual(len(chain["snapshots"]), 2)
        self.assertTrue(chain["marker_linked_version"])
        self.assertEqual(chain["issues"], [])

        orphan = self.project / "records" / ".bioscroll" / "history" / "UNKNOWN-RID"
        orphan.mkdir(parents=True)
        project = project_chain(self.project)
        self.assertIn("UNKNOWN-RID", project["orphan_history_dirs"])
        self.assertIn("HISTORY_ORPHAN", {issue["code"] for issue in project["issues"]})

    def test_ledger_reconcile_preserves_manual_fields(self):
        ledger = self.project / "lab-ledger.csv"
        reader = csv.DictReader(io.StringIO(ledger.read_text(encoding="utf-8-sig")))
        rows = list(reader)
        rows[0]["文件路径"] = "records/wrong-path.md"
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=reader.fieldnames)
        writer.writeheader()
        writer.writerows(rows)
        ledger.write_text(output.getvalue(), encoding="utf-8")

        plan = ledger_reconcile.plan_reconcile(self.project)
        self.assertEqual(len(plan["changes"]), 1)
        self.assertEqual(plan["conflicts"], [])
        backup = ledger_reconcile.apply_reconcile(self.project, plan)
        self.assertIsNotNone(backup)

        updated = list(csv.DictReader(ledger.read_text(encoding="utf-8-sig").splitlines()))
        self.assertEqual(updated[0]["文件路径"], "records/good-cell-culture.md")
        self.assertEqual(updated[0]["备注"], "人工备注")
        self.assertEqual(updated[0]["人工列"], "人工列")

    def test_ledger_reconcile_blocks_unknown_row(self):
        ledger = self.project / "lab-ledger.csv"
        rows = list(csv.reader(ledger.read_text(encoding="utf-8-sig").splitlines()))
        rows.append(["LAB-20261212-99", "2026-12-12", "细胞培养", "未知", "匿名", "草稿", "records/missing.md", "", ""])
        output = io.StringIO(newline="")
        csv.writer(output).writerows(rows)
        ledger.write_text(output.getvalue(), encoding="utf-8")

        plan = ledger_reconcile.plan_reconcile(self.project)
        self.assertIn("LEDGER_ID_UNKNOWN", {issue["code"] for issue in plan["conflicts"]})
        with self.assertRaisesRegex(ValueError, "LEDGER_RECONCILE_CONFLICT"):
            ledger_reconcile.apply_reconcile(self.project, plan)

    def test_manifest_refresh_refuses_finalized_record(self):
        lifecycle.finalize(self.record, "Tester", "Complete review")
        with self.assertRaisesRegex(ValueError, "MANIFEST_REFRESH_FINALIZED"):
            manifest_tool.refresh_manifest(self.record, apply=True)

    def test_manifest_refresh_preserves_manual_notes(self):
        manifest_path = self.project / "records" / "data-manifest.json"
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        data["entries"][0]["file_path"] = "example-cell-culture.tif"
        data["entries"][0]["notes"] = "手动复核备注"
        manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

        result = manifest_tool.refresh_manifest(self.record, dry_run=True)
        self.assertEqual(result["preserved"], 1)
        self.assertEqual(result["conflicts"], [])

        applied = manifest_tool.refresh_manifest(self.record, apply=True)
        refreshed = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(refreshed["entries"][0]["notes"], "手动复核备注")
        self.assertTrue(applied["applied"])
        self.assertEqual(len(lifecycle.history_entries(self.record)), 1)

    def test_handoff_report_read_only_and_passes_clean_project(self):
        report = build_report(self.project)
        self.assertTrue(report["passed"])
        self.assertEqual(report["summary"]["records"], 1)
        self.assertGreaterEqual(report["summary"]["snapshots"], 0)
        self.assertTrue(report["actions"])
