#!/usr/bin/env python3
"""Create a lab-format experiment record: sections, record ID, and ledger entry.

Usage:
    python new_record.py --type "Western blot" --title "<object+treatment+readout>" \
        --recorder "<recorder>" --location "<lab/bench>" --outdir ./records
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import re
import sys
from pathlib import Path

from bio_scroll.core.frontmatter import RECORD_ID
from bio_scroll.core.lifecycle import atomic_write_bytes
from bio_scroll.core.paths import SKILL_DIR
from bio_scroll.core.profiles import resolve_profile
from bio_scroll.records.discovery import record_files
from bio_scroll.records.workspace import (
    LEDGER_HEADER,
    LEDGER_NAME,
    project_lock,
    project_root,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PROFILES_PATH = SKILL_DIR / "assets" / "record-profiles.json"
PROTOCOL_MAP_PATH = SKILL_DIR / "assets" / "protocol-map.json"
CN_NUMS = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "十二"]
RESOURCE_COLUMNS = [
    "类别", "名称", "供应商/来源", "货号/编号", "批号/克隆号", "标识符",
    "版本/代次", "工作条件/稀释比", "种属/类型", "验证方式", "备注",
]


def die(msg: str) -> None:
    print(f"Error: {msg}")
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
        die(f"Record profile configuration not found: {PROFILES_PATH}")
    return json.loads(PROFILES_PATH.read_text(encoding="utf-8"))


def load_protocol_map() -> dict:
    if not PROTOCOL_MAP_PATH.exists():
        return {}
    try:
        return json.loads(PROTOCOL_MAP_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def collect_ids(outdir: Path, ledger: Path) -> set[str]:
    ids: set[str] = set()
    if outdir.exists():
        for path, fm in record_files(outdir):
            if outdir == SKILL_DIR and path.relative_to(SKILL_DIR).parts[0] in {"tests", "references", "assets"}:
                continue
            rid = fm.get("record_id", "").strip()
            if RECORD_ID.fullmatch(rid):
                ids.add(rid)
        # Retain legacy notebooks whose only identifier is in the filename.
        for path in outdir.rglob("LAB-*.md"):
            if any(part.startswith(".") for part in path.relative_to(outdir).parts):
                continue
            match = RECORD_ID.match(path.stem)
            if match:
                ids.add(match[0])
    # Also reserve IDs from pre-1.5.2 ledgers, including cancelled records.
    ledgers = {ledger, *outdir.rglob(LEDGER_NAME)}
    for existing_ledger in sorted(ledgers):
        if not existing_ledger.is_file() or any(
            part.startswith(".") for part in existing_ledger.relative_to(outdir).parts
        ):
            continue
        with existing_ledger.open(encoding="utf-8-sig", newline="") as f:
            rows = csv.DictReader(f)
            if "记录编号" not in (rows.fieldnames or []):
                die("Cannot read ledger header. Restore or rebuild the ledger before continuing.")
            for row in rows:
                rid = (row.get("记录编号") or "").strip()
                if rid and not RECORD_ID.fullmatch(rid):
                    die(f"Invalid ledger ID: {rid}")
                if rid:
                    ids.add(rid)
    return ids


def wb_layout_table() -> list[str]:
    wells = [str(i) for i in range(1, 16)]
    header = "| 点样孔 | " + " | ".join(wells) + " |"
    sep = "|" + "---|" * (len(wells) + 1)
    sample_row = "| 样品名 | " + " | ".join("" for _ in wells) + " |"
    return [header, sep, sample_row, ""]


def md_table(headers: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |"]
    lines.append("|" + "---|" * len(headers))
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return lines


def resource_table() -> list[str]:
    return md_table(RESOURCE_COLUMNS, [["" for _ in RESOURCE_COLUMNS]])


def table_block(spec: dict) -> list[str]:
    headers = [str(c) for c in spec.get("columns", [])]
    rows = spec.get("rows") or [["" for _ in headers]]
    lines = [f"**{spec.get('title', '记录表')}**"]
    lines.extend(md_table(headers, rows))
    return lines


def section_body(profile_key: str, name: str, prof: dict) -> str:
    lines: list[str] = []
    if name == "实验基本信息":
        lines += ["（1）实验目的：", "", "（2）样品信息与点样排布：" if profile_key == "Western blot" else "（2）样品信息：", ""]
        if profile_key == "Western blot":
            lines += wb_layout_table()
    elif name == "实验目的" or name == "实验设计与安排":
        lines += [""]
    elif name == "实验材料与仪器" or name == "实验材料与试剂":
        lines += ["（1）试剂：", "", "（2）仪器：", ""]
    elif name in ("实验所使用的关键材料和仪器",):
        lines += [""]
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
    elif name == "实验结果":
        if profile_key == "Western blot":
            lines += ["结果图：；白光/总蛋白对照图：；条带命名（细胞类别+蛋白+显影时间）："]
        else:
            lines += [""]
    elif name in ("结果小结", "讨论思考"):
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

    tables = prof.get("tables") or []
    for idx, section in enumerate(prof.get("sections", [])):
        num = CN_NUMS[idx] if idx < len(CN_NUMS) else str(idx + 1)
        parts.append(f"## {num}、{section}")
        parts.append("")
        body = section_body(profile_key, section, prof)
        if body:
            parts.extend(body.split("\n"))
        if any(key in section for key in ("材料", "试剂")):
            parts.append("")
            parts.extend(resource_table())
        for spec in tables:
            if spec.get("section") == section:
                parts.append("")
                parts.extend(table_block(spec))
        parts.append("")
    return "\n".join(parts).rstrip() + "\n"


def read_ledger(ledger: Path) -> tuple[list[str], list[list[str]]]:
    """Read a ledger without changing it and verify its required columns."""
    if not ledger.is_file():
        return list(LEDGER_HEADER), []
    raw = ledger.read_bytes()
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline="")))
    if not rows or not rows[0]:
        raise ValueError("LEDGER_INVALID: ledger is empty or has no header")
    header = [value.strip() for value in rows[0]]
    missing = [name for name in ("记录编号", "状态", "文件路径") if name not in header]
    if missing:
        raise ValueError("LEDGER_INVALID: missing columns: " + ", ".join(missing))
    for index, row in enumerate(rows[1:], 2):
        if len(row) > len(header) and any(value.strip() for value in row[len(header):]):
            raise ValueError(f"LEDGER_ROW_INVALID: row {index} has more values than the header")
    return header, rows[1:]


def validate_ledger(ledger: Path) -> None:
    """Fail before creating a record when an existing ledger cannot be appended."""
    read_ledger(ledger)


def append_ledger(ledger: Path, row: list[str]) -> None:
    """Append one row by atomically replacing the ledger, never by partial append."""
    header, rows = read_ledger(ledger)
    index = {name: position for position, name in enumerate(header)}
    new_row = [""] * len(header)
    for name, value in zip(LEDGER_HEADER, row):
        if name in index:
            new_row[index[name]] = value
    output = io.StringIO(newline="")
    csv.writer(output).writerows([header, *rows, new_row])
    encoding = "utf-8-sig"
    if ledger.is_file() and not ledger.read_bytes().startswith(b"\xef\xbb\xbf"):
        encoding = "utf-8"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_bytes(ledger, output.getvalue().encode(encoding))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Create a lab-format experiment record")
    parser.add_argument("--type", required=True, help="Experiment type, such as Western blot, flow cytometry, or cell passage")
    parser.add_argument("--title", required=True, help="Record title: object + treatment + readout")
    parser.add_argument("--date", default=dt.date.today().isoformat(), help="Experiment date YYYY-MM-DD; defaults to today")
    parser.add_argument("--recorder", default="", help="Recorder name")
    parser.add_argument("--location", default="", help="Lab or bench location")
    parser.add_argument("--project", default="", help="Related project")
    parser.add_argument("--related", default="", help="Related record ID")
    parser.add_argument("--issue-id", default="", help="Task or issue ID")
    parser.add_argument("--sample-ids", default="", help="Sample IDs separated by semicolons")
    parser.add_argument("--manifest", default="", help="Raw-data manifest file name or path")
    parser.add_argument("--status", default="草稿", help="Record status; defaults to draft")
    parser.add_argument("--outdir", default=".", help="Directory for the record")
    parser.add_argument("--no-ledger", action="store_true", help="Do not append to the ledger")
    args = parser.parse_args(argv)

    try:
        date_obj = dt.date.fromisoformat(args.date)
    except ValueError:
        die(f"Date must be YYYY-MM-DD; received: {args.date}")
    if date_obj > dt.date.today():
        die("The experiment date cannot be later than today; use the plan mode for future experiments")

    title = args.title.strip()
    if not title:
        die("The record title cannot be empty")
    if len(title) > 40:
        print("Warning: the title exceeds 40 characters; keep it as object + treatment + readout")

    profiles = load_profiles()
    profile_key, prof = resolve_profile(profiles, args.type.strip())
    protocol_map = load_protocol_map()
    protocol = protocol_map.get(profile_key) or protocol_map.get("default")
    if profile_key == "default" and args.type.strip() not in ("default", "通用", "通用湿实验"):
        print(f"Warning: no dedicated profile matched '{args.type}'; the generic wet-lab profile was used")

    outdir = Path(args.outdir).expanduser().resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    root = project_root(outdir)
    ledger = root / LEDGER_NAME
    with project_lock(root):
        existing = collect_ids(root, ledger)
        if not args.no_ledger:
            validate_ledger(ledger)
        datestr = date_obj.strftime("%Y%m%d")
        seqs = [int(rid.rsplit("-", 1)[1]) for rid in existing if rid.startswith(f"LAB-{datestr}-")]
        seq = max(seqs, default=0) + 1
        if seq > 99:
            die(f"Daily sequence exhausted for {datestr} (maximum 99 records)")
        record_id = f"LAB-{datestr}-{seq:02d}"

        base = re.sub(r"\s+", "-", sanitize(args.type)) or "record"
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
        ledger_before = ledger.read_bytes() if ledger.is_file() else None
        with out_path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(content)

        if not args.no_ledger:
            try:
                append_ledger(ledger, [
                    record_id, date_obj.isoformat(), values["experiment_type"], title,
                    values["recorder"], values["status"], out_path.relative_to(root).as_posix(), "",
                ])
            except BaseException:
                # The record must not survive a failed ledger write; otherwise a
                # retry would reserve an ID that has no matching ledger row.
                out_path.unlink(missing_ok=True)
                if ledger_before is None:
                    ledger.unlink(missing_ok=True)
                else:
                    atomic_write_bytes(ledger, ledger_before)
                raise

    print(f"Created record {record_id}")
    print(f"  File: {out_path}")
    print(f"  Profile: {prof.get('label', profile_key)} ({len(prof.get('sections', []))} sections)")
    if prof.get("template"):
        print(f"  Template: assets/institution/templates/{prof['template']}")
    if protocol:
        print(f"  Reference protocol: assets/legacy-methods/{protocol.get('doc', '')} → {protocol.get('section', '')}")
        omissions = protocol.get("omissions") or []
        if omissions:
            print("  Common omitted steps to check (not facts from this run; verify each one):")
            for idx, item in enumerate(omissions[:5], 1):
                print(f"    {idx}. {item}")
    if not args.no_ledger:
        print(f"  Ledger: {ledger}")
    print("Next steps:")
    print(f"  1. Fill in: {out_path.name}")
    print(f"  2. Validate: python scripts/check_record.py \"{out_path}\" --strict")
    print(f"  3. Build Word: python scripts/build_docx.py \"{out_path}\" -o \"{out_path.with_suffix('.docx')}\"")
    print("  4. Develop the discussion with the four-step method in references/record/lab-protocols.md: missed steps, deviations, causes, and next actions")


if __name__ == "__main__":
    main()
