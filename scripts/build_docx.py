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
import shutil
import sys
from pathlib import Path

from record_io import parse_frontmatter

try:
    from docx import Document
    from docx.enum.section import WD_SECTION
    from docx.enum.style import WD_STYLE_TYPE
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor
except ImportError:
    print("python-docx is required; run: python -m pip install -r requirements.txt")
    sys.exit(2)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SKILL_DIR = Path(__file__).resolve().parent.parent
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


THEME_FONT_ATTRS = ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme")


def set_explicit_fonts(rpr, east_asia: str, latin: str = "Times New Roman") -> None:
    """Pin Latin and East Asian fonts and drop theme references.

    Word gives ``w:asciiTheme`` / ``w:eastAsiaTheme`` precedence over explicit
    ``w:ascii`` / ``w:eastAsia`` values. Removing the theme attributes is what
    makes 宋体 + Times New Roman actually stick in headings and TOC styles.
    """
    rfonts = rpr.get_or_add_rFonts()
    for attr in THEME_FONT_ATTRS:
        rfonts.attrib.pop(qn(f"w:{attr}"), None)
    rfonts.set(qn("w:ascii"), latin)
    rfonts.set(qn("w:hAnsi"), latin)
    rfonts.set(qn("w:cs"), latin)
    rfonts.set(qn("w:eastAsia"), east_asia)


def style_run(run, font=None, size=None, bold=None, italic=None, color=None) -> None:
    if font:
        set_explicit_fonts(run._element.get_or_add_rPr(), font)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if color is not None:
        run.font.color.rgb = color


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


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_repeat_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def set_cant_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:cantSplit"))


def set_table_width_pct(table, pct: int = 5000) -> None:
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:type"), "pct")
    tbl_w.set(qn("w:w"), str(pct))


def add_field(paragraph, instr: str, placeholder: str = "1", font: str = "宋体", size: float = 9) -> None:
    run = paragraph.add_run()
    style_run(run, font, size)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr_el = OxmlElement("w:instrText")
    instr_el.set(qn("xml:space"), "preserve")
    instr_el.text = f" {instr} "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text_el = OxmlElement("w:t")
    text_el.text = placeholder
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for el in (begin, instr_el, separate, text_el, end):
        run._r.append(el)


def add_bottom_border(paragraph) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "808080")
    p_bdr.append(bottom)
    p_pr.append(p_bdr)


def split_table_rows(lines: list[str]):
    rows = []
    for ln in lines:
        s = ln.strip()
        s = s[1:] if s.startswith("|") else s
        s = s[:-1] if s.endswith("|") else s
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
    title_match = re.search(r"^#\s+(.+)$", body, flags=re.M)
    title = title_match.group(1).strip() if title_match else path.stem
    parts = re.split(r"^##\s+(.+?)\s*$", body, flags=re.M)
    preamble = re.sub(r"^#\s+.+$", "", parts[0], count=1, flags=re.M)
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


def setup_page(section, cfg: dict) -> None:
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    m = cfg["margin_cm"]
    section.top_margin = Cm(m.get("top", 2.54))
    section.bottom_margin = Cm(m.get("bottom", 2.54))
    section.left_margin = Cm(m.get("left", 3.17))
    section.right_margin = Cm(m.get("right", 3.17))


def usable_width_cm(cfg: dict) -> float:
    m = cfg["margin_cm"]
    return 21 - m.get("left", 3.17) - m.get("right", 3.17)


