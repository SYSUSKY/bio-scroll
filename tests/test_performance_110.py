"""Regression checks for the 1.10.0 performance and handoff work."""
from __future__ import annotations

import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from bio_scroll import cli
from bio_scroll.records import handoff, ledger_reconcile, lifecycle, project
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

class HandoffBriefTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        project.init_project(self.root)
        self.record = self.root / "experiments" / "record.md"
        self.record.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FIXTURES / "records/good-cell-culture.md", self.record)
        shutil.copyfile(FIXTURES / "records/data-manifest.json", self.record.with_name("data-manifest.json"))
        shutil.copytree(FIXTURES / "data", self.root / "data", dirs_exist_ok=True)
        lifecycle.finalize(self.record, "Test", "Review")
        self.data = self.root / "data" / "example-cell-culture.tif"

    def test_verdict_follows_the_report_and_text_matches_json(self):
        report = handoff.build_report(self.root)
        self.assertTrue(report["passed"])
        expected = "review" if report["summary"]["warnings"] else "ready"
        self.assertEqual(report["brief"]["verdict"], expected)
        text = handoff.brief_text(report)
        self.assertLessEqual(len(text.splitlines()), 20)
        for label in ("交接结论", "阻断项", "需人工确认", "建议动作"):
            self.assertIn(label, text)
        self.assertIn("可交接", text)

    def test_blocked_verdict_groups_blockers_by_code(self):
        self.data.write_bytes(b"tampered")
        report = handoff.build_report(self.root)
        self.assertFalse(report["passed"])
        self.assertEqual(report["brief"]["verdict"], "blocked")
        codes = {item["code"] for item in report["brief"]["blockers"]}
        self.assertIn("HASH_MISMATCH", codes)
        group = next(item for item in report["brief"]["blockers"] if item["code"] == "HASH_MISMATCH")
        self.assertGreaterEqual(group["count"], 1)
        self.assertTrue(group["paths"])
        text = handoff.brief_text(report)
        self.assertIn("不可交接", text)
        self.assertIn("HASH_MISMATCH", text)
        self.assertLessEqual(len(text.splitlines()), 20)

    def test_summary_reuses_the_snapshot_instead_of_rescanning(self):
        snapshot = load_snapshot(self.root)
        with patch("bio_scroll.records.handoff.load_snapshot") as reload:
            report = handoff.build_report(self.root, snapshot=snapshot)
            handoff.brief_text(report)
        reload.assert_not_called()
        self.assertEqual(snapshot.transaction_index_builds, 1)

    def test_cli_summary_exit_code_matches_json(self):
        status, output = self._run("--summary")
        self.assertEqual(status, 0)
        self.assertIn("交接结论", output)
        json_status, payload = self._run("--json")
        self.assertEqual(json_status, status)
        self.assertIn(json.loads(payload)["brief"]["verdict"], {"ready", "review"})

        self.data.write_bytes(b"tampered")
        broken, _ = self._run("--summary")
        json_broken, _ = self._run("--json")
        self.assertEqual(broken, 1)
        self.assertEqual(json_broken, broken)

    def test_json_wins_when_both_flags_are_given(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer), redirect_stderr(buffer):
            status = cli.main(["handoff", str(self.root), "--summary", "--json"])
        self.assertEqual(status, 0)
        payload = json.loads(buffer.getvalue())
        self.assertIn("brief", payload)
        self.assertIn("sections", payload)

    def _run(self, flag: str) -> tuple[int, str]:
        buffer = io.StringIO()
        with redirect_stdout(buffer), redirect_stderr(buffer):
            status = cli.main(["handoff", str(self.root), flag])
        return status, buffer.getvalue()
