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

from bio_scroll.core.frontmatter import (
    RECORD_ID,
    duplicate_frontmatter_keys,
    parse_frontmatter,
    split_sections,
)
from bio_scroll.core.lifecycle import file_sha256, manifest_drift, read_final_marker
from bio_scroll.core.paths import SKILL_DIR
from bio_scroll.core.profiles import resolve_profile
from bio_scroll.core.resources import (
    RESOURCE_COLUMN_ALIASES,
    match_column,
    missing_resource_fields,
    resource_category,
)
from bio_scroll.core.tables import parse_tables
from bio_scroll.core.validation import ValidationIssue, make_issue, promote_warnings
from bio_scroll.records.manifest import checked_manifest, file_issues

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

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


def norm_date_token(raw: str) -> str:
    text = raw.strip().replace("/", "-").replace(".", "-")
    parts = text.split("-")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        return text
    y, m, d = (int(p) for p in parts)
    return f"{y:04d}-{m:02d}-{d:02d}"


def norm_heading(heading: str) -> str:
    h = re.sub(r"^[一二三四五六七八九十]+\s*[、.．]\s*", "", heading.strip())
    h = re.sub(r"[：:]\s*$", "", h)
    return h.strip()


def norm_table_cell(text: str) -> str:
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


def parse_resource_table(headers: list[str], rows: list[list[str]]) -> list[dict[str, str]]:
    col_map: dict[str, int] = {}
    for key, aliases in RESOURCE_COLUMN_ALIASES.items():
        for idx, header in enumerate(headers):
            if match_column(header, aliases):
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


class Report:
    """Collect structured issues while preserving the old string-list reads."""

    def __init__(self) -> None:
        self._errors: list[ValidationIssue] = []
        self._warnings: list[ValidationIssue] = []
        self._infos: list[ValidationIssue] = []

    @property
    def errors(self) -> list[str]:
        return [str(issue) for issue in self._errors]

    @property
    def warnings(self) -> list[str]:
        return [str(issue) for issue in self._warnings]

    @property
    def infos(self) -> list[str]:
        return [str(issue) for issue in self._infos]

    @property
    def error_issues(self) -> list[ValidationIssue]:
        return self._errors

    @property
    def warning_issues(self) -> list[ValidationIssue]:
        return self._warnings

    @property
    def info_issues(self) -> list[ValidationIssue]:
        return self._infos

    def err(self, msg: str, *, code: str | None = None, field: str | None = None,
            location: str = "", hint: str = "") -> None:
        self._errors.append(make_issue(msg, "error", code=code, field=field,
                                       location=location, hint=hint))

    def warn(self, msg: str, *, code: str | None = None, field: str | None = None,
             location: str = "", hint: str = "") -> None:
        self._warnings.append(make_issue(msg, "warning", code=code, field=field,
                                         location=location, hint=hint))

    def info(self, msg: str, *, code: str | None = None, field: str | None = None,
             location: str = "", hint: str = "") -> None:
        self._infos.append(make_issue(msg, "info", code=code, field=field,
                                      location=location, hint=hint))

    def strict(self) -> None:
        self._errors.extend(promote_warnings(self._warnings))
        self._warnings.clear()


