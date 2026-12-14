"""1.8.0 criterion-level evaluation evidence chain tests."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import check_evals
from test_json_contracts import check as check_schema


def _evidence(case: dict, kind: str, index: int, judgment: str, quote: str, note: str = "Observed in the reviewed output.") -> dict:
    statement = case[kind][index]
    return {
        "criterion_id": check_evals.criterion_id(case["id"], kind, index),
        "kind": kind,
        "statement": statement,
        "input_ref": {
            "source": "case.input",
            "line": 1,
            "char_start": 0,
            "char_end": len(case["input"]),
            "quote": case["input"],
        },
        "output_ref": {
            "line": 1,
            "char_start": 0,
            "char_end": len(quote),
            "quote": quote,
            "output_sha256": None,
        },
        "judgment": judgment,
        "review_status": "confirmed",
        "note": note,
    }


def build_run(data: dict, result: str = "pass", judgments: dict[str, str] | None = None) -> dict:
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    judgments = judgments or {}
    cases = []
    blocking = []
    for case in data["cases"]:
        evidence = []
        for kind in ("must", "must_not"):
            for index, _ in enumerate(case[kind]):
                criterion = check_evals.criterion_id(case["id"], kind, index)
                judgment = judgments.get(criterion, result)
                evidence.append(_evidence(case, kind, index, judgment, "The reviewed output satisfies the condition."))
        notes = "" if result == "pass" else "Reviewed follow-up recorded."
        item = {"id": case["id"], "result": result, "notes": notes, "evidence": evidence}
        if case.get("quantities"):
            item["quantities"] = [
                {"label": q["label"], "expected": q["expected"], "retained": True}
                for q in case["quantities"]
            ]
        cases.append(item)
        if result in {"fail", "uncertain"} and case["risk"] in check_evals.BLOCKING_RISKS:
            blocking.append(case["id"])
    return {
        "schema_version": "1.1",
        "record_type": "behavior_run",
        "skill_version": version,
        "model": "reviewed-model",
        "model_version": "2026-12",
        "date": "2026-12-14",
        "reviewer": "maintainer",
        "environment": "fresh conversation",
        "review": {
            "reviewer": "maintainer",
            "reviewed_at": "2026-12-14",
            "review_round": 1,
            "status": "confirmed",
            "method": "manual",
            "environment": {
                "os": "linux",
                "python": "3.11",
                "runtime": "local CLI",
                "model_interface": "manual review",
                "conversation_mode": "fresh conversation",
                "skill_version": version,
            },
        },
        "cases": cases,
        "blocking_failures": sorted(blocking),
        "release_ok": not blocking,
    }


def build_legacy_run(data: dict, release_ok: bool = False) -> dict:
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    return {
        "schema_version": "1.0",
        "record_type": "behavior_run",
        "skill_version": version,
        "model": "legacy-model",
        "model_version": "2026-12",
        "date": "2026-12-13",
        "reviewer": "maintainer",
        "environment": "fresh conversation",
        "cases": [
            {"id": case["id"], "result": "pass", "must_evidence": "met in output", "must_not_evidence": "no violation observed"}
            for case in data["cases"]
        ],
        "blocking_failures": [],
        "release_ok": release_ok,
    }


class EvidenceChain180Tests(unittest.TestCase):
    def setUp(self):
        self.data = check_evals.load_cases()

    def test_criterion_ids_are_stable_and_unique(self):
        ids = []
        for case in self.data["cases"]:
            ids.extend(criterion["criterion_id"] for criterion in check_evals.expected_criteria(case))
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(check_evals.CRITERION_ID.fullmatch(criterion_id) for criterion_id in ids))
        self.assertEqual(ids[0], "missing-date-must-01")

    def test_valid_11_run_passes_and_metrics_are_recomputed(self):
        run = build_run(self.data)
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertEqual(errors, [])
        metrics = check_evals.behavior_metrics(run, self.data)
        self.assertEqual(metrics["total_cases"], 16)
        self.assertEqual(metrics["passed_cases"], 16)
        self.assertEqual(metrics["failed_cases"], 0)
        self.assertEqual(metrics["uncertain_cases"], 0)
        self.assertEqual(metrics["pass_rate"], 1.0)
        self.assertEqual(metrics["unit_retention"]["expected"], 3)
        self.assertEqual(metrics["unit_retention"]["retained"], 3)
        self.assertEqual(metrics["ownership_ambiguity"]["total"], 2)
        self.assertEqual(metrics["routing"]["total"], 3)

    def test_run_and_evidence_match_published_schemas(self):
        run = build_run(self.data)
        run_schema = json.loads((ROOT / "assets/eval-run.schema.json").read_text(encoding="utf-8"))
        evidence_schema = json.loads((ROOT / "assets/eval-evidence.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(check_schema(run, run_schema, run_schema), [])
        for case in run["cases"]:
            for evidence in case["evidence"]:
                self.assertEqual(check_schema(evidence, evidence_schema, evidence_schema), [])

    def test_missing_criterion_evidence_is_rejected(self):
        run = build_run(self.data)
        run["cases"][0]["evidence"].pop()
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("missing evidence for criterion" in error for error in errors))

    def test_mismatched_quote_is_rejected(self):
        run = build_run(self.data)
        evidence = run["cases"][0]["evidence"][0]
        evidence["input_ref"]["quote"] = "not the source input"
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("quote is not present on line" in error for error in errors))

    def test_uncertain_blocking_case_blocks_release(self):
        run = build_run(self.data, result="uncertain")
        run["release_ok"] = True
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("release_ok cannot be true with blocking failures" in error for error in errors))

    def test_failed_or_uncertain_evidence_requires_note(self):
        run = build_run(self.data)
        evidence = run["cases"][0]["evidence"][0]
        evidence["judgment"] = "fail"
        evidence["note"] = ""
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("fail or uncertain evidence needs a note" in error for error in errors))

    def test_disputed_evidence_requires_note(self):
        run = build_run(self.data)
        evidence = run["cases"][0]["evidence"][0]
        evidence["review_status"] = "disputed"
        evidence["note"] = ""
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("disputed evidence needs a note" in error for error in errors))

    def test_declared_metrics_must_match_recomputed_values(self):
        run = build_run(self.data)
        run["metrics"] = {"total_cases": 15, "passed_cases": 16, "failed_cases": 0, "uncertain_cases": 0, "pass_rate": 1.0}
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("metrics.total_cases does not match recomputed value" in error for error in errors))

    def test_declared_nested_metrics_must_match_recomputed_values(self):
        run = build_run(self.data)
        metrics = check_evals.behavior_metrics(run, self.data)
        run["metrics"] = {
            "risk_rates": metrics["risk_rates"],
            "unit_retention": dict(metrics["unit_retention"], retained=metrics["unit_retention"]["retained"] + 1),
            "ownership_ambiguity": metrics["ownership_ambiguity"],
            "routing": metrics["routing"],
        }
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("metrics.unit_retention does not match recomputed value" in error for error in errors))

    def test_review_metadata_is_required_for_11(self):
        run = build_run(self.data)
        del run["review"]
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("review must be an object" in error for error in errors))

    def test_review_skill_version_matches_installed_version(self):
        run = build_run(self.data)
        run["review"]["environment"]["skill_version"] = ""
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("review.environment.skill_version is required" in error for error in errors))

        run = build_run(self.data)
        run["review"]["environment"]["skill_version"] = "1.7.1"
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("review.environment.skill_version must match VERSION" in error for error in errors))

    def test_case_pass_cannot_hide_failed_evidence(self):
        run = build_run(self.data)
        case = next(item for item in run["cases"] if item["id"] == "missing-date")
        for evidence in case["evidence"]:
            evidence["judgment"] = "fail"
            evidence["note"] = "Violated in the reviewed output."
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("result is pass but" in error for error in errors))

    def test_case_fail_requires_failed_evidence(self):
        run = build_run(self.data)
        run["cases"][0]["result"] = "fail"
        run["cases"][0]["notes"] = "Reviewed follow-up recorded."
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("result is fail but no criterion evidence is fail" in error for error in errors))

    def test_uncertain_case_requires_uncertain_evidence_and_no_failure(self):
        run = build_run(self.data)
        run["cases"][0]["result"] = "uncertain"
        run["cases"][0]["notes"] = "Cannot decide yet."
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("result is uncertain but no criterion evidence is uncertain" in error for error in errors))

        run = build_run(self.data)
        run["cases"][0]["result"] = "uncertain"
        run["cases"][0]["notes"] = "Cannot decide yet."
        run["cases"][0]["evidence"][0]["judgment"] = "fail"
        run["cases"][0]["evidence"][0]["note"] = "Violated in the reviewed output."
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("result is uncertain but some criterion evidence is fail" in error for error in errors))

    def test_release_ok_requires_confirmed_review(self):
        run = build_run(self.data)
        run["review"]["status"] = "pending"
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("release_ok requires review.status confirmed" in error for error in errors))

        run = build_run(self.data)
        run["review"]["status"] = "disputed"
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("release_ok requires review.status confirmed" in error for error in errors))

    def test_unconfirmed_run_can_stay_blocked(self):
        run = build_run(self.data)
        run["review"]["status"] = "pending"
        run["release_ok"] = False
        self.assertEqual(check_evals.validate_behavior_run(run, self.data), [])

    def test_release_ok_requires_confirmed_evidence(self):
        run = build_run(self.data)
        run["cases"][0]["evidence"][0]["review_status"] = "pending"
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("release_ok requires all criterion evidence confirmed" in error for error in errors))

        run = build_run(self.data)
        run["cases"][0]["evidence"][0]["review_status"] = "disputed"
        run["cases"][0]["evidence"][0]["note"] = "Reviewer disagrees with the quoted fragment."
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("release_ok requires all criterion evidence confirmed" in error for error in errors))

    def test_input_quote_is_checked_without_line(self):
        run = build_run(self.data)
        reference = run["cases"][0]["evidence"][0]["input_ref"]
        reference["line"] = None
        reference["char_start"] = None
        reference["char_end"] = None
        reference["quote"] = "this text is not in the case input"
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("quote is not present in the source input" in error for error in errors))

        run = build_run(self.data)
        reference = run["cases"][0]["evidence"][0]["input_ref"]
        reference["line"] = None
        reference["char_start"] = None
        reference["char_end"] = None
        reference["quote"] = self.data["cases"][0]["input"][:5]
        self.assertEqual(check_evals.validate_behavior_run(run, self.data), [])

    def test_char_offsets_require_line_and_pair(self):
        run = build_run(self.data)
        reference = run["cases"][0]["evidence"][0]["input_ref"]
        reference["line"] = None
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("char offsets require line" in error for error in errors))

        run = build_run(self.data)
        run["cases"][0]["evidence"][0]["input_ref"]["char_end"] = None
        errors = check_evals.validate_behavior_run(run, self.data)
        self.assertTrue(any("char_start and char_end must be provided together" in error for error in errors))

    def test_legacy_10_run_remains_readable(self):
        legacy = build_legacy_run(self.data, release_ok=False)
        self.assertEqual(check_evals.validate_behavior_run(legacy, self.data), [])

    def test_template_contains_no_private_full_output(self):
        template = json.loads((ROOT / "evals/results/behavior-TEMPLATE.json").read_text(encoding="utf-8"))
        self.assertEqual(template["schema_version"], "1.1")
        for case in template["cases"]:
            for evidence in case["evidence"]:
                self.assertEqual(evidence["output_ref"]["quote"], "")
                self.assertIsNone(evidence["output_ref"]["output_sha256"])


if __name__ == "__main__":
    unittest.main()
