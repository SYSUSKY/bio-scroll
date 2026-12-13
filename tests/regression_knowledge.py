#!/usr/bin/env python3
"""Knowledge-base and writing-guidance regression checks."""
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


def check_knowledge(failures: list[str]) -> None:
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

    readme_zh_path = SKILL_DIR / "README.md"
    readme_en_path = SKILL_DIR / "README.en.md"
    if not readme_zh_path.exists() or not readme_en_path.exists():
        failures.append("README.md and README.en.md must both exist")
    else:
        readme_zh = readme_zh_path.read_text(encoding="utf-8")
        readme_en = readme_en_path.read_text(encoding="utf-8")
        if "Shared writing guidance" not in readme_en or "FINER" in readme_en:
            failures.append("English README writing section is not simplified")
        if "### 写作辅助" not in readme_zh or "FINER" in readme_zh:
            failures.append("Chinese README writing section is not simplified")
        if "<summary>中文</summary>" in readme_zh or "<summary>中文</summary>" in readme_en:
            failures.append("README files must not use a merged Chinese toggle")
        if "README.en.md" not in readme_zh or "README.md" not in readme_en:
            failures.append("README language links are missing")
        if "## Features" in readme_zh or "## 功能" in readme_en:
            failures.append("README files are not language-separated")
    if (SKILL_DIR / "README.zh-CN.md").exists():
        failures.append("README.zh-CN.md is retired; use README.md and README.en.md")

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