def check_file(path: Path, profiles: dict, strict: bool) -> Report:
    rep = Report()
    if not path.exists():
        rep.err(f"File not found: {path}", code="FILE_NOT_FOUND")
        return rep

    text = path.read_text(encoding="utf-8")
    fm, body = parse_frontmatter(text)
    if not fm:
        rep.err("Missing record front matter (opening --- ... ---)", code="FRONTMATTER_MISSING")
    for key in duplicate_frontmatter_keys(text):
        rep.err(
            f"Duplicate front-matter key: {key}",
            code="FRONTMATTER_DUPLICATE_KEY",
            field=key,
            hint="Keep one value per key; remove the stale duplicate before finalizing.",
        )

    date_str = fm.get("date", "").strip()
    date_obj = None
    if not date_str:
        rep.err("Front matter is missing the experiment date: date", code="DATE_MISSING")
    else:
        try:
            date_obj = dt.date.fromisoformat(date_str)
        except ValueError:
            rep.err(f"Invalid experiment date: {date_str}; expected YYYY-MM-DD", code="DATE_INVALID")
        else:
            if date_obj > dt.date.today():
                rep.err(f"Experiment date is later than today: {date_str}", code="DATE_FUTURE")

    if not fm.get("experiment_type", "").strip():
        rep.err("Front matter is missing the experiment type: experiment_type", code="EXPERIMENT_TYPE_MISSING")
    if not fm.get("recorder", "").strip():
        rep.err("Front matter is missing the recorder: recorder", code="RECORDER_MISSING")

    status = fm.get("status", "").strip()
    if status and status not in STATUSES:
        rep.warn(f"Record status '{status}' is not one of: {'/'.join(STATUSES)}", code="STATUS_INVALID")

    record_id = fm.get("record_id", "").strip()
    match = RECORD_ID.fullmatch(record_id)
    if not record_id:
        if status == "定稿" or strict:
            rep.err("RECORD_ID_MISSING: missing record_id")
        else:
            rep.warn("RECORD_ID_MISSING: missing record_id")
    elif not match or match[2] == "00":
        rep.warn(f"RECORD_ID_FORMAT: expected LAB-YYYYMMDD-NN, got {record_id}")
    elif date_obj and match[1] != date_obj.strftime("%Y%m%d"):
        rep.err("RECORD_DATE_MISMATCH: date in record ID differs from experiment date")

    if RECORD_ID.fullmatch(record_id):
        try:
            marker = read_final_marker(path, record_id)
        except ValueError as exc:
            rep.err(str(exc))
        else:
            if marker is not None and status != "定稿":
                rep.err("A final marker exists but status is not 定稿",
                        code="FINAL_STATUS_MISMATCH", field="status")
            elif marker is not None:
                if manifest_drift(path, fm, marker):
                    rep.err("Manifest differs from the finalized version",
                            code="FINAL_MANIFEST_MISMATCH", field="manifest")
                expected = str(marker.get("sha256", ""))
                if not expected:
                    rep.err("Final marker has no sha256", code="FINAL_MARKER_INVALID",
                            field="status")
                elif expected != file_sha256(path):
                    rep.err("Record was modified after finalization; run 'bioscroll amend'",
                            code="FINAL_HASH_MISMATCH", field="status",
                            hint="Use bioscroll amend before editing; use --accept-drift after reviewing external changes")

    exp_type = fm.get("experiment_type", "").strip()
    profile_key, prof = resolve_profile(profiles, exp_type) if exp_type else ("default", profiles.get("default", {}))
    required_sections = prof.get("sections", [])

    guidelines = load_guidelines().get(profile_key) or load_guidelines().get("default")
    if guidelines:
        rep.info("Applicable reporting guidelines: " + ", ".join(guidelines.get("guidelines", [])))
        for check in guidelines.get("checks", []):
            rep.info("Guideline check: " + check)

    design = load_design_checklist()
    for section in design.get("sections", []):
        rep.info(f"Design checklist: {section.get('title', section.get('id', ''))}")
        for item in section.get("items", []):
            rep.info("Design checklist item: " + item)

    manifest_name = (fm.get("manifest") or fm.get("manifest_path", "")).strip()
    if manifest_name:
        manifest_path = path.parent / manifest_name
        try:
            data = checked_manifest(manifest_path, fm)
            if strict or status == "定稿":
                for level, message in file_issues(data, manifest_path.parent):
                    (rep.err if level == "Error" else rep.info)(message)
        except (OSError, ValueError) as exc:
            (rep.err if status == "定稿" else rep.warn)(str(exc))

    title_match = re.search(r"^#\s+(.+)$", body, flags=re.MULTILINE)
    title = title_match.group(1).strip() if title_match else ""
    if not title:
        rep.err("Missing level-one title", code="TITLE_MISSING")
    else:
        if not re.match(r"^\d{8}\s*——", title):
            rep.warn("Title should follow YYYYMMDD——record name", code="TITLE_FORMAT")
        if date_obj and re.match(r"^\d{8}", title) and title[:8] != date_obj.strftime("%Y%m%d"):
            rep.err("TITLE_DATE_MISMATCH: title date differs from experiment date")
        name_part = re.sub(r"^\d{8}\s*——\s*", "", title)
        if len(name_part) > 40:
            rep.warn(f"Record name exceeds 40 characters ({len(name_part)}); keep it concise", code="TITLE_TOO_LONG")

    info_line = re.search(r"^.*实验人[：:].*$", body, flags=re.MULTILINE)
    if info_line is None:
        if status == "定稿":
            rep.err("Final record is missing the info line with recorder, date, and location", code="INFO_LINE_MISSING")
        else:
            rep.warn("Missing the recorder/date info line under the title", code="INFO_LINE_MISSING")
    else:
        line = info_line.group(0)
        m_recorder = re.search(r"实验人[：:]\s*(.+?)(?=\s*(?:记录时间|实验地点)[：:]|$)", line)
        if m_recorder and fm.get("recorder") and m_recorder.group(1).strip() != fm["recorder"]:
            rep.err(f"Info-line recorder '{m_recorder.group(1)}' does not match front-matter recorder '{fm['recorder']}'", code="INFO_RECORDER_MISMATCH")
        m_time = re.search(r"记录时间[：:]\s*(\d{4}[-./]\d{1,2}[-./]\d{1,2})", line)
        if m_time and date_str:
            info_date = norm_date_token(m_time.group(1))
            expected_date = norm_date_token(fm.get("record_time", date_str))
            is_backfill = status == "补记" or "补记" in title
            if is_backfill:
                if info_date < date_str:
                    rep.err(f"Backfill date '{info_date}' is earlier than experiment date '{date_str}'", code="INFO_DATE_EARLIER")
            elif info_date != expected_date:
                rep.err(
                    f"Info-line date '{m_time.group(1)}' does not match front matter date/record_time "
                    f"'{fm.get('record_time', date_str)}'",
                    code="INFO_DATE_INVALID",
                )
        m_loc = re.search(r"实验地点[：:]\s*(.+?)\s*$", line)
        if m_loc and fm.get("location", "").strip() and m_loc.group(1) != fm["location"].strip():
            rep.warn(f"Info-line location '{m_loc.group(1)}' does not match front-matter location '{fm['location']}'", code="INFO_LOCATION_MISMATCH")

    sections = split_sections(body)
    found: dict[str, dict[str, str]] = {}

    resources: list[dict[str, str]] = []
    for sec in sections:
        for header, rows in parse_tables(sec["content"]):
            resources.extend(parse_resource_table(header, rows))
    if resources:
        for item in resources:
            cat = resource_category(item)
            if cat == "other":
                continue
            missing = missing_resource_fields(item, cat)
            if missing:
                rep.warn(f"Resource '{item.get('name', 'unnamed')}' is missing: " + ", ".join(missing), code="RESOURCE_FIELDS_MISSING")
    elif profile_key in {"敲低/过表达", "免疫共沉淀", "分子克隆", "Western blot", "流式细胞术"}:
        rep.info("Consider adding a key resource table per references/record/resource-table.md")

    for name in required_sections:
        sec = find_section(sections, name)
        if sec is None:
            rep.err(f"Missing section: {name}", code="SECTION_MISSING")
        else:
            found[name] = sec

    # Multi-day records: ### date headings must be chronological and not earlier than the start date.
    day_tokens = re.findall(r"^###\s+(\d{4}[-./]\d{1,2}[-./]\d{1,2})", body, flags=re.MULTILINE)
    day_dates = []
    for token in day_tokens:
        raw = token.replace("/", "-").replace(".", "-")
        y, mo, d = (int(x) for x in raw.split("-"))
        try:
            day = dt.date(y, mo, d)
        except ValueError:
            rep.err(f"Invalid date in multi-day heading: {token}", code="MULTIDAY_DATE_INVALID")
            continue
        day_dates.append(day)
    if day_dates != sorted(day_dates):
        rep.err("Multi-day ### date headings are not in chronological order", code="MULTIDAY_DATE_ORDER")
    if date_obj:
        earlier = [d for d in day_dates if d < date_obj]
        if earlier:
            rep.err(f"Multi-day heading date is earlier than record start date: {earlier[0].isoformat()}", code="MULTIDAY_DATE_EARLY")

    # Purpose
    purpose = find_first(sections, ["目的"]) or find_section(sections, "实验基本信息")
    if purpose is None:
        rep.err("Purpose section not found", code="PURPOSE_MISSING")
    else:
        content = purpose["content"].strip()
        if not content:
            rep.err("Purpose is empty", code="PURPOSE_EMPTY")
        elif "基本信息" in norm_heading(purpose["heading"]) and "实验目的" not in content:
            rep.warn("Basic information section does not state the experiment purpose", code="PURPOSE_MISSING")

    # Materials
    material = find_first(sections, ["材料", "试剂准备"])
    if material is not None:
        if not material["content"].strip():
            rep.warn("Materials section is empty", code="MATERIALS_EMPTY")
        else:
            tables = parse_tables(material["content"])
            for header, _ in tables:
                joined = " ".join(header)
                header_set = set(header)
                recipe_markers = {"稀释比例", "原液体积", "缓冲液体积", "配方", "用量/体积"}
                panel_markers = {"克隆号", "通道", "用量/test", "种属"}
                is_recipe = bool(recipe_markers & header_set)
                is_panel = bool(panel_markers & header_set)
                flow_panel = ("克隆号" in joined) and ("用量/test" in joined)
                if ("批号" not in joined) and ("Lot" not in joined) and ("货号" in joined):
                    rep.info("Material table has no lot/clone column; add lot for traceability")
                if not is_recipe and not flow_panel and (("试剂" in joined or "抗体" in joined or "材料" in joined) and "货号" not in joined):
                    rep.warn("Material/antibody table is missing the catalog number column", code="RESOURCE_COLUMN_MISSING")
                if "抗体" in joined and is_panel:
                    needs = ("种属",) if flow_panel else ("公司", "货号", "种属")
                    for need in needs:
                        if need not in joined:
                            rep.warn(f"Antibody table is missing the '{need}' column", code="RESOURCE_COLUMN_MISSING")
                    if "比例" not in joined and "稀释" not in joined:
                        rep.warn("Antibody table is missing the dilution/working-condition column", code="RESOURCE_COLUMN_MISSING")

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
            rep.warn("Key table missing rows: " + ", ".join(missing_rows), code="KEY_TABLE_ROWS_MISSING")
        if empty_rows:
            rep.err("Key table still has empty values: " + ", ".join(empty_rows), code="KEY_TABLE_EMPTY")

    for spec in prof.get("tables") or []:
        title = str(spec.get("title", "")).strip()
        if not title:
            continue
        if title not in body:
            rep.warn(f"Profile specialized table missing: {title}", code="SPECIALIZED_TABLE_MISSING")
            continue
        expected = [norm_table_cell(str(c)) for c in spec.get("columns", [])]
        matched = None
        for header, rows in parse_tables(body):
            if [norm_table_cell(h) for h in header] == expected:
                matched = rows
                break
        if matched is None:
            continue
        defaults = [[norm_table_cell(c) for c in row] for row in spec.get("rows", [])]
        filled = 0
        for idx, row in enumerate(matched):
            norm = [norm_table_cell(c) for c in row]
            if not any(norm):
                continue
            if idx < len(defaults) and norm == defaults[idx]:
                continue
            filled += 1
        if filled == 0:
            if status == "定稿":
                rep.err(f"Specialized table '{title}' has no filled rows; fill it or write 不适用", code="SPECIALIZED_TABLE_EMPTY")
            else:
                rep.warn(f"Specialized table '{title}' has no filled rows yet", code="SPECIALIZED_TABLE_EMPTY")

    # Procedure
    steps_sec = find_first(sections, ["步骤", "流程", "染色流程", "具体步骤"])
    if steps_sec is None:
        tail_markers = ("实验结果", "结果小结", "讨论思考", "注意事项", "异常点")
        candidates = [
            sec for sec in sections
            if not any(marker in sec["heading"] for marker in tail_markers)
        ]
        numbered = [
            (len([ln for ln in sec["content"].splitlines() if re.match(r"^\s*(?:\d+\s*[.、．]|（\d+）|\(\d+\)|①|②|③|[-*]\s)", ln)]), sec)
            for sec in candidates
        ]
        numbered.sort(key=lambda item: item[0], reverse=True)
        if numbered and numbered[0][0] >= 3:
            steps_sec = numbered[0][1]
    if steps_sec is None:
        rep.err("Procedure section not found", code="PROCEDURE_MISSING")
    else:
        steps = [
            ln for ln in steps_sec["content"].splitlines()
            if re.match(r"^\s*(?:\d+\s*[.、．]|（\d+）|\(\d+\)|①|②|③|[-*]\s)", ln)
        ]
        if len(steps) < 3:
            rep.err(f"Only {len(steps)} numbered/procedure items; at least 3 are required", code="PROCEDURE_TOO_SHORT")
        vague = [
            ln for ln in steps
            if not re.search(r"\d", ln) and not re.search(r"混匀|静置|弃|加|取|洗|孵育|观察|标记", ln)
        ]
        if vague:
            rep.warn(f"{len(vague)} steps lack both values and concrete actions: {'; '.join(v.strip()[:18] for v in vague[:3])}", code="PROCEDURE_VALUES")
        param_steps = [
            ln for ln in steps
            if re.search(
                r"\d+(?:\.\d+)?\s*(?:μL|uL|μl|ul|mL|ml|L|μg|ug|mg|ng|g|μM|uM|mM|M|%|°C|℃|min|h|小时|分钟|秒|s|V|mA|×g|g|rpm|个|×10)",
                ln,
            )
        ]
        if steps and len(param_steps) / len(steps) < 0.5:
            rep.warn(
                f"Only {len(param_steps)}/{len(steps)} steps include values and units; the record may be hard to reproduce",
                code="PROCEDURE_VALUES",
            )

    # Abnormal issues
    if any("异常" in s for s in required_sections):
        abnormal = find_first(sections, ["异常"])
        if abnormal is None:
            rep.err("Anomalies/abnormal-issues section not found", code="ANOMALIES_MISSING")
        elif not abnormal["content"].strip():
            rep.err("Anomalies section is empty; if there were none, write a complete negative statement", code="ANOMALIES_EMPTY")
        elif re.sub(r"[\s。.;；]", "", abnormal["content"]) in ("无", "没有", "未见异常", "无异常", "无明显异常"):
            rep.warn("Anomalies section only says 'none'; write a complete statement and the basis for that judgment", code="ANOMALIES_WEAK")

    # Result: describe observations/values only; causal judgment belongs in the discussion.
    if any("结果" in s for s in required_sections):
        result = find_first(sections, ["实验结果"])
        if result is not None:
            content = result["content"].strip()
            if not content:
                rep.err("Result section is empty", code="RESULT_EMPTY")
            elif not re.search(r"\d", content) and any(w in content for w in EVAL_WORDS):
                rep.err("Result contains only evaluative wording, no values or image/file name", code="RESULT_NOT_OBSERVABLE")
            elif re.search(r"说明|证明|表明|因此|由此可见|提示|证实", content):
                rep.warn("Result contains causal/conclusive wording; keep observations and values in the result section, reasons and conclusions in discussion", code="RESULT_CAUSAL")

    # Summary: 2-4 factual sentences; do not write causes or conclusions.
    summary = find_section(sections, "结果小结")
    if summary is not None:
        content = summary["content"].strip()
        plain = re.sub(r"[\s。；;，,]", "", content)
        if not content:
            rep.err("Summary section is empty", code="SUMMARY_EMPTY")
        elif len(plain) < 20:
            rep.warn("Summary is too short; use 2-4 factual sentences, including negative or failed outcomes", code="SUMMARY_TOO_SHORT")
        if re.search(r"说明|证明|表明|因此|由此可见|提示|证实", content):
            rep.warn("Summary contains causal/conclusive wording; keep facts here and analysis in discussion", code="SUMMARY_CAUSAL")

    # Discussion: analyze failure, anomalies, improvements, and protocol deviations.
    discussion = find_section(sections, "讨论思考")
    if discussion is not None:
        content = discussion["content"].strip()
        plain = re.sub(r"[\s。；;，,]", "", content)
        if not content:
            rep.err("Discussion section is empty", code="DISCUSSION_EMPTY")
        else:
            if len(plain) < 60:
                rep.warn("Discussion is too short; state whether expected, likely causes, protocol differences/missed steps, and next action", code="DISCUSSION_TOO_SHORT")
            if not re.search(r"原因|可能|失败|异常|改进|优化|漏|未|差异|偏离|下一步|不足|问题|排除|支持", content):
                rep.warn("Discussion lacks analysis; do not write only 'as expected' or 'no anomaly'", code="DISCUSSION_NO_ANALYSIS")
            if not re.search(r"Protocol|常规|步骤|漏|未做|省略|差异|偏离|按常规", content, re.IGNORECASE):
                rep.warn("Discussion does not compare with the protocol; write whether steps were standard, which step differed, and the possible impact", code="DISCUSSION_NO_PROTOCOL")

    # Compatibility note for legacy conclusion section.
    legacy = find_section(sections, "实验结论")
    if legacy is not None:
        rep.info("Legacy conclusion section detected; use summary + discussion instead")

    # Section order: result -> summary -> discussion; discussion remains last.
    headings = [norm_heading(s["heading"]) for s in sections]
    if "结果小结" in headings and "实验结果" in headings and headings.index("结果小结") < headings.index("实验结果"):
        rep.err("Summary must follow the result section", code="SECTION_ORDER")
    if "讨论思考" in headings:
        if headings[-1] != "讨论思考" and headings[-2:] != ["讨论思考", "修订历史"]:
            rep.warn("Discussion should be the final section", code="SECTION_ORDER")
        if "结果小结" in headings and headings.index("讨论思考") < headings.index("结果小结"):
            rep.err("Discussion must follow the summary section", code="SECTION_ORDER")

    # Quantitative grouped records: statistical method must be traceable.
    if re.search(r"n\s*=|生物学重复|技术重复|分组", text) and not re.search(r"统计|检验|效应量|软件版本", text):
        rep.warn("Groups/replicates are mentioned, but statistical method or software version is missing; complete the design checklist", code="STATS_MISSING")

    # Placeholders
    if re.search(r"【待补】", text):
        rep.err("Use a named placeholder such as 【待补：试剂批号】; 【待补】 alone is not acceptable", code="PLACEHOLDER_UNNAMED")
    for bad in ["待补充", "TBD", "TODO", "XXX", "？？？", "???"]:
        if bad in text:
            rep.err(f"Non-standard placeholder '{bad}'; replace with a named 【待补：...】 placeholder", code="PLACEHOLDER_UNNAMED")
    placeholders = re.findall(r"【待(?:补|确认|辨认)：[^】]*】", text)
    if placeholders:
        if status == "定稿":
            rep.err(f"Final record still has {len(placeholders)} pending/unconfirmed placeholders", code="PLACEHOLDER_PENDING")
        else:
            rep.warn(f"{len(placeholders)} placeholders remain: {'; '.join(placeholders[:5])}", code="PLACEHOLDER_PENDING")

    # Raw-data traceability: record file name or storage location.
    if not re.search(
        r"原始(?:文件|数据|图)|数据储存|存储位置|存放于|[A-Za-z]:\\|\.(?:tif|tiff|fcs|xlsx|csv|czi|lsm|jpg|png|nd2|lif|wsp|bmp|gel|scn|raw)",
        text,
        re.IGNORECASE,
    ):
        rep.warn("Raw-data file name or storage location is missing; results are not traceable", code="RAW_DATA_MISSING")

    # Vague amount words
    vague_words = [w for w in ("适量", "少许", "一些", "适当", "若干", "酌情", "必要时") if w in body]
    if vague_words:
        rep.warn("Vague amount words: " + ", ".join(vague_words) + "; replace with concrete values", code="VAGUE_AMOUNT")

    # Profile-specific required items
    for item in prof.get("repro", []):
        pattern = item.get("pattern", "")
        if not pattern:
            continue
        try:
            if not re.search(pattern, text, re.IGNORECASE):
                rep.warn(f"Profile-required item missing: {item.get('label', pattern)}", code="PROFILE_ITEM_MISSING")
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
            rep.warn(f"Unit is non-standard; use {good}", code="UNIT_NONSTANDARD")
    if "℃" in text and "°C" in text:
        rep.warn("Mixed temperature symbols (℃ and °C); use one convention", code="TEMPERATURE_SYMBOLS")

    # Backfilled record
    if (status == "补记" or "补记" in title) and not re.search(r"补记原因", text):
        rep.warn("Backfilled record does not state the backfill reason", code="BACKFILL_REASON_MISSING")

    if strict:
        rep.strict()
    return rep


