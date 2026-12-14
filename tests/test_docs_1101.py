#!/usr/bin/env python3
"""1.10.1 regressions: the handoff brief reads as Chinese end to end."""
from __future__ import annotations

import re
import unittest

from bio_scroll.records import handoff

COUNTS = {
    "records": 2,
    "finalized": 1,
    "drafts": 1,
    "review_required": 0,
    "snapshots": 1,
    "transactions": 0,
    "pending_transactions": 0,
    "errors": 1,
    "warnings": 0,
    "infos": 0,
}


def _report(*, actions=None, blockers=None, verdict="blocked") -> dict:
    return {
        "passed": verdict != "blocked",
        "brief": {
            "verdict": verdict,
            "blockers": blockers or [],
            "review_required": [],
            "actions": actions or [],
            "counts": dict(COUNTS),
        },
    }


class HandoffBriefChineseTest(unittest.TestCase):
    def test_every_known_action_renders_chinese(self):
        actions = [
            "Resolve ledger conflicts before applying `ledger reconcile --apply`.",
            "Inspect unfinished transactions with `transaction inspect`.",
            "Review missing or tampered attachments before handoff.",
            "Assign sample_id values to manifest entries before treating them as verified.",
            "Check an external project archive with handoff --backup <archive.zip>.",
            "Create and verify a current project backup before handoff.",
            "No blocking handoff issue was reported by the read-only checks.",
            "Finish review for 3 record(s) marked 待复核.",
        ]
        text = handoff.brief_text(_report(actions=actions))
        section = text.split("建议动作：", 1)[1]
        for line in section.splitlines():
            if not line.strip():
                continue
            body = re.sub(r"^\s*\d+\.\s*", "", line)
            self.assertTrue(re.search(r"[\u4e00-\u9fff]", body), body)
            self.assertNotRegex(body, r"^(Check|Create|Resolve|Inspect|Review|Assign|Finish) ")

    def test_unknown_action_is_kept_verbatim(self):
        self.assertEqual(handoff.action_text("A future action."), "A future action.")

    def test_review_action_keeps_the_count(self):
        self.assertIn("3 条", handoff.action_text("Finish review for 3 record(s) marked 待复核."))

    def test_truncated_blocker_states_the_total(self):
        blockers = [
            {
                "code": "MANIFEST_MISSING",
                "severity": "error",
                "count": 9,
                "message": "missing",
                "paths": ["a.md", "b.md", "c.md"],
            }
        ]
        text = handoff.brief_text(_report(blockers=blockers))
        self.assertIn("（共 9 处）", text)
        self.assertLessEqual(len(text.splitlines()), 20)

    def test_complete_blocker_list_has_no_extra_label(self):
        blockers = [
            {"code": "HASH_MISMATCH", "severity": "error", "count": 2, "message": "m", "paths": ["a.md", "b.md"]}
        ]
        text = handoff.brief_text(_report(blockers=blockers))
        self.assertNotIn("（共", text)
        self.assertIn("a.md、b.md", text)


if __name__ == "__main__":
    unittest.main()