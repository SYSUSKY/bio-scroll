"""Exercise the public commands and their shared, local-only integrity checks."""
from __future__ import annotations

import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from bio_scroll import cli
from bio_scroll.records import (
    handoff,
    ledger_reconcile,
    lifecycle,
    manifest,
    project,
    transactions,
)
from bio_scroll.records.history_chain import project_chain
from bio_scroll.records.project_snapshot import load_snapshot
from bio_scroll.records.workspace import LEDGER_NAME

FIXTURES = Path(__file__).parent / "fixtures"


class LocalIntegrityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.root = self.home / "project"
        project.init_project(self.root)
        self.ledger = self.root / LEDGER_NAME
        self.record = self.root / "experiments" / "record.md"
        self.linked = self.record.with_name("data-manifest.json")
        shutil.copyfile(FIXTURES / "records/good-cell-culture.md", self.record)
        shutil.copyfile(FIXTURES / "records/data-manifest.json", self.linked)
        shutil.copytree(FIXTURES / "data", self.root / "data", dirs_exist_ok=True)

    def command(self, *args):
        output = io.StringIO()
        with redirect_stderr(output), redirect_stdout(output):
            status = cli.main(list(map(str, args)))
        return status, output.getvalue()

    def test_rollback_checks_the_snapshot_bytes_before_writing(self):
        marker = lifecycle.finalize(self.record, "Test", "Review")
        txn = transactions.list_transactions(self.root)["transactions"][0]
        pre = Path(txn["snapshots"][0]["path"])
        original = pre.read_bytes()
        live = (self.record.read_bytes(), marker.read_bytes(), self.ledger.read_bytes())
        for damaged in (b"", original[:-1], original + b"\n"):
            with self.subTest(size=len(damaged)):
                pre.write_bytes(damaged)
                report = transactions.inspect_transaction(self.record, txn["transaction_id"])
                self.assertFalse(report["rollback_possible"])
                self.assertIn("TRANSACTION_CONFLICT", {issue["code"] for issue in report["issues"]})
                with self.assertRaisesRegex(ValueError, "TRANSACTION_CONFLICT"):
                    transactions.rollback_transaction(self.record, txn["transaction_id"], apply=True)
                self.assertEqual(live, (self.record.read_bytes(), marker.read_bytes(), self.ledger.read_bytes()))

    def test_missing_post_snapshot_blocks_completion(self):
        lifecycle.finalize(self.record, "Test", "Review")
        txn = transactions.list_transactions(self.root)["transactions"][0]
        Path(txn["snapshots"][-1]["path"]).unlink()
        with self.assertRaisesRegex(ValueError, "TRANSACTION_NOT_COMPLETABLE"):
            transactions.complete_transaction(self.record, txn["transaction_id"], apply=True)

    def test_interrupted_amend_completes_without_a_final_marker(self):
        ledger_reconcile.apply_reconcile(self.root, ledger_reconcile.plan_reconcile(self.root))
        marker = lifecycle.finalize(self.record, "Test", "Review")
        old_ledger = self.ledger.read_bytes()
        lifecycle.amend(self.record, "Test", "Correction")
        txn = next(t for t in transactions.list_transactions(self.root)["transactions"] if t["operation"] == "amend")
        tid = txn["transaction_id"]
        transactions.update_transaction_state(self.root, tid, "pending")
        self.ledger.write_bytes(old_ledger)
        preview = transactions.complete_transaction(self.record, tid)
        self.assertTrue(preview["complete_possible"])
        self.assertEqual(self.ledger.read_bytes(), old_ledger)
        result = transactions.complete_transaction(self.record, tid, apply=True)
        self.assertEqual(result["state"], "committed")
        self.assertFalse(marker.exists())
        self.assertIn("待复核", self.ledger.read_text(encoding="utf-8-sig"))

    def test_refresh_cannot_replace_inputs_or_invalid_json(self):
        self.record.write_text(
            "---\nrecord_id: LAB-20261212-01\nsample_ids: S1\n---\n# Note\nsource.csv\n",
            encoding="utf-8",
        )
        raw = self.record.with_name("source.csv")
        raw.write_bytes(b"data\n")
        self.linked.write_bytes(b"{")
        for target in (self.record, raw, self.linked):
            with self.subTest(path=target.name):
                before = target.read_bytes()
                code, _ = self.command("manifest", "refresh", "--record", self.record, "--out", target, "--apply")
                self.assertEqual(code, 1)
                self.assertEqual(target.read_bytes(), before)
                self.assertFalse((self.record.parent / ".bioscroll").exists())

    def test_force_init_preserves_a_finalized_manifest(self):
        lifecycle.finalize(self.record, "Test", "Review")
        original = self.linked.read_bytes()
        code, report = self.command("manifest", "init", "--record", self.record, "--out", self.linked, "--force")
        self.assertEqual(code, 1)
        self.assertIn("MANIFEST_REFRESH_FINALIZED", report)
        self.assertEqual(self.linked.read_bytes(), original)
        with self.assertRaisesRegex(ValueError, "MANIFEST_REFRESH_FINALIZED"):
            manifest.init_manifest(self.record, self.linked)

    def test_duplicate_records_block_reconciliation_and_report_both_paths(self):
        other = self.record.with_name("copy.md")
        shutil.copyfile(self.record, other)
        snapshot = load_snapshot(self.root)
        self.assertIsNone(snapshot.record_by_id("LAB-20261212-01"))
        plan = ledger_reconcile.plan_reconcile(self.root, snapshot=snapshot)
        self.assertEqual(plan["changes"], [])
        conflict = plan["conflicts"][0]
        self.assertEqual(conflict["code"], "LEDGER_DUPLICATE_ID")
        self.assertEqual(set(conflict["paths"]), {"experiments/record.md", "experiments/copy.md"})
        original = self.ledger.read_bytes()
        with self.assertRaisesRegex(ValueError, "LEDGER_RECONCILE_CONFLICT"):
            ledger_reconcile.apply_reconcile(self.root, plan)
        self.assertEqual(self.ledger.read_bytes(), original)

    def test_new_duplicate_after_preview_stops_apply(self):
        plan = ledger_reconcile.plan_reconcile(self.root)
        shutil.copyfile(self.record, self.record.with_name("second.md"))
        with self.assertRaisesRegex(ValueError, "LEDGER_RECONCILE_STALE"):
            ledger_reconcile.apply_reconcile(self.root, plan)

    def test_unreadable_markdown_stops_both_output_modes_and_rebuild(self):
        (self.root / "broken.md").write_bytes(b"\xff")
        target = self.home / "out.csv"
        before = self.ledger.read_bytes()
        for command in (
            ("validate", self.root), ("validate", self.root, "--json"),
            ("rebuild", self.root, "--out", target),
        ):
            code, output = self.command(*command)
            self.assertEqual(code, 1)
            self.assertIn("RECORD_SCAN_ERROR", output)
        self.assertFalse(target.exists())
        code, _ = self.command("ledger", "reconcile", self.root, "--apply")
        self.assertEqual(code, 1)
        self.assertEqual(before, self.ledger.read_bytes())

    def test_handoff_verifies_an_external_archive_against_live_contents(self):
        archive = self.home / "project.zip"
        project.backup(self.root, archive)
        code, output = self.command("handoff", self.root, "--backup", archive, "--json")
        report = json.loads(output)
        self.assertEqual(code, 0, report["issues"])
        self.assertEqual(report["summary"]["verified_backups"], 1)
        self.assertEqual(report["sections"]["backup"]["status"], "verified")
        (self.root / "extra.txt").write_bytes(b"new")
        report = handoff.build_report(self.root, backup_path=archive, strict=True)
        self.assertEqual(report["sections"]["backup"]["status"], "outdated")
        self.assertFalse(report["passed"])
        archive.write_bytes(b"invalid zip")
        report = handoff.build_report(self.root, backup_path=archive)
        self.assertFalse(report["passed"])
        self.assertEqual(report["sections"]["backup"]["status"], "invalid")

    def test_transaction_index_is_scoped_to_one_scan(self):
        lifecycle.finalize(self.record, "Test", "Review")
        other = self.record.with_name("second.md")
        other.write_text("---\nrecord_id: LAB-20261212-02\n---\n", encoding="utf-8")
        with patch("bio_scroll.records.project_snapshot.build_transaction_index",
                   wraps=transactions.build_transaction_index) as build:
            project_chain(self.root)
            self.assertEqual(build.call_count, 1)
            project_chain(self.root)
            self.assertEqual(build.call_count, 2)

    def test_handoff_reads_each_manifest_once_per_run(self):
        lifecycle.finalize(self.record, "Test", "Review")
        with self.record.open("a", encoding="utf-8") as handle:
            handle.write("\n补充说明。\n")
        lifecycle.amend(self.record, "Test", "Review", allow_drift=True)
        snapshot = load_snapshot(self.root)
        handoff.build_report(self.root, snapshot=snapshot)
        self.assertEqual(snapshot.transaction_index_builds, 1)
        self.assertEqual(snapshot.transaction_manifest_reads, 2)
        self.assertEqual(snapshot.history_dir_walks, 1)

    def test_bad_marker_is_local_to_one_record_in_handoff(self):
        marker = lifecycle.finalize(self.record, "Test", "Review")
        marker.write_bytes(b"{")
        report = handoff.build_report(self.root)
        self.assertFalse(report["passed"])
        self.assertIn("FINAL_MARKER_INVALID", {issue["code"] for issue in report["issues"]})
