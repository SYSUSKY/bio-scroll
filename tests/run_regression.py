#!/usr/bin/env python3
"""Minimal regression tests for bio-record.

Run:
    python tests/run_regression.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
PY = sys.executable


def run(args: list[str], cwd: Path = SKILL_DIR) -> subprocess.CompletedProcess[str]:
    return subprocess.run([PY, *args], cwd=cwd, text=True, capture_output=True)


def main() -> int:
    failures: list[str] = []

    # 1. A compliant record passes strict validation.
    good = "tests/fixtures/records/good-cell-culture.md"
    r = run(["scripts/check_record.py", good, "--strict"])
    print(r.stdout)
    if r.returncode != 0:
        failures.append("Compliant record failed strict validation")

    # 2. A record missing resource metadata is blocked in strict mode.
    missing = "tests/fixtures/records/missing-resource-wb.md"
    r = run(["scripts/check_record.py", missing, "--strict"])
    print(r.stdout)
    if r.returncode == 0:
        failures.append("Record missing resource metadata was not blocked")

    # 3. The test manifest passes existence, size, and hash verification.
    manifest = "tests/fixtures/records/data-manifest.json"
    r = run(["scripts/manifest.py", "verify", "--manifest", manifest])
    print(r.stdout)
    if r.returncode != 0:
        failures.append("Test manifest failed verification")

    # 4. Knowledge-base search works.
    r = run(["scripts/search_knowledge.py", "--list"])
    print(r.stdout)
    if r.returncode != 0:
        failures.append("Knowledge-base list search failed")

    # 5. Protocol catalog search and lifecycle status work.
    r = run(["scripts/search_protocols.py", "--keyword", "细胞", "--status", "active", "--limit", "3"])
    print(r.stdout)
    if r.returncode != 0:
        failures.append("Protocol catalog search failed")

    # 6. Plan generation smoke test; verify design checklist is written.
    with tempfile.TemporaryDirectory() as tmp:
        r = run(["scripts/new_plan.py", "--type", "细胞培养", "--title", "示例计划", "--outdir", tmp])
        print(r.stdout)
        if r.returncode != 0:
            failures.append("Experiment plan generation failed")
        plan_path = next(Path(tmp).glob("plan-*.md"))
        plan_text = plan_path.read_text(encoding="utf-8")
        if "实验设计清单" not in plan_text or "统计设计" not in plan_text:
            failures.append("Plan missing design checklist content")

    # 7. Record metadata JSON/CSV export works.
    with tempfile.TemporaryDirectory() as tmp:
        record = SKILL_DIR / "tests/fixtures/records/good-cell-culture.md"
        manifest = SKILL_DIR / "tests/fixtures/records/data-manifest.json"
        json_out = Path(tmp) / "metadata.json"
        r = run(["scripts/export_metadata.py", "--record", str(record), "--manifest", str(manifest), "--out", str(json_out)])
        print(r.stdout)
        if r.returncode != 0 or not json_out.exists():
            failures.append("Record metadata JSON export failed")
        else:
            metadata = json.loads(json_out.read_text(encoding="utf-8"))
            if not metadata["resources"] or not metadata["manifest"]["entries"]:
                failures.append("Metadata export missing resources or manifest entries")

        csv_prefix = Path(tmp) / "metadata"
        r = run(["scripts/export_metadata.py", "--record", str(record), "--manifest", str(manifest), "--format", "csv", "--out", str(csv_prefix)])
        print(r.stdout)
        if r.returncode != 0:
            failures.append("Record metadata CSV export failed")
        if not csv_prefix.with_suffix(".resources.csv").exists():
            failures.append("CSV resource table was not generated")

    if failures:
        print("\nRegression failures:")
        for item in failures:
            print(f"- {item}")
        return 1
    print("\nAll regression tests passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
