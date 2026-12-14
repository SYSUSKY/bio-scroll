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
        agent = (ROOT / "scripts/release-files.txt").read_text(encoding="utf-8").splitlines()
        source = (ROOT / "scripts/source-release-files.txt").read_text(encoding="utf-8").splitlines()
        for relative in (
            "bio_scroll/",
            "docs/refactor-1.1.3.md",
            "docs/record-lifecycle.md",
            "docs/validation-report.md",
            "docs/project-doctor.md",
            "docs/backup-verification.md",
            "assets/validation-report.schema.json",
            "assets/project-index.schema.json",
            "assets/project-search.schema.json",
            "assets/performance-benchmark.schema.json",
            "assets/doctor-report.schema.json",
            "SECURITY.md",
            "CITATION.cff",
            "docs/project-index.md",
            "assets/quickstart/record.md",
        ):
            self.assertIn(relative, agent)
            self.assertIn(relative, source)
        for relative in (
            "assets/eval-run.schema.json",
            "assets/eval-evidence.schema.json",
            "docs/eval-evidence.md",
            "scripts/check_evals.py",
            "scripts/benchmark_project.py",
            "scripts/check_json.py",
            "scripts/check_links.py",
            "CONTRIBUTING.md",
            "bench/",
            "tests/test_evals.py",
            "tests/test_json_contracts.py",
            "tests/test_reliability_161.py",
            "tests/test_project_snapshot_170.py",
            "tests/test_project_index_170.py",
            "tests/test_reliability_170.py",
            "tests/test_reliability_171.py",
            "tests/test_eval_evidence_180.py",
            "tests/test_eval_report_180.py",
            "tests/test_project_index.py",
            "tests/test_doctor.py",
            "tests/test_quickstart.py",
            "tests/test_migration_200.py",
            "tests/regression_core.py",
        ):
            self.assertIn(relative, source)
            self.assertNotIn(relative, agent)
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertIn(f"evals/results/pack-validation-{version}.json", source)
        self.assertFalse(any(entry.startswith("evals/") for entry in agent))
        self.assertNotIn("evals/results/pack-validation-1.8.2.json", source)
        self.assertFalse(any("behavior-run" in entry for entry in source))
        self.assertFalse(any(
            entry.startswith("evals/results/behavior-") and entry != "evals/results/behavior-TEMPLATE.json"
            for entry in source
        ))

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
