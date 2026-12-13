"""Regression tests for the 1.5.4 consistency and compatibility upgrade."""
from __future__ import annotations

import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_release

from bio_scroll.core.export_guard import check_exportable
from bio_scroll.core.outputs import staged_batch
from bio_scroll.records import doctor
from bio_scroll.records.association import link_manifest, scan_manifests
from bio_scroll.records.discovery import discover_records
from bio_scroll.records.lifecycle import finalize
from bio_scroll.records.project_index import build_index
from bio_scroll.release import update as update_skill

FIXTURES = ROOT / "tests" / "fixtures"


class Reliability154(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        self.root.mkdir()

    def seed_finalized(self) -> Path:
        experiments = self.root / "experiments"
        data = self.root / "data"
        experiments.mkdir()
        data.mkdir()
        record = experiments / "good.md"
        shutil.copyfile(FIXTURES / "records" / "good-cell-culture.md", record)
        shutil.copyfile(FIXTURES / "records" / "data-manifest.json", experiments / "data-manifest.json")
        shutil.copyfile(FIXTURES / "data" / "example-cell-culture.tif", data / "example-cell-culture.tif")
        finalize(record, "Reviewer", "1.5.4 regression")
        return record

    def test_export_guard_blocks_drift_and_allows_explicit_unverified_copy(self):
        record = self.seed_finalized()
        original = record.read_text(encoding="utf-8")
        record.write_text(original + "\nDrifted line\n", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "FINAL_HASH_MISMATCH"):
            check_exportable(record)

        result = check_exportable(record, allow_unverified=True)
        self.assertEqual(result["status"], "unverified_copy")
        self.assertIn("FINAL_HASH_MISMATCH", result["issues"][0])

    def test_manifest_link_dry_run_apply_and_mismatch_rejection(self):
        record = self.root / "record.md"
        record.write_text(
            "---\nrecord_id: LAB-20260102-01\nsample_ids: S1\nexperiment_type: Western blot\n---\n# Linked\n",
            encoding="utf-8",
        )
        manifest = self.root / "data-manifest.json"
        manifest.write_text(json.dumps({
            "record_id": "LAB-20260102-01",
            "entries": [{"record_id": "LAB-20260102-01", "file_path": "a.tif", "sample_id": "S1"}],
        }), encoding="utf-8")

        dry = link_manifest(record, manifest, dry_run=True)
        self.assertEqual(dry["target"], "data-manifest.json")
        self.assertFalse("manifest:" in record.read_text(encoding="utf-8"))

        linked = link_manifest(record, manifest)
        self.assertEqual(linked["target"], "data-manifest.json")
        self.assertIn("manifest: data-manifest.json", record.read_text(encoding="utf-8"))

        bad = self.root / "bad.json"
        bad.write_text(json.dumps({"record_id": "LAB-20260103-01", "entries": []}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "MANIFEST_ID_MISMATCH"):
            link_manifest(record, bad)

    def test_doctor_reports_loose_manifest(self):
        record = self.root / "record.md"
        record.write_text(
            "---\nrecord_id: LAB-20260102-01\nexperiment_type: Western blot\n---\n# Loose\n",
            encoding="utf-8",
        )
        loose = self.root / "loose-manifest.json"
        loose.write_text(json.dumps({
            "record_id": "LAB-20260102-01",
            "entries": [{"file_path": "x.tif", "sample_id": "S1"}],
        }), encoding="utf-8")
        report = doctor.scan(self.root)
        codes = [issue["code"] for issue in report["issues"]]
        self.assertIn("MANIFEST_UNLINKED", codes)
        self.assertEqual(scan_manifests(self.root)["loose"][0]["path"], "loose-manifest.json")

    def test_unreadable_record_does_not_abort_project_discovery(self):
        good = self.root / "good.md"
        good.write_text(
            "---\nrecord_id: LAB-20260102-01\nexperiment_type: Western blot\n---\n# Good\n",
            encoding="utf-8",
        )
        broken = self.root / "broken.md"
        broken.write_bytes(b"\xff\xfe bad unicode")

        discovery = discover_records(self.root)
        self.assertEqual(len(discovery["records"]), 1)
        self.assertEqual(discovery["files_failed"], 1)
        self.assertFalse(discovery["scan_complete"])

        report = doctor.scan(self.root)
        self.assertEqual(report["summary"]["files_failed"], 1)
        self.assertFalse(report["summary"]["scan_complete"])
        self.assertTrue(any(issue["code"] == "RECORD_FILE_UNREADABLE" for issue in report["issues"]))

        index = build_index(self.root)
        self.assertEqual(index["summary"]["records"], 1)
        self.assertEqual(index["summary"]["files_failed"], 1)
        self.assertFalse(index["summary"]["scan_complete"])

    def test_batch_csv_failure_leaves_no_targets(self):
        first = self.root / "first.csv"
        second = self.root / "second.csv"
        with self.assertRaisesRegex(RuntimeError, "second writer failed"), staged_batch([first, second], set()) as staged:
            staged[first].write_text("first", encoding="utf-8")
            raise RuntimeError("second writer failed")
        self.assertFalse(first.exists())
        self.assertFalse(second.exists())

    def test_release_rejects_unknown_eval_result(self):
        source = self.root / "src"
        source.mkdir()
        (source / "scripts").mkdir()
        (source / "scripts" / "release-files.txt").write_text("evals/results/\n", encoding="utf-8")
        (source / "VERSION").write_text("1.5.4", encoding="utf-8")
        results = source / "evals" / "results"
        results.mkdir(parents=True)
        (results / "behavior-run.json").write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "evaluation evidence"):
            build_release.clean_copy(source, self.root / "stage")

    def test_upgrade_inventory_classifies_locally_modified_official_file(self):
        source, live = self.root / "src", self.root / "live"
        source.mkdir()
        live.mkdir()
        (source / "scripts").mkdir()
        shipped = ("VERSION", "SKILL.md", "README.md", "README.en.md", "requirements.txt")
        (source / "scripts" / "release-files.txt").write_text("\n".join(shipped), encoding="utf-8")
        for root in (source, live):
            for name in ("VERSION", "SKILL.md", "README.md", "README.en.md", "requirements.txt"):
                (root / name).write_text("original", encoding="utf-8")
        (source / "VERSION").write_text("1.5.4", encoding="utf-8")
        (live / "VERSION").write_text("1.5.3", encoding="utf-8")

        with redirect_stdout(io.StringIO()):
            update_skill.install_skill(source, live)
        (live / "README.md").write_text("locally modified", encoding="utf-8")

        diff = update_skill.release_diff(source, live)
        self.assertIn("README.md", diff["modified"])
        self.assertIn("README.md", diff["changed"])


if __name__ == "__main__":
    unittest.main()