def setup_styles(doc, cfg: dict) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(cfg["size_body"])
    rpr = normal.element.get_or_add_rPr()
    set_explicit_fonts(rpr, cfg["font_body"])
    pf = normal.paragraph_format
    pf.line_spacing = float(cfg["line_spacing"])
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)

    specs = [
        ("Heading 1", cfg["size_title"], 0, 8, WD_ALIGN_PARAGRAPH.CENTER),
        ("Heading 2", cfg["size_body"], 6, 3, WD_ALIGN_PARAGRAPH.LEFT),
        ("Heading 3", cfg["size_body"], 6, 3, WD_ALIGN_PARAGRAPH.LEFT),
    ]
    for name, size, before, after, align in specs:
        st = doc.styles[name]
        st.font.name = "Times New Roman"
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = RGBColor(0, 0, 0)
        rpr = st.element.get_or_add_rPr()
        set_explicit_fonts(rpr, cfg["font_heading"])
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.alignment = align
        st.paragraph_format.keep_with_next = True

    # Word's built-in TOC / header / footer / title styles keep theme fonts
    # unless they are pinned explicitly as well.
    for style in doc.styles:
        if style.type != WD_STYLE_TYPE.PARAGRAPH:
            continue
        if style.name.startswith(("Heading ", "Title", "Subtitle")):
            style.font.name = "Times New Roman"
            set_explicit_fonts(style.element.get_or_add_rPr(), cfg["font_heading"])
    for name in ("TOC 1", "TOC 2", "TOC 3", "Header", "Footer"):
        try:
            st = doc.styles[name]
        except KeyError:
            continue
        st.font.name = "Times New Roman"
        set_explicit_fonts(st.element.get_or_add_rPr(), cfg["font_body"])

    # Document defaults are the last fallback for paragraphs without a style.
    default_rpr = doc.styles.element.find(qn("w:docDefaults"))
    if default_rpr is not None:
        default_rpr = default_rpr.find(qn("w:rPrDefault"))
    if default_rpr is not None:
        default_rpr = default_rpr.find(qn("w:rPr"))
    if default_rpr is not None:
        set_explicit_fonts(default_rpr, cfg["font_body"])


def force_paragraph_fonts(paragraph, font: str) -> None:
    """Pin fonts on a paragraph and every run inside it.

    Used for copied institutional templates, where runs may carry direct
    formatting or theme fonts that override the document styles.
    """
    ppr = paragraph._p.get_or_add_pPr()
    rpr = ppr.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr")
        ppr.append(rpr)
    set_explicit_fonts(rpr, font)
    for run in paragraph._p.iter(qn("w:r")):
        set_explicit_fonts(run.get_or_add_rPr(), font)


def force_container_fonts(container, cfg: dict) -> None:
    for paragraph in container.paragraphs:
        style_name = (paragraph.style.name if paragraph.style is not None else "") or ""
        font = cfg["font_heading"] if style_name.startswith(("Heading ", "Title", "Subtitle")) else cfg["font_body"]
        force_paragraph_fonts(paragraph, font)
    for table in container.tables:
        for row in table.rows:
            for cell in row.cells:
                force_container_fonts(cell, cfg)


def force_document_fonts(doc, cfg: dict) -> None:
    """Force Chinese and Latin fonts across a copied institutional template."""
    for style in doc.styles:
        style_name = style.name or ""
        font = cfg["font_heading"] if style_name.startswith(("Heading ", "Title", "Subtitle")) else cfg["font_body"]
        try:
            style.font.name = "Times New Roman"
        except (AttributeError, ValueError):
            pass
        try:
            set_explicit_fonts(style.element.get_or_add_rPr(), font)
        except (AttributeError, KeyError, ValueError):
            continue

    defaults = doc.styles.element.find(qn("w:docDefaults"))
    if defaults is not None:
        defaults = defaults.find(qn("w:rPrDefault"))
    if defaults is not None:
        defaults = defaults.find(qn("w:rPr"))
    if defaults is not None:
        set_explicit_fonts(defaults, cfg["font_body"])

    force_container_fonts(doc, cfg)
    for section in doc.sections:
        for part in (
            section.header, section.first_page_header, section.even_page_header,
            section.footer, section.first_page_footer, section.even_page_footer,
        ):
            force_container_fonts(part, cfg)


