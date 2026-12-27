#!/usr/bin/env python3
"""Export structured metadata for a record, resources, and manifest.

Usage:
    python scripts/export_metadata.py --record <record.md> --out metadata.json
    python scripts/export_metadata.py --record <record.md> --manifest data-manifest.json --format csv --out metadata
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

from bio_scroll.core.export_guard import check_exportable
from bio_scroll.core.frontmatter import parse_frontmatter, split_sections
from bio_scroll.core.outputs import check_outputs, new_output, staged_batch
from bio_scroll.core.paths import SKILL_DIR, require_record_file
from bio_scroll.core.profiles import resolve_profile
from bio_scroll.core.resources import RESOURCE_COLUMN_ALIASES, match_column
from bio_scroll.core.tables import parse_tables
from bio_scroll.records.manifest import checked_manifest, file_issues, manifest_inputs

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


DESIGN_HEADING_KEYWORDS = {
    "experimental_unit": ["样本", "分组", "设计", "材料", "sample", "group", "design", "material"],
    "replicates": ["样本", "分组", "设计", "sample", "group", "design", "replicate"],
    "randomization": ["分组", "设计", "group", "design", "random"],
    "blinding": ["分组", "设计", "group", "design", "blind"],
    "controls": ["对照", "设计", "control", "design"],
    "statistics": ["统计", "分析", "设计", "结果", "stat", "analysis", "design", "result"],
}
DESIGN_KEYWORDS = {
    "experimental_unit": ["实验单元", "样本单元", "孔", "动物", "批次", "experimental unit", "well", "animal", "batch"],
    "replicates": ["生物学重复", "技术重复", "重复数", "n=", "biological replicate", "technical replicate", "replicate"],
    "randomization": ["随机化", "随机", "分层", "randomization", "randomized", "stratified"],
    "blinding": ["盲法", "单盲", "双盲", "编号隐藏", "blinding", "blinded", "single-blind", "double-blind"],
    "controls": ["对照", "阳性", "阴性", "空白", "IgG", "NTC", "control", "positive", "negative", "vehicle", "blank"],
    "statistics": ["统计", "检验", "P 值", "效应量", "软件版本", "归一化", "statistic", "test", "p value", "effect size", "software version", "normalization"],
}


def norm_cell(text: str) -> str:
    return (
        str(text)
        .strip()
        .replace("（", "(")
        .replace("）", ")")
        .replace("：", ":")
        .replace(" ", "")
        .replace("\u3000", "")
        .lower()
    )


def norm_heading(text: str) -> str:
    return re.sub(r"^[一二三四五六七八九十]+\s*[、.．]\s*", "", str(text).strip()).strip()


def load_profiles() -> dict[str, dict]:
    path = SKILL_DIR / "assets" / "record-profiles.json"
    return json.loads(path.read_text(encoding="utf-8"))


def find_table_by_title(text: str, title: str) -> tuple[list[str], list[list[str]]] | None:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped.startswith("**") or stripped.strip("*").strip() != title:
            continue
        cursor = index + 1
        while cursor < len(lines) and not lines[cursor].strip():
            cursor += 1
        block = []
        while cursor < len(lines) and lines[cursor].strip().startswith("|"):
            block.append(lines[cursor])
            cursor += 1
        if not block:
            continue
        tables = parse_tables("\n".join(block))
        if tables:
            return tables[0]
    return None


def extract_specialized_tables(sections: list[dict[str, str]], profile: dict) -> list[dict[str, object]]:
    specs = profile.get("tables") or []
    if not specs:
        return []
    parsed = []
    for sec in sections:
        heading = norm_heading(sec["heading"])
        for headers, rows in parse_tables(sec["content"]):
            parsed.append((heading, [norm_cell(h) for h in headers], headers, rows))
    tables: list[dict[str, object]] = []
    for spec in specs:
        title = str(spec.get("title", "")).strip()
        expected = [norm_cell(c) for c in spec.get("columns", [])]
        target_section = norm_heading(spec.get("section", ""))
        hit = next(
            (item for item in parsed if item[0] == target_section and item[1] == expected),
            None,
        )
        if hit is None:
            hit = next((item for item in parsed if item[1] == expected), None)
        if hit is None and title:
            for sec in sections:
                found = find_table_by_title(sec["content"], title)
                if found is not None:
                    hit = (norm_heading(sec["heading"]), [norm_cell(h) for h in found[0]], found[0], found[1])
                    break
        if hit is None:
            continue
        heading, _, headers, rows = hit
        exact_header = [norm_cell(h) for h in headers] == expected
        defaults = [[norm_cell(c) for c in row] for row in spec.get("rows", [])]
        exported_rows = []
        for idx, row in enumerate(rows):
            norm = [norm_cell(c) for c in row]
            if not any(norm):
                continue
            if exact_header and idx < len(defaults) and norm == defaults[idx]:
                continue
            exported_rows.append(
                {headers[i]: (row[i].strip() if i < len(row) else "") for i in range(len(headers))}
            )
        tables.append(
            {
                "id": str(spec.get("id", "")),
                "title": title,
                "section": spec.get("section", heading),
                "columns": [str(c) for c in headers],
                "rows": exported_rows,
            }
        )
    return tables


def flatten_tables(tables: list[dict[str, object]]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for table in tables:
        columns = [str(c) for c in table.get("columns", [])]
        for index, row in enumerate(table.get("rows", []), start=1):
            for column in columns:
                value = str(row.get(column, "")).strip()  # type: ignore[union-attr]
                if not value:
                    continue
                rows.append(
                    {
                        "table_id": table.get("id", ""),
                        "table_title": table.get("title", ""),
                        "section": table.get("section", ""),
                        "row_index": index,
                        "column": column,
                        "value": value,
                    }
                )
    return rows


def extract_resources(sections: list[dict[str, str]]) -> list[dict[str, str]]:
    resources: list[dict[str, str]] = []
    for sec in sections:
        for headers, rows in parse_tables(sec["content"]):
            col_map: dict[str, int] = {}
            for key, aliases in RESOURCE_COLUMN_ALIASES.items():
                for idx, header in enumerate(headers):
                    if match_column(header, aliases):
                        col_map[key] = idx
                        break
            if "category" not in col_map or "name" not in col_map:
                continue
            for row in rows:
                item = {key: (row[idx].strip() if idx < len(row) else "") for key, idx in col_map.items()}
                if item.get("name"):
                    resources.append(item)
    return resources


def extract_design(sections: list[dict[str, str]]) -> dict[str, str]:
    design = {key: "" for key in DESIGN_KEYWORDS}
    for sec in sections:
        heading = sec["heading"].lower()
        for key, keywords in DESIGN_KEYWORDS.items():
            if design[key]:
                continue
            if not any(kw.lower() in heading for kw in DESIGN_HEADING_KEYWORDS[key]):
                continue
            for line in sec["content"].splitlines():
                cleaned = re.sub(r"\*\*", "", line.strip(" -·\t"))
                if not cleaned or len(cleaned) < 8 or cleaned.endswith((":", "：")):
                    continue
                if any(kw.lower() in cleaned.lower() for kw in keywords):
                    design[key] = cleaned
                    break
    return design


def build_metadata(record: Path, manifest_path: Path | None) -> dict[str, object]:
    text = record.read_text(encoding="utf-8")
    fm, body = parse_frontmatter(text)
    sections = split_sections(body)
    title_match = re.search(r"^#\s+(.+)$", body, flags=re.MULTILINE)
    resources = extract_resources(sections)
    _, profile = resolve_profile(load_profiles(), fm.get("experiment_type", "").strip())
    declared = fm.get("manifest") or fm.get("manifest_path")
    if declared:
        linked = (record.parent / declared).resolve()
        if manifest_path is not None and manifest_path.resolve() != linked:
            raise ValueError("MANIFEST_PATH_MISMATCH: explicit path differs from the record header")
        manifest_path = linked
    manifest = None
    if manifest_path is not None:
        manifest = checked_manifest(manifest_path, fm)
        errors = [msg for level, msg in file_issues(manifest, manifest_path.parent) if level == "Error"]
        if errors:
            raise ValueError("\n".join(errors))
        fm["manifest_path"] = declared or str(manifest_path)
    else:
        fm["manifest_path"] = ""
    return {
        "schema_version": "1.3",
        "metadata_type": "bio-scroll-metadata",
        "record": {
            **fm,
            "title": title_match.group(1).strip() if title_match else "",
            "sections": [sec["heading"] for sec in sections],
        },
        "resources": resources,
        "specialized_tables": extract_specialized_tables(sections, profile),
        "design": extract_design(sections),
        "manifest": manifest,
    }


def write_csv(records: list[dict[str, object]], out: Path, *, staging: Path | None = None) -> None:
    fields = sorted({key for row in records for key in row})
    target = staging / out.name if staging else out
    with new_output(target, encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for row in records:
            writer.writerow({key: row.get(key, "") for key in fields})


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Export structured record metadata")
    parser.add_argument("--record", required=True, help="Record Markdown file")
    parser.add_argument("--manifest", help="Raw-data manifest JSON")
    parser.add_argument("--format", choices=["json", "csv"], default="json")
    parser.add_argument("--out", help="Output file or CSV prefix")
    parser.add_argument("--section", choices=["record", "resources", "tables", "manifest", "all"], default="all")
    parser.add_argument(
        "--allow-unverified",
        action="store_true",
        help="Export a finalized copy even when its marker or manifest does not verify",
    )
    args = parser.parse_args(argv)

    record = require_record_file(Path(args.record)).expanduser().resolve()
    manifest_path = Path(args.manifest).expanduser().resolve() if args.manifest else None
    export_status = check_exportable(record, allow_unverified=args.allow_unverified)
    if export_status["status"] in {"unverified_copy", "legacy_unverified"}:
        print(
            f"Export verification: {export_status['status']} ({'; '.join(export_status['issues'])})",
            file=sys.stderr,
        )
    metadata = build_metadata(record, manifest_path)
    verification = {
        "status": export_status["status"],
        "issues": list(export_status["issues"]),
    }
    metadata["export_verification"] = verification

    protected = {record}
    linked = metadata["record"].get("manifest_path")
    if linked and metadata["manifest"]:
        protected.update(manifest_inputs((record.parent / linked).resolve(), metadata["manifest"]))

    if args.format == "json":
        out = Path(args.out).expanduser() if args.out else record.with_suffix(".metadata.json")
        check_outputs([out], protected)
        with new_output(out, encoding="utf-8") as handle:
            json.dump(metadata, handle, ensure_ascii=False, indent=2)
        print(f"Exported JSON: {out}")
        return

    base = Path(args.out).expanduser() if args.out else record.with_suffix(".metadata")
    csv_verification = {
        "export_verification_status": verification["status"],
        "export_verification_issues": "; ".join(verification["issues"]),
    }
    record_row = {**metadata["record"], **metadata["design"], **csv_verification}
    tables = metadata.get("specialized_tables") or []
    sections = {
        "record": [record_row],
        "resources": [{**row, **csv_verification} for row in metadata["resources"]],
        "tables": [{**row, **csv_verification} for row in flatten_tables(tables)],
        "manifest": [
            {**row, **csv_verification}
            for row in ((metadata["manifest"] or {}).get("entries", []) if isinstance(metadata["manifest"], dict) else [])
        ],
    }
    selected = [args.section] if args.section != "all" else list(sections)
    targets = {}
    for section in selected:
        if args.out and args.section != "all":
            target = base if base.suffix.lower() == ".csv" else Path(f"{base}.csv")
        else:
            target = Path(f"{base}.{section}.csv")
        targets[section] = target.resolve()

    with staged_batch(list(targets.values()), protected) as staged:
        for section, target in targets.items():
            write_csv(sections[section], target, staging=staged[target].parent)
    for target in targets.values():
        print(f"Exported CSV: {target}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc))