def report_json(path, rid, rep):
    """Serialize one record report using the stable 1.x field names."""
    return {
        "path": str(path),
        "record_id": rid,
        "passed": not rep.error_issues,
        "summary": {"errors": len(rep.error_issues), "warnings": len(rep.warning_issues),
                    "suggestions": len(rep.info_issues)},
        "errors": [issue.to_dict() for issue in rep.error_issues],
        "warnings": [issue.to_dict() for issue in rep.warning_issues],
        "suggestions": [str(issue) for issue in rep.info_issues],
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Validate a lab-format experiment record")
    parser.add_argument("files", nargs="+", help="One or more .md record files")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    parser.add_argument("--json", action="store_true", help="Emit a JSON report for automation")
    args = parser.parse_args(argv)

    profiles = load_profiles()
    total_errors = 0
    results, seen = [], {}
    for item in args.files:
        path = Path(item).expanduser()
        try:
            rep = check_file(path, profiles, args.strict)
            fm = parse_frontmatter(path.read_text(encoding="utf-8"))[0] if path.is_file() else {}
        except (OSError, ValueError) as exc:
            rep, fm = Report(), {}
            rep.err(f"RECORD_READ_ERROR: {exc}")
        rid = fm.get("record_id", "")
        if rid and rid in seen:
            rep.err(f"DUPLICATE_ID: {rid} also appears in {seen[rid]}")
        if rid:
            seen[rid] = str(path)
        total_errors += len(rep.errors)
        if args.json:
            results.append(report_json(path, rid, rep))
            continue
        print(f"\nValidate: {path}")
        if not rep.errors and not rep.warnings:
            print("  All checks passed")
        for level, messages in [("Error", rep.errors), ("Warning", rep.warnings), ("Suggestion", rep.infos)]:
            for msg in messages:
                print(f"  [{level}] {msg}")
        print(f"  Result: {'failed' if rep.errors else 'passed'} ({len(rep.errors)} errors, {len(rep.warnings)} warnings)")
    if args.json:
        summary = {
            "records": len(results),
            "errors": sum(len(item["errors"]) for item in results),
            "warnings": sum(len(item["warnings"]) for item in results),
            "suggestions": sum(len(item["suggestions"]) for item in results),
        }
        print(json.dumps({"schema_version": "1.0", "passed": not total_errors,
                          "summary": summary, "records": results}, ensure_ascii=False))
    sys.exit(1 if total_errors else 0)


if __name__ == "__main__":
    main()
