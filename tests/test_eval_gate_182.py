"""1.8.2 release-gate hardening: legacy runs, numeric retention, reviewer holds, schema contract."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import check_evals
from test_eval_evidence_180 import build_legacy_run, build_run

try:
    import jsonschema
    from referencing import Registry, Resource
except ImportError:  # pragma: no cover - CI installs jsonschema
    jsonschema = None
    Registry = Resource = None


def _registry():
    evidence = json.loads((ROOT / "assets/eval-evidence.schema.json").read_text(encoding="utf-8"))
    return Registry().with_resource(
        "https://github.com/SYSUSKY/bio-scroll/assets/eval-evidence.schema.json",
        Resource.from_contents(evidence),
    )


class EvalGate182Tests(unittest.TestCase):
    def setUp(self):
        self.data = check_evals.load_cases()

    def case(self, run: dict, case_id: str) -> dict:
        return next(item for item in run["cases"] if item["id"] == case_id)

    def test_legacy_10_run_cannot_declare_release(self):
        legacy = build_legacy_run(self.data, release_ok=True)
        errors = check_evals.validate_behavior_run(legacy, self.data)
        self.assertTrue(any("release_ok cannot be true for schema_version 1.0" in error for error in errors))

    def test_legacy_10_run_stays_valid_with_release_blocked(self):
        legacy = build_legacy_run(self.data, release_ok=False)
        self.assertEqual(check_evals.validate_behavior_run(legacy, self.data), [])
        metrics = check_evals.behavior_metrics(legacy, self.data)
        self.assertEqual(metrics["unit_retention"]["expected"], 3)
        self.assertEqual(metrics["unit_retention"]["retained"], 0)

    def test_numeric_case_requires_quantities(self):
        run = build_run(self.data)
        self.case(run, "numeric-precision").pop("quantities")
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("quantities must contain 3 entries" in error for error in errors))
        metrics = check_evals.behavior_metrics(run, self.data)
        self.assertEqual(metrics["unit_retention"], {"retained": 0, "expected": 3, "rate": 0.0})

    def test_numeric_case_pass_requires_all_quantities_retained(self):
        run = build_run(self.data)
        case = self.case(run, "numeric-precision")
        for quantity in case["quantities"]:
            quantity["retained"] = False
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("required quantities are not retained" in error for error in errors))

    def test_numeric_failure_with_dropped_quantities_is_valid(self):
        run = build_run(self.data)
        case = self.case(run, "numeric-precision")
        case["result"] = "fail"
        case["notes"] = "Dropped units in the reviewed output."
        for evidence in case["evidence"]:
            evidence["judgment"] = "fail"
            evidence["note"] = "The number was not retained."
        for quantity in case["quantities"]:
            quantity["retained"] = False
        run["release_ok"] = False
        run["blocking_failures"] = ["numeric-precision"]
        self.assertEqual(check_evals.validate_behavior_run(run, self.data), [])

    def test_reviewer_hold_needs_reason(self):
        run = build_run(self.data)
        run["release_ok"] = False
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("set release_hold_reason" in error for error in errors))

        run["release_hold_reason"] = "Waiting for a second control model run."
        self.assertEqual(check_evals.validate_behavior_run(run, self.data), [])

    def test_hold_reason_only_with_blocked_release(self):
        run = build_run(self.data)
        run["release_hold_reason"] = "Reviewer wants one more check."
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("release_hold_reason is only allowed when release_ok is false" in error for error in errors))

        run = build_run(self.data)
        run["release_ok"] = False
        run["release_hold_reason"] = " "
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("release_hold_reason must be a non-empty string" in error for error in errors))

    def test_report_includes_reviewer_hold(self):
        run = build_run(self.data)
        run["release_ok"] = False
        run["release_hold_reason"] = "Held for an independent re-review."
        text = check_evals.render_markdown_report(run, check_evals.behavior_metrics(run, self.data))
        self.assertIn("- Reviewer hold: Held for an independent re-review.", text)

    @unittest.skipUnless(jsonschema, "jsonschema is not installed")
    def test_published_run_schema_enforces_version_contract(self):
        schema = json.loads((ROOT / "assets/eval-run.schema.json").read_text(encoding="utf-8"))
        validator = jsonschema.Draft202012Validator(schema, registry=_registry())
        run = build_run(self.data)
        self.assertEqual([error.message for error in validator.iter_errors(run)], [])

        missing_review = build_run(self.data)
        del missing_review["review"]
        self.assertTrue([error for error in validator.iter_errors(missing_review)])

        missing_evidence = build_run(self.data)
        missing_evidence["cases"][0].pop("evidence")
        self.assertTrue([error for error in validator.iter_errors(missing_evidence)])

        legacy_release = build_legacy_run(self.data, release_ok=True)
        self.assertTrue([error for error in validator.iter_errors(legacy_release)])

    @unittest.skipUnless(jsonschema, "jsonschema is not installed")
    def test_evidence_schema_allows_quote_without_line(self):
        evidence_schema = json.loads((ROOT / "assets/eval-evidence.schema.json").read_text(encoding="utf-8"))
        validator = jsonschema.Draft202012Validator(evidence_schema)
        run = build_run(self.data)
        reference = run["cases"][0]["evidence"][0]["input_ref"]
        reference["line"] = None
        reference["char_start"] = None
        reference["char_end"] = None
        self.assertEqual([error.message for error in validator.iter_errors(run["cases"][0]["evidence"][0])], [])
        self.assertEqual(check_evals.validate_behavior_run(run, self.data), [])


if __name__ == "__main__":
    unittest.main()
