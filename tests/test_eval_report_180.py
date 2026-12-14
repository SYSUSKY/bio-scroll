"""1.8.0 local evaluation report and comparison CLI tests."""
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


class EvalReport180Tests(unittest.TestCase):
    def setUp(self):
        self.data = check_evals.load_cases()

    def test_summary_output_contains_recomputed_metrics(self):
        run = build_run(self.data)
        output = io.StringIO()
        with redirect_stdout(output):
            status = check_evals.main(["--results", str(_write_run(run)), "--summary"])
        self.assertEqual(status, 0)
        payload = json.loads(output.getvalue())
        self.assertTrue(payload["passed"])
        self.assertEqual(payload["metrics"]["total_cases"], 16)
        self.assertEqual(payload["metrics"]["pass_rate"], 1.0)
        self.assertEqual(payload["metrics"]["blocking_failures"], [])

    def test_markdown_report_writes_criteria_and_metrics(self):
        run = build_run(self.data)
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "report.md"
            status = check_evals.main(["--results", str(_write_run(run)), "--report-md", str(report)])
            self.assertEqual(status, 0)
            text = report.read_text(encoding="utf-8")
        self.assertIn("missing-date", text)
        self.assertIn("Pass rate", text)
        self.assertIn("Unit retention", text)

    def test_markdown_report_missing_directory_is_clean_error(self):
        run = build_run(self.data)
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "missing" / "report.md"
            output = io.StringIO()
            errors = io.StringIO()
            with redirect_stdout(output), redirect_stderr(errors):
                status = check_evals.main(["--results", str(_write_run(run)), "--report-md", str(report)])
        self.assertEqual(status, 2)
        self.assertIn("REPORT_WRITE_ERROR", errors.getvalue())
        self.assertNotIn("Traceback", errors.getvalue())
        self.assertFalse(report.exists())

    def test_compare_reports_fixed_failure_and_no_regression(self):
        baseline = build_run(self.data, result="fail")
        baseline["release_ok"] = False
        fixed = build_run(self.data, result="pass")
        comparison = compare(baseline, fixed)
        self.assertEqual(comparison["regressions"], [])
        self.assertEqual(set(comparison["fixed_failures"]), {case["id"] for case in self.data["cases"]})
        self.assertGreaterEqual(comparison["pass_rate_delta"], 0)

    def test_compare_separates_uncertain_results_from_fixes(self):
        failed = build_run(self.data, result="fail")
        unsure = build_run(self.data, result="uncertain")
        changed = compare(failed, unsure)
        self.assertEqual(changed["fixed_failures"], [])
        self.assertEqual(len(changed["unresolved_failures"]), len(self.data["cases"]))
        changed = compare(unsure, failed)
        self.assertEqual(changed["regressions"], changed["confirmed_failures"])
        self.assertTrue(changed["regressions"])

    def test_markdown_report_cannot_replace_its_input(self):
        path = _write_run(build_run(self.data))
        self.addCleanup(path.unlink, missing_ok=True)
        before = path.read_bytes()
        with redirect_stderr(io.StringIO()):
            status = check_evals.main(["--results", str(path), "--report-md", str(path)])
        self.assertEqual(status, 2)
        self.assertEqual(before, path.read_bytes())

    def test_compare_flags_regression(self):
        baseline = build_run(self.data, result="pass")
        current = build_run(self.data, result="fail")
        current["release_ok"] = False
        comparison = compare(baseline, current)
        self.assertTrue(comparison["regressions"])
        self.assertTrue(comparison["blocking_failures"])

    def test_compare_rejects_invalid_run(self):
        baseline = build_run(self.data)
        baseline["cases"][0]["result"] = "not-a-result"
        with tempfile.TemporaryDirectory() as tmp:
            baseline_path = Path(tmp) / "baseline.json"
            current_path = Path(tmp) / "current.json"
            baseline_path.write_text(json.dumps(baseline), encoding="utf-8")
            current_path.write_text(json.dumps(build_run(self.data)), encoding="utf-8")
            output = io.StringIO()
            errors = io.StringIO()
            with redirect_stdout(output), redirect_stderr(errors):
                status = check_evals.main(["--compare", str(baseline_path), str(current_path)])
        self.assertEqual(status, 1)
        self.assertIn("result must be pass, fail, or uncertain", errors.getvalue())


def _write_run(run: dict) -> Path:
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False) as handle:
        json.dump(run, handle)
        return Path(handle.name)


def compare(baseline: dict, current: dict) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        baseline_path = Path(tmp) / "baseline.json"
        current_path = Path(tmp) / "current.json"
        baseline_path.write_text(json.dumps(baseline), encoding="utf-8")
        current_path.write_text(json.dumps(current), encoding="utf-8")
        output = io.StringIO()
        with redirect_stdout(output):
            check_evals.main(["--compare", str(baseline_path), str(current_path)])
    payload = json.loads(output.getvalue())
    if "regressions" not in payload:
        raise AssertionError("comparison payload lacks regressions")
    return payload


if __name__ == "__main__":
    unittest.main()
