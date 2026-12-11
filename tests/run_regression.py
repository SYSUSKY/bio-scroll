#!/usr/bin/env python3
"""bio-record 最小回归测试。

运行：
    python tests/run_regression.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
PY = sys.executable


def run(args: list[str], cwd: Path = SKILL_DIR) -> subprocess.CompletedProcess[str]:
    return subprocess.run([PY, *args], cwd=cwd, text=True, capture_output=True)


def main() -> int:
    failures: list[str] = []

    # 1. 合规记录应通过严格校验
    good = "tests/fixtures/records/good-cell-culture.md"
    r = run(["scripts/check_record.py", good, "--strict"])
    print(r.stdout)
    if r.returncode != 0:
        failures.append("合规记录未通过严格校验")

    # 2. 缺资源信息的记录应被严格校验拦截
    missing = "tests/fixtures/records/missing-resource-wb.md"
    r = run(["scripts/check_record.py", missing, "--strict"])
    print(r.stdout)
    if r.returncode == 0:
        failures.append("缺资源信息记录未被拦截")

    # 3. 测试 manifest 应通过存在性、大小和哈希校验
    manifest = "tests/fixtures/records/data-manifest.json"
    r = run(["scripts/manifest.py", "verify", "--manifest", manifest])
    print(r.stdout)
    if r.returncode != 0:
        failures.append("测试 manifest 未通过校验")

    # 4. 知识库检索可用
    r = run(["scripts/search_knowledge.py", "--list"])
    print(r.stdout)
    if r.returncode != 0:
        failures.append("知识库列表检索失败")

    # 5. Protocol 目录检索与生命周期状态可用
    r = run(["scripts/search_protocols.py", "--keyword", "细胞", "--status", "active", "--limit", "3"])
    print(r.stdout)
    if r.returncode != 0:
        failures.append("Protocol 目录检索失败")

    # 6. 计划生成冒烟测试，并检查设计清单已写入
    with tempfile.TemporaryDirectory() as tmp:
        r = run(["scripts/new_plan.py", "--type", "细胞培养", "--title", "示例计划", "--outdir", tmp])
        print(r.stdout)
        if r.returncode != 0:
            failures.append("实验计划生成失败")
        plan_path = next(Path(tmp).glob("plan-*.md"))
        plan_text = plan_path.read_text(encoding="utf-8")
        if "实验设计清单" not in plan_text or "统计设计" not in plan_text:
            failures.append("实验计划缺少设计清单内容")

    # 7. 记录元数据 JSON/CSV 导出可用
    with tempfile.TemporaryDirectory() as tmp:
        record = SKILL_DIR / "tests/fixtures/records/good-cell-culture.md"
        manifest = SKILL_DIR / "tests/fixtures/records/data-manifest.json"
        json_out = Path(tmp) / "metadata.json"
        r = run(["scripts/export_metadata.py", "--record", str(record), "--manifest", str(manifest), "--out", str(json_out)])
        print(r.stdout)
        if r.returncode != 0 or not json_out.exists():
            failures.append("记录元数据 JSON 导出失败")
        else:
            metadata = json.loads(json_out.read_text(encoding="utf-8"))
            if not metadata["resources"] or not metadata["manifest"]["entries"]:
                failures.append("元数据导出缺少资源或清单条目")

        csv_prefix = Path(tmp) / "metadata"
        r = run(["scripts/export_metadata.py", "--record", str(record), "--manifest", str(manifest), "--format", "csv", "--out", str(csv_prefix)])
        print(r.stdout)
        if r.returncode != 0:
            failures.append("记录元数据 CSV 导出失败")
        if not csv_prefix.with_suffix(".resources.csv").exists():
            failures.append("CSV 资源表未生成")

    if failures:
        print("\n回归失败：")
        for item in failures:
            print(f"- {item}")
        return 1
    print("\n全部回归测试通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
