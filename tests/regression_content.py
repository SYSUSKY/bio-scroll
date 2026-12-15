#!/usr/bin/env python3
"""Content, version, and safety regression checks."""
from __future__ import annotations

import re

from regression_support import SKILL_DIR


def _intro_after(text: str, heading: str) -> str:
    """Return the first non-empty line after a README heading, or an empty string."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if heading in line:
            return next((item.strip() for item in lines[index + 1 :] if item.strip()), "")
    return ""


def check_content_and_version(failures: list[str]) -> None:
    readme_zh_path = SKILL_DIR / "README.md"
    readme_en_path = SKILL_DIR / "README.en.md"
    # 20. Version metadata is consistent, the merged LICENSE is present, and each README documents the gh dependency.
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
    if not readme_zh_path.exists() or not readme_en_path.exists():
        failures.append("README.md and README.en.md must both exist")
    else:
        readme_zh = readme_zh_path.read_text(encoding="utf-8")
        readme_en = readme_en_path.read_text(encoding="utf-8")
        if "GitHub CLI (`gh`)" not in readme_en:
            failures.append("English README does not document the gh dependency")
        if "GitHub CLI（`gh`）" not in readme_zh:
            failures.append("Chinese README does not document the gh dependency")
        if "README.en.md" not in readme_zh or "README.md" not in readme_en:
            failures.append("README language links are missing")
        if "## Features" in readme_zh or "## 功能" in readme_en:
            failures.append("README files are not language-separated")
        zh_intro = _intro_after(readme_zh, f"**{version} · 工程稳定版**")
        if not zh_intro.startswith(f"{version} "):
            failures.append("Chinese README introduction does not match VERSION or stable status")
        en_intro = _intro_after(readme_en, f"**{version} · Engineering stable**")
        if not en_intro.startswith(f"Version {version} "):
            failures.append("English README introduction does not match VERSION or stable status")
        if version.startswith("2."):
            if "真实模型运行数为 0" not in readme_zh:
                failures.append("Chinese README does not state the zero-run evaluation status")
            if "zero real model runs" not in readme_en.lower():
                failures.append("English README does not state the zero-run evaluation status")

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
        ("references/knowledge/plate-assays.md", "每孔随机 5 个视野", "常见起点为每孔 3–5 个随机视野"),
        ("references/knowledge/plate-assays.md", "每组至少 3 个复孔、3 个视野", "不能把复孔当独立生物学重复"),
        ("references/knowledge/cell-culture.md", "每个时间点 3 个复孔", "常见起点为 3 个复孔"),
    ]
    for rel, banned, required in wording_guards:
        text = (SKILL_DIR / rel).read_text(encoding="utf-8")
        if banned in text:
            failures.append(f"Over-generalized wording still present in {rel}: {banned}")
        if required not in text:
            failures.append(f"Corrected wording missing from {rel}: {required}")
