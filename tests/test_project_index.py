"""Tests for the stable project index and search JSON contracts."""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import bioscroll

from bio_scroll.records.history import snapshot
from bio_scroll.records.project_index import build_index, search_project

RECORD_A = """---
record_id: LAB-20260102-01
date: 2026-01-02
experiment_type: cell culture
recorder: A
status: 草稿
manifest: data-manifest.json
---
# 第一份记录

原始文件：`result 1.tif`
"""

RECORD_B = """---
record_id: LAB-20260103-01
date: 2026-01-03
experiment_type: Western blot
recorder: B
status: 定稿
---
# 第二份记录

曝光时间 30 s。
"""


class ProjectIndex(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.experiments = self.root / "experiments"
        self.experiments.mkdir()
        self.record_a = self.experiments / "a.md"
        self.record_b = self.experiments / "b.md"
        self.record_a.write_text(RECORD_A, encoding="utf-8")
        self.record_b.write_text(RECORD_B, encoding="utf-8")
        (self.experiments / "data-manifest.json").write_text(
            json.dumps({"record_id": "LAB-20260102-01", "entries": []}),
            encoding="utf-8",
        )
        (self.root / "plans").mkdir()
        (self.root / "plans" / "plan.md").write_text(
            "---\ndoc_type: experiment-plan\nexperiment_type: cell culture\n---\n# Plan\n",
            encoding="utf-8",
        )
        bioscroll.snapshot(self.record_b, "Reviewer", "Reviewed")

    def test_index_summary_and_records(self):
        index = build_index(self.root)
        self.assertEqual(index["schema_version"], "1.0")
        self.assertEqual(index["summary"], {
            "records": 2,
            "files_scanned": 3,
            "files_failed": 0,
            "scan_complete": True,
            "draft": 1,
            "finalized": 1,
            "other": 0,
            "manifests": 1,
            "history_snapshots": 1,
        })
        self.assertEqual([item["path"] for item in index["records"]], ["experiments/a.md", "experiments/b.md"])
        first, second = index["records"]
        self.assertEqual(first["record_id"], "LAB-20260102-01")
        self.assertEqual(first["title"], "第一份记录")
        self.assertEqual(first["manifest"], "experiments/data-manifest.json")
        self.assertTrue(first["manifest_exists"])
        self.assertFalse(first["finalized"])
        self.assertEqual(first["history_count"], 0)
        self.assertTrue(second["finalized"])
        self.assertEqual(second["history_count"], 1)
        self.assertEqual(second["status"], "定稿")

    def test_aborted_snapshot_is_not_counted_as_history(self):
        snapshot(self.record_b, "Reviewer", "Failed run", state="aborted")
        index = build_index(self.root)
        second = index["records"][1]
        self.assertEqual(second["history_count"], 1)
        self.assertEqual(index["summary"]["history_snapshots"], 1)

    def test_list_json_cli(self):
        output = io.StringIO()
        with redirect_stdout(output):
            status = bioscroll.run(["list", str(self.root), "--json"])
        self.assertEqual(status, 0)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["summary"]["records"], 2)
        self.assertEqual(payload["records"][0]["path"], "experiments/a.md")
        self.assertEqual(payload["records"][1]["history_count"], 1)

    def test_list_human_output_keeps_paths(self):
        output = io.StringIO()
        with redirect_stdout(output):
            bioscroll.run(["list", str(self.root)])
        text = output.getvalue()
        self.assertIn("LAB-20260102-01", text)
        self.assertIn(str(self.record_a), text)
        self.assertIn("LAB-20260103-01", text)

    def test_search_human_output_keeps_paths(self):
        output = io.StringIO()
        with redirect_stdout(output):
            status = bioscroll.run(["search", str(self.root), "曝光"])
        self.assertEqual(status, 0)
        text = output.getvalue()
        self.assertIn("LAB-20260103-01", text)
        self.assertIn(str(self.record_b), text)
        self.assertNotIn("LAB-20260102-01", text)

    def test_missing_record_id_is_tolerated(self):
        path = self.experiments / "no-id.md"
        path.write_text(
            "---\nexperiment_type: Western blot\nstatus: 草稿\n---\n# Without ID\n",
            encoding="utf-8",
        )
        index = build_index(self.root)
        entry = next(item for item in index["records"] if item["path"] == "experiments/no-id.md")
        self.assertEqual(entry["record_id"], "")
        self.assertEqual(entry["history_count"], 0)

    def test_nested_manifest_path_is_project_relative(self):
        nested = self.experiments / "nested"
        nested.mkdir()
        data_dir = self.root / "data"
        data_dir.mkdir()
        (data_dir / "manifest.json").write_text(
            json.dumps({"record_id": "LAB-20260104-01", "entries": []}),
            encoding="utf-8",
        )
        (nested / "nested.md").write_text(
            "---\nrecord_id: LAB-20260104-01\nexperiment_type: Western blot\n"
            "manifest: ../../data/manifest.json\n---\n# Nested\n",
            encoding="utf-8",
        )
        index = build_index(self.root)
        entry = next(item for item in index["records"] if item["path"] == "experiments/nested/nested.md")
        self.assertEqual(entry["manifest"], "data/manifest.json")
        self.assertTrue(entry["manifest_exists"])

    def test_search_json_and_no_path_match(self):
        result = search_project(self.root, "曝光")
        self.assertEqual(result["query"], "曝光")
        self.assertEqual(result["summary"], {"records": 2, "matches": 1})
        match = result["matches"][0]
        self.assertEqual(match["record_id"], "LAB-20260103-01")
        self.assertGreater(match["line"], 0)
        self.assertIn("曝光", match["excerpt"])

        path_match = search_project(self.root, "b.md")
        self.assertEqual(path_match["matches"], [])

    def test_search_cli_json(self):
        output = io.StringIO()
        with redirect_stdout(output):
            status = bioscroll.run(["search", str(self.root), "第一份", "--json"])
        self.assertEqual(status, 0)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["summary"]["matches"], 1)
        self.assertEqual(payload["matches"][0]["record_id"], "LAB-20260102-01")

    def test_empty_project(self):
        empty = self.root / "empty"
        empty.mkdir()
        index = build_index(empty)
        self.assertEqual(index["records"], [])
        self.assertEqual(index["summary"], {
            "records": 0,
            "files_scanned": 0,
            "files_failed": 0,
            "scan_complete": True,
            "draft": 0,
            "finalized": 0,
            "other": 0,
            "manifests": 0,
            "history_snapshots": 0,
        })
        self.assertEqual(search_project(empty, "anything")["matches"], [])

    def test_invalid_inputs(self):
        with self.assertRaisesRegex(ValueError, "SEARCH_QUERY_EMPTY"):
            search_project(self.root, "  ")
        with self.assertRaisesRegex(ValueError, "PROJECT_NOT_FOUND"):
            build_index(self.root / "missing")

    def test_schema_files_describe_required_fields(self):
        for name in ("project-index.schema.json", "project-search.schema.json"):
            schema = json.loads((ROOT / "assets" / name).read_text(encoding="utf-8"))
            self.assertEqual(schema["properties"]["schema_version"]["const"], "1.0")
            self.assertIn("$defs", schema)


if __name__ == "__main__":
    unittest.main()
