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