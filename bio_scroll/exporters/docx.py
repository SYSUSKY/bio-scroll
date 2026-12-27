#!/usr/bin/env python3
"""Render a Markdown record into an A4 lab-format Word document.

Usage:
    python build_docx.py record.md -o record.docx
    python build_docx.py --compile a.md b.md -o book.docx --project "<project>"
    python build_docx.py record.md -o record.docx --template "<optional institutional Word template>"
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from bio_scroll.core.export_guard import check_exportable
from bio_scroll.core.frontmatter import parse_frontmatter
from bio_scroll.core.outputs import check_outputs, new_output
from bio_scroll.core.paths import SKILL_DIR
from bio_scroll.exporters.docx_style import *

try:
    from docx import Document
    from docx.enum.section import WD_SECTION
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor
except ImportError:
    print("python-docx is required; run: python -m pip install -r requirements.txt")
    sys.exit(2)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DEFAULT_CONFIG = SKILL_DIR / "assets" / "institution" / "config.json"
PLACEHOLDER_COLOR = RGBColor(0xC0, 0x00, 0x00)
DEFAULTS = {
    "institution": "",
    "org_line": "",
    "font_body": "宋体",
    "font_heading": "宋体",
    "size_body": 12,
    "size_title": 16,
    "line_spacing": 1.5,
    "margin_cm": {"top": 2.54, "bottom": 2.54, "left": 3.17, "right": 3.17},
    "show_header": False,
    "show_page_number": False,
    "footer_text": "",
    "extra_fields": {},
    "cell_mapping": {},
}
TOKEN_RE = re.compile(r"(~~[^\n]+?~~|\*\*.+?\*\*|\*[^*\n]+?\*|【[^】]*】|`[^`\n]+?`)")


def load_config(path: Path | None) -> dict:
    cfg = json.loads(json.dumps(DEFAULTS))
    if path and path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            print(f"Error: invalid JSON configuration: {path} ({exc})")
            sys.exit(2)
        for key, value in data.items():
            if isinstance(value, dict) and isinstance(cfg.get(key), dict):
                cfg[key].update(value)
            else:
                cfg[key] = value
    return cfg








def add_inline(paragraph, text: str, size: float, font: str, base_color=None) -> None:
    if not text:
        return
    for token in TOKEN_RE.split(text):
        if not token:
            continue
        if token.startswith("~~") and token.endswith("~~") and len(token) > 4:
            run = paragraph.add_run(token[2:-2])
            style_run(run, font, size, color=base_color)
            run.font.strike = True
        elif token.startswith("**") and token.endswith("**") and len(token) > 4:
            run = paragraph.add_run(token[2:-2])
            style_run(run, font, size, bold=True, color=base_color)
        elif token.startswith("`") and token.endswith("`") and len(token) > 2:
            run = paragraph.add_run(token[1:-1])
            style_run(run, font, size, color=base_color)
        elif token.startswith("*") and token.endswith("*") and len(token) > 2:
            run = paragraph.add_run(token[1:-1])
            style_run(run, font, size, italic=True, color=base_color)
        elif token.startswith("【") and token.endswith("】"):
            inner = token[1:-1]
            is_placeholder = inner.startswith(("待补", "待确认", "待辨认"))
            run = paragraph.add_run(token)
            style_run(run, font, size, bold=is_placeholder,
                      color=PLACEHOLDER_COLOR if is_placeholder else base_color)
        else:
            run = paragraph.add_run(token)
            style_run(run, font, size, color=base_color)














def split_table_rows(lines: list[str]):
    rows = []
    for ln in lines:
        s = ln.strip()
        s = s.removeprefix("|")
        s = s.removesuffix("|")
        rows.append([c.strip() for c in s.split("|")])
    if len(rows) < 2:
        return None
    sep = [c.replace(":", "").replace("-", "").strip() for c in rows[1]]
    if any(sep):
        return None
    return rows[0], rows[2:]


def parse_blocks(text: str) -> list[tuple]:
    blocks: list[tuple] = []
    pending: list[str] = []
    lines = text.split("\n")
    i = 0

    def flush() -> None:
        nonlocal pending
        for line in pending:
            if line.strip():
                blocks.append(("p", line.strip()))
        pending = []

    while i < len(lines):
        s = lines[i].strip()
        if not s:
            flush()
            i += 1
            continue
        if s.startswith("|"):
            flush()
            table_lines = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_lines.append(lines[i].strip())
                i += 1
            parsed = split_table_rows(table_lines)
            if parsed:
                blocks.append(("table", parsed[0], parsed[1]))
            continue
        if re.match(r"^#{3,}\s", s):
            flush()
            blocks.append(("h3", s.lstrip("#").strip()))
            i += 1
            continue
        if re.match(r"^[-*]\s+", s):
            flush()
            items = []
            while i < len(lines) and re.match(r"^[-*]\s+", lines[i].strip()):
                items.append(re.sub(r"^[-*]\s+", "", lines[i].strip()))
                i += 1
            blocks.append(("ul", items))
            continue
        if re.match(r"^\d+\s*[.、．]", s):
            flush()
            items = []
            while i < len(lines) and re.match(r"^\d+\s*[.、．]", lines[i].strip()):
                items.append(lines[i].strip())
                i += 1
            blocks.append(("ol", items))
            continue
        if s.startswith(">"):
            flush()
            blocks.append(("quote", s.lstrip(">").strip()))
            i += 1
            continue
        pending.append(s)
        i += 1
    flush()
    return blocks


def parse_record(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    fm, body = parse_frontmatter(text)
    title_match = re.search(r"^#\s+(.+)$", body, flags=re.MULTILINE)
    title = title_match.group(1).strip() if title_match else path.stem
    parts = re.split(r"^##\s+(.+?)\s*$", body, flags=re.MULTILINE)
    preamble = re.sub(r"^#\s+.+$", "", parts[0], count=1, flags=re.MULTILINE)
    sections = []
    for i in range(1, len(parts), 2):
        sections.append({
            "heading": parts[i].strip(),
            "blocks": parse_blocks(parts[i + 1] if i + 1 < len(parts) else ""),
        })
    return {
        "path": path,
        "fm": fm,
        "title": title,
        "preamble": parse_blocks(preamble),
        "sections": sections,
    }




















def add_table(doc, header: list[str], rows: list[list[str]], cfg: dict) -> None:
    ncols = max(len(header), 1)
    table = doc.add_table(rows=1, cols=ncols)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    set_table_width_pct(table)
    size = max(cfg["size_body"] - 1.5, 8)
    if ncols >= 12:
        size = 8
    elif ncols >= 8:
        size = 9

    header_row = table.rows[0]
    set_repeat_header(header_row)
    set_cant_split(header_row)
    for i in range(ncols):
        cell = header_row.cells[i]
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.0
        run = p.add_run(header[i] if i < len(header) else "")
        style_run(run, cfg["font_body"], size, bold=True)
        set_cell_shading(cell, "E7E6E6")

    for row_data in rows:
        row = table.add_row()
        set_cant_split(row)
        for i in range(ncols):
            cell = row.cells[i]
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.line_spacing = 1.0
            add_inline(p, row_data[i] if i < len(row_data) else "", size, cfg["font_body"])

    joined = " ".join(header)
    weights = None
    if ncols == 11 and "供应商/来源" in joined:
        weights = [0.9, 1.7, 1.3, 1.0, 1.2, 0.9, 0.8, 1.4, 0.9, 1.4, 1.2]
    elif header and header[0] == "点样孔":
        weights = [1.7] + [1.0] * (ncols - 1)
    if weights:
        table.autofit = False
        total = usable_width_cm(cfg)
        scale = total / sum(weights)
        for i, weight in enumerate(weights):
            table.columns[i].width = Cm(weight * scale)
        for row in table.rows:
            for i, weight in enumerate(weights):
                if i < len(row.cells):
                    row.cells[i].width = Cm(weight * scale)


def render_blocks(doc, blocks: list[tuple], cfg: dict) -> None:
    for block in blocks:
        kind = block[0]
        if kind == "p":
            p = doc.add_paragraph()
            add_inline(p, block[1], cfg["size_body"], cfg["font_body"])
        elif kind == "ul":
            for item in block[1]:
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.74)
                p.paragraph_format.first_line_indent = Cm(-0.37)
                run = p.add_run("• ")
                style_run(run, cfg["font_body"], cfg["size_body"])
                add_inline(p, item, cfg["size_body"], cfg["font_body"])
        elif kind == "ol":
            for item in block[1]:
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.74)
                p.paragraph_format.first_line_indent = Cm(-0.74)
                add_inline(p, item, cfg["size_body"], cfg["font_body"])
        elif kind == "quote":
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.74)
            add_inline(p, block[1], cfg["size_body"], cfg["font_body"],
                       base_color=RGBColor(0x59, 0x59, 0x59))
        elif kind == "h3":
            doc.add_heading(block[1], level=3)
        elif kind == "table":
            add_table(doc, block[1], block[2], cfg)


def display_title(rec: dict) -> str:
    title = rec["title"]
    date_str = rec["fm"].get("date", "")
    if date_str and not re.match(r"^\d{4}[.\-/]?\d{2}[.\-/]?\d{2}\s*[—–-]+", title):
        return f"{date_str.replace('-', '')}——{title}"
    return title


def render_info_line(doc, fm: dict, cfg: dict) -> None:
    parts = []
    if fm.get("recorder"):
        parts.append(f"实验人：{fm['recorder']}")
    if fm.get("date"):
        parts.append(f"记录时间：{fm['date']}")
    if fm.get("location"):
        parts.append(f"实验地点：{fm['location']}")
    if not parts:
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)
    run = p.add_run("    ".join(parts))
    style_run(run, cfg["font_body"], cfg["size_body"])


def _export_notice_text(export_status: dict) -> str:
    status = str(export_status.get("status", ""))
    issues = "；".join(str(item) for item in (export_status.get("issues") or []))
    text = f"【未核验副本】导出核验状态：{status}。"
    if issues:
        text += f"问题：{issues}。"
    return text + "本文件不是已核验的定稿副本，仅供审阅。"


def _announce_export_status(export_status: dict) -> None:
    status = str(export_status.get("status", ""))
    if status in {"unverified_copy", "legacy_unverified"}:
        issues = "; ".join(str(item) for item in (export_status.get("issues") or []))
        print(f"Export verification: {status} ({issues})", file=sys.stderr)


def _add_export_notice(doc, cfg: dict, export_status: dict) -> None:
    status = str(export_status.get("status", ""))
    if status not in {"unverified_copy", "legacy_unverified"}:
        return
    p = doc.add_paragraph()
    run = p.add_run(_export_notice_text(export_status))
    style_run(run, cfg["font_body"], cfg["size_body"])
    run.bold = True


def render_record(doc, rec: dict, cfg: dict, page_break_before: bool = False,
                  export_status: dict | None = None) -> None:
    if page_break_before:
        doc.add_page_break()
    doc.add_heading(display_title(rec), level=1)
    if export_status is not None:
        _add_export_notice(doc, cfg, export_status)
    has_info_line = any(
        block[0] == "p" and "实验人：" in block[1] for block in rec["preamble"]
    )
    if not has_info_line:
        render_info_line(doc, rec["fm"], cfg)
    render_blocks(doc, rec["preamble"], cfg)
    for sec in rec["sections"]:
        doc.add_heading(sec["heading"], level=2)
        render_blocks(doc, sec["blocks"], cfg)


def render_cover(doc, recs: list[dict], cfg: dict, project: str, recorder: str, notebook: str) -> None:
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(30)
    run = p.add_run("实 验 记 录 本")
    style_run(run, cfg["font_heading"], 28, bold=True)

    dates = sorted(r["fm"].get("date", "") for r in recs if r["fm"].get("date"))
    date_range = f"{dates[0]} 至 {dates[-1]}" if dates else ""
    lines = [("课题/项目", project), ("实验人", recorder), ("起止日期", date_range)]
    if notebook:
        lines.append(("记录本编号", notebook))
    lines.append(("记录条数", f"{len(recs)} 条"))
    for label, value in lines:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(8)
        run = p.add_run(f"{label}：")
        style_run(run, cfg["font_body"], 14)
        run = p.add_run(value or "　")
        style_run(run, cfg["font_body"], 14)

    for _ in range(6):
        doc.add_paragraph()
    if cfg.get("org_line"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(cfg["org_line"])
        style_run(run, cfg["font_body"], 12)


def add_toc(doc, cfg: dict) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(14)
    run = p.add_run("目  录")
    style_run(run, cfg["font_heading"], 16, bold=True)
    p2 = doc.add_paragraph()
    add_field(p2, r'TOC \o "1-1" \h \z \u', "（在 Word 中右键此处，选择“更新域”生成目录）",
              font=cfg["font_body"], size=10.5)


def enable_update_fields(doc) -> None:
    settings = doc.settings.element
    if settings.find(qn("w:updateFields")) is None:
        el = OxmlElement("w:updateFields")
        el.set(qn("w:val"), "true")
        settings.append(el)


def blocks_to_text(blocks: list[tuple]) -> str:
    lines: list[str] = []
    for block in blocks:
        kind = block[0]
        if kind == "p":
            lines.append(block[1])
        elif kind == "ul":
            lines.extend(f"• {item}" for item in block[1])
        elif kind == "ol":
            lines.extend(block[1])
        elif kind == "quote" or kind == "h3":
            lines.append(block[1])
        elif kind == "table":
            lines.append(" | ".join(block[1]))
            for row in block[2]:
                if any(c.strip() for c in row):
                    lines.append(" | ".join(row))
    return "\n".join(lines).strip()


def build_mapping(rec: dict) -> dict[str, str]:
    mapping = dict(rec["fm"])
    mapping["实验名称"] = rec["title"]
    mapping["记录编号"] = rec["fm"].get("record_id", "")
    mapping["实验日期"] = rec["fm"].get("date", "")
    mapping["实验人"] = rec["fm"].get("recorder", "")
    mapping["标题"] = display_title(rec)
    for sec in rec["sections"]:
        text = blocks_to_text(sec["blocks"])
        mapping[sec["heading"]] = text
        name = re.sub(r"^[一二三四五六七八九十]+\s*[、.．]\s*", "", sec["heading"]).strip()
        mapping[name] = text
        for block in sec["blocks"]:
            if block[0] != "table":
                continue
            rows = [block[1]] + list(block[2])
            for row in rows:
                if len(row) >= 2 and row[0].strip() and row[1].strip():
                    mapping.setdefault(row[0].strip(), row[1].strip())
    return mapping


def set_run_text(run, text: str) -> None:
    for child in list(run._r):
        if child.tag in (qn("w:t"), qn("w:br"), qn("w:tab")):
            run._r.remove(child)
    parts = text.split("\n")
    for idx, part in enumerate(parts):
        if idx:
            run.add_break()
        run.add_text(part)


def replace_in_paragraph(paragraph, mapping: dict[str, str]) -> bool:
    full = "".join(run.text for run in paragraph.runs)
    if "{{" not in full:
        return False
    new_text = full
    for key, value in mapping.items():
        token = "{{" + key + "}}"
        if token in new_text:
            new_text = new_text.replace(token, value)
    if new_text == full:
        return False
    if not paragraph.runs:
        paragraph.add_run(new_text)
        return True
    first = paragraph.runs[0]
    for run in paragraph.runs[1:]:
        run._r.getparent().remove(run._r)
    if "~~" in new_text:
        from copy import deepcopy
        chunks = re.split(r"(~~[^\n]+?~~)", new_text)
        for i, chunk in enumerate(chunks):
            run = first if not i else paragraph.add_run()
            if i and first._r.rPr is not None:
                run._r.insert(0, deepcopy(first._r.rPr))
            set_run_text(run, chunk[2:-2] if i % 2 else chunk)
            if i % 2:
                run.font.strike = True
    else:
        set_run_text(first, new_text)
    return True


def lookup_value(mapping: dict[str, str], label: str) -> str:
    if label in mapping:
        return mapping[label]

    def norm(text: str) -> str:
        return re.sub(r"[\s（）()：:/／、,，.\-—]", "", text).lower()

    target = norm(label)
    if not target:
        return ""
    for key, value in mapping.items():
        candidate = norm(key)
        if candidate and (candidate in target or target in candidate):
            return value
    return ""


def fill_template(template: Path, out_path: Path, rec: dict, cfg: dict,
                  export_status: dict | None = None) -> None:
    doc = Document(template)
    if export_status is not None and export_status.get("status") in {"unverified_copy", "legacy_unverified"}:
        if doc.paragraphs:
            notice_paragraph = doc.paragraphs[0].insert_paragraph_before()
        else:
            notice_paragraph = doc.add_paragraph()
        notice_run = notice_paragraph.add_run(_export_notice_text(export_status))
        style_run(notice_run, cfg["font_body"], cfg["size_body"])
        notice_run.bold = True
    mapping = {k: v for k, v in build_mapping(rec).items() if v}
    for paragraph in doc.paragraphs:
        replace_in_paragraph(paragraph, mapping)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    replace_in_paragraph(paragraph, mapping)
    for section in doc.sections:
        for part in (section.header, section.footer):
            for paragraph in part.paragraphs:
                replace_in_paragraph(paragraph, mapping)

    cell_mapping = cfg.get("cell_mapping") or {}
    entries = cell_mapping.get(template.name) or cell_mapping
    filled, missing = 0, []
    for key, pos in entries.items():
        if not isinstance(pos, dict) or "table" not in pos:
            continue
        value = lookup_value(mapping, key)
        if not value:
            missing.append(key)
            continue
        try:
            table = doc.tables[int(pos["table"])]
            cell = table.rows[int(pos["row"])].cells[int(pos["col"])]
        except (KeyError, IndexError, ValueError, TypeError):
            print(f"Warning: cell_mapping position unavailable, skipped: {key}")
            continue
        cell.text = ""
        add_inline(cell.paragraphs[0], value, cfg["size_body"], cfg["font_body"])
        filled += 1
    force_document_fonts(doc, cfg)
    with new_output(out_path, binary=True) as stream:
        doc.save(stream)
    if filled or missing:
        print(f"Table cells filled: {filled}")
    if missing:
        print("Cells pending: " + "；".join(missing))


def clean_core_metadata(doc) -> None:
    """Remove default generator comments and blank last-modified-by metadata."""
    core = doc.core_properties._element
    dc_ns = "http://purl.org/dc/elements/1.1/"
    for tag in (f"{{{dc_ns}}}description", f"{{{dc_ns}}}comments"):
        for node in core.findall(tag):
            core.remove(node)
    doc.core_properties.last_modified_by = ""


def build_single(path: Path, out_path: Path, cfg: dict, template: Path | None,
                 *, allow_unverified: bool = False) -> None:
    export_status = check_exportable(path, allow_unverified=allow_unverified)
    _announce_export_status(export_status)
    rec = parse_record(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if template:
        fill_template(template, out_path, rec, cfg, export_status=export_status)
        print(f"Generated (institutional template): {out_path}")
        return

    doc = Document()
    setup_styles(doc, cfg)
    section = doc.sections[0]
    setup_page(section, cfg)
    build_header(section, cfg, rec["fm"])
    build_footer(section, cfg)
    set_page_start(section, 1)
    render_record(doc, rec, cfg, export_status=export_status)
    enable_update_fields(doc)
    doc.core_properties.title = display_title(rec)
    doc.core_properties.author = rec["fm"].get("recorder", "")
    clean_core_metadata(doc)
    with new_output(out_path, binary=True) as stream:
        doc.save(stream)
    print(f"Generated: {out_path}")


def build_compile(paths: list[Path], out_path: Path, cfg: dict,
                  project: str, recorder: str, notebook: str,
                  *, allow_unverified: bool = False) -> None:
    export_statuses = []
    for path in paths:
        status = check_exportable(path, allow_unverified=allow_unverified)
        _announce_export_status(status)
        export_statuses.append(status)
    paired = list(zip([parse_record(p) for p in paths], export_statuses))
    paired.sort(key=lambda item: (item[0]["fm"].get("date", ""), item[0]["fm"].get("record_id", "")))
    recs = [rec for rec, _ in paired]
    out_path.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()
    setup_styles(doc, cfg)
    cover_section = doc.sections[0]
    setup_page(cover_section, cfg)
    render_cover(doc, recs, cfg, project, recorder, notebook)

    body_section = doc.add_section(WD_SECTION.NEW_PAGE)
    setup_page(body_section, cfg)
    build_header(body_section, cfg, {"project": project, "notebook": notebook})
    build_footer(body_section, cfg, force=True)
    set_page_start(body_section, 1)

    add_toc(doc, cfg)
    for rec, status in paired:
        render_record(doc, rec, cfg, page_break_before=True, export_status=status)

    enable_update_fields(doc)
    doc.core_properties.title = f"{project or 'Experiment'} notebook"
    doc.core_properties.author = recorder
    clean_core_metadata(doc)
    with new_output(out_path, binary=True) as stream:
        doc.save(stream)
    print(f"Generated notebook: {out_path} ({len(recs)} records)")


LAYOUT_REF = "references/record/docx-layout-checklist.md"


def print_layout_report(out_path: Path) -> None:
    """Print a short post-export checklist so callers can finish Word layout."""
    try:
        doc = Document(out_path)
    except Exception as exc:  # pragma: no cover - defensive
        print(f"Layout check skipped: could not reopen {out_path} ({exc})")
        return
    counts = sorted({len(table.columns) for table in doc.tables})
    wide = [n for n in counts if n >= 8]
    medium = [n for n in counts if 6 <= n < 8]

    print("\n[BioScroll] Word 导出后版面检查：")
    if wide:
        cols = "、".join(str(n) for n in wide)
        print(f"- 宽表：检测到 {cols} 列表格。点样表用 MK/M1–M3/V1–V3/G1–G3 缩写并加图例；资源表可拆成抗体、试剂、仪器三张，避免货号/批号断行。")
    if medium:
        cols = "、".join(str(n) for n in medium)
        print(f"- 6–7 列表格：检测到 {cols} 列。脚本没有内置列宽预设；重点检查公司名、货号、批号是否从中间断行，必要时在 Word 中调宽或降到 9.5–10 pt。")
    print("- 分页：检查表格是否跨页、标题是否孤行；必要时在大表前加分页。")
    print("- 图片：build_docx.py 只写文件名，不嵌入图片；需要时手动插入，模拟图必须标注“模拟示意图”。")
    print("- 复核：转 PDF 逐页检查宽表断行、跨页表头、空白页和页脚。")
    print(f"  细节与后处理示例：{LAYOUT_REF}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Convert Markdown records to lab-format Word")
    parser.add_argument("files", nargs="+", help="One or more .md record files")
    parser.add_argument("-o", "--output", required=True, help="Output .docx path")
    parser.add_argument("--compile", action="store_true", help="Compile records into a notebook with cover and TOC")
    parser.add_argument("--template", help="Institutional Word template with {{field}} placeholders or cell_mapping")
    parser.add_argument("--no-template", action="store_true", help="Ignore the configured institutional template")
    parser.add_argument("--config", help="Institutional configuration; defaults to assets/institution/config.json")
    parser.add_argument("--project", default="", help="Compiled cover: project name")
    parser.add_argument("--recorder", default="", help="Compiled cover: recorder")
    parser.add_argument("--notebook", default="", help="Compiled cover: notebook ID")
    parser.add_argument(
        "--allow-unverified",
        action="store_true",
        help="Export finalized copies even when their marker or manifest does not verify",
    )
    args = parser.parse_args(argv)

    files = [Path(f).expanduser() for f in args.files]
    missing = [str(f) for f in files if not f.exists()]
    if missing:
        print(f"Error: files not found: {'、'.join(missing)}")
        sys.exit(2)

    config_path = Path(args.config).expanduser() if args.config else DEFAULT_CONFIG
    cfg = load_config(config_path if config_path.exists() else None)

    template: Path | None = None
    if not args.no_template:
        if args.template:
            template = Path(args.template).expanduser()
        elif cfg.get("template_docx"):
            candidate = (config_path.parent / cfg["template_docx"]) if config_path.exists() else None
            if candidate and candidate.exists():
                template = candidate
        if template and not template.exists():
            print(f"Error: institutional template not found: {template}")
            sys.exit(2)

    out_path = Path(args.output).expanduser()
    check_outputs([out_path], set(files) | ({template} if template else set()))

    if args.compile:
        if template:
            print("Warning: compile mode does not use a fixed table template; the built-in layout is used")
        project = args.project or (parse_record(files[0])["fm"].get("project", "") if files else "")
        recorder = args.recorder or (parse_record(files[0])["fm"].get("recorder", "") if files else "")
        notebook = args.notebook or (cfg.get("extra_fields") or {}).get("记录本编号", "")
        build_compile(
            files, out_path, cfg, project, recorder, notebook,
            allow_unverified=args.allow_unverified,
        )
    else:
        if len(files) > 1:
            print("Error: non-compile mode accepts one file; use --compile for multiple records")
            sys.exit(2)
        build_single(files[0], out_path, cfg, template, allow_unverified=args.allow_unverified)

    print("Note: TOC and page fields may require F9 on first open; automatic field update is enabled in document settings.")
    print_layout_report(out_path)


if __name__ == "__main__":
    main()
