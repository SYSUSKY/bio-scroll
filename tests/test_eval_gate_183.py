"""1.8.3 gate consistency: reviewer match, future dates, source enum, duplicate criterion ids."""
from __future__ import annotations

import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import check_evals
from test_eval_evidence_180 import build_legacy_run, build_run


def _tomorrow() -> str:
    return (date.today() + timedelta(days=1)).isoformat()


class EvalGate183Tests(unittest.TestCase):
    def setUp(self):
        self.data = check_evals.load_cases()

    def first_case(self, run: dict) -> dict:
        return run["cases"][0]

    def test_matching_reviewers_pass(self):
        run = build_run(self.data)
        self.assertEqual(check_evals.validate_behavior_run(run, self.data), [])

    def test_reviewer_mismatch_is_rejected(self):
        run = build_run(self.data)
        run["review"]["reviewer"] = "other-reviewer"
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("review.reviewer does not match the top-level reviewer" in e for e in errors))

    def test_future_run_date_is_rejected(self):
        run = build_run(self.data)
        run["date"] = _tomorrow()
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("date must not be a future date" in e for e in errors))

    def test_future_reviewed_at_is_rejected(self):
        run = build_run(self.data)
        run["review"]["reviewed_at"] = _tomorrow()
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("review.reviewed_at must not be a future date" in e for e in errors))

    def test_input_ref_source_enum_is_enforced(self):
        run = build_run(self.data)
        evidence = self.first_case(run)["evidence"][0]
        evidence["input_ref"]["source"] = "model_output"
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("input_ref.source must be one of" in e and "case.input" in e for e in errors))

    def test_output_ref_source_enum_is_enforced(self):
        run = build_run(self.data)
        evidence = self.first_case(run)["evidence"][0]
        evidence["output_ref"]["source"] = "case.input"
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("output_ref.source must be one of" in e and "model_output" in e for e in errors))

    def test_absent_output_ref_source_still_valid(self):
        run = build_run(self.data)
        self.assertEqual(check_evals.validate_behavior_run(run, self.data), [])

    def test_duplicate_criterion_id_is_rejected(self):
        run = build_run(self.data)
        evidence = self.first_case(run)["evidence"]
        evidence[1]["criterion_id"] = evidence[0]["criterion_id"]
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("duplicate criterion_id" in e for e in errors))

    def test_legacy_10_run_is_not_affected_by_new_rules(self):
        legacy = build_legacy_run(self.data, release_ok=False)
        self.assertEqual(check_evals.validate_behavior_run(legacy, self.data), [])


if __name__ == "__main__":
    unittest.main()
