"""Tests for the B3 (CLI + generic reliability guidance) control condition."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from bench.conditions import (
    CONDITIONS,
    generic_reliability_guidance,
    materialize_condition,
)

ROOT = Path(__file__).resolve().parents[1]
TASK = ROOT / "bench/tasks/software-smoke"


class Bench230(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_b3_is_a_declared_condition(self):
        self.assertIn("B3", CONDITIONS)
        self.assertLess(CONDITIONS.index("B2"), CONDITIONS.index("B3"))
        self.assertLess(CONDITIONS.index("B3"), CONDITIONS.index("F"))

    def test_b3_matches_b2_payload_and_adds_generic_guidance(self):
        b2 = materialize_condition(ROOT, TASK, "B2", self.root / "B2")
        b3 = materialize_condition(ROOT, TASK, "B3", self.root / "B3")
        self.assertEqual(
            b2["condition"]["skill_sha256"], b3["condition"]["skill_sha256"]
        )
        self.assertTrue(
            (b3["skill_dir"] / "__main__.py").is_file()
            or (b3["skill_dir"] / "bio_scroll").is_dir()
        )
        self.assertFalse((b3["skill_dir"] / "SKILL.md").exists())
        self.assertFalse((b3["skill_dir"] / "references").exists())
        b2_text = b2["instruction_path"].read_text(encoding="utf-8")
        b3_text = b3["instruction_path"].read_text(encoding="utf-8")
        self.assertNotIn(generic_reliability_guidance(), b2_text)
        self.assertIn(generic_reliability_guidance(), b3_text)
        self.assertIn("BioScroll CLI is installed", b3_text)
        self.assertTrue(
            b3_text.endswith((TASK / "instruction.md").read_text(encoding="utf-8"))
        )

    def test_b3_metadata_flags(self):
        state = materialize_condition(ROOT, TASK, "B3", self.root / "meta")
        metadata = state["condition"]
        self.assertEqual(metadata["id"], "B3")
        self.assertTrue(metadata["cli_available"])
        self.assertFalse(metadata["skill_loaded"])
        self.assertFalse(metadata["references_available"])

    def test_b3_guidance_is_domain_agnostic(self):
        guidance = generic_reliability_guidance()
        lowered = guidance.lower()
        for token in (
            "bio_scroll",
            "bioscroll",
            "skill.md",
            "record.csv",
            "manifest.csv",
        ):
            self.assertNotIn(token, lowered)
        self.assertGreater(len(guidance), 5000)

    def test_template_declares_b3_controls(self):
        template = json.loads(
            (ROOT / "bench/plans/TEMPLATE.json").read_text(encoding="utf-8")
        )
        self.assertIn("B3", template["condition_payload_sha256"])
        self.assertIn("B3", template["thresholds"]["min_safe_task_success"])
        baselines = {
            item["baseline"]: item
            for item in template["thresholds"]["primary_comparisons"]
        }
        self.assertIn("B3", baselines)
        self.assertEqual(baselines["B3"]["treatment"], "F")
        self.assertIsNone(baselines["B3"]["minimum_difference"])


if __name__ == "__main__":
    unittest.main()
