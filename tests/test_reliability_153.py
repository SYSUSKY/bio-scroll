"""Regression tests for the 1.5.3 data-protection upgrade."""
from __future__ import annotations

import csv
import io
import json
import shutil
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_record

from bio_scroll import cli
from bio_scroll.core.frontmatter import duplicate_frontmatter_keys
from bio_scroll.records import create as create_record
from bio_scroll.records import doctor, manifest, project
from bio_scroll.records.lifecycle import finalize, history_entries

FIXTURES = ROOT / "tests" / "fixtures"


def seed_project(root: Path) -> Path:
    """Create a minimal project with one valid, finalizable record."""
    experiments = root / "experiments"
    data = root / "data"
    experiments.mkdir(parents=True)
    data.mkdir()
    shutil.copyfile(FIXTURES / "records" / "good-cell-culture.md", experiments / "good.md")
    shutil.copyfile(FIXTURES / "records" / "data-manifest.json", experiments / "data-manifest.json")
    shutil.copyfile(FIXTURES / "data" / "example-cell-culture.tif", data / "example-cell-culture.tif")
    return experiments / "good.md"


def write_ledger(root: Path, rows: list[list[str]], header: list[str] | None = None) -> Path:
    ledger = root / "lab-ledger.csv"
    with ledger.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header or [
            "记录编号", "日期", "实验类型", "实验名称", "实验人", "状态", "文件路径", "备注",
        ])
        writer.writerows(rows)
    return ledger


