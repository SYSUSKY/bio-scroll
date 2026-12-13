#!/usr/bin/env python3
"""Word style, page, and field helpers for the BioScroll exporter."""
from __future__ import annotations

from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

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
