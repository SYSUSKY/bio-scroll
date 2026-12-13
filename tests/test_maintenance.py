"""End-to-end checks for commands used together on an external project."""
from __future__ import annotations

import codecs
import csv
import io
import json
import shlex
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from bio_scroll import cli
from bio_scroll.core.frontmatter import parse_frontmatter
from bio_scroll.core.lifecycle import final_marker_path
from bio_scroll.exporters import metadata
from bio_scroll.records import doctor, lifecycle, manifest, project
from bio_scroll.records.discovery import record_files
from bio_scroll.records.doctor_output import _next_command
from bio_scroll.records.project_index import build_index
from bio_scroll.records.validate import check_file, load_profiles

FIXTURES = Path(__file__).parent / "fixtures"


class Maintenance(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.root = self.home / "项目 1"
        self.records = self.root / "experiments"
        self.ledger = self.root / "lab-ledger.csv"
        self.record = self.records / "sample.v2.md"
        self.manifest = self.records / "data-manifest.json"
        self.rid = "LAB-20261212-01"
        self.marker = final_marker_path(self.record, self.rid)
        project.init_project(self.root)

    def seed(self):
        shutil.copyfile(FIXTURES / "records/good-cell-culture.md", self.record)
        shutil.copyfile(FIXTURES / "records/data-manifest.json", self.manifest)
        shutil.copytree(FIXTURES / "data", self.root / "data", dirs_exist_ok=True)
        with self.ledger.open("a", encoding="utf-8", newline="") as f:
            csv.writer(f).writerow([self.rid, "2026-12-12", "", "", "", "草稿",
                                    "experiments/sample.v2.md", "keep, this note"])

    def rows(self):
        with self.ledger.open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def command(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli.run(list(map(str, args)))
        return code, out.getvalue()

    def test_existing_raw_csv_and_dotted_names(self):
        raw = self.record.with_suffix(".csv")
        raw.write_bytes(b"x,y\n1,2\n")
        self.record.write_text("---\nrecord_id: LAB-20261212-01\nsample_ids: S1\n"
                               "manifest: data-manifest.json\n---\n# Title\nsample.v2.csv\n",
                               encoding="utf-8")
        manifest.init_manifest(self.record, self.manifest)
        args = ["export", "--record", self.record, "--format", "csv", "--section", "record"]
        self.assertEqual(self.command(*args)[0], 0)
        self.assertTrue((self.records / "sample.v2.metadata.record.csv").is_file())
        with self.assertRaisesRegex(ValueError, "OUTPUT_CONFLICT"):
            self.command(*args, "--out", raw)
        with self.assertRaises(FileExistsError):
            self.command(*args)
        self.assertEqual(raw.read_bytes(), b"x,y\n1,2\n")
        self.assertEqual(manifest.verify_manifest(self.manifest)[0], 0)

    def test_preflight_and_other_exporters(self):
        self.seed()
        out = self.records / "bundle.v2"
        taken = self.records / "bundle.v2.tables.csv"
        taken.write_bytes(b"old")
        with self.assertRaises(FileExistsError):
            self.command("export", "--record", self.record, "--format", "csv", "--out", out)
        self.assertFalse((self.records / "bundle.v2.record.csv").exists())
        with self.assertRaises(FileExistsError):
            self.command("export", "--record", self.record, "--out", taken)
        with self.assertRaises(FileExistsError):
            self.command("word", self.record, "-o", taken)
        with self.assertRaises(FileExistsError):
            manifest.export_csv(self.manifest, taken)
        with self.assertRaisesRegex(ValueError, "OUTPUT_CONFLICT"):
            metadata.main(["--record", str(self.record), "--out", str(self.manifest)])
        self.assertEqual(taken.read_bytes(), b"old")

    def test_init_new_nested_and_project_lock(self):
        self.assertEqual(self.command("init", self.root)[0], 0)
        args = ["new", "--type", "default", "--date", "2026-01-02", "--title", "test", "--outdir"]
        for folder in (self.records, self.records / "A", self.records / "B"):
            self.assertEqual(self.command(*args, folder)[0], 0)
        self.assertEqual(list(self.root.rglob("lab-ledger.csv")), [self.ledger])
        self.assertEqual([r["记录编号"] for r in self.rows()],
                         [f"LAB-20260102-{i:02d}" for i in range(1, 4)])
        for row in self.rows():
            self.assertTrue((self.root / row["文件路径"]).is_file())
        self.assertTrue(doctor.scan(self.root, strict=True)["passed"])
        (self.root / ".bioscroll-record.lock").mkdir()
        with self.assertRaisesRegex(ValueError, "Another writer"):
            self.command(*args, self.records / "A")

    def test_old_ledger_ids_remain_reserved(self):
        old = self.records / "lab-ledger.csv"
        old.write_text("记录编号,备注\nLAB-20260102-03,cancelled\n", encoding="utf-8")
        before = old.read_bytes()
        self.command("new", "--type", "default", "--date", "2026-01-02",
                     "--title", "test", "--outdir", self.records / "sub")
        self.assertEqual(self.rows()[0]["记录编号"], "LAB-20260102-04")
        self.assertEqual(old.read_bytes(), before)

    def test_bom_line_endings_and_ledger(self):
        self.seed()
        clean = self.record.read_text(encoding="utf-8-sig")
        for bom in (b"", codecs.BOM_UTF8):
            for newline in ("\n", "\r\n"):
                with self.subTest(bom=bom, newline=newline):
                    original = bom + clean.replace("\n", newline).encode()
                    self.record.write_bytes(original)
                    lifecycle.finalize(self.record, "A", "review")
                    self.assertEqual(self.rows()[0]["状态"], "定稿")
                    for status in ("定稿", "待复核"):
                        if status == "待复核":
                            lifecycle.amend(self.record, "A", "revision")
                        raw = self.record.read_bytes()
                        self.assertTrue(raw.startswith(bom + b"---" + newline.encode()))
                        fields, body = parse_frontmatter(raw.decode())
                        self.assertEqual(fields["status"], status)
                        self.assertEqual(body, parse_frontmatter(original.decode())[1])
                        self.assertEqual(self.rows()[0]["状态"], status)
                        self.assertEqual(self.rows()[0]["备注"], "keep, this note")
                        self.assertEqual(len(list(record_files(self.root))), 1)
                        self.assertTrue(doctor.scan(self.root, deep=True, strict=True)["passed"])

    def test_failure_restores_live_bytes_and_marker(self):
        self.seed()
        before = self.record.read_bytes()
        with (
            patch.object(lifecycle, "write_final_marker", side_effect=OSError("disk full")),
            self.assertRaises(OSError),
        ):
            lifecycle.finalize(self.record, "A", "review")
        self.assertEqual(self.record.read_bytes(), before)
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.rows()[0]["状态"], "草稿")
        lifecycle.finalize(self.record, "A", "review")
        final, marker = self.record.read_bytes(), self.marker.read_bytes()
        with (
            patch.object(lifecycle, "sync_status", side_effect=OSError("read only")),
            self.assertRaises(OSError),
        ):
            lifecycle.amend(self.record, "A", "revision")
        self.assertEqual(self.record.read_bytes(), final)
        self.assertEqual(self.marker.read_bytes(), marker)
        self.assertEqual(self.rows()[0]["状态"], "定稿")
        self.assertTrue(doctor.scan(self.root, deep=True, strict=True)["passed"])

    def test_final_manifest_and_archive_verification(self):
        self.seed()
        before = self.manifest.read_bytes()
        lifecycle.finalize(self.record, "A", "review")
        final = lifecycle.history_entries(self.record)[-1]
        archived = Path(final["path"]).with_name("manifest.json")
        self.assertEqual(archived.read_bytes(), before)
        data = json.loads(before)
        row = data["entries"][0]
        raw = self.manifest.parent / row["file_path"]
        raw.write_bytes(b"new")
        row.update(size_bytes=3, sha256=manifest.sha256_file(raw))
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(manifest.verify_manifest(self.manifest)[0], 0)
        report = doctor.scan(self.root, deep=True, strict=True)
        self.assertIn("FINAL_MANIFEST_MISMATCH", {i["code"] for i in report["issues"]})
        issues = check_file(self.record, load_profiles(), True).error_issues
        self.assertIn("FINAL_MANIFEST_MISMATCH", {i.code for i in issues})
        with self.assertRaisesRegex(ValueError, "FINAL_MANIFEST_MISMATCH"):
            lifecycle.amend(self.record, "A", "review")
        archived.write_bytes(b"changed")
        self.assertIn("HISTORY_MANIFEST_MISMATCH", {i.code for i in lifecycle.verify_history(self.record)})

    def test_legacy_marker(self):
        self.seed()
        lifecycle.finalize(self.record, "A", "review")
        data = json.loads(self.marker.read_bytes())
        data.pop("manifest_sha256")
        self.marker.write_text(json.dumps(data), encoding="utf-8")
        self.assertTrue(doctor.scan(self.root, deep=True, strict=True)["passed"])
        lifecycle.amend(self.record, "A", "revision")

    def test_invalid_revision_metadata_is_reported(self):
        self.seed()
        lifecycle.finalize(self.record, "A", "review")
        entry = lifecycle.history_entries(self.record)[0]
        for invalid in (b"[]", b"null", b"\xff"):
            Path(entry["path"]).with_name("revision.json").write_bytes(invalid)
            for args in (("doctor", self.root), ("history", self.record, "--verify")):
                status, output = self.command(*args, "--json")
                self.assertEqual(status, 1)
                issues = json.loads(output)["issues"]
                self.assertIn("HISTORY_METADATA_INVALID", {i["code"] for i in issues})
            self.assertEqual(build_index(self.root)["summary"]["history_snapshots"], 1)

    def test_restore_for_comparison(self):
        self.seed()
        original = self.record.read_bytes()
        lifecycle.finalize(self.record, "A", "review")
        version = lifecycle.history_entries(self.record)[0]["version"]
        code, _ = self.command("restore-record", self.record, "--version", version, "--verify")
        self.assertEqual(code, 0)
        copy = self.records / ".bioscroll/restored" / self.rid / version / self.record.name
        self.assertEqual(copy.read_bytes(), original)
        self.assertEqual(build_index(self.root)["summary"]["records"], 1)
        self.assertTrue(doctor.scan(self.root, strict=True)["passed"])
        with self.assertRaisesRegex(ValueError, "OUTPUT_EXISTS"):
            lifecycle.restore_record(self.record, version)

    def test_doctor_commands_and_cli_errors(self):
        self.seed()
        for code in ("RECORD_DATE_MISMATCH", "DUPLICATE_ID"):
            suggestion = _next_command(code, str(self.root), "experiments/sample.v2.md")
            args = shlex.split(suggestion)[3:]
            self.assertEqual(self.command(*args)[0], 0)
        err = io.StringIO()
        with redirect_stderr(err):
            status, _ = self.command("manifest", "init", "--record", self.record, "--out", self.manifest)
        self.assertEqual(status, 1)
        self.assertIn("Manifest already exists", err.getvalue())

    def test_backup_restores_empty_directories(self):
        empty = self.root / "analysis/空 目录/sub"
        empty.mkdir(parents=True)
        dest = self.home / "restored"
        archive = self.home / "project.zip"
        project.backup(self.root, archive)
        project.restore(archive, dest)
        self.assertTrue((dest / empty.relative_to(self.root)).is_dir())
        self.assertTrue(all((dest / name).is_dir() for name in project.PROJECT_DIRS))
        self.assertEqual((dest / self.ledger.name).read_bytes(), self.ledger.read_bytes())
