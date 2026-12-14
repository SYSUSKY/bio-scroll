"""Checks generated Word structure, release boundaries and upgrade behavior."""
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_docx
import build_release
import release_check
import update_skill


class Delivery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_word(self):
        records = []
        for n in (1, 2):
            path = self.root / f"{n}.md"
            path.write_text(f"---\nrecord_id: LAB-20260102-0{n}\ndate: 2026-01-02\n---\n# Note {n}\n## 修订历史\n~~100~~ 108\n", encoding="utf-8")
            records.append(path)
        out = self.root / "book.docx"
        build_docx.build_compile(records, out, dict(build_docx.DEFAULTS, show_header=True), "Demo", "A", "Book03")
        doc = Document(out)
        header = "\n".join(p.text for p in doc.sections[-1].header.paragraphs)
        self.assertIn("Book03", header)
        self.assertNotIn("LAB-", header)
        self.assertEqual([r.text for p in doc.paragraphs for r in p.runs if r.font.strike], ["100", "100"])

    def test_template(self):
        doc = Document()
        p = doc.add_paragraph("{{change}}")
        self.assertTrue(build_docx.replace_in_paragraph(p, {"change": "~~100~~ 108"}))
        self.assertEqual(p.text, "100 108")
        self.assertEqual([r.text for r in p.runs if r.font.strike], ["100"])

    def test_release(self):
        source, stage = self.root / "src", self.root / "stage"
        source.mkdir()
        (source / "scripts").mkdir()
        (source / "scripts" / "release-files.txt").write_text("VERSION\nassets/institution/config.json\n", encoding="utf-8")
        (source / "VERSION").write_text("1.1.2rc1", encoding="utf-8")
        (source / "unlisted.txt").write_text("unlisted", encoding="utf-8")
        (source / "lab-ledger.csv").write_text("private")
        local_inventory = source / "references/institution/lab-inventory.local.md"
        local_inventory.parent.mkdir(parents=True)
        local_inventory.write_text("private", encoding="utf-8")
        templates = source / "assets/institution/templates"
        templates.mkdir(parents=True)
        (templates / "mine.docx").write_bytes(b"private")
        (templates.parent / "config.json").write_text('{"org_line":"private"}')
        build_release.clean_copy(source, stage)
        self.assertEqual(sorted(p.relative_to(stage).as_posix() for p in stage.rglob("*") if p.is_file()),
                         ["VERSION", "assets/institution/config.json"])
        self.assertEqual(json.loads((stage / "assets/institution/config.json").read_text(encoding="utf-8"))["org_line"], "")

    def test_release_rejects_missing_whitelist_entry(self):
        source = self.root / "src"
        source.mkdir()
        (source / "scripts").mkdir()
        (source / "scripts" / "release-files.txt").write_text("missing.txt\n", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "Release whitelist entry is missing"):
            build_release.clean_copy(source, self.root / "stage")

    def test_release_rejects_private_whitelist_entries(self):
        for name in ("records/", "references/institution/lab-inventory.local.md", "secrets.env", "lab-ledger.csv"):
            with self.subTest(name=name):
                source = self.root / name.replace("/", "_")
                source.mkdir()
                (source / "scripts").mkdir()
                (source / "scripts" / "release-files.txt").write_text(f"{name}\n", encoding="utf-8")
                target = source / name.rstrip("/")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("private", encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "is private"):
                    build_release.clean_copy(source, source / "stage")

    def test_release_rejects_private_files_inside_whitelisted_directory(self):
        source = self.root / "src"
        (source / "scripts").mkdir(parents=True)
        (source / "scripts" / "release-files.txt").write_text("bio_scroll/\n", encoding="utf-8")
        (source / "bio_scroll").mkdir()
        (source / "bio_scroll/__init__.py").write_text("x", encoding="utf-8")
        (source / "bio_scroll/notes").mkdir()
        (source / "bio_scroll/notes/lab-inventory.local.md").write_text("private", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "private file"):
            build_release.clean_copy(source, self.root / "stage")

    def test_release_skips_finder_metadata(self):
        source = self.root / "src"
        (source / "scripts").mkdir(parents=True)
        (source / "scripts" / "release-files.txt").write_text("bio_scroll/\n", encoding="utf-8")
        (source / "bio_scroll").mkdir()
        (source / "bio_scroll/__init__.py").write_text("x", encoding="utf-8")
        (source / "bio_scroll/.DS_Store").write_bytes(b"junk")
        stage = self.root / "stage"
        build_release.clean_copy(source, stage)
        self.assertFalse((stage / "bio_scroll/.DS_Store").exists())
        self.assertTrue((stage / "bio_scroll/__init__.py").exists())

    def test_release_rejects_symlinks(self):
        source = self.root / "src"
        (source / "scripts").mkdir(parents=True)
        (source / "scripts" / "release-files.txt").write_text("bio_scroll/\n", encoding="utf-8")
        (source / "bio_scroll").mkdir()
        (source / "bio_scroll/__init__.py").write_text("x", encoding="utf-8")
        outside = self.root / "outside.txt"
        outside.write_text("secret", encoding="utf-8")
        try:
            os.symlink(outside, source / "bio_scroll/link.txt")
        except (OSError, NotImplementedError):
            self.skipTest("symlinks are not available in this environment")
        with self.assertRaisesRegex(RuntimeError, "symlink"):
            build_release.clean_copy(source, self.root / "stage")

    def test_dry_run_leaves_target_unchanged(self):
        source, live = self.root / "src", self.root / "live"
        joint = ("VERSION", "SKILL.md", "README.md", "README.en.md", "requirements.txt")
        for root, text in ((source, "new"), (live, "old")):
            (root / "scripts").mkdir(parents=True)
            (root / "scripts" / "release-files.txt").write_text(
                "\n".join(joint + ("docs/",)) + "\n", encoding="utf-8"
            )
            for name in joint:
                (root / name).write_text(text, encoding="utf-8")
            (root / "docs").mkdir()
            (root / "docs/keep.md").write_text(text, encoding="utf-8")
        (source / "VERSION").write_text("1.5.0", encoding="utf-8")
        (live / "VERSION").write_text("1.4.9", encoding="utf-8")
        (source / "docs/new.md").write_text("new", encoding="utf-8")
        (live / "docs/old.md").write_text("old", encoding="utf-8")
        (live / "notes.local.md").write_text("mine", encoding="utf-8")
        before = {
            path.relative_to(live).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in live.rglob("*")
            if path.is_file()
        }
        output = io.StringIO()
        with redirect_stdout(output):
            unknown = update_skill.install_skill(source, live, dry_run=True)
        after = {
            path.relative_to(live).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in live.rglob("*")
            if path.is_file()
        }
        self.assertEqual(before, after)
        self.assertFalse(list(self.root.glob("live.backup-*")))
        self.assertEqual(unknown, ["docs/old.md", "notes.local.md"])
        printed = output.getvalue()
        self.assertIn("added 1", printed)
        self.assertIn("retired 0", printed)
        self.assertIn("preserve old: docs/old.md", printed)
        self.assertIn("notes.local.md", printed)
        self.assertIn("Nothing was changed", printed)

    def test_prune_backups_keeps_newest(self):
        live = self.root / "live"
        live.mkdir()
        for number in (10, 20, 30):
            backup = self.root / f"live.backup-{number}"
            backup.mkdir()
            (backup / "file.txt").write_text("x", encoding="utf-8")
        unrelated = self.root / "live.backup-old"
        unrelated.mkdir()
        removed = update_skill.prune_old_backups(live, 1)
        self.assertEqual([name for name, _ in removed], ["live.backup-10", "live.backup-20"])
        self.assertTrue((self.root / "live.backup-30").exists())
        self.assertTrue(unrelated.exists())
        with self.assertRaises(RuntimeError):
            update_skill.prune_old_backups(live, -1)
        update_skill.prune_old_backups(live, 0)
        self.assertFalse((self.root / "live.backup-30").exists())
        self.assertTrue(unrelated.exists())

    def test_prune_backups_cli_runs_without_update(self):
        live = self.root / "live"
        live.mkdir()
        (live / "VERSION").write_text("1.5.0\n", encoding="utf-8")
        for number in (10, 20):
            backup = self.root / f"live.backup-{number}"
            backup.mkdir()
        output = io.StringIO()
        with redirect_stdout(output):
            status = update_skill.main(["--install-dir", str(live), "--prune-backups", "1"])
        self.assertEqual(status, 0)
        self.assertFalse((self.root / "live.backup-10").exists())
        self.assertTrue((self.root / "live.backup-20").exists())
        self.assertIn("Pruned 1 backup(s)", output.getvalue())

    def test_prune_backups_cli_reports_nothing_to_prune(self):
        live = self.root / "live"
        live.mkdir()
        (live / "VERSION").write_text("1.5.0\n", encoding="utf-8")
        backup = self.root / "live.backup-10"
        backup.mkdir()
        output = io.StringIO()
        with redirect_stdout(output):
            status = update_skill.main(["--install-dir", str(live), "--prune-backups", "1"])
        self.assertEqual(status, 0)
        self.assertTrue(backup.exists())
        self.assertIn("No backup directories pruned", output.getvalue())

    def test_update_drops_stale_pack_snapshot_but_keeps_behavior_runs(self):
        live, stage = self.root / "live", self.root / "stage"
        results = live / "evals" / "results"
        results.mkdir(parents=True)
        (results / "pack-validation-1.4.9.json").write_text("{}", encoding="utf-8")
        (results / "behavior-run.json").write_text("{}", encoding="utf-8")
        stage.mkdir()
        preserved = update_skill.preserve_local_files(live, stage)
        self.assertEqual(preserved, ["evals/results/behavior-run.json"])
        self.assertFalse((stage / "evals/results/pack-validation-1.4.9.json").exists())
        self.assertTrue((stage / "evals/results/behavior-run.json").exists())

    def test_release_check_requires_local_composite_action(self):
        self.assertIn(".github/actions/test-python/action.yml", release_check.SOURCE_REQUIRED)
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        archive = self.root / "source.zip"
        with zipfile.ZipFile(archive, "w") as handle:
            handle.writestr("bio-scroll/VERSION", f"{version}\n")
            handle.writestr(
                "bio-scroll/.github/workflows/ci.yml",
                "jobs:\n  test:\n    steps:\n      - uses: ./.github/actions/missing\n",
            )
        errors = release_check.check_source(archive, version)
        self.assertTrue(any("missing local Action referenced by workflow" in error for error in errors))

    def test_release_archive_is_deterministic(self):
        source = self.root / "src"
        source.mkdir()
        (source / "alpha.txt").write_text("alpha", encoding="utf-8")
        (source / "beta.txt").write_text("beta", encoding="utf-8")
        first = self.root / "first.zip"
        second = self.root / "second.zip"
        build_release.create_zip(source, first)
        build_release.create_zip(source, second)
        self.assertEqual(first.read_bytes(), second.read_bytes())
        with zipfile.ZipFile(first) as archive:
            for info in archive.infolist():
                self.assertEqual(info.create_system, 3)
                self.assertEqual((info.external_attr >> 16) & 0o777, 0o644)

    def test_release_compatibility_archive_is_agent_copy(self):
        source = self.root / "payload"
        source.mkdir()
        (source / "VERSION").write_text("2.0.1\n", encoding="utf-8")
        (source / "SKILL.md").write_text("# Demo\n", encoding="utf-8")
        agent = self.root / "bio-scroll-v2.0.1-agent.zip"
        build_release.create_zip(source, agent)
        with redirect_stdout(io.StringIO()):
            compatibility = build_release.build_compatibility_archive(agent, "2.0.1", self.root)
        self.assertEqual(compatibility.name, "bio-scroll-v2.0.1-release.zip")
        self.assertEqual(compatibility.read_bytes(), agent.read_bytes())
        self.assertEqual(release_check.check_compatibility(agent, compatibility), [])
        sidecar = (self.root / "bio-scroll-v2.0.1-release.zip.sha256").read_text(encoding="utf-8").split()
        self.assertEqual(sidecar[0], hashlib.sha256(agent.read_bytes()).hexdigest())
        self.assertEqual(sidecar[1], compatibility.name)
        self.assertTrue(release_check.compatibility_required("2.0.1"))
        self.assertFalse(release_check.compatibility_required("2.0.0"))
        compatibility.write_bytes(b"different")
        errors = release_check.check_compatibility(agent, compatibility)
        self.assertTrue(any("byte-identical" in error for error in errors))

    def test_bundled_links_and_json_parse(self):
        from bio_scroll.release import json_check, links

        self.assertEqual(links.collect_errors(ROOT), [])
        self.assertEqual(json_check.collect_errors(ROOT), [])

    def test_tif_fixtures_match_manifests(self):
        pairs = [
            (ROOT / "assets/quickstart/data/example-cell-culture.tif", ROOT / "assets/quickstart/data-manifest.json"),
            (ROOT / "tests/fixtures/data/example-cell-culture.tif", ROOT / "tests/fixtures/records/data-manifest.json"),
        ]
        for image, manifest_path in pairs:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertTrue(image.read_bytes().startswith((b"II*\x00", b"MM\x00*")))
            for entry in data["entries"]:
                if entry["file_path"].endswith(image.name):
                    self.assertEqual(entry["size_bytes"], image.stat().st_size)
                    self.assertEqual(entry["sha256"], hashlib.sha256(image.read_bytes()).hexdigest())

    def test_installed_files(self):
        self.assertTrue(update_skill.is_newer("v1.1.2", "1.1.2rc1"))
        source, live = self.root / "src", self.root / "live"
        for path in (source, live):
            (path / "assets/institution/templates").mkdir(parents=True)
            (path / "references/institution").mkdir(parents=True)
            (path / "assets/institution/config.json").write_text(path.name)
        (source / "VERSION").write_text("1.1.2rc1")
        for name in ("SKILL.md", "README.md", "README.en.md", "requirements.txt"):
            (source / name).write_text("doc", encoding="utf-8")
        (live / "assets/institution/templates/local.docx").write_bytes(b"abc")
        (live / "references/institution/lab-inventory.local.md").write_text("local-only")
        (live / "record.md").write_text("note")
        unknown = update_skill.install_skill(source, live)
        self.assertEqual((live / "assets/institution/config.json").read_text(), "live")
        self.assertEqual((live / "assets/institution/templates/local.docx").read_bytes(), b"abc")
        self.assertEqual((live / "references/institution/lab-inventory.local.md").read_text(), "local-only")
        self.assertEqual((live / "VERSION").read_text(), "1.1.2rc1")
        self.assertEqual((live / "record.md").read_text(), "note")
        self.assertEqual(unknown, ["record.md"])
        self.assertEqual(len(list(self.root.glob("live.backup-*"))), 1)

    def test_update_refreshes_documentation_and_keeps_local_artifacts(self):
        """A shipped README must survive an update; local build output must too."""
        source, live = self.root / "src", self.root / "live"
        joint = ("VERSION", "SKILL.md", "README.md", "README.en.md", "requirements.txt")
        for root, text in ((source, "new"), (live, "old")):
            root.mkdir()
            for name in joint:
                (root / name).write_text(text, encoding="utf-8")
        (live / "release-dist").mkdir()
        (live / "release-dist/local.zip").write_bytes(b"keep")
        (live / "records").mkdir()
        (live / "records/note.md").write_text("mine", encoding="utf-8")
        update_skill.install_skill(source, live)
        for name in joint:
            self.assertEqual((live / name).read_text(encoding="utf-8"), "new", name)
        self.assertEqual((live / "release-dist/local.zip").read_bytes(), b"keep")
        self.assertEqual((live / "records/note.md").read_text(encoding="utf-8"), "mine")

    def test_update_rolls_back_when_installed_cli_fails(self):
        source, live = self.root / "src", self.root / "live"
        joint = ("VERSION", "SKILL.md", "README.md", "README.en.md", "requirements.txt")
        for root, text in ((source, "new"), (live, "old")):
            root.mkdir()
            for name in joint:
                (root / name).write_text(text, encoding="utf-8")
        (source / "bio_scroll").mkdir()
        (source / "bio_scroll/__main__.py").write_text("raise SystemExit(3)\n", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "CLI smoke test failed"):
            update_skill.install_skill(source, live)
        for name in joint:
            self.assertEqual((live / name).read_text(encoding="utf-8"), "old", name)
        self.assertFalse(list(self.root.glob("live.backup-*")))

    def test_update_refuses_incomplete_stage_and_restores_target(self):
        source, live = self.root / "src", self.root / "live"
        source.mkdir()
        live.mkdir()
        (source / "VERSION").write_text("1.4.6", encoding="utf-8")
        (source / "SKILL.md").write_text("new", encoding="utf-8")
        for name in ("README.md", "README.en.md", "requirements.txt"):
            (live / name).write_text("old", encoding="utf-8")
        (live / "VERSION").write_text("1.4.5", encoding="utf-8")
        (live / "SKILL.md").write_text("old", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "missing required files"):
            update_skill.install_skill(source, live)
        self.assertEqual((live / "VERSION").read_text(encoding="utf-8"), "1.4.5")
        self.assertEqual((live / "README.md").read_text(encoding="utf-8"), "old")
        self.assertFalse(list(self.root.glob("live.backup-*")))

    def test_update_refuses_stage_without_skill_md(self):
        """A stage missing SKILL.md is unusable and must not be swapped in."""
        source, live = self.root / "src", self.root / "live"
        source.mkdir()
        live.mkdir()
        (source / "VERSION").write_text("1.4.8", encoding="utf-8")
        for name in ("README.md", "README.en.md", "requirements.txt"):
            (source / name).write_text("new", encoding="utf-8")
        (live / "VERSION").write_text("1.4.7", encoding="utf-8")
        (live / "SKILL.md").write_text("old", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "missing required files.*SKILL.md"):
            update_skill.install_skill(source, live)
        self.assertEqual((live / "VERSION").read_text(encoding="utf-8"), "1.4.7")
        self.assertEqual((live / "SKILL.md").read_text(encoding="utf-8"), "old")
        self.assertFalse(list(self.root.glob("live.backup-*")))


if __name__ == "__main__":
    unittest.main()