class Reliability153(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"

    def test_backup_failure_leaves_no_archive(self):
        self.root.mkdir()
        (self.root / "a.txt").write_text("a", encoding="utf-8")
        (self.root / "b.txt").write_text("b", encoding="utf-8")
        archive = Path(tempfile.mkdtemp()) / "backup.zip"
        self.addCleanup(shutil.rmtree, archive.parent, True)
        real_open = zipfile.ZipFile.open
        calls = {"count": 0}

        def flaky(self, *args, **kwargs):
            calls["count"] += 1
            if calls["count"] >= 2:
                raise OSError("simulated disk full")
            return real_open(self, *args, **kwargs)

        with mock.patch.object(zipfile.ZipFile, "open", flaky), self.assertRaises(OSError):
            project.backup(self.root, archive)
        self.assertFalse(archive.exists())
        self.assertEqual(list(archive.parent.glob(".*.partial")), [])

    def test_backup_excludes_runtime_directories(self):
        self.root.mkdir()
        (self.root / "a.txt").write_text("a", encoding="utf-8")
        transient = self.root / "nested" / ".revision-running"
        transient.mkdir(parents=True)
        (transient / "tmp.txt").write_text("tmp", encoding="utf-8")
        archive = Path(tempfile.mkdtemp()) / "backup.zip"
        self.addCleanup(shutil.rmtree, archive.parent, True)
        project.backup(self.root, archive)
        with zipfile.ZipFile(archive) as source:
            names = source.namelist()
        self.assertIn("a.txt", names)
        self.assertFalse(any(".bioscroll-record.lock" in name for name in names))
        self.assertFalse(any(".revision-running" in name for name in names))

    def test_restore_rejects_partial_and_cleans_failed_destination(self):
        self.root.mkdir()
        (self.root / "a.txt").write_text("a", encoding="utf-8")
        archive = Path(tempfile.mkdtemp()) / "backup.zip"
        self.addCleanup(shutil.rmtree, archive.parent, True)
        project.backup(self.root, archive)
        tampered = archive.parent / "tampered.zip"
        with zipfile.ZipFile(archive) as source, zipfile.ZipFile(tampered, "w") as target:
            for info in source.infolist():
                data = source.read(info.filename)
                if info.filename == "a.txt":
                    data = b"b"
                target.writestr(info, data)
        destination = self.root / "restored"
        with self.assertRaisesRegex(ValueError, "BACKUP_HASH_MISMATCH"):
            project.restore(tampered, destination)
        self.assertFalse(destination.exists())

        partial = archive.parent / "partial.zip"
        with zipfile.ZipFile(partial, "w") as target:
            target.writestr("only.txt", "only")
        with self.assertRaisesRegex(ValueError, "BACKUP_MANIFEST_MISSING"):
            project.restore(partial, destination)
        self.assertFalse(destination.exists())

    def test_manifest_empty_force_preserves_existing_bytes(self):
        record = self.root / "record.md"
        self.root.mkdir(exist_ok=True)
        record.write_text(
            "---\nrecord_id: LAB-20260102-01\nsample_ids: S1\n---\n# No files\n",
            encoding="utf-8",
        )
        out = self.root / "data-manifest.json"
        original = {
            "record_id": "LAB-20260102-01",
            "entries": [{"file_path": "keep.bin", "notes": "keep this"}],
        }
        out.write_text(json.dumps(original), encoding="utf-8")
        before = out.read_bytes()
        with redirect_stdout(io.StringIO()):
            status = cli.run([
                "manifest", "init", "--record", str(record), "--out", str(out), "--force",
            ])
        self.assertEqual(status, 1)
        self.assertEqual(out.read_bytes(), before)

    def test_manifest_force_keeps_manual_fields(self):
        self.root.mkdir()
        record = self.root / "record.md"
        record.write_text(
            "---\nrecord_id: LAB-20260102-01\nsample_ids: S1\n---\n"
            "# Test\n\n原始文件：a.csv\n",
            encoding="utf-8",
        )
        (self.root / "a.csv").write_text("v1", encoding="utf-8")
        out = self.root / "data-manifest.json"
        manifest.init_manifest(record, out)
        data = manifest.load_manifest(out)
        data["entries"][0]["notes"] = "manual note"
        data["entries"][0]["sample_id"] = "S1"
        out.write_text(json.dumps(data), encoding="utf-8")
        (self.root / "a.csv").write_text("v2", encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            status = cli.run([
                "manifest", "init", "--record", str(record), "--out", str(out), "--force",
            ])
        self.assertEqual(status, 0)
        merged = manifest.load_manifest(out)["entries"][0]
        self.assertEqual(merged["notes"], "manual note")
        self.assertEqual(merged["sample_id"], "S1")
        self.assertNotEqual(merged["sha256"], data["entries"][0]["sha256"])

    def test_manifest_output_cannot_replace_a_record_input(self):
        self.root.mkdir()
        record = self.root / "record.md"
        record.write_text(
            "---\nrecord_id: LAB-20260102-01\nsample_ids: S1\n---\n"
            "# Test\n\n原始文件：a.csv\n",
            encoding="utf-8",
        )
        (self.root / "a.csv").write_text("v1", encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            status = cli.run([
                "manifest", "init", "--record", str(record), "--out", str(self.root / "a.csv"), "--force",
            ])
        self.assertEqual(status, 1)
        self.assertEqual((self.root / "a.csv").read_text(encoding="utf-8"), "v1")

    def test_manifest_dry_run_reports_without_writing(self):
        self.root.mkdir()
        record = self.root / "record.md"
        record.write_text(
            "---\nrecord_id: LAB-20260102-01\nsample_ids: S1\n---\n"
            "# Test\n\n原始文件：a.csv\n",
            encoding="utf-8",
        )
        (self.root / "a.csv").write_text("v1", encoding="utf-8")
        out = self.root / "data-manifest.json"
        output = io.StringIO()
        with redirect_stdout(output):
            status = cli.run([
                "manifest", "init", "--record", str(record), "--out", str(out), "--dry-run",
            ])
        self.assertEqual(status, 0)
        self.assertIn("Dry run", output.getvalue())
        self.assertFalse(out.exists())

    def test_create_rolls_back_record_when_ledger_write_fails(self):
        experiments = self.root / "experiments"
        experiments.mkdir(parents=True)
        args = [
            "--type", "default", "--date", "2026-01-02", "--title", "T",
            "--outdir", str(experiments),
        ]
        with (
            mock.patch.object(create_record, "append_ledger", side_effect=OSError("disk full")),
            redirect_stdout(io.StringIO()),
            self.assertRaises(OSError),
        ):
            create_record.main(args)
        self.assertEqual(list(experiments.glob("*.md")), [])
        self.assertFalse((experiments / "lab-ledger.csv").exists())

        with redirect_stdout(io.StringIO()):
            create_record.main(args)
        records = list(experiments.glob("*.md"))
        self.assertEqual(len(records), 1)
        self.assertTrue((experiments / "lab-ledger.csv").is_file())
        self.assertIn("LAB-20260102-01", records[0].read_text(encoding="utf-8"))

    def test_doctor_checks_duplicate_status_and_path(self):
        record = seed_project(self.root)
        shutil.copyfile(record, record.with_name("other.md"))
        write_ledger(self.root, [
            ["LAB-20261212-01", "2026-12-12", "细胞培养", "示例", "匿名记录人", "定稿",
             "experiments/good.md", ""],
            ["LAB-20261212-01", "2026-12-12", "细胞培养", "示例", "匿名记录人", "定稿",
             "experiments/other.md", ""],
        ])
        report = doctor.scan(self.root)
        codes = {item["code"] for item in report["issues"]}
        self.assertIn("LEDGER_DUPLICATE_ID", codes)
        self.assertIn("LEDGER_STATUS_MISMATCH", codes)
        self.assertIn("LEDGER_PATH_MISMATCH", codes)

    def test_doctor_reports_incomplete_ledger_header(self):
        seed_project(self.root)
        write_ledger(self.root, [], header=["记录编号", "状态"])
        report = doctor.scan(self.root)
        self.assertIn("LEDGER_HEADER_INCOMPLETE", {item["code"] for item in report["issues"]})

    def test_duplicate_frontmatter_blocks_validation_and_finalize(self):
        record = seed_project(self.root)
        text = record.read_text(encoding="utf-8")
        record.write_text(text.replace("status: 草稿", "status: 草稿\nstatus: 草稿"), encoding="utf-8")
        self.assertEqual(duplicate_frontmatter_keys(record.read_text(encoding="utf-8")), ["status"])
        report = check_record.check_file(record, check_record.load_profiles(), True)
        self.assertIn("FRONTMATTER_DUPLICATE_KEY", {issue.code for issue in report.error_issues})
        with self.assertRaisesRegex(ValueError, "FINALIZATION_BLOCKED"):
            finalize(record, "Tester", "review")

    def test_failed_finalize_does_not_mark_snapshots_committed(self):
        record = seed_project(self.root)
        with (
            mock.patch("bio_scroll.records.lifecycle.sync_status", side_effect=OSError("ledger locked")),
            self.assertRaises(OSError),
        ):
            finalize(record, "Tester", "review")
        self.assertIn("status: 草稿", record.read_text(encoding="utf-8"))
        entries = history_entries(record)
        self.assertTrue(entries)
        self.assertNotIn("committed", {entry["state"] for entry in entries})

    def test_successful_finalize_marks_snapshots_committed(self):
        record = seed_project(self.root)
        finalize(record, "Tester", "review")
        entries = history_entries(record)
        self.assertEqual({entry["state"] for entry in entries}, {"committed"})
        self.assertEqual({entry["operation"] for entry in entries}, {"finalize"})


if __name__ == "__main__":
    unittest.main()
