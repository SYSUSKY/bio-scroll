"""Regression tests for the 1.5.5 patch-level consistency and diagnostics."""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from bio_scroll.core.errors import error_payload
from bio_scroll.records import doctor, project
from bio_scroll.records.association import link_manifest, scan_manifests
from bio_scroll.records.manifest import diff_manifests
from bio_scroll.release import update as update_skill


class Reliability155(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        self.root.mkdir()

    def manifest(self, **entries: object) -> dict[str, object]:
        return {
            "record_id": "LAB-20260102-01",
            "entries": [
                {
                    "record_id": "LAB-20260102-01",
                    "file_path": "a.tif",
                    "sample_id": "S1",
                    **entries,
                }
            ],
        }

    def record(self, record_id: str = "LAB-20260102-01", samples: str = "S1") -> Path:
        path = self.root / "record.md"
        path.write_text(
            f"---\nrecord_id: {record_id}\nsample_ids: {samples}\n"
            "experiment_type: Western blot\n---\n# Linked\n",
            encoding="utf-8",
        )
        return path

    def test_error_payload_carries_module_field_hint_and_suggestion(self):
        payload = error_payload(
            ValueError("SAMPLE_MISMATCH: S2 is not listed"),
            location="manifest/entries[1]",
            module="records.manifest",
            field="sample_id",
            hint="Check that the entry sample_id matches the record sample_ids.",
            suggestion="Add S2 to sample_ids or choose an existing sample.",
        )
        self.assertEqual(payload["module"], "records.manifest")
        self.assertEqual(payload["field"], "sample_id")
        self.assertTrue(payload["hint"].startswith("Check that"))
        self.assertTrue(payload["suggestion"].startswith("Add S2"))
        self.assertEqual(payload["location"], "manifest/entries[1]")
        self.assertFalse(payload["details"])

    def test_doctor_reports_unreadable_and_malformed_manifests(self):
        self.record()
        (self.root / "bad-manifest.json").write_bytes(b"\xff\xfe not json")
        (self.root / "shape-manifest.json").write_text(
            json.dumps({"record_id": "LAB-20260102-01", "entries": "not-a-list"}),
            encoding="utf-8",
        )
        (self.root / "id-manifest.json").write_text(
            json.dumps({"entries": [{"file_path": "x.tif"}]}), encoding="utf-8",
        )

        report = doctor.scan(self.root)
        codes = {issue["code"] for issue in report["issues"]}
        self.assertIn("MANIFEST_UNREADABLE", codes)
        self.assertIn("MANIFEST_FORMAT", codes)
        self.assertIn("MANIFEST_ID_MISSING", codes)

        scanned = scan_manifests(self.root)
        invalid_paths = {item["path"] for item in scanned["invalid"]}
        self.assertEqual(
            invalid_paths,
            {"bad-manifest.json", "shape-manifest.json", "id-manifest.json"},
        )

    def test_link_rejects_ownership_sample_and_missing_sample_errors(self):
        record = self.record()

        entry_mismatch = self.manifest()
        entry_mismatch["entries"][0]["record_id"] = "LAB-20260103-01"
        bad_entry = self.root / "entry-mismatch.json"
        bad_entry.write_text(json.dumps(entry_mismatch), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "ENTRY_ID_MISMATCH"):
            link_manifest(record, bad_entry)

        sample_mismatch = self.manifest(sample_id="S2")
        bad_sample = self.root / "sample-mismatch.json"
        bad_sample.write_text(json.dumps(sample_mismatch), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "SAMPLE_MISMATCH"):
            link_manifest(record, bad_sample)

        unresolved = self.manifest(sample_id="")
        bad_sample = self.root / "unresolved.json"
        bad_sample.write_text(json.dumps(unresolved), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "SAMPLE_UNRESOLVED"):
            link_manifest(record, bad_sample)

    def test_manifest_row_diff_classifies_added_removed_changed_and_unchanged(self):
        old = {
            "record_id": "LAB-20260102-01",
            "entries": [
                {"record_id": "LAB-20260102-01", "file_path": "a.tif", "sample_id": "S1", "role": "input"},
                {"record_id": "LAB-20260102-01", "file_path": "b.tif", "sample_id": "S1", "role": "input"},
            ],
        }
        new = {
            "record_id": "LAB-20260102-01",
            "entries": [
                {"record_id": "LAB-20260102-01", "file_path": "a.tif", "sample_id": "S2", "role": "input"},
                {"record_id": "LAB-20260102-01", "file_path": "c.tif", "sample_id": "S1", "role": "output"},
            ],
        }
        diff = diff_manifests(old, new)
        self.assertEqual([row["file_path"] for row in diff["added"]], ["c.tif"])
        self.assertEqual([row["file_path"] for row in diff["removed"]], ["b.tif"])
        self.assertEqual([row["file_path"] for row in diff["changed"]], ["a.tif"])
        self.assertEqual(diff["unchanged"], 0)
        self.assertEqual(diff["total"], 2)
        changes = {change["field"]: change["old"] for change in diff["changed"][0]["changes"]}
        self.assertEqual(changes["sample_id"], "S1")

    def test_upgrade_diff_classifies_removed_locally_modified_files(self):
        source, live = self.root / "src", self.root / "live"
        source.mkdir()
        live.mkdir()
        shipped = ("VERSION", "SKILL.md", "README.md", "README.en.md", "requirements.txt", "legacy.txt")
        (source / "scripts").mkdir()
        (source / "scripts" / "release-files.txt").write_text("\n".join(shipped), encoding="utf-8")
        for base in (source, live):
            for name in shipped:
                (base / name).write_text("original", encoding="utf-8")
        (source / "VERSION").write_text("1.5.5", encoding="utf-8")
        (live / "VERSION").write_text("1.5.4", encoding="utf-8")

        with redirect_stdout(io.StringIO()):
            update_skill.install_skill(source, live)

        # Simulate a release that drops the old file; the live copy was edited.
        (source / "legacy.txt").unlink()
        (live / "legacy.txt").write_text("locally modified old official file", encoding="utf-8")

        diff = update_skill.release_diff(source, live)
        self.assertIn("legacy.txt", diff["removed_modified"])
        self.assertNotIn("legacy.txt", diff["removed"])
        self.assertNotIn("legacy.txt", diff["changed"])

    def test_legacy_restore_warns_about_runtime_lock_entries(self):
        archive = self.root / "legacy.zip"
        with zipfile.ZipFile(archive, "w") as target:
            target.writestr("old.txt", "old project content")
            target.writestr(".bioscroll-record.lock", "stale lock")

        destination = self.root / "restored"
        output = io.StringIO()
        with redirect_stdout(output):
            project.restore(archive, destination, allow_legacy=True)
        self.assertTrue((destination / "old.txt").is_file())
        warning = output.getvalue()
        self.assertIn("Skipped runtime lock/transaction entries", warning)
        self.assertIn("stale locks", warning)


if __name__ == "__main__":
    unittest.main()
