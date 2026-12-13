#!/usr/bin/env python3
"""Record and plan regression checks."""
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

from regression_support import PY, SKILL_DIR, run

import validate_configs as vc
import update_skill as updater


def check_records_and_plans(failures: list[str]) -> None:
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
