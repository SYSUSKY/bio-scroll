"""Reliability regression tests for BioScroll 1.6.1 patch work."""
from __future__ import annotations

import csv
import io
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import TestCase

from bio_scroll.records import doctor, ledger_reconcile, lifecycle, transactions
from bio_scroll.records import manifest as manifest_tool
from bio_scroll.records.handoff import build_report
from bio_scroll.records.history_chain import record_chain

FIXTURES = Path(__file__).parent / "fixtures"
ROOT = Path(__file__).resolve().parents[1]
RECORD_ID = "LAB-20261212-01"


class Reliability161Tests(TestCase):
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

    def tearDown(self):
        self.temp.cleanup()

    def _ledger(self, rows: list[list[str]], *, newline: str = "\n", header_extra: list[str] | None = None) -> Path:
        header = ["记录编号", "日期", "实验类型", "实验名称", "实验人", "状态", "文件路径", "备注"]
        if header_extra:
            header.extend(header_extra)
        output = io.StringIO(newline="")
        writer = csv.writer(output, lineterminator=newline)
        writer.writerow(header)
        writer.writerows(rows)
        path = self.project / "lab-ledger.csv"
        path.write_bytes(output.getvalue().encode("utf-8"))
        return path

    def _finalize(self) -> str:
        lifecycle.finalize(self.record, "Tester", "Complete review")
        return transactions.list_transactions(self.project)["transactions"][0]["transaction_id"]

    def _run(self, *args: str, expect: int | None = 0) -> subprocess.CompletedProcess:
        completed = subprocess.run(
            [sys.executable, "-m", "bio_scroll", *args],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )
        if expect is not None:
            self.assertEqual(completed.returncode, expect, completed.stderr or completed.stdout)
        return completed

    def test_rollback_refuses_external_edit(self):
        transaction_id = self._finalize()
        self.record.write_text(self.record.read_text(encoding="utf-8") + "\n外部追加\n", encoding="utf-8")
        inspection = transactions.inspect_transaction(self.record, transaction_id)
        self.assertEqual(inspection["live_matches"], "neither")
        self.assertFalse(inspection["rollback_possible"])
        with self.assertRaisesRegex(ValueError, "TRANSACTION_CONFLICT"):
            transactions.rollback_transaction(self.record, transaction_id, apply=True)
        self.assertIn("外部追加", self.record.read_text(encoding="utf-8"))

    def test_rollback_blocks_marker_edit(self):
        transaction_id = self._finalize()
        marker = self.project / "records" / ".bioscroll" / "final" / f"{RECORD_ID}.json"
        marker.write_bytes(marker.read_bytes() + b"\n")
        inspection = transactions.inspect_transaction(self.record, transaction_id)
        self.assertEqual(inspection["live_matches"], "neither")
        with self.assertRaisesRegex(ValueError, "TRANSACTION_CONFLICT"):
            transactions.rollback_transaction(self.record, transaction_id, apply=True)

    def test_rollback_blocks_manifest_edit(self):
        transaction_id = self._finalize()
        manifest = self.project / "records" / "data-manifest.json"
        manifest.write_bytes(manifest.read_bytes() + b"\n")
        inspection = transactions.inspect_transaction(self.record, transaction_id)
        self.assertEqual(inspection["live_matches"], "neither")
        with self.assertRaisesRegex(ValueError, "TRANSACTION_CONFLICT"):
            transactions.rollback_transaction(self.record, transaction_id, apply=True)

    def test_crlf_transaction_inspect_and_complete(self):
        self.record.write_bytes(self.record.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        transaction_id = self._finalize()
        inspection = transactions.inspect_transaction(self.record, transaction_id)
        self.assertEqual(inspection["live_matches"], "intended")
        self.assertTrue(inspection["complete_possible"])
        self.assertEqual(inspection["issues"], [])
        completed = transactions.complete_transaction(self.record, transaction_id, apply=True)
        self.assertEqual(completed["state"], "committed")

    def test_crlf_rollback_restores_original_bytes(self):
        self.record.write_bytes(self.record.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        original = self.record.read_bytes()
        transaction_id = self._finalize()
        transactions.rollback_transaction(self.record, transaction_id, apply=True)
        self.assertEqual(self.record.read_bytes(), original)

    def test_ledger_apply_preserves_lf_and_crlf(self):
        row = [RECORD_ID, "2026-12-12", "细胞培养", "示例细胞系换液", "匿名记录人", "草稿", "records/good-cell-culture.md", "备注"]
        for newline in ("\n", "\r\n"):
            ledger = self._ledger([row], newline=newline)
            plan = ledger_reconcile.plan_reconcile(self.project)
            self.assertEqual(plan["ledger_newline"], newline)
            ledger_reconcile.apply_reconcile(self.project, plan)
            data = ledger.read_bytes()
            if newline == "\r\n":
                self.assertIn(b"\r\n", data)
            else:
                self.assertNotIn(b"\r\n", data)

    def test_ledger_preserves_bom_and_row_order(self):
        header = "记录编号,日期,实验类型,实验名称,实验人,状态,文件路径,备注\r\n"
        rows = (
            "LAB-20261212-99,2026-12-12,细胞培养,未知,匿名记录人,取消,records/unknown.md,备注\r\n"
            f"{RECORD_ID},2026-12-12,细胞培养,标题,匿名记录人,草稿,records/good-cell-culture.md,备注\r\n"
        )
        ledger = self.project / "lab-ledger.csv"
        ledger.write_bytes(b"\xef\xbb\xbf" + (header + rows).encode("utf-8"))
        plan = ledger_reconcile.plan_reconcile(self.project)
        ledger_reconcile.apply_reconcile(self.project, plan)
        data = ledger.read_bytes()
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        parsed = list(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline="")))
        self.assertEqual([row[0] for row in parsed[1:]], ["LAB-20261212-99", RECORD_ID])
        self.assertIn(b"\r\n", data)

    def test_ledger_blocks_row_width_mismatch(self):
        self._ledger([[RECORD_ID, "2026-12-12", "细胞培养", "标题", "匿名", "草稿", "records/good-cell-culture.md", "备注", "多出来的一列"]])
        plan = ledger_reconcile.plan_reconcile(self.project)
        self.assertIn("LEDGER_ROW_INVALID", {item["code"] for item in plan["conflicts"]})
        with self.assertRaisesRegex(ValueError, "LEDGER_RECONCILE_CONFLICT"):
            ledger_reconcile.apply_reconcile(self.project, plan)

    def test_ledger_stale_plan_is_rejected(self):
        self._ledger([[RECORD_ID, "2026-12-12", "细胞培养", "标题", "匿名记录人", "草稿", "records/good-cell-culture.md", "备注"]])
        plan = ledger_reconcile.plan_reconcile(self.project)
        ledger = self.project / "lab-ledger.csv"
        ledger.write_bytes(ledger.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "LEDGER_RECONCILE_STALE"):
            ledger_reconcile.apply_reconcile(self.project, plan)

    def test_manifest_refresh_blocks_unresolved_sample_and_allows_opt_in(self):
        self.record.write_text(
            self.record.read_text(encoding="utf-8").replace('sample_ids: "S-01"', 'sample_ids: "S-01,S-02"'),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "MANIFEST_UNRESOLVED"):
            manifest_tool.refresh_manifest(self.record, apply=True)
        result = manifest_tool.refresh_manifest(self.record, apply=True, allow_unresolved=True)
        self.assertTrue(result["applied"])
        self.assertEqual(result["unresolved_sample_ids"], ["example-cell-culture.tif"])
        manifest = json.loads((self.project / "records" / "data-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["entries"][0]["sample_id"], "")

    def test_manifest_refresh_reports_missing_and_external(self):
        self.record.write_text(
            self.record.read_text(encoding="utf-8")
            + "\n外部参考: https://example.org/data.csv\n缺失文件: missing.csv\n",
            encoding="utf-8",
        )
        result = manifest_tool.refresh_manifest(self.record, dry_run=True)
        self.assertIn("https://example.org/data.csv", result["external_links"])
        self.assertIn("missing.csv", result["missing_files"])

    def test_manifest_refresh_snapshot_preserves_crlf_bytes(self):
        self.record.write_bytes(self.record.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        manifest_tool.refresh_manifest(self.record, apply=True)
        entries = lifecycle.history_entries(self.record)
        self.assertEqual(len(entries), 1)
        snapshot = Path(entries[0]["path"])
        self.assertEqual(snapshot.read_bytes(), self.record.read_bytes())

    def test_history_detects_missing_amend_snapshot(self):
        self._finalize()
        lifecycle.amend(self.record, "Tester", "Amend after review")
        chain = record_chain(self.record, self.project)
        self.assertEqual(chain["issues"], [])
        history = self.project / "records" / ".bioscroll" / "history" / RECORD_ID
        folders = sorted(path for path in history.iterdir() if path.is_dir())
        self.assertGreaterEqual(len(folders), 3)
        shutil.rmtree(folders[-1])
        chain = record_chain(self.record, self.project)
        self.assertIn("HISTORY_MISSING_INTERMEDIATE", {issue["code"] for issue in chain["issues"]})
        scan = doctor.scan(self.project, deep=True)
        self.assertIn("HISTORY_MISSING_INTERMEDIATE", {issue["code"] for issue in scan["issues"]})

    def test_handoff_lists_review_required_records(self):
        self.record.write_text(
            self.record.read_text(encoding="utf-8").replace("status: 草稿", "status: 待复核"),
            encoding="utf-8",
        )
        report = build_report(self.project)
        self.assertEqual(report["summary"]["review_required"], 1)
        self.assertEqual(report["sections"]["review_required"][0]["record_id"], RECORD_ID)

    def test_handoff_normalizes_ledger_conflicts_and_reports_scan_scope(self):
        self._ledger([[RECORD_ID, "2026-12-12", "细胞培养", "标题", "匿名", "定稿", "records/good-cell-culture.md", "备注"]])
        report = build_report(self.project)
        self.assertGreaterEqual(report["summary"]["ledger_conflicts"], 1)
        self.assertTrue(all("severity" in issue for issue in report["issues"]))
        self.assertIn("files_scanned", report["summary"])
        self.assertIn("scan_complete", report["summary"])
        completed = self._run("handoff", str(self.project), expect=1)
        self.assertNotIn("Traceback", completed.stderr)
        self.assertIn("LEDGER_FIELD_CONFLICT", completed.stdout)

    def test_cli_missing_directories_and_conflicting_modes(self):
        missing = self.root / "missing"
        payload = json.loads(self._run("transaction", "status", str(missing), "--json", expect=1).stdout)
        self.assertEqual(payload["error"], "PROJECT_NOT_FOUND")
        payload = json.loads(self._run("ledger", "check", str(missing), "--json", expect=1).stdout)
        self.assertEqual(payload["error"], "PROJECT_NOT_FOUND")
        payload = json.loads(self._run(
            "transaction", "inspect", str(self.project), "--transaction-id", "x", "--json", expect=1
        ).stdout)
        self.assertEqual(payload["error"], "RECORD_REQUIRED")
        self._run("transaction", "status", str(missing), "--dry-run", "--apply", expect=2)
        self._run("ledger", "check", str(missing), "--dry-run", "--apply", expect=2)

    def test_ledger_strict_requires_clean_plan(self):
        self._ledger([[RECORD_ID, "2026-12-12", "细胞培养", "标题", "匿名记录人", "草稿", "records/wrong-path.md", "备注"]])
        self._run("ledger", "check", str(self.project), "--json", expect=0)
        payload = json.loads(self._run("ledger", "check", str(self.project), "--strict", "--json", expect=1).stdout)
        self.assertGreaterEqual(len(payload["changes"]), 1)


if __name__ == "__main__":
    import unittest
    unittest.main()
