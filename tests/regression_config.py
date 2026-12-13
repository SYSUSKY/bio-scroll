#!/usr/bin/env python3
"""Configuration and schema regression checks."""
from __future__ import annotations

import csv
import io
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

from regression_support import PY, SKILL_DIR, run

import validate_configs as vc
import update_skill as updater


def check_configuration(failures: list[str]) -> None:
    # 11. Missing front-matter fields are rejected with a clear diagnostic.
    with tempfile.TemporaryDirectory() as tmp:
        invalid = Path(tmp) / "invalid-record.md"
        invalid.write_text(
            "---\nrecord_id: LAB-20261212-01\n---\n\n# 20261212——示例\n",
            encoding="utf-8",
        )
        r = run(["scripts/check_record.py", str(invalid)])
        print(r.stdout)
        if r.returncode == 0 or "recorder" not in r.stdout or "date" not in r.stdout:
            failures.append("Invalid record did not expose recorder/date diagnostics")

    # 12. Unknown protocol source IDs are rejected by plan generation.
    with tempfile.TemporaryDirectory() as tmp:
        r = run([
            "scripts/new_plan.py",
            "--type", "细胞培养",
            "--title", "invalid source",
            "--sources", "NOT-001",
            "--outdir", tmp,
        ])
        print(r.stdout)
        combined = r.stdout + r.stderr
        if r.returncode == 0 or "NOT-001" not in combined:
            failures.append("Plan generation accepted an unknown protocol source ID")

    # 13. Configuration validator catches malformed profile and checklist cases.
    validator_errors: list[str] = []
    vc.validate_profiles(
        {
            "default": {"sections": ["实验结果", "结果小结", "讨论思考"]},
            "missing-tail": {"sections": ["实验结果"]},
            "empty-sections": {"sections": []},
        },
        validator_errors,
    )
    vc.validate_design_checklist({"sections": [{"title": "Design", "items": [""]}]}, validator_errors)
    if not any("missing tail sections" in item for item in validator_errors):
        failures.append("Validator did not report missing required tail sections")
    if not any("non-empty sections list" in item for item in validator_errors):
        failures.append("Validator did not report an empty profile sections list")
    if not any("empty item" in item for item in validator_errors):
        failures.append("Validator did not report an empty design checklist item")

    # 13b. Profile validator rejects malformed specialized tables.
    table_errors: list[str] = []
    vc.validate_profiles(
        {
            "default": {"sections": ["实验结果", "结果小结", "讨论思考"]},
            "bad-table": {
                "sections": ["实验设计与安排", "实验结果", "结果小结", "讨论思考"],
                "tables": [
                    {"id": "missing-section", "section": "不存在章节", "title": "缺章节", "columns": ["A"], "rows": [[""]]},
                    {"id": "bad-columns", "section": "实验设计与安排", "title": "缺列", "columns": [], "rows": []},
                    {"id": "short-row", "section": "实验设计与安排", "title": "短行", "columns": ["A", "B"], "rows": [[""]]},
                ],
            },
        },
        table_errors,
    )
    for expected in ("references missing section", "needs non-empty columns", "must match 2 columns"):
        if not any(expected in item for item in table_errors):
            failures.append(f"Profile table validator did not report: {expected}")

    # 13c. SKILL.md frontmatter follows the generic Skill metadata schema.
    front_errors: list[str] = []
    vc.validate_skill_frontmatter(vc.SKILL_MD, front_errors)
    if front_errors:
        failures.append("Bundled SKILL.md frontmatter failed validation: " + "; ".join(front_errors))
    with tempfile.TemporaryDirectory() as tmp:
        invalid_skill = Path(tmp) / "SKILL.md"
        invalid_skill.write_text(
            "---\nname: test-skill\ndisplay_name: \"示例\"\ndescription: 测试描述\n---\n",
            encoding="utf-8",
        )
        invalid_errors: list[str] = []
        vc.validate_skill_frontmatter(invalid_skill, invalid_errors)
        if not any("Unexpected SKILL.md frontmatter key" in item and "display_name" in item for item in invalid_errors):
            failures.append("SKILL.md validator did not reject display_name")

    # 14. Catalog validator rejects duplicate, license-action, path, and reference errors.
    with tempfile.TemporaryDirectory() as tmp:
        catalog_path = Path(tmp) / "sources.csv"
        columns = [
            "id", "category", "title", "license", "github_action", "lifecycle_status",
            "next_review_date", "github_path", "redistribute", "superseded_by",
        ]
        rows = [
            {
                "id": "DUP-01", "category": "x", "title": "Duplicate", "license": "CC BY 4.0",
                "github_action": "include", "lifecycle_status": "active", "next_review_date": "",
                "github_path": "missing/file.md", "redistribute": "yes", "superseded_by": "",
            },
            {
                "id": "DUP-01", "category": "x", "title": "Duplicate", "license": "CC BY 4.0",
                "github_action": "include", "lifecycle_status": "active", "next_review_date": "",
                "github_path": "missing/file.md", "redistribute": "yes", "superseded_by": "",
            },
            {
                "id": "NO-REDIST", "category": "x", "title": "Not redistributable", "license": "CC BY 4.0",
                "github_action": "include", "lifecycle_status": "active", "next_review_date": "",
                "github_path": "", "redistribute": "no", "superseded_by": "",
            },
            {
                "id": "BAD-LICENSE", "category": "x", "title": "Bad include license", "license": "MIT",
                "github_action": "include", "lifecycle_status": "active", "next_review_date": "",
                "github_path": "", "redistribute": "yes", "superseded_by": "",
            },
            {
                "id": "LINK-LICENSE", "category": "x", "title": "Bad link license", "license": "MIT",
                "github_action": "link-only", "lifecycle_status": "active", "next_review_date": "",
                "github_path": "", "redistribute": "no", "superseded_by": "",
            },
            {
                "id": "BAD-ACTION", "category": "x", "title": "Unknown action", "license": "CC BY 4.0",
                "github_action": "mirror", "lifecycle_status": "active", "next_review_date": "",
                "github_path": "", "redistribute": "yes", "superseded_by": "",
            },
            {
                "id": "MISSING-SUP", "category": "x", "title": "Missing successor", "license": "Proprietary/free-access",
                "github_action": "link-only", "lifecycle_status": "active", "next_review_date": "",
                "github_path": "", "redistribute": "no", "superseded_by": "NOPE-99",
            },
        ]
        with catalog_path.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)
        catalog_errors: list[str] = []
        vc.validate_catalog(catalog_errors, catalog_path=catalog_path, base_dir=SKILL_DIR)
        required_messages = [
            "Duplicate catalog ID",
            "include source must be marked redistributable",
            "include source uses non-open license",
            "bundled file not found",
            "link-only source uses unexpected license",
            "unknown github_action",
            "superseded_by references missing ID",
        ]
        for expected in required_messages:
            if not any(expected in item for item in catalog_errors):
                failures.append(f"Catalog validator did not report: {expected}")
