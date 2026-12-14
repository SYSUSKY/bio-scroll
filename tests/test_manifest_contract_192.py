"""1.9.2: malformed existing manifests are refused without silent replacement."""
from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from bio_scroll.records import manifest, project

FIXTURES = Path(__file__).parent / "fixtures"


class ManifestContract192Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.root = self.home / "项目"
        self.record = self.root / "experiments" / "sample.md"
        project.init_project(self.root)
        shutil.copyfile(FIXTURES / "records/good-cell-culture.md", self.record)
        self.bad = self.root / "experiments" / "bad-manifest.json"
        self.bad.write_bytes(b"{")

    def test_init_and_refresh_refuse_a_malformed_existing_manifest(self):
        before = self.bad.read_bytes()
        with self.assertRaises(ValueError):
            manifest.init_manifest(self.record, self.bad, merge_existing=True)
        self.assertEqual(self.bad.read_bytes(), before)
        with self.assertRaises(ValueError):
            manifest.refresh_manifest(self.record, self.bad, apply=True)
        self.assertEqual(self.bad.read_bytes(), before)
