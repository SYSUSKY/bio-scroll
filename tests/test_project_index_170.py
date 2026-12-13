"""Index and search behavior tests for BioScroll 1.7.0."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from bio_scroll.records.project_index import build_index, search_project

RECORD_A = """---
record_id: LAB-20261212-01
date: 2026-12-12
experiment_type: Western blot
status: 草稿
recorder: Tester
---
# Record A

一抗孵育过夜。
Western blot 条带可见。
二抗室温 1 h。
"""

RECORD_B = """---
record_id: LAB-20261212-02
date: 2026-12-12
experiment_type: Western blot
status: 草稿
recorder: Tester
---
# Record B

Western blot 重复验证信号。
"""

LONG_LINE = "x" * 180 + "WB" + "y" * 180


class ProjectIndex170Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.experiments = self.root / "experiments"
        self.experiments.mkdir()
        (self.experiments / "record-a.md").write_text(RECORD_A, encoding="utf-8")
        (self.experiments / "record-b.md").write_text(RECORD_B, encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_search_returns_context_and_match_fields(self):
        result = search_project(self.root, "条带可见", context_lines=1)
        self.assertEqual(result["summary"]["matches"], 1)
        match = result["matches"][0]
        self.assertEqual(match["record_id"], "LAB-20261212-01")
        self.assertEqual(match["line"], 11)
        self.assertEqual(match["matched_text"], "条带可见")
        self.assertEqual(match["context_before"], "一抗孵育过夜。")
        self.assertEqual(match["context_after"], "二抗室温 1 h。")
        self.assertEqual(match["match_count"], 1)

    def test_long_line_keeps_matched_substring(self):
        long_record = self.experiments / "long.md"
        long_record.write_text(
            "---\nrecord_id: LAB-20261212-03\ndate: 2026-12-12\nexperiment_type: WB\nstatus: 草稿\n---\n"
            "# Long\n\n" + LONG_LINE + "\n",
            encoding="utf-8",
        )
        result = search_project(self.root, "WB")
        match = next(item for item in result["matches"] if item["record_id"] == "LAB-20261212-03")
        self.assertIn("WB", match["excerpt"])
        self.assertEqual(match["matched_text"], "WB")

    def test_case_sensitive_search(self):
        insensitive = search_project(self.root, "western")
        self.assertEqual(insensitive["summary"]["matches"], 2)
        sensitive = search_project(self.root, "western", case_sensitive=True)
        self.assertEqual(sensitive["summary"]["matches"], 0)

    def test_path_is_not_searched(self):
        path_record = self.experiments / "cell-culture.md"
        path_record.write_text(
            "---\nrecord_id: LAB-20261212-04\ndate: 2026-12-12\nexperiment_type: cell\nstatus: 草稿\n---\n"
            "# Untitled record\n\nNo body keyword here.\n",
            encoding="utf-8",
        )
        result = search_project(self.root, "culture")
        self.assertNotIn("LAB-20261212-04", [item["record_id"] for item in result["matches"]])

    def test_limit_and_parameter_validation(self):
        limited = search_project(self.root, "Western", limit=1)
        self.assertEqual(len(limited["matches"]), 1)
        with self.assertRaisesRegex(ValueError, "SEARCH_QUERY_EMPTY"):
            search_project(self.root, "   ")
        with self.assertRaisesRegex(ValueError, "SEARCH_CONTEXT_INVALID"):
            search_project(self.root, "Western", context_lines=-1)
        with self.assertRaisesRegex(ValueError, "SEARCH_LIMIT_INVALID"):
            search_project(self.root, "Western", limit=0)

    def test_index_reuses_snapshot(self):
        from bio_scroll.records.project_snapshot import load_snapshot

        snapshot = load_snapshot(self.root, body_policy="metadata")
        index = build_index(self.root, snapshot=snapshot)
        self.assertEqual(index["summary"]["records"], 2)
        self.assertEqual(index["records"][0]["history_count"], 0)


if __name__ == "__main__":
    unittest.main()
