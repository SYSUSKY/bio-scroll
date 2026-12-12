#!/usr/bin/env python3
"""Minimal regression tests for bio-record.

Run:
    python tests/run_regression.py
"""
from __future__ import annotations

import csv
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "scripts"))
PY = sys.executable

import validate_configs as vc
import update_skill as updater


def run(args: list[str], cwd: Path = SKILL_DIR) -> subprocess.CompletedProcess[str]:
    return subprocess.run([PY, *args], cwd=cwd, text=True, capture_output=True)


def main() -> int:
    failures: list[str] = []

    # 1. A compliant record passes strict validation.
    good = "tests/fixtures/records/good-cell-culture.md"
    r = run(["scripts/check_record.py", good, "--strict"])
    print(r.stdout)
    if r.returncode != 0:
        failures.append("Compliant record failed strict validation")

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
        if r.returncode != 0 or not docx_path.exists() or docx_path.stat().st_size == 0:
            failures.append("Word document generation smoke test failed")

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

    # 17. Molecular knowledge notes are present, indexed, and searchable.
    knowledge_notes = [
        "nucleic-acid-prep.md",
        "electrophoresis.md",
        "pcr-variants.md",
        "library-screening.md",
        "restriction-flanking-bases.md",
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
    if readme_en_path.exists() and readme_zh_path.exists():
        readme_en = readme_en_path.read_text(encoding="utf-8")
        readme_zh = readme_zh_path.read_text(encoding="utf-8")
        if "Shared writing guidance" not in readme_en or "FINER" in readme_en:
            failures.append("English README writing section is not simplified")
        if "### 写作辅助" not in readme_zh or "FINER" in readme_zh:
            failures.append("Chinese README writing section is not simplified")

    if failures:
        print("\nRegression failures:")
        for item in failures:
            print(f"- {item}")
        return 1
    print("\nAll regression tests passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
