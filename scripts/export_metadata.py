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

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SKILL_DIR = Path(__file__).resolve().parent.parent

RESOURCE_COLUMNS = {
    "category": ["类别", "类别/类型", "资源类别", "category", "type"],
    "name": ["名称", "资源名称", "name", "resource"],
    "supplier": ["供应商/来源", "供应商", "来源", "supplier", "source"],
    "catalog": ["货号/编号", "货号", "编号", "catalog", "catalog number", "item no."],
    "lot": ["批号/克隆号", "批号", "克隆号", "lot", "lot no.", "clone"],
    "identifier": ["标识符", "rrid", "cellosaurus", "identifier"],
    "version": ["版本/代次", "版本", "代次", "version", "passage"],
    "condition": ["工作条件/稀释比", "工作条件", "稀释比", "用量", "condition", "dilution", "dose"],
    "species": ["种属/类型", "种属", "类型", "species", "host"],
    "validation": ["验证方式", "验证", "validation", "verified"],
    "notes": ["备注", "notes", "note"],
}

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


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        return {}, text
    data: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            key, value = line.split(":", 1)
            data[key.strip()] = value.strip().strip("\"'")
    return data, text[m.end():]


def split_sections(body: str) -> list[dict[str, str]]:
    parts = re.split(r"^##\s+(.+?)\s*$", body, flags=re.M)
    sections = []
    for i in range(1, len(parts), 2):
        sections.append({"heading": parts[i].strip(), "content": parts[i + 1] if i + 1 < len(parts) else ""})
    return sections


def parse_tables(text: str) -> list[tuple[list[str], list[list[str]]]]:
    lines = text.splitlines()
    tables = []
    i = 0
    while i < len(lines):
        if lines[i].strip().startswith("|"):
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i].strip())
                i += 1
            if len(block) < 2:
                continue
            rows = []
            for ln in block:
                cells = [c.strip() for c in ln.strip("|").split("|")]
                rows.append(cells)
            sep = [c.replace(":", "").replace("-", "").strip() for c in rows[1]]
            if any(sep):
                continue
            tables.append((rows[0], rows[2:]))
        else:
            i += 1
    return tables


def match_column(header: str, aliases: list[str]) -> bool:
    h = header.strip().lower()
    return any(a.lower() == h or a.lower() in h for a in aliases)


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


def resolve_profile(profiles: dict[str, dict], type_name: str) -> dict:
    if type_name in profiles:
        return profiles[type_name]
    low = type_name.strip().lower()
    for key, prof in profiles.items():
        if key.lower() == low:
            return prof
        for alias in prof.get("aliases", []):
            if str(alias).lower() == low:
                return prof
    for key, prof in profiles.items():
        if key != "default" and (key in type_name or type_name in key):
            return prof
    return profiles.get("default", {})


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
            for key, aliases in RESOURCE_COLUMNS.items():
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


def load_manifest(path: Path | None) -> dict[str, object] | None:
    if not path or not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"error": "Manifest JSON parse failed", "path": str(path)}


def build_metadata(record: Path, manifest_path: Path | None) -> dict[str, object]:
    text = record.read_text(encoding="utf-8")
    fm, body = parse_frontmatter(text)
    sections = split_sections(body)
    title_match = re.search(r"^#\s+(.+)$", body, flags=re.M)
    resources = extract_resources(sections)
    profile = resolve_profile(load_profiles(), fm.get("experiment_type", "").strip())
    manifest = load_manifest(manifest_path)
    return {
        "schema_version": "1.2",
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


def write_csv(records: list[dict[str, object]], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    fields = sorted({key for row in records for key in row.keys()})
    with out.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for row in records:
            writer.writerow({key: row.get(key, "") for key in fields})


def main() -> None:
    parser = argparse.ArgumentParser(description="Export structured record metadata")
    parser.add_argument("--record", required=True, help="Record Markdown file")
    parser.add_argument("--manifest", help="Raw-data manifest JSON")
    parser.add_argument("--format", choices=["json", "csv"], default="json")
    parser.add_argument("--out", help="Output file or CSV prefix")
    parser.add_argument("--section", choices=["record", "resources", "tables", "manifest", "all"], default="all")
    args = parser.parse_args()

    record = Path(args.record).expanduser().resolve()
    manifest_path = Path(args.manifest).expanduser().resolve() if args.manifest else None
    metadata = build_metadata(record, manifest_path)

    if args.format == "json":
        out = Path(args.out).expanduser().resolve() if args.out else record.with_suffix(".metadata.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Exported JSON: {out}")
        return

    base = Path(args.out).expanduser().resolve() if args.out else record.with_suffix(".metadata")
    base.parent.mkdir(parents=True, exist_ok=True)
    record_row = {**metadata["record"], **metadata["design"]}
    tables = metadata.get("specialized_tables") or []
    sections = {
        "record": [record_row],
        "resources": metadata["resources"],
        "tables": flatten_tables(tables),
        "manifest": (metadata["manifest"] or {}).get("entries", []) if isinstance(metadata["manifest"], dict) else [],
    }
    selected = [args.section] if args.section != "all" else list(sections)
    for section in selected:
        suffix = f".{section}.csv" if args.section == "all" else ".csv"
        write_csv(sections[section], base.with_suffix(suffix))
        print(f"Exported {section} CSV: {base.with_suffix(suffix)}")


if __name__ == "__main__":
    main()
