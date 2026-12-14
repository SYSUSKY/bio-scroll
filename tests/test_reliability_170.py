"""Reliability and reuse regression tests for BioScroll 1.7.0."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from bio_scroll.core.frontmatter import RECORD_ID
from bio_scroll.records import doctor, ledger_reconcile
from bio_scroll.records.association import scan_manifests
from bio_scroll.records.handoff import build_report
from bio_scroll.records.history_chain import project_chain
from bio_scroll.records.project_snapshot import load_snapshot
from scripts import benchmark_project

ROOT = Path(__file__).resolve().parents[1]
RECORD = """---
record_id: LAB-20261212-01
date: 2026-12-12
experiment_type: Western blot
status: 草稿
recorder: Tester
---
# Record

Western blot signal.
"""


class Reliability170Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.experiments = self.root / "experiments"
        self.experiments.mkdir()
        self.record = self.experiments / "record.md"
        self.record.write_text(RECORD, encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_downstream_components_reuse_one_snapshot(self):
        snapshot = load_snapshot(self.root, body_policy="text")
        doctor_report = doctor.scan(self.root, snapshot=snapshot)
        chain = project_chain(self.root, snapshot=snapshot)
        ledger_plan = ledger_reconcile.plan_reconcile(self.root, snapshot=snapshot)
        manifests = scan_manifests(self.root, snapshot=snapshot)
        report = build_report(self.root, snapshot=snapshot)

        self.assertEqual(doctor_report["summary"]["records"], 1)
        self.assertEqual(chain["summary"]["records"], 1)
        self.assertEqual(len(ledger_plan["records"]), 1)
        self.assertEqual(len(manifests["associated"]) + len(manifests["loose"]), 0)
        self.assertEqual(report["summary"]["records"], 1)

    def test_handoff_issues_are_deduped(self):
        snapshot = load_snapshot(self.root, body_policy="text")
        report = build_report(self.root, snapshot=snapshot)
        keys = [
            (issue.get("code", ""), issue.get("location", ""), issue.get("message", ""))
            for issue in report["issues"]
        ]
        self.assertEqual(len(keys), len(set(keys)))

    def test_benchmark_ids_are_valid_and_unique_at_scale(self):
        identities = [benchmark_project._identity(n) for n in range(1, 10001)]
        self.assertEqual(len({rid for rid, _ in identities}), 10000)
        for rid, date in identities:
            match = RECORD_ID.fullmatch(rid)
            self.assertIsNotNone(match)
            self.assertEqual(match[1], date.replace("-", ""))

    def test_benchmark_smoke_report_is_valid(self):
        out = Path(self.temp.name) / "benchmark.json"
        completed = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "benchmark_project.py"),
                "--records",
                "5",
                "--history-every",
                "2",
                "--runs",
                "1",
                "--out",
                str(out),
            ],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr or completed.stdout)
        report = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(report["schema_version"], "1.1")
        self.assertIn("commit", report["repository"])
        self.assertEqual(report["parameters"]["runs"], 1)
        scale = report["scales"][0]
        self.assertEqual(scale["records"], 5)
        self.assertTrue(report["includes_discovery"])
        self.assertEqual(scale["manifests"], 2)
        self.assertEqual(scale["snapshots"], 2)
        commands = {item["command"]: item for item in scale["commands"]}
        self.assertEqual(set(commands), {"list", "search", "doctor", "history", "handoff"})
        for item in commands.values():
            self.assertTrue(item["success"], item["error"])
            self.assertGreaterEqual(item["elapsed_seconds_median"], 0)
            self.assertGreaterEqual(item["tracemalloc_peak_kb"], 0)
            self.assertEqual(len(item["elapsed_seconds_runs"]), 1)
            expected_builds = 1 if item["command"] in ("history", "handoff") else 0
            self.assertEqual(item["transaction_index_builds"], expected_builds)
            self.assertLessEqual(item["history_dir_walks"], 1)


if __name__ == "__main__":
    unittest.main()
