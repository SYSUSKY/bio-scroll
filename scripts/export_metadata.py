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
    "category": ["类别", "类别/类型", "资源类别", "类型", "category", "type"],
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
    manifest = load_manifest(manifest_path)
    return {
        "schema_version": "1.0",
        "metadata_type": "bio-record-metadata",
        "record": {
            **fm,
            "title": title_match.group(1).strip() if title_match else "",
            "sections": [sec["heading"] for sec in sections],
        },
        "resources": resources,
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
    parser.add_argument("--section", choices=["record", "resources", "manifest", "all"], default="all")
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
    sections = {
        "record": [record_row],
        "resources": metadata["resources"],
        "manifest": (metadata["manifest"] or {}).get("entries", []) if isinstance(metadata["manifest"], dict) else [],
    }
    selected = [args.section] if args.section != "all" else list(sections)
    for section in selected:
        suffix = f".{section}.csv" if args.section == "all" else ".csv"
        write_csv(sections[section], base.with_suffix(suffix))
        print(f"Exported {section} CSV: {base.with_suffix(suffix)}")


if __name__ == "__main__":
    main()
