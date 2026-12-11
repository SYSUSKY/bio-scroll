#!/usr/bin/env python3
"""Generate a draft experiment plan (module two).

A plan is not a final record. After the experiment, create a formal record with new_record.py.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SKILL_DIR = Path(__file__).resolve().parent.parent
PROFILES = SKILL_DIR / "assets" / "record-profiles.json"
GUIDELINES = SKILL_DIR / "assets" / "reporting-guidelines.json"
DESIGN_CHECKLIST = SKILL_DIR / "assets" / "design-checklist.json"
CATALOG = SKILL_DIR / "assets" / "protocol-library" / "catalog" / "sources.csv"


def sanitize(name: str, maxlen: int = 40) -> str:
    s = re.sub(r'[\\/:*?"<>|\r\n\t]', "", name).strip()
    s = re.sub(r"\s+", " ", s)
    return s[:maxlen].rstrip(" .") or "experiment-plan"


def yaml_scalar(value: str) -> str:
    value = "" if value is None else str(value).strip()
    if not value:
        return '""'
    if re.search(r"[:#\[\]{}&*!|>'\"%@`]", value):
        return '"' + value.replace('"', '\\"') + '"'
    return value


def load_profiles() -> dict:
    if not PROFILES.exists():
        return {}
    return json.loads(PROFILES.read_text(encoding="utf-8"))


def load_guidelines() -> dict:
    if not GUIDELINES.exists():
        return {}
    try:
        return json.loads(GUIDELINES.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def load_design_checklist() -> dict:
    if not DESIGN_CHECKLIST.exists():
        return {}
    try:
        return json.loads(DESIGN_CHECKLIST.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def resolve_profile(profiles: dict, type_name: str) -> tuple[str, dict]:
    if type_name in profiles:
        return type_name, profiles[type_name]
    low = type_name.strip().lower()
    for key, prof in profiles.items():
        if key.lower() == low:
            return key, prof
        for alias in prof.get("aliases", []):
            if alias.lower() == low:
                return key, prof
    for key, prof in profiles.items():
        if key != "default" and (key in type_name or type_name in key):
            return key, prof
    return "default", profiles.get("default", {"label": "通用湿实验"})


def load_sources() -> dict[str, dict[str, str]]:
    if not CATALOG.exists():
        return {}
    with CATALOG.open(encoding="utf-8-sig", newline="") as fh:
        return {r["id"]: r for r in csv.DictReader(fh)}


def build_plan(profile_key: str, prof: dict, args: argparse.Namespace, sources: list[dict[str, str]], guide: dict | None = None, checklist: dict | None = None) -> str:
    date = args.date
    guide_lines = []
    if guide:
        guide_lines.append("适用指南：" + ", ".join(guide.get("guidelines", [])))
        guide_lines.extend(f"- {check}" for check in guide.get("checks", []))
    else:
        guide_lines.append("【待补：按实验类型匹配报告指南检查项】")
    checklist_lines: list[str] = []
    for section in (checklist or {}).get("sections", []):
        checklist_lines.append(f"**{section.get('title', section.get('id', ''))}**")
        checklist_lines.extend(f"- {item}" for item in section.get("items", []))
    sections = [
        ("实验目的与问题", ["要回答的生物学问题：", "预期方向与判定标准："]),
        ("样本与分组设计", ["样本来源、编号、代次/周龄：", "分组、重复数 n 与随机化方式："]),
        ("实验设计清单", checklist_lines or ["【待补：按设计清单核对实验单元、对照、重复、盲法和统计规则】"]),
        ("材料与关键试剂", ["试剂/抗体/仪器：", "货号、批号、稀释比或关键参数："]),
        ("适用报告指南", guide_lines),
        ("参考 Protocol 与来源", []),
        ("实验流程与时间安排", ["1. ", ""]),
        ("对照与判据", ["阳性/阴性/空白对照：", "成立判据："]),
        ("风险与备选", ["可能失败点：", "备选方案："]),
        ("决策记录", ["当前选择与理由：", "依据（记录编号、Protocol 版本、说明书或对照结果）：", "待复核事项："]),
        ("结果记录与分析安排", ["原始数据文件名与存放位置：", "统计方法与归一化方式："]),
        ("待补信息", ["【待补：未确认的试剂批号、样本量、仪器条件】"]),
    ]

    parts = ["---"]
    meta = {
        "doc_type": "experiment-plan",
        "status": "草稿",
        "date": date,
        "experiment_type": profile_key,
        "recorder": args.recorder,
        "project": args.project,
        "sources": ";".join(s["id"] for s in sources),
        "guidelines": ";".join((guide or {}).get("guidelines", [])),
    }
    for k, v in meta.items():
        parts.append(f"{k}: {yaml_scalar(v)}")
    parts += ["---", "", f"# {date}——{args.title}", ""]

    for title, body_lines in sections:
        parts.append(f"## {title}")
        if title == "参考 Protocol 与来源":
            if sources:
                for s in sources:
                    parts.append(f"- [{s['id']}] {s['title']}（{s['license']}）")
                    parts.append(f"  - {s['citation']}")
            else:
                parts.append("【待补：检索并选择匹配的 Protocol 来源】")
            parts.append("")
            continue
        for line in body_lines:
            parts.append(line)
        parts.append("")

    return "\n".join(parts).rstrip() + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a draft experiment plan")
    parser.add_argument("--type", default="通用湿实验", help="Experiment type; see record-profiles.json")
    parser.add_argument("--title", required=True, help="Plan title: object + treatment + readout")
    parser.add_argument("--date", default=dt.date.today().isoformat(), help="Plan date YYYY-MM-DD")
    parser.add_argument("--recorder", default="", help="Recorder name")
    parser.add_argument("--project", default="", help="Related project")
    parser.add_argument("--sources", default="", help="Protocol catalog IDs separated by semicolons, such as PRT-03;FLW-03")
    parser.add_argument("--outdir", default=".", help="Output directory")
    args = parser.parse_args()

    try:
        dt.date.fromisoformat(args.date)
    except ValueError:
        raise SystemExit("Date must be YYYY-MM-DD")

    profiles = load_profiles()
    profile_key, prof = resolve_profile(profiles, args.type.strip())
    guide = load_guidelines().get(profile_key) or load_guidelines().get("default")
    checklist = load_design_checklist()
    catalog = load_sources()

    source_ids = [x.strip() for x in args.sources.split(";") if x.strip()]
    sources = []
    missing = []
    for sid in source_ids:
        row = catalog.get(sid)
        if row:
            sources.append(row)
        else:
            missing.append(sid)
    if missing:
        raise SystemExit(f"Source IDs not found in catalog: {', '.join(missing)}")

    outdir = Path(args.outdir).expanduser().resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    base = sanitize(args.title)
    type_slug = re.sub(r"\s+", "-", sanitize(profile_key)).lower()
    out_path = outdir / f"plan-{type_slug}-{args.date.replace('-', '')}.md"
    suffix = 2
    while out_path.exists():
        out_path = outdir / f"plan-{type_slug}-{args.date.replace('-', '')}-{suffix:02d}.md"
        suffix += 1

    out_path.write_text(build_plan(profile_key, prof, args, sources, guide, checklist), encoding="utf-8")
    print(f"Created plan: {out_path}")
    print(f"Type: {prof.get('label', profile_key)}; references: {len(sources)}")
    print("Next: complete sample size, controls, parameters, and schedule; after the experiment, create a formal record with new_record.py.")


if __name__ == "__main__":
    main()
