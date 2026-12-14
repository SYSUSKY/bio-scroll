"""Checks for the package boundary and compatibility layer."""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Architecture(unittest.TestCase):
    def test_package_modules_import(self):
        import bio_scroll.cli
        import bio_scroll.core.frontmatter
        import bio_scroll.exporters.docx
        import bio_scroll.records.doctor
        import bio_scroll.records.doctor_output
        import bio_scroll.records.lifecycle
        import bio_scroll.records.project_index
        import bio_scroll.records.project_snapshot
        import bio_scroll.records.quickstart
        import bio_scroll.records.validate

        self.assertEqual(bio_scroll.cli.__name__, "bio_scroll.cli")
        self.assertTrue(callable(bio_scroll.core.frontmatter.parse_frontmatter))
        self.assertTrue(callable(bio_scroll.records.doctor.scan))
        self.assertTrue(callable(bio_scroll.records.doctor_output.format_report))
        self.assertTrue(callable(bio_scroll.records.validate.check_file))
        self.assertTrue(callable(bio_scroll.records.lifecycle.finalize))
        self.assertTrue(callable(bio_scroll.records.project_index.build_index))
        self.assertTrue(callable(bio_scroll.records.project_index.search_project))
        self.assertTrue(callable(bio_scroll.records.quickstart.create))
        self.assertTrue(callable(bio_scroll.exporters.docx.build_single))

    def test_citation_matches_version(self):
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        self.assertIn(f'version: "{version}"', citation)
        self.assertIn("SYSUSKY BioScroll contributors", citation)

    def test_wrappers_are_thin(self):
        wrapper = (ROOT / "scripts/check_record.py").read_text(encoding="utf-8")
        self.assertIn("from bio_scroll.records.validate import *", wrapper)
        self.assertNotIn("def check_file", wrapper)

    def test_module_cli_entry_point(self):
        result = subprocess.run(
            [sys.executable, "-m", "bio_scroll", "--help"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("validate", result.stdout)

    def test_release_manifest_covers_package_and_docs(self):
        entries = (ROOT / "scripts/release-files.txt").read_text(encoding="utf-8").splitlines()
        self.assertIn("bio_scroll/", entries)
        self.assertIn("docs/refactor-1.1.3.md", entries)
        self.assertIn("docs/record-lifecycle.md", entries)
        self.assertIn("docs/validation-report.md", entries)
        self.assertIn("docs/project-doctor.md", entries)
        self.assertIn("docs/backup-verification.md", entries)
        self.assertIn("assets/validation-report.schema.json", entries)
        self.assertIn("assets/project-index.schema.json", entries)
        self.assertIn("assets/project-search.schema.json", entries)
        self.assertIn("assets/performance-benchmark.schema.json", entries)
        self.assertIn("assets/doctor-report.schema.json", entries)
        self.assertIn("assets/eval-run.schema.json", entries)
        self.assertIn("assets/eval-evidence.schema.json", entries)
        self.assertIn("docs/eval-evidence.md", entries)
        self.assertIn("SECURITY.md", entries)
        self.assertIn("CITATION.cff", entries)
        self.assertNotIn("CONTRIBUTING.md", entries)
        self.assertIn("docs/project-index.md", entries)
        self.assertIn("assets/quickstart/record.md", entries)
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertIn(f"evals/results/pack-validation-{version}.json", entries)
        self.assertNotIn("evals/results/pack-validation-1.8.2.json", entries)
        self.assertFalse(any("behavior-run" in entry for entry in entries))
        self.assertFalse(any(entry.startswith("evals/results/behavior-") and entry != "evals/results/behavior-TEMPLATE.json" for entry in entries))
        self.assertIn("scripts/check_evals.py", entries)
        self.assertIn("scripts/benchmark_project.py", entries)
        self.assertIn("scripts/check_json.py", entries)
        self.assertIn("scripts/check_links.py", entries)
        self.assertIn("tests/test_evals.py", entries)
        self.assertIn("tests/test_json_contracts.py", entries)
        self.assertIn("tests/test_reliability_161.py", entries)
        self.assertIn("tests/test_project_snapshot_170.py", entries)
        self.assertIn("tests/test_project_index_170.py", entries)
        self.assertIn("tests/test_reliability_170.py", entries)
        self.assertIn("tests/test_reliability_171.py", entries)
        self.assertIn("tests/test_eval_evidence_180.py", entries)
        self.assertIn("tests/test_eval_report_180.py", entries)
        self.assertIn("tests/test_project_index.py", entries)
        self.assertIn("tests/test_doctor.py", entries)
        self.assertIn("tests/test_quickstart.py", entries)
        self.assertIn("tests/regression_core.py", entries)

    def test_shared_parsers_have_one_definition(self):
        definitions = {}
        for path in (ROOT / "bio_scroll").rglob("*.py"):
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.startswith("def parse_frontmatter("):
                    definitions.setdefault("parse_frontmatter", []).append(path)
                if line.startswith("def resolve_profile("):
                    definitions.setdefault("resolve_profile", []).append(path)
                if line.startswith("def parse_tables("):
                    definitions.setdefault("parse_tables", []).append(path)
        for name, paths in definitions.items():
            self.assertEqual(len(paths), 1, f"{name} defined in {paths}")


if __name__ == "__main__":
    unittest.main()
