#!/usr/bin/env python3
"""Validate a lab-format experiment record. Exit code 0 means no errors; 1 means errors.

Usage:
    python check_record.py records/<record>.md
    python check_record.py records/*.md --strict
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SKILL_DIR = Path(__file__).resolve().parent.parent
PROFILES_PATH = SKILL_DIR / "assets" / "record-profiles.json"
GUIDELINES_PATH = SKILL_DIR / "assets" / "reporting-guidelines.json"
DESIGN_CHECKLIST_PATH = SKILL_DIR / "assets" / "design-checklist.json"
STATUSES = ["草稿", "待复核", "定稿", "补记"]
EVAL_WORDS = ["良好", "较好", "很好", "成功", "明显", "符合预期", "正常", "不错", "理想"]


def load_profiles() -> dict:
    if not PROFILES_PATH.exists():
        return {"default": {"sections": []}}
    return json.loads(PROFILES_PATH.read_text(encoding="utf-8"))


def load_guidelines() -> dict:
    if not GUIDELINES_PATH.exists():
        return {}
    try:
        return json.loads(GUIDELINES_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def load_design_checklist() -> dict:
    if not DESIGN_CHECKLIST_PATH.exists():
        return {}
    try:
        return json.loads(DESIGN_CHECKLIST_PATH.read_text(encoding="utf-8"))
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
    return "default", profiles.get("default", {"sections": []})


def norm_date_token(raw: str) -> str:
    text = raw.strip().replace("/", "-").replace(".", "-")
    parts = text.split("-")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        return text
    y, m, d = (int(p) for p in parts)
    return f"{y:04d}-{m:02d}-{d:02d}"


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        return {}, text
    data: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" in line and not line.startswith((" ", "\t")):
            key, value = line.split(":", 1)
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            data[key.strip()] = value
    return data, text[m.end():]


def split_sections(body: str) -> list[dict[str, str]]:
    parts = re.split(r"^##\s+(.+?)\s*$", body, flags=re.M)
    sections = []
    for i in range(1, len(parts), 2):
        sections.append({
            "heading": parts[i].strip(),
            "content": parts[i + 1] if i + 1 < len(parts) else "",
        })
    return sections


def norm_heading(heading: str) -> str:
    h = re.sub(r"^[一二三四五六七八九十]+\s*[、.．]\s*", "", heading.strip())
    h = re.sub(r"[：:]\s*$", "", h)
    return h.strip()


def find_section(sections: list[dict[str, str]], name: str) -> dict[str, str] | None:
    target = norm_heading(name)
    for sec in sections:
        if norm_heading(sec["heading"]) == target:
            return sec
    for sec in sections:
        h = norm_heading(sec["heading"])
        if target in h or h in target:
            return sec
    return None


def find_first(sections: list[dict[str, str]], keywords: list[str]) -> dict[str, str] | None:
    for kw in keywords:
        for sec in sections:
            if kw in norm_heading(sec["heading"]):
                return sec
    return None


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
                s = ln[1:] if ln.startswith("|") else ln
                s = s[:-1] if s.endswith("|") else s
                rows.append([c.strip() for c in s.split("|")])
            sep = [c.replace(":", "").replace("-", "").strip() for c in rows[1]]
            if any(sep):
                continue
            tables.append((rows[0], rows[2:]))
        else:
            i += 1
    return tables


RESOURCE_COLUMN_ALIASES: dict[str, list[str]] = {
    "category": ["类别", "类别/类型", "资源类别", "类型"],
    "name": ["名称", "资源名称"],
    "supplier": ["供应商/来源", "供应商", "来源"],
    "catalog": ["货号/编号", "货号", "编号"],
    "lot": ["批号/克隆号", "批号", "克隆号"],
    "identifier": ["标识符", "rrid", "cellosaurus"],
    "version": ["版本/代次", "版本", "代次"],
    "condition": ["工作条件/稀释比", "工作条件", "稀释比", "用量"],
    "species": ["种属/类型", "种属", "类型"],
    "validation": ["验证方式", "验证"],
    "notes": ["备注"],
}

RESOURCE_REQUIRED: dict[str, list[tuple[str, str]]] = {
    "antibody": [
        ("supplier", "供应商/来源"),
        ("catalog", "货号/编号"),
        ("lot", "批号/克隆号"),
        ("condition", "工作条件/稀释比"),
        ("species", "种属/类型"),
        ("validation", "验证方式"),
    ],
    "cell": [
        ("supplier", "供应商/来源"),
        ("version", "版本/代次"),
        ("validation", "验证方式"),
    ],
    "plasmid": [
        ("supplier", "供应商/来源"),
        ("catalog", "货号/编号"),
        ("validation", "验证方式"),
    ],
    "reagent": [
        ("supplier", "供应商/来源"),
        ("catalog", "货号/编号"),
        ("lot", "批号/克隆号"),
    ],
    "software": [
        ("name", "名称"),
        ("version", "版本/代次"),
    ],
    "instrument": [
        ("name", "名称"),
        ("version", "版本/型号"),
    ],
}


def _match_column(header: str, aliases: list[str]) -> bool:
    h = header.strip().lower()
    return any(a.lower() == h or a.lower() in h for a in aliases)


def parse_resource_table(headers: list[str], rows: list[list[str]]) -> list[dict[str, str]]:
    col_map: dict[str, int] = {}
    for key, aliases in RESOURCE_COLUMN_ALIASES.items():
        for idx, header in enumerate(headers):
            if _match_column(header, aliases):
                col_map[key] = idx
                break
    if "category" not in col_map or "name" not in col_map:
        return []
    resources: list[dict[str, str]] = []
    for row in rows:
        item = {key: (row[idx].strip() if idx < len(row) else "") for key, idx in col_map.items()}
        if item.get("name"):
            resources.append(item)
    return resources


def resource_category(item: dict[str, str]) -> str:
    cat = item.get("category", "")
    name = item.get("name", "")
    text = f"{cat} {name}"
    if "抗体" in text:
        return "antibody"
    if "细胞" in text:
        return "cell"
    if "质粒" in text or "菌株" in text:
        return "plasmid"
    if "试剂" in text or "试剂盒" in text:
        return "reagent"
    if "软件" in text:
        return "software"
    if "仪器" in text:
        return "instrument"
    return "other"


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.infos: list[str] = []

    def err(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def info(self, msg: str) -> None:
        self.infos.append(msg)


def check_file(path: Path, profiles: dict, strict: bool) -> Report:
    rep = Report()
    if not path.exists():
        rep.err(f"文件不存在：{path}")
        return rep

    text = path.read_text(encoding="utf-8")
    fm, body = parse_frontmatter(text)
    if not fm:
        rep.err("缺少记录头（文件开头 --- ... ---）")

    date_str = fm.get("date", "").strip()
    date_obj = None
    if not date_str:
        rep.err("记录头缺少实验日期 date")
    else:
        try:
            date_obj = dt.date.fromisoformat(date_str)
        except ValueError:
            rep.err(f"实验日期格式错误：{date_str}（应为 YYYY-MM-DD）")
        else:
            if date_obj > dt.date.today():
                rep.err(f"实验日期晚于今天：{date_str}")

    if not fm.get("experiment_type", "").strip():
        rep.err("记录头缺少实验类型 experiment_type")
    if not fm.get("recorder", "").strip():
        rep.err("记录头缺少实验人 recorder")

    status = fm.get("status", "").strip()
    if status and status not in STATUSES:
        rep.warn(f"记录状态「{status}」不在枚举内：{'/'.join(STATUSES)}")

    record_id = fm.get("record_id", "").strip()
    if record_id and not re.fullmatch(r"LAB-\d{8}-\d{2}", record_id):
        rep.warn(f"记录编号格式建议为 LAB-YYYYMMDD-NN：{record_id}")
        m = re.fullmatch(r"LAB-(\d{8})-\d{2}", record_id)
        if m and date_str and m.group(1) != date_str.replace("-", ""):
            rep.err("记录编号中的日期与实验日期不一致")

    exp_type = fm.get("experiment_type", "").strip()
    profile_key, prof = resolve_profile(profiles, exp_type) if exp_type else ("default", profiles.get("default", {}))
    required_sections = prof.get("sections", [])

    guidelines = load_guidelines().get(profile_key) or load_guidelines().get("default")
    if guidelines:
        rep.info("适用报告指南：" + ", ".join(guidelines.get("guidelines", [])))
        for check in guidelines.get("checks", []):
            rep.info("指南检查项：" + check)

    design = load_design_checklist()
    for section in design.get("sections", []):
        rep.info(f"设计清单：{section.get('title', section.get('id', ''))}")
        for item in section.get("items", []):
            rep.info("设计检查项：" + item)

    manifest_name = fm.get("manifest", "").strip()
    if manifest_name:
        manifest_path = Path(manifest_name)
        if not manifest_path.is_absolute():
            manifest_path = path.parent / manifest_path
        if not manifest_path.exists():
            rep.warn(f"记录头 manifest 指向的清单不存在：{manifest_name}")

    title_match = re.search(r"^#\s+(.+)$", body, flags=re.M)
    title = title_match.group(1).strip() if title_match else ""
    if not title:
        rep.err("缺少一级标题")
    else:
        if not re.match(r"^\d{8}\s*——", title):
            rep.warn("标题建议写成「YYYYMMDD——实验名称」")
        name_part = re.sub(r"^\d{8}\s*——\s*", "", title)
        if len(name_part) > 40:
            rep.warn(f"实验名称超过 40 字（{len(name_part)} 字），建议精简")

    info_line = re.search(r"^.*实验人[：:].*$", body, flags=re.M)
    if info_line is None:
        if status == "定稿":
            rep.err("定稿记录缺少「实验人：… 记录时间：… 实验地点：…」信息行")
        else:
            rep.warn("标题下缺少「实验人：… 记录时间：…」信息行")
    else:
        line = info_line.group(0)
        m_recorder = re.search(r"实验人[：:]\s*([^\s　]+)", line)
        if m_recorder and fm.get("recorder") and m_recorder.group(1) != fm["recorder"]:
            rep.err(f"信息行实验人「{m_recorder.group(1)}」与记录头 recorder「{fm['recorder']}」不一致")
        m_time = re.search(r"记录时间[：:]\s*(\d{4}[-./]\d{1,2}[-./]\d{1,2})", line)
        if m_time and date_str:
            info_date = norm_date_token(m_time.group(1))
            expected_date = norm_date_token(fm.get("record_time", date_str))
            is_backfill = status == "补记" or "补记" in title
            if is_backfill:
                if info_date < date_str:
                    rep.err(f"补记记录时间「{info_date}」早于实验日期「{date_str}」")
            elif info_date != expected_date:
                rep.err(
                    f"信息行记录时间「{m_time.group(1)}」与记录头 date/record_time"
                    f"「{fm.get('record_time', date_str)}」不一致"
                )
        m_loc = re.search(r"实验地点[：:]\s*([^\s　]+)", line)
        if m_loc and fm.get("location", "").strip() and m_loc.group(1) != fm["location"].strip():
            rep.warn(f"信息行实验地点「{m_loc.group(1)}」与记录头 location「{fm['location']}」不一致")

    sections = split_sections(body)
    found: dict[str, dict[str, str]] = {}

    resources: list[dict[str, str]] = []
    for sec in sections:
        for header, rows in parse_tables(sec["content"]):
            resources.extend(parse_resource_table(header, rows))
    if resources:
        for item in resources:
            cat = resource_category(item)
            required = RESOURCE_REQUIRED.get(cat)
            if not required:
                continue
            missing = [label for key, label in required if not item.get(key)]
            if missing:
                rep.warn(f"资源表「{item.get('name', '未命名')}」缺少：" + "、".join(missing))
    elif profile_key in {"敲低/过表达", "免疫共沉淀", "分子克隆", "Western blot", "流式细胞术"}:
        rep.info("建议按 references/record/resource-table.md 补充关键资源表")

    for name in required_sections:
        sec = find_section(sections, name)
        if sec is None:
            rep.err(f"缺少章节「{name}」")
        else:
            found[name] = sec

    # Multi-day records: ### date headings must be chronological and not earlier than the start date.
    day_tokens = re.findall(r"^###\s+(\d{4}[-./]\d{1,2}[-./]\d{1,2})", body, flags=re.M)
    day_dates = []
    for token in day_tokens:
        raw = token.replace("/", "-").replace(".", "-")
        y, mo, d = (int(x) for x in raw.split("-"))
        try:
            day = dt.date(y, mo, d)
        except ValueError:
            rep.err(f"跨天小标题日期无效：{token}")
            continue
        day_dates.append(day)
    if day_dates != sorted(day_dates):
        rep.err("跨天小标题（### 日期）未按时间顺序排列")
    if date_obj:
        earlier = [d for d in day_dates if d < date_obj]
        if earlier:
            rep.err(f"跨天小标题日期早于记录起始日：{earlier[0].isoformat()}")

    # Purpose
    purpose = find_first(sections, ["目的"]) or find_section(sections, "实验基本信息")
    if purpose is None:
        rep.err("找不到实验目的（「实验目的」或「实验基本信息」）")
    else:
        content = purpose["content"].strip()
        if not content:
            rep.err("实验目的为空")
        elif "基本信息" in norm_heading(purpose["heading"]) and "实验目的" not in content:
            rep.warn("「实验基本信息」中未看到「实验目的」字样")

    # Materials
    material = find_first(sections, ["材料", "试剂准备"])
    if material is not None:
        if not material["content"].strip():
            rep.warn("实验材料章节为空")
        else:
            tables = parse_tables(material["content"])
            for header, _ in tables:
                joined = " ".join(header)
                if ("批号" not in joined) and ("Lot" not in joined) and ("货号" in joined):
                    rep.info("材料表未设批号列；关键试剂建议补批号以便追溯")
                if ("试剂" in joined or "抗体" in joined or "材料" in joined) and "货号" not in joined:
                    rep.warn("材料/抗体表缺少「货号」列")
                if "抗体" in joined:
                    for need in ("公司", "货号", "种属"):
                        if need not in joined:
                            rep.warn(f"抗体表缺少「{need}」列（模板要求）")
                    if "比例" not in joined and "稀释" not in joined:
                        rep.warn("抗体表缺少「稀释比例」列（模板要求）")

    # Key information table: required rows must exist and be filled for knockdown/overexpression, Co-IP, etc.
    key_rows = prof.get("key_table") or []
    if key_rows:
        collected: dict[str, str] = {}
        for sec in sections:
            for header, rows in parse_tables(sec["content"]):
                if len(header) < 2 or ("项目" not in header[0] and "内容" not in header[1]):
                    continue
                for row in rows:
                    if len(row) >= 2 and row[0].strip():
                        collected[norm_heading(row[0])] = row[1].strip()
        missing_rows, empty_rows = [], []
        for label in key_rows:
            target = norm_heading(label)
            hit = None
            for key in collected:
                if key == target or (key and (key in target or target in key)):
                    hit = key
                    break
            if hit is None:
                missing_rows.append(label)
            elif not collected[hit]:
                empty_rows.append(label)
        if missing_rows:
            rep.warn("关键信息表缺少行：" + "、".join(missing_rows))
        if empty_rows:
            rep.err("关键信息表仍有空值：" + "、".join(empty_rows))

    # Procedure
    steps_sec = find_first(sections, ["步骤", "流程", "染色流程", "具体步骤"])
    if steps_sec is None:
        rep.err("找不到实验步骤章节")
    else:
        steps = [
            ln for ln in steps_sec["content"].splitlines()
            if re.match(r"^\s*(?:\d+\s*[.、．]|（\d+）|\(\d+\)|①|②|③|[-*]\s)", ln)
        ]
        if len(steps) < 3:
            rep.err(f"实验步骤只有 {len(steps)} 条编号/项目内容，至少需要 3 条")
        vague = [
            ln for ln in steps
            if not re.search(r"\d", ln) and not re.search(r"混匀|静置|弃|加|取|洗|孵育|观察|标记", ln)
        ]
        if vague:
            rep.warn(f"{len(vague)} 条步骤既无数值也无具体动作：{'；'.join(v.strip()[:18] for v in vague[:3])}")
        param_steps = [
            ln for ln in steps
            if re.search(
                r"\d+(?:\.\d+)?\s*(?:μL|uL|μl|ul|mL|ml|L|μg|ug|mg|ng|g|μM|uM|mM|M|%|°C|℃|min|h|小时|分钟|秒|s|V|mA|×g|g|rpm|个|×10)",
                ln,
            )
        ]
        if steps and len(param_steps) / len(steps) < 0.5:
            rep.warn(
                f"仅 {len(param_steps)}/{len(steps)} 条步骤含具体数值与单位，别人难以照此复现"
            )

    # Abnormal issues
    if any("异常" in s for s in required_sections):
        abnormal = find_first(sections, ["异常"])
        if abnormal is None:
            rep.err("缺少异常点章节")
        elif not abnormal["content"].strip():
            rep.err("异常点为空；无异常请写「本实验无异常。」")
        elif re.sub(r"[\s。.;；]", "", abnormal["content"]) in ("无", "没有", "未见异常", "无异常", "无明显异常"):
            rep.warn("异常点只写了「无」；请写完整句「本实验无异常。」并说明判断依据")

    # Result: describe observations/values only; causal judgment belongs in the discussion.
    if any("结果" in s for s in required_sections):
        result = find_first(sections, ["实验结果"])
        if result is not None:
            content = result["content"].strip()
            if not content:
                rep.err("实验结果为空")
            elif not re.search(r"\d", content) and any(w in content for w in EVAL_WORDS):
                rep.err("实验结果只有评价性描述，没有数值或图像文件名")
            elif re.search(r"说明|证明|表明|因此|由此可见|提示|证实", content):
                rep.warn("实验结果里出现因果/结论性表述；结果只写现象与数值，原因和结论放到「讨论思考」")

    # Summary: 2-4 factual sentences; do not write causes or conclusions.
    summary = find_section(sections, "结果小结")
    if summary is not None:
        content = summary["content"].strip()
        plain = re.sub(r"[\s。；;，,]", "", content)
        if not content:
            rep.err("「结果小结」为空")
        elif len(plain) < 20:
            rep.warn("「结果小结」过短；用 2–4 句话概括本次结果（含阴性/失败）")
        if re.search(r"说明|证明|表明|因此|由此可见|提示|证实", content):
            rep.warn("「结果小结」里出现因果/结论性表述；小结只写事实，分析放到「讨论思考」")

    # Discussion: analyze failure, anomalies, improvements, and protocol deviations.
    discussion = find_section(sections, "讨论思考")
    if discussion is not None:
        content = discussion["content"].strip()
        plain = re.sub(r"[\s。；;，,]", "", content)
        if not content:
            rep.err("「讨论思考」为空")
        else:
            if len(plain) < 60:
                rep.warn("「讨论思考」内容偏少；至少写清“是否符合预期—可能原因—与 Protocol 差异/漏步—下一步”")
            if not re.search(r"原因|可能|失败|异常|改进|优化|漏|未|差异|偏离|下一步|不足|问题|排除|支持", content):
                rep.warn("「讨论思考」缺少分析性内容；不要只写“符合预期/无异常”")
            if not re.search(r"Protocol|常规|步骤|漏|未做|省略|差异|偏离|按常规", content, re.I):
                rep.warn("「讨论思考」未对照常规 Protocol/漏步；无差异请写“按常规执行”，有差异写清哪一步、可能影响什么")

    # Compatibility note for legacy conclusion section.
    legacy = find_section(sections, "实验结论")
    if legacy is not None:
        rep.info("检测到旧版「实验结论」；当前版本起用「结果小结 + 讨论思考」替代，建议迁移")

    # Section order: result -> summary -> discussion; discussion remains last.
    headings = [norm_heading(s["heading"]) for s in sections]
    if "结果小结" in headings and "实验结果" in headings:
        if headings.index("结果小结") < headings.index("实验结果"):
            rep.err("「结果小结」应放在「实验结果」之后")
    if "讨论思考" in headings:
        if headings[-1] != "讨论思考":
            rep.warn("「讨论思考」应放在记录最后一段")
        if "结果小结" in headings and headings.index("讨论思考") < headings.index("结果小结"):
            rep.err("「讨论思考」应放在「结果小结」之后")

    # Quantitative grouped records: statistical method must be traceable.
    if re.search(r"n\s*=|生物学重复|技术重复|分组", text) and not re.search(r"统计|检验|效应量|软件版本", text):
        rep.warn("记录包含分组或重复，但未说明统计方法或软件版本；定量比较请按设计清单补全")

    # Placeholders
    if re.search(r"【待补】", text):
        rep.err("存在「【待补】」未写字段名，应为「【待补：试剂批号】」")
    for bad in ["待补充", "TBD", "TODO", "XXX", "？？？", "???"]:
        if bad in text:
            rep.err(f"存在不规范占位符「{bad}」，请改为「【待补：具体字段名】」")
    placeholders = re.findall(r"【待(?:补|确认|辨认)：[^】]*】", text)
    if placeholders:
        if status == "定稿":
            rep.err(f"定稿记录仍有 {len(placeholders)} 处待补/待确认")
        else:
            rep.warn(f"仍有 {len(placeholders)} 处待补/待确认：{'、'.join(placeholders[:5])}")

    # Raw-data traceability: record file name or storage location.
    if not re.search(
        r"原始(?:文件|数据|图)|数据储存|存储位置|存放于|[A-Za-z]:\\|\.(?:tif|tiff|fcs|xlsx|csv|czi|lsm|jpg|png|nd2|lif|wsp|bmp|gel|scn|raw)",
        text,
        re.I,
    ):
        rep.warn("未写原始数据文件名或存放位置，结果无法追溯（模板要求）")

    # Vague amount words
    vague_words = [w for w in ("适量", "少许", "一些", "适当", "若干", "酌情", "必要时") if w in body]
    if vague_words:
        rep.warn("出现模糊用量词：" + "、".join(vague_words) + "；请改为具体数值")

    # Profile-specific required items
    for item in prof.get("repro", []):
        pattern = item.get("pattern", "")
        if not pattern:
            continue
        try:
            if not re.search(pattern, text, re.I):
                rep.warn(f"模板必记项缺失：{item.get('label', pattern)}")
        except re.error:
            continue

    # Units
    for bad, good in [
        (r"(?<![A-Za-z])ul(?![A-Za-z])", "μL"),
        (r"(?<![A-Za-z])ug(?![A-Za-z])", "μg"),
        (r"(?<![A-Za-z])ml(?![A-Za-z])", "mL"),
        (r"转\s*/\s*分", "×g 或注明 rpm"),
    ]:
        if re.search(bad, text):
            rep.warn(f"单位写法不规范，建议改为「{good}」")
    if "℃" in text and "°C" in text:
        rep.warn("温度符号混用（℃ 与 °C），请统一")

    # Backfilled record
    if status == "补记" or "补记" in title:
        if not re.search(r"补记原因", text):
            rep.warn("补记记录未在异常点写明补记原因")

    if strict:
        rep.errors.extend(rep.warnings)
        rep.warnings = []
    return rep


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate a lab-format experiment record")
    parser.add_argument("files", nargs="+", help="One or more .md record files")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    args = parser.parse_args()

    profiles = load_profiles()
    total_errors = 0
    for item in args.files:
        path = Path(item).expanduser()
        rep = check_file(path, profiles, args.strict)
        print(f"\nValidate: {path}")
        if not rep.errors and not rep.warnings:
            print("  All checks passed")
        for msg in rep.errors:
            print(f"  [Error] {msg}")
        for msg in rep.warnings:
            print(f"  [Warning] {msg}")
        for msg in rep.infos:
            print(f"  [Suggestion] {msg}")
        if rep.errors:
            print(f"  Result: failed ({len(rep.errors)} errors, {len(rep.warnings)} warnings)")
        else:
            print(f"  Result: passed ({len(rep.warnings)} warnings, {len(rep.infos)} suggestions)")
        total_errors += len(rep.errors)

    sys.exit(1 if total_errors else 0)


if __name__ == "__main__":
    main()
