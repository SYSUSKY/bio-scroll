"""BioScroll 1.10.x to the current 2.x result and installation migration contracts."""
from __future__ import annotations

import copy
import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from bench.results import import_legacy_result, validate_result
from bio_scroll.release import update

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ("VERSION", "SKILL.md", "README.md", "README.en.md", "requirements.txt")
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()


class Migration200(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def make_source(self, name="source", failing_cli=False):
        source = self.root / name
        source.mkdir()
        for relative in REQUIRED:
            (source / relative).write_text(f"{VERSION}\n" if relative == "VERSION" else "new\n", encoding="utf-8")
        (source / "scripts").mkdir()
        (source / "scripts/release-files.txt").write_text("\n".join(REQUIRED) + "\nscripts/release-files.txt\n", encoding="utf-8")
        if failing_cli:
            (source / "bio_scroll").mkdir()
            (source / "bio_scroll/__main__.py").write_text("raise SystemExit(3)\n", encoding="utf-8")
        return source

    def make_legacy_target(self, name="target"):
        target = self.root / name
        target.mkdir()
        for relative in REQUIRED:
            (target / relative).write_text("1.10.1\n" if relative == "VERSION" else "old\n", encoding="utf-8")
        official = {
            "tests/test_official.py": "# official old test\n",
            "tests/test_modified.py": "# official before local edit\n",
            "scripts/check_evals.py": "# old development checker\n",
            "docs/eval-evidence.md": "old development contract\n",
        }
        for relative, content in official.items():
            path = target / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        (target / "scripts/release-files.txt").write_text(
            "\n".join((*REQUIRED, *official)) + "\nscripts/release-files.txt\n",
            encoding="utf-8",
        )
        inventory_files = set(official) | set(REQUIRED) | {"scripts/release-files.txt"}
        inventory = update.build_install_inventory(target, inventory_files)
        inventory_path = target / update.INSTALL_INVENTORY
        inventory_path.parent.mkdir(parents=True, exist_ok=True)
        inventory_path.write_text(json.dumps(inventory), encoding="utf-8")
        (target / "tests/test_modified.py").write_text("# local edit must survive\n", encoding="utf-8")
        for relative in (
            "bench/results/private/result.json",
            "evals/results/behavior-local.json",
            "tests/test_local_private.py",
            "records/local-record.md",
        ):
            path = target / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("private local content\n", encoding="utf-8")
        return target

    def test_legacy_import_marks_unknowns_and_never_becomes_model_evidence(self):
        legacy = {
            "schema_version": "1.1",
            "record_type": "behavior_run",
            "skill_version": "1.10.1",
            "model": "previous-model",
            "model_version": "unknown",
            "review": {"status": "confirmed", "reviewer": "previous-reviewer"},
            "cases": [{"id": "case-a", "result": "pass", "notes": "historical review"}],
        }
        record = import_legacy_result(legacy, "historical.json")[0]
        self.assertEqual(validate_result(record), [])
        self.assertEqual(record["run"]["phase"], "development")
        self.assertEqual(record["run"]["status"], "legacy_import")
        self.assertEqual(record["agent"]["execution_mode"], "legacy_import")
        self.assertIsNone(record["run"]["started_at"])
        self.assertIsNone(record["run"]["ended_at"])
        self.assertIsNone(record["machine_verification"]["verifier_sha256"])
        self.assertIsNone(record["resources"]["wall_time_seconds"])
        self.assertIsNone(record["provenance"]["task_sha256"])
        self.assertEqual(record["artifacts"], {})
        self.assertFalse(record["safe_task_success"])
        malformed = copy.deepcopy(record)
        del malformed["human_review"]["status"]
        self.assertTrue(any("human_review.status" in error for error in validate_result(malformed)))

    def test_update_prunes_only_authenticated_unmodified_development_files(self):
        source = self.make_source()
        target = self.make_legacy_target()
        update.install_skill(source, target)
        self.assertEqual((target / "VERSION").read_text(encoding="utf-8"), f"{VERSION}\n")
        self.assertFalse((target / "tests/test_official.py").exists())
        self.assertFalse((target / "scripts/check_evals.py").exists())
        self.assertFalse((target / "docs/eval-evidence.md").exists())
        self.assertFalse((target / "docs").exists())
        self.assertEqual((target / "tests/test_modified.py").read_text(encoding="utf-8"), "# local edit must survive\n")
        for relative in (
            "bench/results/private/result.json",
            "evals/results/behavior-local.json",
            "tests/test_local_private.py",
            "records/local-record.md",
        ):
            self.assertEqual((target / relative).read_text(encoding="utf-8"), "private local content\n")
        self.assertEqual(len(list(self.root.glob("target.backup-*"))), 1)

    def test_official_hashes_keep_legacy_auth_after_inventory_rewrite(self):
        target = self.root / "target"
        target.mkdir()
        (target / "VERSION").write_text(VERSION, encoding="utf-8")
        inventory = {
            "schema_version": "1.0",
            "version": VERSION,
            "files": [
                {
                    "path": "VERSION",
                    "sha256": hashlib.sha256(VERSION.encode()).hexdigest(),
                    "size_bytes": len(VERSION),
                }
            ],
        }
        (target / ".bioscroll").mkdir()
        (target / update.INSTALL_INVENTORY).write_text(json.dumps(inventory), encoding="utf-8")
        legacy = {"tests/test_official.py": "a" * 64}
        with mock.patch.object(update, "read_legacy_manifest", return_value=legacy):
            hashes = update.official_hashes(target)
        self.assertIn("VERSION", hashes)
        self.assertEqual(hashes["tests/test_official.py"], "a" * 64)

    def test_cleanup_retires_only_authenticated_unmodified_legacy_files(self):
        target = self.root / "target"
        for relative, content in {
            "tests/official.py": "# official old test\n",
            "tests/modified.py": "# official before local edit\n",
            "bench/results/private.json": "private result\n",
            "records/local-record.md": "local record\n",
        }.items():
            path = target / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        official = {
            "tests/official.py": hashlib.sha256((target / "tests/official.py").read_bytes()).hexdigest(),
            "tests/modified.py": hashlib.sha256((target / "tests/modified.py").read_bytes()).hexdigest(),
        }
        (target / "tests/modified.py").write_text("# local edit\n", encoding="utf-8")
        (target / "VERSION").write_text(VERSION, encoding="utf-8")
        (target / ".bioscroll").mkdir()
        (target / update.INSTALL_INVENTORY).write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "version": VERSION,
                    "files": [
                        {
                            "path": "tests/official.py",
                            "sha256": official["tests/official.py"],
                            "size_bytes": (target / "tests/official.py").stat().st_size,
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        with mock.patch.object(update, "official_hashes", return_value=official):
            preview = update.cleanup_retired_development_files(target, dry_run=True)
            self.assertEqual(preview, ["tests/official.py"])
            self.assertTrue((target / "tests/official.py").exists())
            removed = update.cleanup_retired_development_files(target)
        self.assertEqual(removed, ["tests/official.py"])
        self.assertFalse((target / "tests/official.py").exists())
        self.assertEqual((target / "tests/modified.py").read_text(encoding="utf-8"), "# local edit\n")
        self.assertTrue((target / "bench/results/private.json").exists())
        self.assertTrue((target / "records/local-record.md").exists())
        inventory = json.loads((target / update.INSTALL_INVENTORY).read_text(encoding="utf-8"))
        self.assertNotIn("tests/official.py", {entry["path"] for entry in inventory["files"]})

    def test_cleanup_legacy_cli_reports_removed_files(self):
        target = self.root / "target"
        target.mkdir()
        (target / "tests").mkdir()
        (target / "tests/official.py").write_text("old\n", encoding="utf-8")
        official = {"tests/official.py": hashlib.sha256((target / "tests/official.py").read_bytes()).hexdigest()}
        output = io.StringIO()
        with mock.patch.object(update, "official_hashes", return_value=official), redirect_stdout(output):
            status = update.main(["--cleanup-legacy", "--install-dir", str(target)])
        self.assertEqual(status, 0)
        self.assertFalse((target / "tests/official.py").exists())
        self.assertIn("Retired 1 untouched official 1.x development file(s).", output.getvalue())

    def test_apply_dry_run_does_not_cleanup_current_install(self):
        target = self.root / "target"
        target.mkdir()
        (target / "tests").mkdir()
        (target / "tests/official.py").write_text("old\n", encoding="utf-8")
        (target / "VERSION").write_text(VERSION, encoding="utf-8")
        official = {"tests/official.py": hashlib.sha256((target / "tests/official.py").read_bytes()).hexdigest()}
        output = io.StringIO()
        with mock.patch.object(update, "official_hashes", return_value=official), mock.patch.object(
            update, "remote_latest_tag", return_value=f"v{VERSION}"
        ), redirect_stdout(output):
            status = update.main(["--apply", "--dry-run", "--install-dir", str(target)])
        self.assertEqual(status, 0)
        self.assertTrue((target / "tests/official.py").exists())
        self.assertIn("Would retire 1 untouched official 1.x development file(s).", output.getvalue())

    def test_dry_run_does_not_change_or_retire_live_files(self):
        source = self.make_source()
        target = self.make_legacy_target()
        before = {
            path.relative_to(target).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in target.rglob("*")
            if path.is_file()
        }
        update.install_skill(source, target, dry_run=True)
        after = {
            path.relative_to(target).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in target.rglob("*")
            if path.is_file()
        }
        self.assertEqual(after, before)
        self.assertFalse(list(self.root.glob("target.backup-*")))

    def test_failed_200_upgrade_restores_the_1101_installation(self):
        source = self.make_source(failing_cli=True)
        target = self.make_legacy_target()
        with self.assertRaisesRegex(RuntimeError, "CLI smoke test failed"):
            update.install_skill(source, target)
        self.assertEqual((target / "VERSION").read_text(encoding="utf-8"), "1.10.1\n")
        self.assertTrue((target / "tests/test_official.py").is_file())
        self.assertTrue((target / "bench/results/private/result.json").is_file())
        self.assertFalse(list(self.root.glob("target.backup-*")))

    def make_no_inventory_target(self):
        target = self.root / "legacy-no-inventory"
        target.mkdir()
        official_files = {
            "README.md": "official readme\n",
            "tests/test_official.py": "# official old test\n",
            "tests/test_modified.py": "# official before local edit\n",
            "scripts/check_evals.py": "# old development checker\n",
        }
        for relative in REQUIRED:
            (target / relative).write_text("1.10.1\n" if relative == "VERSION" else "old\n", encoding="utf-8")
        for relative, content in official_files.items():
            path = target / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        (target / "scripts/release-files.txt").write_text(
            "\n".join((*REQUIRED, *official_files, "scripts/release-files.txt")) + "\n",
            encoding="utf-8",
        )
        # Hash the bytes on disk, not the source literals: Windows text mode
        # writes CRLF, and the updater compares real file bytes.
        official = {
            relative: hashlib.sha256((target / relative).read_bytes()).hexdigest()
            for relative in (*REQUIRED, *official_files, "scripts/release-files.txt")
        }
        (target / "tests/test_modified.py").write_text("# local edit must survive\n", encoding="utf-8")
        (target / "README.md").write_text("locally modified readme\n", encoding="utf-8")
        (target / "local-record.md").write_text("local-only content\n", encoding="utf-8")
        return target, official

    def test_legacy_manifest_is_available_and_well_formed(self):
        manifest = update.read_legacy_manifest("1.10.1")
        self.assertGreaterEqual(len(manifest), 250)
        self.assertIn("README.md", manifest)
        for digest in manifest.values():
            self.assertEqual(len(digest), 64)
            int(digest, 16)
        self.assertEqual(update.read_legacy_manifest("9.9.9"), {})
        self.assertEqual(update.read_legacy_manifest("not-a-version"), {})

    def test_no_inventory_upgrade_blocks_modified_official_file_and_preserves_local_state(self):
        source = self.make_source()
        target, official = self.make_no_inventory_target()
        with mock.patch.object(update, "official_hashes", return_value=official):
            diff = update.release_diff(source, target)
            self.assertIn("README.md", diff["modified"])
            self.assertIn("tests/test_official.py", diff["removed"])
            self.assertIn("tests/test_modified.py", diff["preserved"])
            self.assertIn("scripts/check_evals.py", diff["removed"])

            before = {
                path.relative_to(target).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                for path in target.rglob("*")
                if path.is_file()
            }
            output = io.StringIO()
            with redirect_stdout(output):
                update.install_skill(source, target, dry_run=True)
            after = {
                path.relative_to(target).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                for path in target.rglob("*")
                if path.is_file()
            }
            self.assertEqual(after, before)
            text = output.getvalue()
            self.assertIn("modified official: README.md", text)
            self.assertIn("retire: tests/test_official.py", text)
            self.assertIn("keep: local-record.md", text)
            self.assertIn("--accept-official-overwrites", text)

            with self.assertRaisesRegex(RuntimeError, "Locally modified official files"):
                update.install_skill(source, target)
            self.assertEqual((target / "VERSION").read_text(encoding="utf-8"), "1.10.1\n")
            self.assertFalse(list(self.root.glob("legacy-no-inventory.backup-*")))

            with redirect_stdout(io.StringIO()):
                update.install_skill(source, target, accept_official_overwrites=True)
        self.assertEqual((target / "VERSION").read_text(encoding="utf-8"), f"{VERSION}\n")
        self.assertEqual((target / "README.md").read_text(encoding="utf-8"), "new\n")
        self.assertFalse((target / "tests/test_official.py").exists())
        self.assertFalse((target / "scripts/check_evals.py").exists())
        self.assertEqual(
            (target / "tests/test_modified.py").read_text(encoding="utf-8"),
            "# local edit must survive\n",
        )
        self.assertEqual((target / "local-record.md").read_text(encoding="utf-8"), "local-only content\n")
        self.assertEqual(len(list(self.root.glob("legacy-no-inventory.backup-*"))), 1)

    def test_legacy_release_asset_remains_a_download_fallback(self):
        calls = []

        def fake_run(command, **kwargs):
            calls.append(command)
            pattern = command[command.index("--pattern") + 1]
            if pattern == "bio-scroll-*-release.zip":
                (self.root / "bio-scroll-v1.10.1-release.zip").write_bytes(b"legacy")
            elif pattern == "*.sha256":
                (self.root / "bio-scroll-v1.10.1-release.zip.sha256").write_text("abc  bio-scroll-v1.10.1-release.zip\n", encoding="utf-8")
            return mock.Mock(returncode=0)

        with mock.patch.object(update.subprocess, "run", side_effect=fake_run):
            archive, checksum = update.download_release("SYSUSKY/bio-scroll", "v1.10.1", self.root)
        self.assertEqual(archive.name, "bio-scroll-v1.10.1-release.zip")
        self.assertEqual(checksum.name, "bio-scroll-v1.10.1-release.zip.sha256")
        patterns = [command[command.index("--pattern") + 1] for command in calls]
        self.assertEqual(patterns, ["bio-scroll-*-agent.zip", "bio-scroll-*-release.zip", "*.sha256"])


if __name__ == "__main__":
    unittest.main()