def build_header(section, cfg: dict, fm: dict) -> None:
    if not cfg.get("show_header"):
        return
    left_text = cfg.get("org_line") or fm.get("project", "")
    right_text = f"记录编号：{fm.get('record_id', '')}" if fm.get("record_id") else ""
    if fm.get("notebook"):
        right_text = f"记录本编号：{fm['notebook']}"
    if not left_text and not right_text:
        return
    header = section.header
    header.is_linked_to_previous = False
    p = header.paragraphs[0]
    p.text = ""
    p.paragraph_format.tab_stops.add_tab_stop(Cm(usable_width_cm(cfg)), WD_TAB_ALIGNMENT.RIGHT)
    if left_text:
        run = p.add_run(left_text)
        style_run(run, cfg["font_body"], 9)
    run = p.add_run("\t" + right_text)
    style_run(run, cfg["font_body"], 9)
    add_bottom_border(p)


def build_footer(section, cfg: dict, force: bool = False) -> None:
    if not (cfg.get("show_page_number") or force):
        return
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0]
    p.text = ""
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("第 ")
    style_run(run, cfg["font_body"], 9)
    add_field(p, "PAGE", font=cfg["font_body"], size=9)
    run = p.add_run(" 页")
    style_run(run, cfg["font_body"], 9)
    if cfg.get("footer_text"):
        run = p.add_run("    " + cfg["footer_text"])
        style_run(run, cfg["font_body"], 9)


def set_page_start(section, start: int = 1) -> None:
    sect_pr = section._sectPr
    pg_type = sect_pr.find(qn("w:pgNumType"))
    if pg_type is None:
        pg_type = OxmlElement("w:pgNumType")
        sect_pr.append(pg_type)
    pg_type.set(qn("w:start"), str(start))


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


def render_record(doc, rec: dict, cfg: dict, page_break_before: bool = False) -> None:
    if page_break_before:
        doc.add_page_break()
    doc.add_heading(display_title(rec), level=1)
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
        elif kind == "quote":
            lines.append(block[1])
        elif kind == "h3":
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


def fill_template(template: Path, out_path: Path, rec: dict, cfg: dict) -> None:
    shutil.copyfile(template, out_path)
    doc = Document(out_path)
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
    doc.save(out_path)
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


def build_single(path: Path, out_path: Path, cfg: dict, template: Path | None) -> None:
    rec = parse_record(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if template:
        fill_template(template, out_path, rec, cfg)
        print(f"Generated (institutional template): {out_path}")
        return

    doc = Document()
    setup_styles(doc, cfg)
    section = doc.sections[0]
    setup_page(section, cfg)
    build_header(section, cfg, rec["fm"])
    build_footer(section, cfg)
    set_page_start(section, 1)
    render_record(doc, rec, cfg)
    enable_update_fields(doc)
    doc.core_properties.title = display_title(rec)
    doc.core_properties.author = rec["fm"].get("recorder", "")
    clean_core_metadata(doc)
    doc.save(out_path)
    print(f"Generated: {out_path}")


def build_compile(paths: list[Path], out_path: Path, cfg: dict,
                  project: str, recorder: str, notebook: str) -> None:
    recs = [parse_record(p) for p in paths]
    recs.sort(key=lambda r: (r["fm"].get("date", ""), r["fm"].get("record_id", "")))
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
    for rec in recs:
        render_record(doc, rec, cfg, page_break_before=True)

    enable_update_fields(doc)
    doc.core_properties.title = f"{project or 'Experiment'} notebook"
    doc.core_properties.author = recorder
    clean_core_metadata(doc)
    doc.save(out_path)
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


def main() -> None:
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
    args = parser.parse_args()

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

    if args.compile:
        if template:
            print("Warning: compile mode does not use a fixed table template; the built-in layout is used")
        project = args.project or (parse_record(files[0])["fm"].get("project", "") if files else "")
        recorder = args.recorder or (parse_record(files[0])["fm"].get("recorder", "") if files else "")
        notebook = args.notebook or (cfg.get("extra_fields") or {}).get("记录本编号", "")
        build_compile(files, out_path, cfg, project, recorder, notebook)
    else:
        if len(files) > 1:
            print("Error: non-compile mode accepts one file; use --compile for multiple records")
            sys.exit(2)
        build_single(files[0], out_path, cfg, template)

    print("Note: TOC and page fields may require F9 on first open; automatic field update is enabled in document settings.")
    print_layout_report(out_path)


if __name__ == "__main__":
    main()
