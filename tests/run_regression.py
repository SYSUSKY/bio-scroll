#!/usr/bin/env python3
"""Minimal regression tests for bio-scroll.

Run:
    python tests/run_regression.py
"""
from __future__ import annotations

import csv
import io
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "scripts"))
PY = sys.executable

import validate_configs as vc
import update_skill as updater


def run(args: list[str], cwd: Path = SKILL_DIR) -> subprocess.CompletedProcess[str]:
    return subprocess.run([PY, *args], cwd=cwd, text=True, encoding="utf-8", capture_output=True)


def main() -> int:
    failures: list[str] = []

    # 1. A compliant record passes strict validation.
    good = "tests/fixtures/records/good-cell-culture.md"
    good_coip = "tests/fixtures/records/good-coip.md"
    good_mihc = "tests/fixtures/records/good-multiplex-ihc.md"
    good_myeloid = "tests/fixtures/records/good-myeloid.md"
    for record_path in (good, good_coip, good_mihc, good_myeloid):
        r = run(["scripts/check_record.py", record_path, "--strict"])
        print(r.stdout)
        if r.returncode != 0:
            failures.append(f"Compliant record failed strict validation: {record_path}")

    # 1b. Shipped example records pass strict validation.
    for example in ("references/examples/compliant-record.md", "references/examples/failed-control-record.md"):
        if not Path(example).exists():
            continue
        r = run(["scripts/check_record.py", example, "--strict"])
        print(r.stdout)
        if r.returncode != 0:
            failures.append(f"Example record failed strict validation: {example}")

    # 2. A record missing resource metadata is blocked in strict mode.
    missing = "tests/fixtures/records/missing-resource-wb.md"
    r = run(["scripts/check_record.py", missing, "--strict"])
    print(r.stdout)
    if r.returncode == 0:
        failures.append("Record missing resource metadata was not blocked")

    # 3. The test manifest passes existence, size, and hash verification.
    manifest = "tests/fixtures/records/data-manifest.json"
    r = run(["scripts/manifest.py", "verify", "--manifest", manifest])
    print(r.stdout)
    if r.returncode != 0:
        failures.append("Test manifest failed verification")

    # 3b. Manifest init refuses to overwrite an existing manifest without --force.
    with tempfile.TemporaryDirectory() as tmp:
        record = Path(tmp) / "record.md"
        record.write_text(
            "---\nrecord_id: LAB-20260101-01\nsample_ids: S-01\n---\n\n# 20260101——示例\n\n原始文件：`a.tif`。\n",
            encoding="utf-8",
        )
        manifest = Path(tmp) / "data-manifest.json"
        r = run(["scripts/manifest.py", "init", "--record", str(record), "--out", str(manifest)])
        if r.returncode != 0:
            failures.append("Manifest init failed on a new output path")
        r = run(["scripts/manifest.py", "init", "--record", str(record), "--out", str(manifest)])
        if r.returncode == 0:
            failures.append("Manifest init overwrote an existing manifest without --force")
        r = run(["scripts/manifest.py", "init", "--record", str(record), "--out", str(manifest), "--force"])
        if r.returncode != 0:
            failures.append("Manifest init did not overwrite with --force")

    # 4. Knowledge-base search works.
    r = run(["scripts/search_knowledge.py", "--list"])
    print(r.stdout)
    if r.returncode != 0:
        failures.append("Knowledge-base list search failed")

    # 5. Protocol catalog search and lifecycle status work.
    r = run(["scripts/search_protocols.py", "--keyword", "细胞", "--limit", "3"])
    print(r.stdout)
    if r.returncode != 0 or "Matched 0 sources" in r.stdout:
        failures.append("Protocol catalog default search returned nothing")
    r = run(["scripts/search_protocols.py", "--keyword", "细胞", "--status", "active", "--limit", "3"])
    print(r.stdout)
    if r.returncode != 0:
        failures.append("Protocol catalog search failed")

    # 6. Plan generation smoke test; verify design checklist is written.
    with tempfile.TemporaryDirectory() as tmp:
        r = run(["scripts/new_plan.py", "--type", "细胞培养", "--title", "示例计划", "--outdir", tmp])
        print(r.stdout)
        if r.returncode != 0:
            failures.append("Experiment plan generation failed")
        plan_path = next(Path(tmp).glob("plan-*.md"))
        plan_text = plan_path.read_text(encoding="utf-8")
        if "实验设计清单" not in plan_text or "统计设计" not in plan_text:
            failures.append("Plan missing design checklist content")
        if "决策记录" not in plan_text:
            failures.append("Plan missing decision-record section")

    # 7. Microscopy profile and anonymized examples load correctly.
    with tempfile.TemporaryDirectory() as tmp:
        r = run([
            "scripts/new_record.py",
            "--type", "荧光成像",
            "--title", "显微成像示例",
            "--recorder", "匿名记录人",
            "--date", "2026-12-12",
            "--outdir", tmp,
        ])
        print(r.stdout)
        if r.returncode != 0:
            failures.append("Microscopy record generation failed")
        record_path = next(Path(tmp).glob("*.md"), None)
        if record_path is None:
            failures.append("Microscopy record was not created")
        else:
            record_text = record_path.read_text(encoding="utf-8")
            if "成像与采集条件" not in record_text or "图像分析设置" not in record_text:
                failures.append("Microscopy record missing collection or analysis sections")

    # 7b. WB skeleton uses the two-row 1–15 layout and records result/loading-control images.
    with tempfile.TemporaryDirectory() as tmp:
        r = run([
            "scripts/new_record.py",
            "--type", "Western blot",
            "--title", "WB 示例",
            "--recorder", "匿名记录人",
            "--date", "2026-12-12",
            "--outdir", tmp,
        ])
        print(r.stdout)
        if r.returncode != 0:
            failures.append("WB record generation failed")
        wb_path = next(Path(tmp).glob("*.md"), None)
        if wb_path is None:
            failures.append("WB record was not created")
        else:
            wb_text = wb_path.read_text(encoding="utf-8")
            if "点样孔" not in wb_text or "样品名" not in wb_text:
                failures.append("WB record missing the 1–15 well layout table")
            if "白光/总蛋白对照图" not in wb_text:
                failures.append("WB record missing result/loading-control image prompt")
            if "条带命名" not in wb_text:
                failures.append("WB record missing band-naming prompt")

    # 7c. Original-template specialized tables are generated in the record skeleton.
    specialized_cases: dict[str, list[str]] = {
        "组织蛋白提取": ["组织蛋白提取记录表", "组织重量(mg)", "裂解液体积(µL)"],
        "ELISA": ["96 孔板排布", "抗体稀释配方表", "稀释比例"],
        "RNA提取与qPCR": ["RNA 质检表", "逆转录 Mix 表", "qPCR Mix 表", "板位/管号表"],
        "流式细胞术": ["抗体 Panel 表", "缓冲液配方表", "克隆号"],
        "免疫组化/免疫荧光": ["逐轮染色记录表", "苏木素染色时长"],
        "原代细胞分离": ["标本/分离回收表", "消化酶配方表"],
        "动物实验": ["纵向观察表", "存活/健康状况"],
        "电镜": ["样品与铜网记录表", "铜网/镍网编号"],
        "免疫共沉淀": ["缓冲液与抑制剂配方表", "转染质粒与试剂表", "IP 抗体与磁珠表", "洗涤与洗脱记录表"],
        "多重组化染色": ["标本来源与编号表", "染色标记（抗体 Panel）表", "试剂与缓冲液配制表", "逐轮染色记录表", "轮间脱色与洗脱表"],
        "髓系细胞培养": ["Donor 铺板表", "分组与刺激矩阵", "抑制剂稀释表", "排板顺序表", "多日形态观察表"],
        "B细胞培养": ["Donor/样本回收表", "分组与处理矩阵", "试剂稀释配方表"],
        "T细胞培养": ["Donor/样本回收表", "分组与处理矩阵", "试剂稀释配方表"],
    }
    with tempfile.TemporaryDirectory() as tmp:
        for profile_type, expected in specialized_cases.items():
            r = run([
                "scripts/new_record.py", "--type", profile_type,
                "--title", f"示例 {profile_type}", "--recorder", "匿名记录人",
                "--date", "2026-12-12", "--outdir", tmp,
            ])
            print(r.stdout)
            if r.returncode != 0:
                failures.append(f"Specialized-table record generation failed: {profile_type}")
                continue
            slug = profile_type.replace("/", "")
            record_path = next(Path(tmp).glob(f"*{slug}*.md"), None)
            if record_path is None:
                failures.append(f"Specialized-table record was not created: {profile_type}")
                continue
            record_text = record_path.read_text(encoding="utf-8")
            for needle in expected:
                if needle not in record_text:
                    failures.append(f"{profile_type} skeleton missing specialized table field: {needle}")
            if "类别" in record_text and "供应商/来源" in record_text and "货号/编号" in record_text:
                continue
            failures.append(f"{profile_type} skeleton missing the standard resource table")

    # 7d. Specialized tables must be filled before a record is finalized.
    with tempfile.TemporaryDirectory() as tmp:
        r = run([
            "scripts/new_record.py", "--type", "髓系细胞培养",
            "--title", "空表骨架", "--recorder", "匿名记录人",
            "--date", "2026-12-12", "--outdir", tmp,
        ])
        print(r.stdout)
        skeleton = next(Path(tmp).glob("*.md"), None)
        if skeleton is None:
            failures.append("Empty-table regression skeleton was not created")
        else:
            r = run(["scripts/check_record.py", str(skeleton)])
            print(r.stdout)
            if "no filled rows yet" not in r.stdout:
                failures.append("Draft skeleton with empty specialized tables did not warn")

    blank_source = (SKILL_DIR / "tests/fixtures/records/good-myeloid.md").read_text(encoding="utf-8")
    blank_lines = []
    for line in blank_source.splitlines():
        if line.startswith("| 2-DG |") or line.startswith("| 6-AN（DMSO 溶解） |"):
            cells = line.strip("|").split("|")
            blank_lines.append("|" + "|".join(" " for _ in cells) + "|")
        else:
            blank_lines.append(line)
    finalized = "\n".join(blank_lines).replace("status: 草稿", "status: 定稿")
    blank_record = SKILL_DIR / "tests/fixtures/records/_tmp-final-blank.md"
    blank_record.write_text(finalized, encoding="utf-8")
    try:
        r = run(["scripts/check_record.py", str(blank_record), "--strict"])
        print(r.stdout)
        if "no filled rows" not in r.stdout or r.returncode == 0:
            failures.append("Final record with an empty specialized table was not blocked")
    finally:
        blank_record.unlink()

    # 7e. Every declared specialized table reaches the Word export.
    profiles = json.loads((SKILL_DIR / "assets" / "record-profiles.json").read_text(encoding="utf-8"))
    from docx import Document

    with tempfile.TemporaryDirectory() as tmp:
        for profile_key, prof in profiles.items():
            specs = prof.get("tables") or []
            if not specs:
                continue
            outdir = Path(tmp) / profile_key.replace("/", "_")
            outdir.mkdir()
            r = run([
                "scripts/new_record.py", "--type", profile_key,
                "--title", f"出口检查 {profile_key}", "--recorder", "匿名记录人",
                "--date", "2026-12-12", "--outdir", str(outdir),
            ])
            record = next(outdir.glob("*.md"), None)
            docx_path = outdir / "export.docx"
            if r.returncode != 0 or record is None:
                failures.append(f"Word export skeleton generation failed: {profile_key}")
                continue
            r = run(["scripts/build_docx.py", str(record), "-o", str(docx_path)])
            if r.returncode != 0 or not docx_path.exists():
                failures.append(f"Word export failed: {profile_key}")
                continue
            document = Document(docx_path)
            headers = [[cell.text.strip() for cell in table.rows[0].cells] for table in document.tables]
            for spec in specs:
                expected = [str(column).strip() for column in spec["columns"]]
                if expected not in headers:
                    failures.append(f"Word export missing specialized table: {profile_key} / {spec['title']}")

    example_files = [
        "references/examples/compliant-record.md",
        "references/examples/failed-control-record.md",
        "references/examples/teaching-sop.md",
        "references/examples/before-after-wording.md",
    ]
    for relative in example_files:
        path = SKILL_DIR / relative
        if not path.exists():
            failures.append(f"Anonymized example missing: {relative}")

    # 8. Record metadata JSON/CSV export works.
    with tempfile.TemporaryDirectory() as tmp:
        record = SKILL_DIR / "tests/fixtures/records/good-cell-culture.md"
        manifest = SKILL_DIR / "tests/fixtures/records/data-manifest.json"
        json_out = Path(tmp) / "metadata.json"
        r = run(["scripts/export_metadata.py", "--record", str(record), "--manifest", str(manifest), "--out", str(json_out)])
        print(r.stdout)
        if r.returncode != 0 or not json_out.exists():
            failures.append("Record metadata JSON export failed")
        else:
            metadata = json.loads(json_out.read_text(encoding="utf-8"))
            schema = json.loads((SKILL_DIR / "assets" / "metadata-schema.json").read_text(encoding="utf-8"))
            if metadata.get("schema_version") != schema["schema_version"]:
                failures.append("Metadata export schema version does not match schema file")
            if metadata.get("metadata_type") != schema["metadata_type"]:
                failures.append("Metadata export type does not match schema file")
            if not set(schema["top_level_fields"]).issubset(metadata.keys()):
                failures.append("Metadata export is missing schema top-level fields")
            if not metadata["resources"] or not metadata["manifest"]["entries"]:
                failures.append("Metadata export missing resources or manifest entries")

        csv_prefix = Path(tmp) / "metadata"
        r = run(["scripts/export_metadata.py", "--record", str(record), "--manifest", str(manifest), "--format", "csv", "--out", str(csv_prefix)])
        print(r.stdout)
        if r.returncode != 0:
            failures.append("Record metadata CSV export failed")
        if not csv_prefix.with_suffix(".resources.csv").exists():
            failures.append("CSV resource table was not generated")

        coip_json = Path(tmp) / "coip-metadata.json"
        coip_record = SKILL_DIR / "tests/fixtures/records/good-coip.md"
        r = run(["scripts/export_metadata.py", "--record", str(coip_record), "--out", str(coip_json)])
        print(r.stdout)
        if r.returncode != 0 or not coip_json.exists():
            failures.append("Co-IP metadata JSON export failed")
        else:
            coip_metadata = json.loads(coip_json.read_text(encoding="utf-8"))
            coip_names = [item.get("name", "") for item in coip_metadata["resources"]]
            if len(coip_metadata["resources"]) != 4:
                failures.append("Co-IP metadata exported an unexpected number of resources")
            if any("Clone-FL01" in name and "/" in name for name in coip_names):
                failures.append("Co-IP specialized antibody/beads table was duplicated as a resource")

        myeloid_json = Path(tmp) / "myeloid-metadata.json"
        myeloid_record = SKILL_DIR / "tests/fixtures/records/good-myeloid.md"
        r = run(["scripts/export_metadata.py", "--record", str(myeloid_record), "--out", str(myeloid_json)])
        print(r.stdout)
        if r.returncode != 0 or not myeloid_json.exists():
            failures.append("Myeloid metadata JSON export failed")
        else:
            myeloid_metadata = json.loads(myeloid_json.read_text(encoding="utf-8"))
            tables = myeloid_metadata.get("specialized_tables") or []
            required = {"id", "title", "section", "columns", "rows"}
            if len(tables) != 5:
                failures.append("Myeloid metadata did not export all five specialized tables")
            for table in tables:
                if not required.issubset(table.keys()):
                    failures.append(f"Specialized table export missing fields: {table.get('id', '?')}")
            if not any(
                row.get("使用浓度", "").strip() for table in tables for row in table.get("rows", [])
            ):
                failures.append("Specialized table export lost recorded row values")

        tables_csv = Path(tmp) / "myeloid-tables.csv"
        r = run([
            "scripts/export_metadata.py", "--record", str(myeloid_record),
            "--format", "csv", "--section", "tables", "--out", str(tables_csv.with_suffix("")),
        ])
        print(r.stdout)
        if r.returncode != 0 or not tables_csv.exists():
            failures.append("Specialized table CSV export failed")
        else:
            with tables_csv.open(encoding="utf-8-sig", newline="") as fh:
                table_rows = list(csv.DictReader(fh))
            if not table_rows:
                failures.append("Specialized table CSV export produced no rows")
            elif not {"table_id", "row_index", "column", "value"}.issubset(table_rows[0].keys()):
                failures.append("Specialized table CSV is missing long-format fields")

    # 9. Bundled configurations load and satisfy the expected schema.
    r = run(["scripts/validate_configs.py"])
    print(r.stdout)
    if r.returncode != 0:
        failures.append("Bundled configuration validation failed")

    # 10. Word document generation produces a non-empty .docx from the fixture record.
    with tempfile.TemporaryDirectory() as tmp:
        docx_path = Path(tmp) / "record.docx"
        r = run(["scripts/build_docx.py", good, "-o", str(docx_path)])
        print(r.stdout)
        if "[BioScroll] Word 导出后版面检查" not in r.stdout:
            failures.append("Word export did not print the post-export layout checklist")
        if "references/record/docx-layout-checklist.md" not in r.stdout:
            failures.append("Word export layout checklist lacks the reference path")
        if not (SKILL_DIR / "references/record/docx-layout-checklist.md").exists():
            failures.append("Word layout checklist reference is missing")
        if r.returncode != 0 or not docx_path.exists() or docx_path.stat().st_size == 0:
            failures.append("Word document generation smoke test failed")
        else:
            from docx import Document
            from docx.oxml.ns import qn

            document = Document(docx_path)
            theme_attrs = ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme")
            for style_name in ("Normal", "Heading 1", "Heading 2", "Heading 3", "Header", "Footer"):
                style = document.styles[style_name]
                rfonts = style.element.rPr.rFonts if style.element.rPr is not None else None
                if rfonts is None:
                    failures.append(f"{style_name} style has no explicit rFonts")
                    continue
                if rfonts.get(qn("w:ascii")) != "Times New Roman" or rfonts.get(qn("w:eastAsia")) != "宋体":
                    failures.append(f"{style_name} style does not use 宋体 + Times New Roman")
                if any(rfonts.get(qn(f"w:{attr}")) for attr in theme_attrs):
                    failures.append(f"{style_name} style still carries theme font attributes")
            for paragraph in document.paragraphs:
                if paragraph.style.name.startswith(("Heading", "Title", "TOC")):
                    continue
                for body_run in paragraph.runs:
                    if not body_run.text.strip():
                        continue
                    rpr = body_run._element.rPr
                    rfonts = rpr.rFonts if rpr is not None else None
                    if rfonts is None or rfonts.get(qn("w:ascii")) != "Times New Roman" or rfonts.get(qn("w:eastAsia")) != "宋体":
                        failures.append(f"Body run lacks 宋体 + Times New Roman: {body_run.text[:20]!r}")
                        break

        # 10b. Institutional templates keep their layout but force the same fonts.
        from docx import Document
        from docx.oxml.ns import qn

        template_path = Path(tmp) / "institutional-template.docx"
        template_doc = Document()
        template_doc.add_heading("模板标题", level=1)
        template_p = template_doc.add_paragraph("模板正文 ")
        template_run = template_p.add_run("Mixed 123")
        template_run.font.name = "Arial"
        template_table = template_doc.add_table(rows=1, cols=2)
        template_table.cell(0, 0).text = "表头中文"
        template_table.cell(0, 1).text = "Value 123"
        template_doc.sections[0].header.paragraphs[0].text = "页眉 Header"
        template_doc.sections[0].footer.paragraphs[0].text = "页脚 Footer"
        template_doc.save(template_path)

        template_out = Path(tmp) / "template-record.docx"
        r = run([
            "scripts/build_docx.py", good, "-o", str(template_out),
            "--template", str(template_path),
        ])
        print(r.stdout)
        if r.returncode != 0 or not template_out.exists() or template_out.stat().st_size == 0:
            failures.append("Institutional template Word generation failed")
        else:
            document = Document(template_out)
            theme_attrs = ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme")
            template_bad: list[str] = []

            def check_template_paragraphs(paragraphs, where: str) -> None:
                for paragraph in paragraphs:
                    for body_run in paragraph.runs:
                        if not body_run.text.strip():
                            continue
                        rpr = body_run._element.rPr
                        rfonts = rpr.rFonts if rpr is not None else None
                        if (
                            rfonts is None
                            or rfonts.get(qn("w:ascii")) != "Times New Roman"
                            or rfonts.get(qn("w:eastAsia")) != "宋体"
                            or any(rfonts.get(qn(f"w:{attr}")) for attr in theme_attrs)
                        ):
                            template_bad.append(f"{where}: {body_run.text[:20]!r}")

            check_template_paragraphs(document.paragraphs, "body")
            for table in document.tables:
                for row in table.rows:
                    for cell in row.cells:
                        check_template_paragraphs(cell.paragraphs, "table")
            for section in document.sections:
                for part in (section.header, section.footer):
                    check_template_paragraphs(part.paragraphs, "header/footer")
            if template_bad:
                failures.append("Institutional template output did not force fonts: " + "; ".join(template_bad[:3]))

        coip_docx = Path(tmp) / "coip-record.docx"
        r = run(["scripts/build_docx.py", good_coip, "-o", str(coip_docx)])
        print(r.stdout)
        if r.returncode != 0 or not coip_docx.exists() or coip_docx.stat().st_size == 0:
            failures.append("Co-IP Word document generation failed")
        else:
            from docx import Document

            document = Document(coip_docx)
            table_headers = [[cell.text for cell in table.rows[0].cells] for table in document.tables]
            expected_headers = [
                ["组分/缓冲液", "储存液或配方", "工作浓度/比例", "用量/体积", "备注"],
                ["质粒/组分", "用量", "稀释液", "体积/条件", "备注"],
                ["类型", "名称/克隆号", "用量/体积", "孵育条件", "备注"],
                ["步骤", "缓冲液/试剂", "次数/体积", "离心/吸附条件", "备注"],
            ]
            if len(document.tables) != 6:
                failures.append("Co-IP Word document does not contain the expected six tables")
            for expected in expected_headers:
                if expected not in table_headers:
                    failures.append(f"Co-IP Word document missing specialized table: {expected}")

        mihc_docx = Path(tmp) / "mihc-record.docx"
        r = run(["scripts/build_docx.py", good_mihc, "-o", str(mihc_docx)])
        print(r.stdout)
        if r.returncode != 0 or not mihc_docx.exists() or mihc_docx.stat().st_size == 0:
            failures.append("Multiplex IHC Word document generation failed")
        else:
            from docx import Document

            document = Document(mihc_docx)
            table_headers = [[cell.text for cell in table.rows[0].cells] for table in document.tables]
            expected_headers = [
                ["癌种/组织类型", "病例编号", "蜡块/切片编号", "切片厚度(μm)", "备注"],
                ["轮次", "抗体", "公司", "货号", "稀释比例", "种属", "每张用量"],
                ["试剂/缓冲液", "储存液或配方", "工作浓度/比例", "本次用量", "备注"],
                ["轮次", "日期", "抗体(稀释比例、种属)", "修复或洗脱方式", "二抗 HRP", "显色系统及时间", "苏木素染色时长"],
                ["步骤", "试剂/条件", "时间", "温度", "判据/备注"],
            ]
            if len(document.tables) != 6:
                failures.append("Multiplex IHC Word document does not contain the expected six tables")
            for expected in expected_headers:
                if expected not in table_headers:
                    failures.append(f"Multiplex IHC Word document missing specialized table: {expected}")
            if not any(p.text.startswith("2026-12-") and p.style.name == "Heading 3" for p in document.paragraphs):
                failures.append("Multiplex IHC Word document lost per-day date headings")

        myeloid_docx = Path(tmp) / "myeloid-record.docx"
        r = run(["scripts/build_docx.py", good_myeloid, "-o", str(myeloid_docx)])
        print(r.stdout)
        if r.returncode != 0 or not myeloid_docx.exists() or myeloid_docx.stat().st_size == 0:
            failures.append("Myeloid culture Word document generation failed")
        else:
            from docx import Document

            document = Document(myeloid_docx)
            table_headers = [[cell.text for cell in table.rows[0].cells] for table in document.tables]
            expected_headers = [
                ["Donor", "细胞类型", "孔板", "孔数", "每孔密度", "培养体系"],
                ["组别", "Donor", "刺激/抑制剂", "工作浓度", "加入体积", "复孔"],
                ["抑制剂", "储存浓度", "使用浓度", "稀释比例", "500 μL 体系加入量", "处理时长"],
                ["行", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10"],
                ["日期/Day", "Donor", "组别", "密度/融合度", "形态", "备注/照片编号"],
            ]
            if len(document.tables) != 6:
                failures.append("Myeloid culture Word document does not contain the expected six tables")
            for expected in expected_headers:
                if expected not in table_headers:
                    failures.append(f"Myeloid culture Word document missing specialized table: {expected}")
            if not any(p.text.startswith("2026-12-") and p.style.name == "Heading 3" for p in document.paragraphs):
                failures.append("Myeloid culture Word document lost per-day date headings")

    # 11. Missing front-matter fields are rejected with a clear diagnostic.
    with tempfile.TemporaryDirectory() as tmp:
        invalid = Path(tmp) / "invalid-record.md"
        invalid.write_text(
            "---\nrecord_id: LAB-20261212-01\n---\n\n# 20261212——示例\n",
            encoding="utf-8",
        )
        r = run(["scripts/check_record.py", str(invalid)])
        print(r.stdout)
        if r.returncode == 0 or "recorder" not in r.stdout or "date" not in r.stdout:
            failures.append("Invalid record did not expose recorder/date diagnostics")

    # 12. Unknown protocol source IDs are rejected by plan generation.
    with tempfile.TemporaryDirectory() as tmp:
        r = run([
            "scripts/new_plan.py",
            "--type", "细胞培养",
            "--title", "invalid source",
            "--sources", "NOT-001",
            "--outdir", tmp,
        ])
        print(r.stdout)
        combined = r.stdout + r.stderr
        if r.returncode == 0 or "NOT-001" not in combined:
            failures.append("Plan generation accepted an unknown protocol source ID")

    # 13. Configuration validator catches malformed profile and checklist cases.
    validator_errors: list[str] = []
    vc.validate_profiles(
        {
            "default": {"sections": ["实验结果", "结果小结", "讨论思考"]},
            "missing-tail": {"sections": ["实验结果"]},
            "empty-sections": {"sections": []},
        },
        validator_errors,
    )
    vc.validate_design_checklist({"sections": [{"title": "Design", "items": [""]}]}, validator_errors)
    if not any("missing tail sections" in item for item in validator_errors):
        failures.append("Validator did not report missing required tail sections")
    if not any("non-empty sections list" in item for item in validator_errors):
        failures.append("Validator did not report an empty profile sections list")
    if not any("empty item" in item for item in validator_errors):
        failures.append("Validator did not report an empty design checklist item")

    # 13b. Profile validator rejects malformed specialized tables.
    table_errors: list[str] = []
    vc.validate_profiles(
        {
            "default": {"sections": ["实验结果", "结果小结", "讨论思考"]},
            "bad-table": {
                "sections": ["实验设计与安排", "实验结果", "结果小结", "讨论思考"],
                "tables": [
                    {"id": "missing-section", "section": "不存在章节", "title": "缺章节", "columns": ["A"], "rows": [[""]]},
                    {"id": "bad-columns", "section": "实验设计与安排", "title": "缺列", "columns": [], "rows": []},
                    {"id": "short-row", "section": "实验设计与安排", "title": "短行", "columns": ["A", "B"], "rows": [[""]]},
                ],
            },
        },
        table_errors,
    )
    for expected in ("references missing section", "needs non-empty columns", "must match 2 columns"):
        if not any(expected in item for item in table_errors):
            failures.append(f"Profile table validator did not report: {expected}")

    # 13c. SKILL.md frontmatter follows the generic Skill metadata schema.
    front_errors: list[str] = []
    vc.validate_skill_frontmatter(vc.SKILL_MD, front_errors)
    if front_errors:
        failures.append("Bundled SKILL.md frontmatter failed validation: " + "; ".join(front_errors))
    with tempfile.TemporaryDirectory() as tmp:
        invalid_skill = Path(tmp) / "SKILL.md"
        invalid_skill.write_text(
            "---\nname: test-skill\ndisplay_name: \"示例\"\ndescription: 测试描述\n---\n",
            encoding="utf-8",
        )
        invalid_errors: list[str] = []
        vc.validate_skill_frontmatter(invalid_skill, invalid_errors)
        if not any("Unexpected SKILL.md frontmatter key" in item and "display_name" in item for item in invalid_errors):
            failures.append("SKILL.md validator did not reject display_name")

    # 14. Catalog validator rejects duplicate, license-action, path, and reference errors.
    with tempfile.TemporaryDirectory() as tmp:
        catalog_path = Path(tmp) / "sources.csv"
        columns = [
            "id", "category", "title", "license", "github_action", "lifecycle_status",
            "next_review_date", "github_path", "redistribute", "superseded_by",
        ]
        rows = [
            {
                "id": "DUP-01", "category": "x", "title": "Duplicate", "license": "CC BY 4.0",
                "github_action": "include", "lifecycle_status": "active", "next_review_date": "",
                "github_path": "missing/file.md", "redistribute": "yes", "superseded_by": "",
            },
            {
                "id": "DUP-01", "category": "x", "title": "Duplicate", "license": "CC BY 4.0",
                "github_action": "include", "lifecycle_status": "active", "next_review_date": "",
                "github_path": "missing/file.md", "redistribute": "yes", "superseded_by": "",
            },
            {
                "id": "NO-REDIST", "category": "x", "title": "Not redistributable", "license": "CC BY 4.0",
                "github_action": "include", "lifecycle_status": "active", "next_review_date": "",
                "github_path": "", "redistribute": "no", "superseded_by": "",
            },
            {
                "id": "BAD-LICENSE", "category": "x", "title": "Bad include license", "license": "MIT",
                "github_action": "include", "lifecycle_status": "active", "next_review_date": "",
                "github_path": "", "redistribute": "yes", "superseded_by": "",
            },
            {
                "id": "LINK-LICENSE", "category": "x", "title": "Bad link license", "license": "MIT",
                "github_action": "link-only", "lifecycle_status": "active", "next_review_date": "",
                "github_path": "", "redistribute": "no", "superseded_by": "",
            },
            {
                "id": "BAD-ACTION", "category": "x", "title": "Unknown action", "license": "CC BY 4.0",
                "github_action": "mirror", "lifecycle_status": "active", "next_review_date": "",
                "github_path": "", "redistribute": "yes", "superseded_by": "",
            },
            {
                "id": "MISSING-SUP", "category": "x", "title": "Missing successor", "license": "Proprietary/free-access",
                "github_action": "link-only", "lifecycle_status": "active", "next_review_date": "",
                "github_path": "", "redistribute": "no", "superseded_by": "NOPE-99",
            },
        ]
        with catalog_path.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)
        catalog_errors: list[str] = []
        vc.validate_catalog(catalog_errors, catalog_path=catalog_path, base_dir=SKILL_DIR)
        required_messages = [
            "Duplicate catalog ID",
            "include source must be marked redistributable",
            "include source uses non-open license",
            "bundled file not found",
            "link-only source uses unexpected license",
            "unknown github_action",
            "superseded_by references missing ID",
        ]
        for expected in required_messages:
            if not any(expected in item for item in catalog_errors):
                failures.append(f"Catalog validator did not report: {expected}")

    # 15. Manifest initialization resolves relative paths against the record directory.
    with tempfile.TemporaryDirectory() as tmp:
        record_dir = Path(tmp) / "record"
        data_dir = Path(tmp) / "data"
        record_dir.mkdir()
        data_dir.mkdir()
        source_data = SKILL_DIR / "tests/fixtures/data/example-cell-culture.tif"
        local_data = data_dir / "example-cell-culture.tif"
        local_data.write_bytes(source_data.read_bytes())
        record = record_dir / "record.md"
        record.write_text(
            "---\nrecord_id: LAB-TEST-01\nsample_ids: S-01\n---\n\n# Test\n\nRaw file: ../data/example-cell-culture.tif\n",
            encoding="utf-8",
        )
        manifest_path = record_dir / "data-manifest.json"
        r = run(["scripts/manifest.py", "init", "--record", str(record), "--out", str(manifest_path)])
        print(r.stdout)
        if r.returncode != 0:
            failures.append("Relative manifest initialization failed")
        else:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            entries = manifest.get("entries", [])
            if len(entries) != 1 or entries[0].get("size_bytes") is None or not entries[0].get("sha256"):
                failures.append("Manifest relative path did not resolve and hash the local file")
            verify = run(["scripts/manifest.py", "verify", "--manifest", str(manifest_path)])
            print(verify.stdout)
            if verify.returncode != 0:
                failures.append("Relative manifest verification failed")

    # 16. Update helper compares semantic versions without relying on network access.
    if not updater.is_newer("0.8.2", "0.8.1"):
        failures.append("Update helper did not recognize a newer remote version")
    if updater.is_newer("0.8.1", "0.8.1"):
        failures.append("Update helper treated the same version as newer")
    if updater.is_newer("0.8.1", "0.8.2"):
        failures.append("Update helper treated an older remote version as newer")

    # 16a. A failed update check is reported as a failure, not as "up to date".
    local_version = updater.read_local_version(SKILL_DIR)
    original_remote_latest = updater.remote_latest_tag
    original_argv = sys.argv[:]
    updater.remote_latest_tag = lambda _repo: (_ for _ in ()).throw(RuntimeError("offline"))
    sys.argv = ["update_skill.py", "--check"]
    check_output = io.StringIO()
    try:
        with redirect_stdout(check_output):
            check_status = updater.main()
    finally:
        updater.remote_latest_tag = original_remote_latest
        sys.argv = original_argv
    output = check_output.getvalue()
    if check_status == 0:
        failures.append("Failed update check returned a success status")
    if "Update check could not be completed" not in output:
        failures.append("Failed update check did not explain the failure")
    if f"Current version: v{local_version}" not in output:
        failures.append("Failed update check did not report the current version")
    if "Already on the latest" in output:
        failures.append("Failed update check claimed the skill was up to date")

    # 16b. Update extraction rejects archive members that escape the target directory.
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "unsafe.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr("../escape.txt", "x")
        try:
            updater.extract_skill_root(archive, Path(tmp) / "out")
        except RuntimeError:
            pass
        else:
            failures.append("Update helper extracted an archive member outside the target directory")

    # 16c. Install excludes only root-level packaging files and keeps nested indexes.
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "release.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr("bio-scroll/SKILL.md", "---\nname: bio-scroll\n---\n")
            zf.writestr("bio-scroll/README.md", "root readme")
            zf.writestr("bio-scroll/CHANGELOG.md", "changelog")
            zf.writestr("bio-scroll/references/foundations/README.md", "nested index")
            zf.writestr("bio-scroll/references/foundations/01-note.md", "note")
            zf.writestr("bio-scroll/references/foundations/__pycache__/x.pyc", "cache")
        source_root = updater.extract_skill_root(archive, Path(tmp) / "extracted")
        target = Path(tmp) / "installed" / "bio-scroll"
        updater.install_skill(source_root, target)
        if (target / "README.md").exists():
            failures.append("Update install kept the root README.md")
        if (target / "CHANGELOG.md").exists():
            failures.append("Update install kept the root CHANGELOG.md")
        if not (target / "references/foundations/README.md").exists():
            failures.append("Update install dropped the nested foundations README.md")
        if not (target / "references/foundations/01-note.md").exists():
            failures.append("Update install dropped a nested theory note")
        if (target / "references/foundations/__pycache__").exists():
            failures.append("Update install kept a nested __pycache__ directory")

        # Install the real tree and validate the installed configuration.
        actual_target = Path(tmp) / "actual" / "bio-scroll"
        updater.install_skill(SKILL_DIR, actual_target)
        if not (actual_target / "references/foundations/README.md").exists():
            failures.append("Full-tree install dropped references/foundations/README.md")
        config_check = run(["scripts/validate_configs.py"], cwd=actual_target)
        if config_check.returncode != 0:
            failures.append("Installed skill failed configuration validation")

    # 17. Molecular knowledge notes are present, indexed, and searchable.
    knowledge_notes = [
        "nucleic-acid-prep.md",
        "electrophoresis.md",
        "pcr-variants.md",
        "library-screening.md",
        "restriction-flanking-bases.md",
        "rna-interference.md",
    ]
    for name in knowledge_notes:
        if not (SKILL_DIR / "references" / "knowledge" / name).exists():
            failures.append(f"Knowledge note missing: {name}")

    r = run(["scripts/search_knowledge.py", "--list"])
    print(r.stdout)
    for name in knowledge_notes:
        if name.removesuffix(".md") not in r.stdout:
            failures.append(f"Knowledge note not listed by search_knowledge: {name}")

    r = run(["scripts/search_knowledge.py", "--category", "pcr-variants", "--keyword", "DpnI"])
    print(r.stdout)
    if r.returncode != 0 or "DpnI" not in r.stdout:
        failures.append("Knowledge search failed for pcr-variants/DpnI")

    r = run(["scripts/search_knowledge.py", "--keyword", "保护碱基"])
    print(r.stdout)
    if r.returncode != 0 or "molecular-cloning" not in r.stdout:
        failures.append("Knowledge search did not find end-protection bases in molecular-cloning")
    if "restriction-flanking-bases" not in r.stdout:
        failures.append("Knowledge search did not find the flanking-bases note")

    r = run(["scripts/search_knowledge.py", "--category", "restriction-flanking-bases", "--keyword", "Golden Gate"])
    print(r.stdout)
    if r.returncode != 0 or "Golden Gate" not in r.stdout:
        failures.append("Knowledge search failed for restriction-flanking-bases/Golden Gate")

    # 18. Writing guidance files exist, theory links to them, READMEs stay high-level.
    for name in ("plain-language.md", "experiment-strategy.md"):
        if not (SKILL_DIR / "references" / "writing" / name).exists():
            failures.append(f"Writing guidance missing: {name}")

    theory_text = (SKILL_DIR / "references" / "writing" / "theory.md").read_text(encoding="utf-8")
    for name in ("plain-language.md", "experiment-strategy.md"):
        if name not in theory_text:
            failures.append(f"theory.md does not link to {name}")

    readme_en_path = SKILL_DIR / "README.md"
    readme_zh_path = SKILL_DIR / "README.zh-CN.md"
    if readme_en_path.exists():
        readme = readme_en_path.read_text(encoding="utf-8")
        if "Shared writing guidance" not in readme or "FINER" in readme:
            failures.append("English README writing section is not simplified")
        if "### 写作辅助" not in readme or "FINER" in readme:
            failures.append("Chinese README writing section is not simplified")
        if "<summary>中文</summary>" not in readme:
            failures.append("README must expose the Chinese version through a 中文 toggle")
        if "简体中文" in readme:
            failures.append("README must label the Chinese toggle as 中文, not 简体中文")
    if readme_zh_path.exists():
        failures.append("README.zh-CN.md must be merged into README.md")

    # 19. Local lab inventory is present and pins the corrected DMEM/TEMED/Q5 facts.
    inventory_path = SKILL_DIR / "references" / "institution" / "lab-inventory.md"
    if not inventory_path.exists():
        failures.append("Local lab inventory is missing")
    else:
        inventory = inventory_path.read_text(encoding="utf-8")
        for needle in ("13.4 g", "100 µg/mL", "10% TEMED", "KMM-101", "Q5"):
            if needle not in inventory:
                failures.append(f"Local lab inventory is missing key fact: {needle}")
        if "终浓度 100 mg/mL" in inventory:
            failures.append("Local lab inventory contains the incorrect streptomycin concentration")

        am9738_line = next((line for line in inventory.splitlines() if "AM9738" in line), "")
        dmso_line = next((line for line in inventory.splitlines() if "317275" in line), "")
        plasmid_line = next((line for line in inventory.splitlines() if "P1112-03" in line), "")
        if "TRI Reagent Solution" not in am9738_line or "1.8–2.2" not in am9738_line:
            failures.append("AM9738 inventory entry must identify TRI Reagent Solution and the manual purity range")
        if "TRIzol" in am9738_line:
            failures.append("AM9738 must not be paired with the TRIzol product name")
        if "A260/280 应 ≥1.7" in inventory:
            failures.append("AM9738 entry must not record the unsupported ≥1.7 manufacturer threshold")
        if "ACS 试剂级" not in dmso_line or "DMSO（细胞培养级）" in dmso_line:
            failures.append("317275 DMSO must be labeled ACS Reagent Grade and must not be marked cell-culture grade")
        if "不能把 200 µg 写成保证产量" not in plasmid_line:
            failures.append("P1112-03 yield must be recorded as a non-guaranteed advertised maximum")
        for banned in ("公开边界", "实验室指纹", "公开前须确认", "实验室已同意"):
            if banned in inventory:
                failures.append(f"Local lab inventory still contains a consent/fingerprint disclaimer: {banned}")
        if "本实验室" in inventory:
            failures.append("Local lab inventory should use generic wording rather than 本实验室")

        skill_text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        if "references/institution/lab-inventory.md" not in skill_text:
            failures.append("SKILL.md does not route to the local lab inventory")
        if "references/institution/lab-inventory.local.md" not in skill_text:
            failures.append("SKILL.md does not document the optional local inventory overlay")

    # 20. Version metadata is consistent, the merged LICENSE is present, and the README documents the gh dependency in both languages.
    version = (SKILL_DIR / "VERSION").read_text(encoding="utf-8").strip()
    skill_text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    if f'version: "{version}"' not in skill_text:
        failures.append("VERSION and SKILL.md metadata version are inconsistent")
    license_text = (SKILL_DIR / "LICENSE").read_text(encoding="utf-8") if (SKILL_DIR / "LICENSE").exists() else ""
    if "Part A — Apache License 2.0" not in license_text or "Apache License" not in license_text:
        failures.append("LICENSE must contain the Apache-2.0 full text as Part A")
    if "Part B — Creative Commons Attribution 4.0 International" not in license_text or "Attribution 4.0 International" not in license_text:
        failures.append("LICENSE must contain the CC BY 4.0 full text as Part B")
    for retired in ("LICENSE-CODE", "LICENSE-DOCS"):
        if (SKILL_DIR / retired).exists():
            failures.append(f"Retired license file still present: {retired}")
    if readme_en_path.exists():
        readme_en = readme_en_path.read_text(encoding="utf-8")
        if "GitHub CLI (`gh`)" not in readme_en:
            failures.append("English README does not document the gh dependency")
        if "GitHub CLI（`gh`）" not in readme_en:
            failures.append("Chinese README section does not document the gh dependency")

    # 21. Foundational theory notes are present, English-only, indexed, and routed.
    foundations_dir = SKILL_DIR / "references" / "foundations"
    foundation_notes = [
        "01-molecular-biology-and-gene-expression.md",
        "02-synthetic-biology-and-enzyme-engineering.md",
        "03-cell-metabolism-and-metabolic-engineering.md",
        "04-experimental-design-and-statistics.md",
        "05-transcriptomics-and-cell-based-assays.md",
        "06-tumor-immune-microenvironment.md",
    ]
    foundations_readme = foundations_dir / "README.md"
    if not foundations_readme.exists():
        failures.append("Foundational theory index is missing: references/foundations/README.md")
    else:
        foundations_index = foundations_readme.read_text(encoding="utf-8")
        for name in foundation_notes:
            path = foundations_dir / name
            if not path.exists():
                failures.append(f"Foundational theory note missing: {name}")
                continue
            text = path.read_text(encoding="utf-8")
            if name not in foundations_index:
                failures.append(f"Foundational theory index does not list {name}")
            if re.search(r"[\u3400-\u9fff]", text):
                failures.append(f"Foundational theory note contains CJK text: {name}")
            lowered = text.lower()
            for banned in ("course", "lecture", "powerpoint", "ppt", "slide deck", "igem", "sysusky", "sun yat-sen", "guangzhou"):
                if banned in lowered:
                    failures.append(f"Foundational theory note contains source/clinic term '{banned}': {name}")
            if len(text.split()) < 400:
                failures.append(f"Foundational theory note is too thin to be useful: {name}")

    skill_text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    if "references/foundations/README.md" not in skill_text or "流程 L：基础理论查询" not in skill_text:
        failures.append("SKILL.md does not route to the foundational theory notes")
    knowledge_index = (SKILL_DIR / "references" / "knowledge" / "index.md").read_text(encoding="utf-8")
    if "../foundations/README.md" not in knowledge_index:
        failures.append("Knowledge index does not link to the foundational theory notes")

    # 22. Guards for previously over-generalized scientific and safety statements.
    wording_guards = [
        ("references/knowledge/cell-culture.md", "75% 乙醇灭活", "按本室生物安全与废物处理 SOP"),
        ("references/foundations/02-synthetic-biology-and-enzyme-engineering.md", "several dozen", "149 genes"),
        ("references/foundations/03-cell-metabolism-and-metabolic-engineering.md", "1 ATP, 2 NADPH, 1 NADH", "2 NADPH per glucose-6-phosphate oxidized"),
        ("references/foundations/03-cell-metabolism-and-metabolic-engineering.md", "inverse measure of affinity", "not the binding dissociation constant"),
        ("references/knowledge/nucleic-acid-prep.md", "等体积异丙醇", "0.5 mL 异丙醇"),
        ("references/knowledge/molecular-cloning.md", "不要按 1:100", "1:100 不是绝对禁区"),
        ("references/knowledge/lab-safety.md", "超速管装液 >90% 体积", "并非所有管型统一适用"),
        ("references/knowledge/rna-interference.md", "5′ 端磷酸化是 RISC 装载所需", "不能一概而论"),
        ("references/knowledge/rna-interference.md", "用 21 nt 以内短双链", "不能保证完全避免"),
        ("references/foundations/04-experimental-design-and-statistics.md", "about ≤20", "use an incomplete block design"),
        ("references/foundations/04-experimental-design-and-statistics.md", "most stringent of the three", "Do not rank procedures"),
        ("references/foundations/04-experimental-design-and-statistics.md", "which biases the result", "when missingness is not MCAR"),
        ("references/foundations/04-experimental-design-and-statistics.md", "Pearson requires approximate bivariate normality", "its usual significance test assumes approximate bivariate normality"),
        ("references/foundations/05-transcriptomics-and-cell-based-assays.md", "20–40%", "not a guarantee of power"),
        ("references/foundations/06-tumor-immune-microenvironment.md", "More than 85%", "Evidence boundary"),
    ]
    for rel, banned, required in wording_guards:
        text = (SKILL_DIR / rel).read_text(encoding="utf-8")
        if banned in text:
            failures.append(f"Over-generalized wording still present in {rel}: {banned}")
        if required not in text:
            failures.append(f"Corrected wording missing from {rel}: {required}")

    if failures:
        print("\nRegression failures:")
        for item in failures:
            print(f"- {item}")
        return 1
    print("\nAll regression tests passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
