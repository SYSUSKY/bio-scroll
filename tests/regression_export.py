#!/usr/bin/env python3
"""Metadata and Word export regression checks."""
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


def check_exports_and_word(failures: list[str]) -> None:
    good = "tests/fixtures/records/good-cell-culture.md"
    # 8. Record metadata JSON/CSV export works.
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
            schema = json.loads((SKILL_DIR / "assets" / "metadata-schema.json").read_text(encoding="utf-8"))
            if metadata.get("schema_version") != schema["schema_version"]:
                failures.append("Metadata export schema version does not match schema file")
            if metadata.get("metadata_type") != schema["metadata_type"]:
                failures.append("Metadata export type does not match schema file")
            if not set(schema["top_level_fields"]).issubset(metadata.keys()):
                failures.append("Metadata export is missing schema top-level fields")
            if not metadata["resources"] or not metadata["manifest"]["entries"]:
                failures.append("Metadata export missing resources or manifest entries")

        csv_prefix = Path(tmp) / "metadata"
        r = run(["scripts/export_metadata.py", "--record", str(record), "--manifest", str(manifest), "--format", "csv", "--out", str(csv_prefix)])
        print(r.stdout)
        if r.returncode != 0:
            failures.append("Record metadata CSV export failed")
        if not csv_prefix.with_suffix(".resources.csv").exists():
            failures.append("CSV resource table was not generated")

        coip_json = Path(tmp) / "coip-metadata.json"
        coip_record = SKILL_DIR / "tests/fixtures/records/good-coip.md"
        r = run(["scripts/export_metadata.py", "--record", str(coip_record), "--out", str(coip_json)])
        print(r.stdout)
        if r.returncode != 0 or not coip_json.exists():
            failures.append("Co-IP metadata JSON export failed")
        else:
            coip_metadata = json.loads(coip_json.read_text(encoding="utf-8"))
            coip_names = [item.get("name", "") for item in coip_metadata["resources"]]
            if len(coip_metadata["resources"]) != 4:
                failures.append("Co-IP metadata exported an unexpected number of resources")
            if any("Clone-FL01" in name and "/" in name for name in coip_names):
                failures.append("Co-IP specialized antibody/beads table was duplicated as a resource")

        myeloid_json = Path(tmp) / "myeloid-metadata.json"
        myeloid_record = SKILL_DIR / "tests/fixtures/records/good-myeloid.md"
        r = run(["scripts/export_metadata.py", "--record", str(myeloid_record), "--out", str(myeloid_json)])
        print(r.stdout)
        if r.returncode != 0 or not myeloid_json.exists():
            failures.append("Myeloid metadata JSON export failed")
        else:
            myeloid_metadata = json.loads(myeloid_json.read_text(encoding="utf-8"))
            tables = myeloid_metadata.get("specialized_tables") or []
            required = {"id", "title", "section", "columns", "rows"}
            if len(tables) != 5:
                failures.append("Myeloid metadata did not export all five specialized tables")
            for table in tables:
                if not required.issubset(table.keys()):
                    failures.append(f"Specialized table export missing fields: {table.get('id', '?')}")
            if not any(
                row.get("使用浓度", "").strip() for table in tables for row in table.get("rows", [])
            ):
                failures.append("Specialized table export lost recorded row values")

        tables_csv = Path(tmp) / "myeloid-tables.csv"
        r = run([
            "scripts/export_metadata.py", "--record", str(myeloid_record),
            "--format", "csv", "--section", "tables", "--out", str(tables_csv.with_suffix("")),
        ])
        print(r.stdout)
        if r.returncode != 0 or not tables_csv.exists():
            failures.append("Specialized table CSV export failed")
        else:
            with tables_csv.open(encoding="utf-8-sig", newline="") as fh:
                table_rows = list(csv.DictReader(fh))
            if not table_rows:
                failures.append("Specialized table CSV export produced no rows")
            elif not {"table_id", "row_index", "column", "value"}.issubset(table_rows[0].keys()):
                failures.append("Specialized table CSV is missing long-format fields")

    # 9. Bundled configurations load and satisfy the expected schema.
    r = run(["scripts/validate_configs.py"])
    print(r.stdout)
    if r.returncode != 0:
        failures.append("Bundled configuration validation failed")
