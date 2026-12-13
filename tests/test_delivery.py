"""Checks generated Word structure, release boundaries and upgrade behavior."""
import hashlib
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_docx
import build_release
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
                self.assertEqual((info.external_attr >> 16) & 0o777, 0o644)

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
        (live / "assets/institution/templates/local.docx").write_bytes(b"abc")
        (live / "references/institution/lab-inventory.local.md").write_text("local-only")
        (live / "record.md").write_text("note")
        update_skill.install_skill(source, live)
        self.assertEqual((live / "assets/institution/config.json").read_text(), "live")
        self.assertEqual((live / "assets/institution/templates/local.docx").read_bytes(), b"abc")
        self.assertEqual((live / "references/institution/lab-inventory.local.md").read_text(), "local-only")
        self.assertEqual((live / "VERSION").read_text(), "1.1.2rc1")
        self.assertEqual((live / "record.md").read_text(), "note")
        self.assertEqual(len(list(self.root.glob("live.backup-*"))), 1)


if __name__ == "__main__":
    unittest.main()
