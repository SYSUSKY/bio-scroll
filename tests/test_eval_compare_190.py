"""1.9.0: evaluation comparison records the skill/schema version caliber without blocking."""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import check_evals
from test_eval_evidence_180 import build_run


class EvalCompareVersionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = check_evals.load_cases()

    def _write_pair(self, baseline: dict, current: dict) -> tuple[Path, Path]:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        baseline_path = Path(tmp.name) / "baseline.json"
        current_path = Path(tmp.name) / "current.json"
        baseline_path.write_text(json.dumps(baseline), encoding="utf-8")
        current_path.write_text(json.dumps(current), encoding="utf-8")
        return baseline_path, current_path

    def test_same_versions_report_no_mismatch(self) -> None:
        comparison = check_evals.compare_runs(build_run(self.data), build_run(self.data), self.data)
        self.assertFalse(comparison["version_mismatch"])
        self.assertEqual(comparison["versions"]["baseline"], comparison["versions"]["current"])

    def test_different_skill_version_is_flagged_not_blocking(self) -> None:
        baseline = build_run(self.data)
        current = build_run(self.data)
        baseline["skill_version"] = "1.7.1"
        current["skill_version"] = "1.8.3"
        baseline["review"]["environment"]["skill_version"] = "1.7.1"
        current["review"]["environment"]["skill_version"] = "1.8.3"
        baseline_path, current_path = self._write_pair(baseline, current)
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = check_evals.main(["--compare", str(baseline_path), str(current_path)])
        self.assertEqual(status, 0)  # no regressions, mismatch must not block
        payload = json.loads(stdout.getvalue())
        self.assertTrue(payload["version_mismatch"])
        self.assertIn("different skill/schema versions", payload["version_note"])
        self.assertIn("different skill/schema versions", stderr.getvalue())

    def test_different_schema_version_is_flagged(self) -> None:
        baseline = build_run(self.data)
        current = build_run(self.data)
        current["schema_version"] = "1.0"
        comparison = check_evals.compare_runs(baseline, current, self.data)
        self.assertTrue(comparison["version_mismatch"])


if __name__ == "__main__":
    unittest.main()
