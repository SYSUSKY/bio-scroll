"""2.2.5: manifest ambiguity, export verification labels, batch rollback, recovery state."""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document

from bio_scroll.core import outputs as outputs_module
from bio_scroll.core.export_guard import ExportGuardError, check_exportable
from bio_scroll.core.outputs import staged_batch
from bio_scroll.exporters import docx as docx_exporter
from bio_scroll.exporters import metadata as metadata_exporter
from bio_scroll.records import lifecycle, manifest, project, transactions

FIXTURES = Path(__file__).parent / "fixtures"
RID = "LAB-20261212-01"


class ManifestDuplicatePathTests(unittest.TestCase):
    def test_validate_manifest_rejects_normalized_duplicates(self):
        data = {
            "record_id": RID,
            "entries": [
                {"record_id": RID, "file_path": "data/a.csv", "sample_id": "S1"},
                {"record_id": RID, "file_path": "./data/a.csv", "sample_id": "S2"},
            ],
        }
        with self.assertRaisesRegex(ValueError, "MANIFEST_DUPLICATE_PATH"):
            manifest.validate_manifest(data)

    def test_merge_rejects_duplicate_old_entries(self):
        old = {
            "record_id": RID,
            "entries": [
                {"record_id": RID, "file_path": "data/a.csv", "sample_id": "S1", "notes": "A"},
                {"record_id": RID, "file_path": "./data/a.csv", "sample_id": "S2", "notes": "B"},
            ],
        }
        new = {
            "record_id": RID,
            "entries": [{"record_id": RID, "file_path": "data/a.csv", "sample_id": "S1"}],
        }
        with self.assertRaisesRegex(ValueError, "MANIFEST_DUPLICATE_PATH"):
            manifest._merge_manual_entries(old, new)

    def test_diff_rejects_duplicate_entries(self):
        old = {
            "record_id": RID,
            "entries": [
                {"record_id": RID, "file_path": "data/a.csv", "sample_id": "S1"},
                {"record_id": RID, "file_path": "./data/a.csv", "sample_id": "S2"},
            ],
        }
        new = {
            "record_id": RID,
            "entries": [{"record_id": RID, "file_path": "data/a.csv", "sample_id": "S1"}],
        }
        with self.assertRaisesRegex(ValueError, "MANIFEST_DUPLICATE_PATH"):
            manifest.diff_manifests(old, new)

    def test_build_manifest_rejects_two_spellings_of_same_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "data" / "result.csv").write_text("x", encoding="utf-8")
            record = root / "r.md"
            record.write_text(
                "---\nrecord_id: LAB-20261227-01\nsample_ids: S1\n---\n"
                "# t\nfiles: data/result.csv\nfiles: ./data/result.csv\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "MANIFEST_DUPLICATE_PATH"):
                manifest.build_manifest(record, root / "manifest.json")

    def test_refresh_dry_run_rejects_ambiguous_existing_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "data" / "a.csv").write_text("x", encoding="utf-8")
            record = root / "r.md"
            record.write_text(
                "---\nrecord_id: LAB-20261227-01\nsample_ids: S1\n---\n# t\nfiles: data/a.csv\n",
                encoding="utf-8",
            )
            target = root / "manifest.json"
            target.write_text(json.dumps({
                "record_id": "LAB-20261227-01",
                "entries": [
                    {"record_id": "LAB-20261227-01", "file_path": "data/a.csv", "sample_id": "S1"},
                    {"record_id": "LAB-20261227-01", "file_path": "./data/a.csv", "sample_id": "S1"},
                ],
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "MANIFEST_DUPLICATE_PATH"):
                manifest.refresh_manifest(record, target, dry_run=True)


class _FinalizedProject(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        project.init_project(self.root)
        self.record = self.root / "experiments" / "good.md"
        shutil.copyfile(FIXTURES / "records" / "good-cell-culture.md", self.record)
        shutil.copyfile(FIXTURES / "records" / "data-manifest.json", self.root / "experiments" / "data-manifest.json")
        shutil.copyfile(FIXTURES / "data" / "example-cell-culture.tif", self.root / "data" / "example-cell-culture.tif")
        lifecycle.finalize(self.record, "Reviewer", "2.2.5 regression")
        self.marker = self.record.parent / ".bioscroll" / "final" / f"{RID}.json"


class ExportVerificationTests(_FinalizedProject):
    def test_metadata_json_records_verified_status(self):
        out = self.root / "verified.json"
        metadata_exporter.main(["--record", str(self.record), "--out", str(out)])
        metadata = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(metadata["export_verification"], {"status": "verified", "issues": []})

    def test_metadata_and_csv_carry_unverified_status(self):
        self.record.write_text(self.record.read_text(encoding="utf-8") + "\nDrifted line\n", encoding="utf-8")
        out = self.root / "drifted.json"
        metadata_exporter.main(["--record", str(self.record), "--out", str(out), "--allow-unverified"])
        metadata = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(metadata["export_verification"]["status"], "unverified_copy")
        self.assertIn("FINAL_HASH_MISMATCH", metadata["export_verification"]["issues"][0])

        prefix = self.root / "drifted"
        metadata_exporter.main([
            "--record", str(self.record), "--format", "csv", "--out", str(prefix), "--allow-unverified",
        ])
        with (prefix.with_suffix(".record.csv")).open(encoding="utf-8-sig", newline="") as handle:
            rows = list(__import__("csv").DictReader(handle))
        self.assertTrue(rows)
        self.assertEqual(rows[0]["export_verification_status"], "unverified_copy")
        self.assertIn("FINAL_HASH_MISMATCH", rows[0]["export_verification_issues"])

    def test_word_export_marks_unverified_copy(self):
        self.record.write_text(self.record.read_text(encoding="utf-8") + "\nDrifted line\n", encoding="utf-8")
        out = self.root / "drifted.docx"
        docx_exporter.main([str(self.record), "-o", str(out), "--no-template", "--allow-unverified"])
        text = "\n".join(p.text for p in Document(out).paragraphs)
        self.assertIn("未核验副本", text)
        self.assertIn("FINAL_HASH_MISMATCH", text)

    def test_legacy_final_without_marker_is_distinct_status(self):
        self.marker.unlink()
        with self.assertRaises(ExportGuardError):
            check_exportable(self.record)
        status = check_exportable(self.record, allow_unverified=True)
        self.assertEqual(status["status"], "legacy_unverified")
        self.assertIn("FINAL_MARKER_MISSING", status["issues"][0])


class StagedBatchRollbackTests(unittest.TestCase):
    def test_second_publish_failure_rolls_back_first_target(self):
        real_publish = outputs_module._publish
        calls = []

        def fail_second(source, target):
            calls.append(target.name)
            if len(calls) == 2:
                raise OSError("second publish failed")
            return real_publish(source, target)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, second = root / "a.csv", root / "b.csv"
            with (
                patch.object(outputs_module, "_publish", side_effect=fail_second),
                self.assertRaisesRegex(OSError, "second publish failed"),
                staged_batch([first, second]) as staged,
            ):
                staged[first].write_text("a", encoding="utf-8")
                staged[second].write_text("b", encoding="utf-8")
            self.assertFalse(first.exists())
            self.assertFalse(second.exists())

    def test_publish_never_overwrites_file_created_after_preflight(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, second = root / "a.csv", root / "b.csv"
            with (
                self.assertRaisesRegex(FileExistsError, "OUTPUT_EXISTS"),
                staged_batch([first, second]) as staged,
            ):
                staged[first].write_text("a", encoding="utf-8")
                staged[second].write_text("b", encoding="utf-8")
                second.write_text("other writer", encoding="utf-8")
            self.assertFalse(first.exists())
            self.assertEqual(second.read_text(encoding="utf-8"), "other writer")


class TransactionRecoveryStateTests(_FinalizedProject):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        project.init_project(self.root)
        self.record = self.root / "experiments" / "good.md"
        shutil.copyfile(FIXTURES / "records" / "good-cell-culture.md", self.record)
        shutil.copyfile(FIXTURES / "records" / "data-manifest.json", self.root / "experiments" / "data-manifest.json")
        shutil.copyfile(FIXTURES / "data" / "example-cell-culture.tif", self.root / "data" / "example-cell-culture.tif")

    def test_commit_state_write_failure_records_recovery_required(self):
        real_update = transactions.update_transaction_state

        def fail_commit(root, transaction_id, state, *, completed=False):
            if state == "committed":
                raise OSError("transaction state write failed")
            return real_update(root, transaction_id, state, completed=completed)

        with patch("bio_scroll.records.lifecycle.update_transaction_state", side_effect=fail_commit), self.assertRaises(OSError):
            lifecycle.finalize(self.record, "Reviewer", "commit state failure")
        listing = transactions.list_transactions(self.root)
        self.assertEqual([item["state"] for item in listing["transactions"]], ["recovery_required"])
        self.assertIn("status: 定稿", self.record.read_text(encoding="utf-8"))
        self.assertTrue((self.record.parent / ".bioscroll" / "final" / f"{RID}.json").exists())

    def test_failure_before_mutation_stays_aborted(self):
        with patch("bio_scroll.records.lifecycle.atomic_write_text", side_effect=OSError("record write failed")), self.assertRaises(OSError):
            lifecycle.finalize(self.record, "Reviewer", "record write failure")
        listing = transactions.list_transactions(self.root)
        self.assertEqual([item["state"] for item in listing["transactions"]], ["aborted"])

    def test_update_state_fails_loudly_when_manifest_missing(self):
        with self.assertRaisesRegex(ValueError, "TRANSACTION_MANIFEST_MISSING"):
            transactions.update_transaction_state(self.root, "missing-id", "aborted")

    def test_update_state_fails_loudly_when_manifest_invalid(self):
        txn_dir = self.root / ".bioscroll" / "transactions"
        txn_dir.mkdir(parents=True)
        (txn_dir / "broken.json").write_text("{not valid json", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "TRANSACTION_MANIFEST_INVALID"):
            transactions.update_transaction_state(self.root, "broken", "aborted")


if __name__ == "__main__":
    unittest.main()