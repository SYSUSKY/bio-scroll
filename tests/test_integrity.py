"""Regression tests for portable records. Uses synthetic documents and temporary data."""
import io
import json
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import bioscroll
import check_record
import export_metadata
import manifest
import new_record
from record_io import record_files

FIXTURES = ROOT / "tests" / "fixtures" / "records"


class Integrity(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.note = self.root / "experiments" / "a.md"
        self.note.parent.mkdir()
        self.out = self.root / "manifests" / "list.json"
        self.out.parent.mkdir()
        self.fm = {"record_id": "LAB-20260102-01", "sample_ids": "S1"}

    def draft(self, names, ids="S1"):
        text = "---\nrecord_id: LAB-20260102-01\nsample_ids: " + ids + "\n---\n# Test\n" + names
        self.note.write_text(text, encoding="utf-8")
        return manifest.init_manifest(self.note, self.out)

    def test_different_directories_and_tamper(self):
        image = self.note.parent / "结果 1.tiff"
        image.write_bytes(b"abc")
        row, = self.draft("原始文件：" + chr(96) + image.name + chr(96))
        self.assertEqual(row["file_path"], "../experiments/结果 1.tiff")
        self.assertEqual(manifest.verify_manifest(self.out, self.fm)[0], 0)
        image.write_bytes(b"xyz")
        self.assertEqual(manifest.verify_manifest(self.out, self.fm)[0], 1)
        with self.assertRaisesRegex(ValueError, "HASH_MISMATCH"):
            export_metadata.build_metadata(self.note, self.out)

    def test_no_implicit_first_sample(self):
        entries = self.draft("A.csv\nB.csv", "S1； S2")
        self.assertEqual(["", ""], [e["sample_id"] for e in entries])
        with self.assertRaisesRegex(ValueError, "SAMPLE_UNRESOLVED"):
            manifest.checked_manifest(self.out)

    def test_cross_record_and_bad_sample(self):
        self.draft("a.csv")
        for field, value, code in [("record_id", "wrong", "MANIFEST_ID_MISMATCH"),
                                   ("sample_ids", "S2", "SAMPLE_MISMATCH")]:
            with self.assertRaisesRegex(ValueError, code):
                manifest.checked_manifest(self.out, {**self.fm, field: value})
        data = manifest.load_manifest(self.out)
        data["entries"][0]["record_id"] = "other"
        self.out.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "ENTRY_ID_MISMATCH"):
            manifest.checked_manifest(self.out)

    def test_empty_and_unreadable(self):
        self.out.write_text(
            json.dumps({"record_id": "LAB-20260102-01", "entries": [{"file_path": "keep.bin"}]}),
            encoding="utf-8",
        )
        before = self.out.read_bytes()
        with self.assertRaisesRegex(ValueError, "MANIFEST_EMPTY"):
            self.draft("nothing")
        self.assertEqual(self.out.read_bytes(), before)
        self.out.write_text("{", encoding="utf-8")
        for path in [self.out, self.root / "missing.json"]:
            with self.assertRaisesRegex(ValueError, "MANIFEST_READ_ERROR"):
                export_metadata.build_metadata(self.note, path)

    def test_paths(self):
        for name in ["结果.tif", "实验组 1.tiff", "data/test.tiff", "data/My File.csv",
                     "a.fasta", "a.fas", "analysis.py", r"C:\Docs\file.csv", "https://example.org/x.csv"]:
            self.assertEqual(manifest.files_in_text(name), [name])
        self.assertEqual(manifest.files_in_text("image.tif.bak"), [])
        self.assertEqual(manifest.detect_role("sensor.raw"), "raw")
        self.assertEqual(manifest.detect_role("main.R"), "script")

    def test_ledgerless_creation(self):
        argv = ["new_record.py", "--type", "default", "--date", "2026-01-02",
                "--title", "T", "--no-ledger", "--outdir", str(self.note.parent)]
        with patch.object(sys, "argv", argv), redirect_stdout(io.StringIO()):
            new_record.main()
            new_record.main()
        records = list(record_files(self.note.parent))
        self.assertEqual(sorted(f["record_id"] for _, f in records), ["LAB-20260102-01", "LAB-20260102-02"])
        out = self.root / "ledger.csv"
        bioscroll.rebuild(self.note.parent, records, out)
        self.assertIn("LAB-20260102-02", out.read_text(encoding="utf-8-sig"))

    def test_revisions_and_ids(self):
        original = (FIXTURES / "good-cell-culture.md").read_text(encoding="utf-8")
        original = original.replace("manifest: data-manifest.json", 'manifest: ""') + "\n## 修订历史\n\n更正笔误。\n"
        for rid, code in [("LAB-20261212-01", ""), ("LAB-20260101-01", "RECORD_DATE_MISMATCH"),
                          ("", "RECORD_ID_MISSING")]:
            self.note.write_text(original.replace("LAB-20261212-01", rid), encoding="utf-8")
            report = check_record.check_file(self.note, check_record.load_profiles(), True)
            if code:
                self.assertIn(code, " ".join(report.errors))
            else:
                self.assertEqual(report.errors, [])

    def test_duplicate_json(self):
        src = (FIXTURES / "good-cell-culture.md").read_text(encoding="utf-8")
        self.note.write_text(src.replace("manifest: data-manifest.json", 'manifest: ""'), encoding="utf-8")
        capture = io.StringIO()
        with (
            patch.object(sys, "argv", ["check", str(self.note), str(self.note), "--strict", "--json"]),
            redirect_stdout(capture),
            self.assertRaises(SystemExit) as caught,
        ):
            check_record.main()
        self.assertEqual(caught.exception.code, 1)
        result = json.loads(capture.getvalue())
        self.assertFalse(result["passed"])
        self.assertIn("DUPLICATE_ID", [e["code"] for e in result["records"][1]["errors"]])

    def test_header_manifest_and_fixture(self):
        ok = export_metadata.build_metadata(FIXTURES / "good-cell-culture.md", None)
        self.assertEqual(ok["manifest"]["record_id"], ok["record"]["record_id"])
        with self.assertRaisesRegex(ValueError, "MANIFEST_ID_MISMATCH"):
            export_metadata.build_metadata(FIXTURES / "good-myeloid.md", FIXTURES / "data-manifest.json")

    def test_plan_not_record(self):
        for doc_type in ("experiment-plan", "plan"):
            plan = self.note.parent / f"plan-{doc_type}.md"
            plan.write_text(
                f"---\ndoc_type: {doc_type}\nexperiment_type: Western blot\ndate: 2026-01-02\n---\n# Plan\n",
                encoding="utf-8",
            )
        record = self.note.parent / "record.md"
        record.write_text(
            "---\nrecord_id: LAB-20260102-01\ndate: 2026-01-02\nexperiment_type: Western blot\nrecorder: A\n---\n# Record\n",
            encoding="utf-8",
        )
        records = list(record_files(self.note.parent))
        self.assertEqual([path.name for path, _ in records], ["record.md"])
        out = self.root / "ledger.csv"
        bioscroll.rebuild(self.note.parent, records, out)
        text = out.read_text(encoding="utf-8-sig")
        self.assertIn("LAB-20260102-01", text)
        self.assertNotIn("plan-", text)

    def test_init_creates_plans(self):
        project = self.root / "project"
        output = io.StringIO()
        with redirect_stdout(output):
            bioscroll.run(["init", str(project)])
        for name in ("experiments", "plans", "data", "analysis"):
            self.assertTrue((project / name).is_dir(), name)
        ledger = project / "lab-ledger.csv"
        self.assertTrue(ledger.is_file())
        self.assertTrue(ledger.read_text(encoding="utf-8-sig").startswith("记录编号,日期,"))
        self.assertIn("Next:", output.getvalue())
        ledger.write_text("custom ledger\n", encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            bioscroll.run(["init", str(project)])
        self.assertEqual(ledger.read_text(encoding="utf-8"), "custom ledger\n")

    def test_resource_aliases(self):
        instrument = check_record.parse_resource_table(
            ["类别", "名称", "供应商/来源", "货号/编号", "型号"],
            [["仪器", "离心机", "示例厂商", "5810R", "5810R"]],
        )[0]
        self.assertEqual(instrument["version"], "5810R")
        self.assertEqual(check_record.resource_category(instrument), "instrument")
        self.assertEqual(check_record.missing_resource_fields(instrument, "instrument"), [])

        for version in ("", "V1"):
            reagent = check_record.parse_resource_table(
                ["类别", "名称", "供应商/来源", "货号/编号", "版本"],
                [["试剂", "示例试剂", "示例厂商", "R-001", version]],
            )[0]
            missing = check_record.missing_resource_fields(reagent, "reagent")
            if version:
                self.assertEqual(missing, [])
            else:
                self.assertIn("批号/克隆号或版本", missing)

    def test_lab_inventory_no_consent_text(self):
        text = (ROOT / "references/institution/lab-inventory.md").read_text(encoding="utf-8")
        for banned in ("公开边界", "实验室指纹", "公开前须确认", "实验室已同意"):
            self.assertNotIn(banned, text)
        self.assertNotIn("本实验室", text)

    def test_snapshot_excluded_from_scan(self):
        self.draft("a.csv")
        old = self.note.read_bytes()
        path = bioscroll.snapshot(self.note, "Editor", "Correct a typo")
        self.note.write_bytes(old + b"\n")
        self.assertEqual(path.read_bytes(), old)
        self.assertEqual(len(list(record_files(self.root))), 1)

    def test_original_positive_records(self):
        records = list(FIXTURES.glob("good-*.md"))
        records += [ROOT / "references/examples" / name for name in
                    ("compliant-record.md", "failed-control-record.md")]
        self.assertEqual(len(records), 6)
        for record in records:
            with self.subTest(record=record.name):
                result = check_record.check_file(record, check_record.load_profiles(), True)
                self.assertEqual(result.errors, [])

    def test_manifest_path_conflict(self):
        self.draft("a.csv")
        self.note.write_text(self.note.read_text(encoding="utf-8").replace(
            "sample_ids: S1", "sample_ids: S1\nmanifest: other.json"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "MANIFEST_PATH_MISMATCH"):
            export_metadata.build_metadata(self.note, self.out)

    def test_project_archive(self):
        self.draft("a.csv")
        archive = self.root / "backup.zip"
        dest = self.root / "restored"
        bioscroll.backup(self.note.parent, archive)
        with zipfile.ZipFile(archive) as source:
            self.assertIn("backup-manifest.json", source.namelist())
            manifest = json.loads(source.read("backup-manifest.json"))
            self.assertEqual(manifest["files"][0]["path"], "a.md")
            self.assertEqual(len(manifest["files"][0]["sha256"]), 64)
        bioscroll.restore(archive, dest)
        self.assertEqual((dest / self.note.name).read_bytes(), self.note.read_bytes())
        self.assertFalse((dest / "backup-manifest.json").exists())
        with self.assertRaises(FileExistsError):
            bioscroll.restore(archive, dest)

    def test_project_archive_rejects_tampered_member(self):
        self.draft("a.csv")
        archive = self.root / "backup.zip"
        tampered = self.root / "tampered.zip"
        bioscroll.backup(self.note.parent, archive)
        with zipfile.ZipFile(archive) as source, zipfile.ZipFile(tampered, "w") as target:
            for info in source.infolist():
                data = source.read(info.filename)
                if info.filename == "a.md":
                    data = data[:-1] + bytes([data[-1] ^ 0x01])
                target.writestr(info, data)
        with self.assertRaisesRegex(ValueError, "BACKUP_HASH_MISMATCH"):
            bioscroll.restore(tampered, self.root / "tampered-restored")

    def test_legacy_backup_without_manifest_requires_opt_in(self):
        archive = self.root / "legacy.zip"
        with zipfile.ZipFile(archive, "w") as target:
            target.writestr("old.txt", "old")
        dest = self.root / "legacy-restored"
        with self.assertRaisesRegex(ValueError, "BACKUP_MANIFEST_MISSING"):
            bioscroll.restore(archive, dest)
        self.assertFalse(dest.exists())
        bioscroll.restore(archive, dest, allow_legacy=True)
        self.assertEqual((dest / "old.txt").read_text(), "old")


if __name__ == "__main__":
    unittest.main()
