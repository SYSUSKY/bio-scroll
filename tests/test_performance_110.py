"""Regression checks for the 1.10.0 performance and handoff work."""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from bio_scroll.records import ledger_reconcile, project
from bio_scroll.records.project_snapshot import load_snapshot

FIXTURES = Path(__file__).resolve().parent / "fixtures"
ROOT = Path(__file__).resolve().parents[1]


class LedgerPathRegressionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        project.init_project(self.root)

    def _record(self, folder: str, record_id: str) -> Path:
        target = self.root / "experiments" / folder
        target.mkdir(parents=True)
        shutil.copyfile(FIXTURES / "records/good-cell-culture.md", target / "record.md")
        shutil.copyfile(FIXTURES / "records/data-manifest.json", target / "data-manifest.json")
        data = self.root / "experiments" / "data"
        if not data.exists():
            shutil.copytree(FIXTURES / "data", data)
        record = target / "record.md"
        manifest = target / "data-manifest.json"
        for path in (record, manifest):
            text = path.read_text(encoding="utf-8")
            path.write_text(text.replace("LAB-20261212-01", record_id), encoding="utf-8")
        return record

    def test_multi_record_ledger_paths_are_compared_row_by_row(self):
        self._record("first", "LAB-20261212-01")
        second = self._record("second", "LAB-20261212-02")
        self.assertTrue(second.is_file())

        snapshot = load_snapshot(self.root)
        ledger_reconcile.apply_reconcile(
            self.root, ledger_reconcile.plan_reconcile(self.root, snapshot=snapshot), backup=False
        )

        plan = ledger_reconcile.plan_reconcile(self.root)
        codes = {item["code"] for item in plan["conflicts"]}
        self.assertNotIn("LEDGER_PATH_CONFLICT", codes)
        self.assertEqual(plan["conflicts"], [])
        self.assertEqual(len(plan["changes"]), 0)


class BenchmarkContractTests(unittest.TestCase):
    def test_schema_accepts_legacy_and_current_samples(self):
        from tests.test_json_contracts import check

        schema = json.loads((ROOT / "assets/performance-benchmark.schema.json").read_text(encoding="utf-8"))
        for name in ("benchmark-1.0.sample.json", "benchmark-1.1.sample.json"):
            sample = json.loads((FIXTURES / "benchmarks" / name).read_text(encoding="utf-8"))
            self.assertEqual(check(sample, schema, schema), [], name)

    def test_schema_rejects_unknown_version(self):
        from tests.test_json_contracts import check

        schema = json.loads((ROOT / "assets/performance-benchmark.schema.json").read_text(encoding="utf-8"))
        sample = json.loads((FIXTURES / "benchmarks" / "benchmark-1.1.sample.json").read_text(encoding="utf-8"))
        sample["schema_version"] = "9.9"
        self.assertNotEqual(check(sample, schema, schema), [])


if __name__ == "__main__":
    unittest.main()