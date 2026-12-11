#!/usr/bin/env python3
"""新建一条实验室格式的实验记录：按实验类型生成章节骨架、编号、台账。

用法：
    python new_record.py --type "Western blot" --title "<对象+处理+检测指标>" \
        --recorder "<实验人>" --location "<实验室/机位>" --outdir ./records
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
PROFILES_PATH = SKILL_DIR / "assets" / "record-profiles.json"
PROTOCOL_MAP_PATH = SKILL_DIR / "assets" / "protocol-map.json"
LEDGER_NAME = "lab-ledger.csv"
LEDGER_HEADER = ["记录编号", "日期", "实验类型", "实验名称", "实验人", "状态", "文件路径", "备注"]
CN_NUMS = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "十二"]


def die(msg: str) -> None:
    print(f"错误：{msg}")
    sys.exit(2)


def yaml_scalar(value: str) -> str:
    value = "" if value is None else str(value).strip()
    if value == "":
        return ""
    if re.search(r"[:#\[\]{}&*!|>'\"%@`]", value):
        return '"' + value.replace('"', '\\"') + '"'
    return value


def sanitize(name: str, maxlen: int = 40) -> str:
    s = re.sub(r'[\\/:*?"<>|\r\n\t]', "", name).strip()
    s = re.sub(r"\s+", " ", s)
    return s[:maxlen].rstrip(" .")


def load_profiles() -> dict:
    if not PROFILES_PATH.exists():
        die(f"找不到实验类型配置：{PROFILES_PATH}")
    return json.loads(PROFILES_PATH.read_text(encoding="utf-8"))


def load_protocol_map() -> dict:
    if not PROTOCOL_MAP_PATH.exists():
        return {}
    try:
        return json.loads(PROTOCOL_MAP_PATH.read_text(encoding="utf-8"))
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
    return "default", profiles["default"]


def collect_ids(outdir: Path, ledger: Path) -> set[str]:
    ids: set[str] = set()
    if outdir.exists():
        for p in outdir.glob("*.md"):
            m = re.match(r"^(LAB-\d{8}-\d{2})", p.stem)
            if m:
                ids.add(m.group(1))
    if ledger.exists():
        try:
            with ledger.open(encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f):
                    rid = (row.get("记录编号") or "").strip()
                    if rid:
                        ids.add(rid)
        except Exception:
            pass
    return ids


def section_body(name: str, prof: dict) -> str:
    lines: list[str] = []
    if name == "实验基本信息":
        lines += ["（1）实验目的：", "", "（2）样品信息：", ""]
    elif name == "实验目的":
        lines += [""]
    elif name == "实验设计与安排":
        lines += [""]
    elif name == "实验材料与仪器":
        lines += ["（1）试剂：", "", "（2）仪器：", ""]
    elif name == "实验材料与试剂":
        lines += ["（1）试剂：", "", "（2）仪器：", ""]
    elif name in ("实验所使用的关键材料和仪器",):
        cols = prof.get("material_table") or ["试剂或材料名称", "供应商", "货号"]
        lines.append("| " + " | ".join(cols) + " |")
        lines.append("|" + "---|" * len(cols))
        lines.append("|" + "  |" * len(cols))
    elif name in ("构建关键信息记录", "实验关键信息记录"):
        cols = prof.get("key_table") or ["项目", "内容"]
        if len(cols) == 2:
            lines.append("| 项目 | 内容 |")
            lines.append("|---|---|")
            lines.append(f"| {cols[0] if cols[0] != '项目' else '细胞系名称'} |  |")
        else:
            lines.append("| 项目 | 内容 |")
            lines.append("|---|---|")
            for key in cols:
                lines.append(f"| {key} |  |")
    elif name in ("实验步骤", "实验流程", "实验流程与方法", "具体步骤", "染色流程", "细胞准备", "样品与RNA提取"):
        lines += ["1. ", ""]
    elif name == "逆转录":
        lines += ["（1）试剂盒：", "", "（2）反应体系：", ""]
    elif name == "qPCR反应":
        lines += ["（1）引物：", "", "（2）反应体系与程序：", ""]
    elif name == "引物与反应体系":
        lines += ["（1）引物：", "", "（2）反应体系：", ""]
    elif name == "表达构建与条件":
        lines += ["（1）载体与宿主：", "", "（2）诱导条件：", ""]
    elif name == "细胞接种与处理":
        lines += ["（1）接种：", "", "（2）处理：", ""]
    elif name in ("扩增程序", "产物检测与回收", "诱导表达", "蛋白纯化", "检测步骤", "细胞准备", "迁移或侵袭实验", "诱导与收集", "染色与检测"):
        lines += [""]
    elif name in ("实验结果", "结果小结", "讨论思考"):
        lines += [""]
    else:
        lines += [""]
    return "\n".join(lines)


def build_markdown(profile_key: str, prof: dict, values: dict, title: str) -> str:
    date_compact = values["date"].replace("-", "")
    parts = ["---"]
    for key in ["record_id", "date", "experiment_type", "recorder", "location", "project", "related", "issue_id", "sample_ids", "manifest", "status"]:
        parts.append(f"{key}: {yaml_scalar(values.get(key, ''))}")
    parts.append("---")
    parts.append("")
    parts.append(f"# {date_compact}——{title}")
    parts.append("")

    info = [f"实验人：{values.get('recorder') or '　'}"]
    info.append(f"记录时间：{values.get('date', '')}")
    if values.get("location"):
        info.append(f"实验地点：{values['location']}")
    parts.append("    ".join(info))
    parts.append("")

    for idx, section in enumerate(prof.get("sections", [])):
        num = CN_NUMS[idx] if idx < len(CN_NUMS) else str(idx + 1)
        parts.append(f"## {num}、{section}")
        parts.append("")
        body = section_body(section, prof)
        if body:
            parts.extend(body.split("\n"))
        parts.append("")
    return "\n".join(parts).rstrip() + "\n"


def append_ledger(ledger: Path, row: list[str]) -> None:
    new_file = not ledger.exists()
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("a", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(LEDGER_HEADER)
        writer.writerow(row)


def main() -> None:
    parser = argparse.ArgumentParser(description="新建实验室格式实验记录")
    parser.add_argument("--type", required=True, help="实验类型，如 Western blot / 流式 / 细胞传代")
    parser.add_argument("--title", required=True, help="实验名称（对象+处理+检测指标）")
    parser.add_argument("--date", default=dt.date.today().isoformat(), help="实验日期 YYYY-MM-DD，默认今天")
    parser.add_argument("--recorder", default="", help="实验人")
    parser.add_argument("--location", default="", help="实验地点")
    parser.add_argument("--project", default="", help="所属项目")
    parser.add_argument("--related", default="", help="关联记录编号")
    parser.add_argument("--issue-id", default="", help="任务/Issue 编号")
    parser.add_argument("--sample-ids", default="", help="样本编号，分号分隔")
    parser.add_argument("--manifest", default="", help="原始数据清单文件名或路径")
    parser.add_argument("--status", default="草稿", help="记录状态，默认 草稿")
    parser.add_argument("--outdir", default=".", help="记录存放目录")
    parser.add_argument("--no-ledger", action="store_true", help="不登记台账")
    args = parser.parse_args()

    try:
        date_obj = dt.date.fromisoformat(args.date)
    except ValueError:
        die(f"日期格式应为 YYYY-MM-DD，收到：{args.date}")
    if date_obj > dt.date.today():
        die("实验日期不能晚于今天；计划性实验请使用 protocol 模式")

    title = args.title.strip()
    if not title:
        die("实验名称不能为空")
    if len(title) > 40:
        print("提醒：实验名称超过 40 字，建议精简为「对象 + 处理 + 检测指标」")

    profiles = load_profiles()
    profile_key, prof = resolve_profile(profiles, args.type.strip())
    protocol_map = load_protocol_map()
    protocol = protocol_map.get(profile_key) or protocol_map.get("default")
    if profile_key == "default" and args.type.strip() not in ("default", "通用", "通用湿实验"):
        print(f"提醒：实验类型「{args.type}」未匹配到专用骨架，已使用通用湿实验骨架")

    outdir = Path(args.outdir).expanduser().resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    ledger = outdir / LEDGER_NAME

    existing = collect_ids(outdir, ledger)
    datestr = date_obj.strftime("%Y%m%d")
    seqs = [int(rid.rsplit("-", 1)[1]) for rid in existing if rid.startswith(f"LAB-{datestr}-")]
    seq = max(seqs, default=0) + 1
    if seq > 99:
        die(f"{datestr} 当日流水号已用尽（最多 99 条）")
    record_id = f"LAB-{datestr}-{seq:02d}"

    base = sanitize(args.type) or "实验记录"
    out_path = outdir / f"{base}-{datestr}.md"
    suffix = 2
    while out_path.exists():
        out_path = outdir / f"{base}-{datestr}-{suffix:02d}.md"
        suffix += 1

    values = {
        "record_id": record_id,
        "date": date_obj.isoformat(),
        "experiment_type": profile_key if profile_key != "default" else args.type.strip(),
        "recorder": args.recorder.strip(),
        "location": args.location.strip(),
        "project": args.project.strip(),
        "related": args.related.strip(),
        "issue_id": args.issue_id.strip(),
        "sample_ids": args.sample_ids.strip(),
        "manifest": args.manifest.strip(),
        "status": args.status.strip(),
    }
    content = build_markdown(profile_key, prof, values, title)
    out_path.write_text(content, encoding="utf-8")

    if not args.no_ledger:
        append_ledger(ledger, [
            record_id, date_obj.isoformat(), values["experiment_type"], title,
            values["recorder"], values["status"], out_path.name, "",
        ])

    print(f"已创建记录 {record_id}")
    print(f"  文件：{out_path}")
    print(f"  骨架：{prof.get('label', profile_key)}（{len(prof.get('sections', []))} 段）")
    if prof.get("template"):
        print(f"  对应模板：assets/institution/templates/{prof['template']}")
    if protocol:
        print(f"  参考 Protocol：assets/legacy-methods/{protocol.get('doc', '')} → {protocol.get('section', '')}")
        omissions = protocol.get("omissions") or []
        if omissions:
            print("  讨论思考可对照的常见漏步（不是本次事实，需逐条核对）：")
            for idx, item in enumerate(omissions[:5], 1):
                print(f"    {idx}. {item}")
    if not args.no_ledger:
        print(f"  台账：{ledger}")
    print("下一步：")
    print(f"  1. 填写内容：{out_path.name}")
    print(f"  2. 校验：python scripts/check_record.py \"{out_path}\"")
    print(f"  3. 生成 Word：python scripts/build_docx.py \"{out_path}\" -o \"{out_path.with_suffix('.docx')}\"")
    print("  4. 讨论思考按 references/record/lab-protocols.md 的“四步法”展开，写清漏步/差异与下一步")


if __name__ == "__main__":
    main()
