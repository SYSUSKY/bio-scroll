#!/usr/bin/env python3
"""检索本地实验知识库。

知识库是提炼后的通用实验要点，不含版权全文；需要原始出处时按文件末尾的
“依据”回查 assets/protocol-library/catalog/sources.csv 或原始链接。

用法：
    python scripts/search_knowledge.py --list
    python scripts/search_knowledge.py --keyword "支原体"
    python scripts/search_knowledge.py --category cell-culture --keyword "胰酶"
    python scripts/search_knowledge.py --keyword "同源重组" --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SKILL_DIR = Path(__file__).resolve().parent.parent
KNOWLEDGE_DIR = SKILL_DIR / "references" / "knowledge"


def load_files() -> list[Path]:
    if not KNOWLEDGE_DIR.exists():
        raise SystemExit(f"找不到知识库目录：{KNOWLEDGE_DIR}")
    return sorted(p for p in KNOWLEDGE_DIR.glob("*.md") if p.name != "index.md")


def title_of(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return path.stem


def snippets(path: Path, keyword: str, max_hits: int = 3) -> list[str]:
    if not keyword:
        return []
    hits: list[str] = []
    key = keyword.lower()
    for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if key in line.lower():
            hits.append(f"L{no}: {line.strip()}")
            if len(hits) >= max_hits:
                break
    return hits


def main() -> None:
    parser = argparse.ArgumentParser(description="检索本地实验知识库")
    parser.add_argument("--keyword", help="关键词，大小写不敏感")
    parser.add_argument("--category", help="文件名词干，如 cell-culture、molecular-cloning")
    parser.add_argument("--list", action="store_true", help="列出全部知识文件")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()

    files = load_files()
    if args.category:
        files = [p for p in files if p.stem == args.category]
        if not files:
            raise SystemExit(f"没有这个类别：{args.category}（用 --list 查看）")

    rows = []
    for path in files:
        hits = snippets(path, args.keyword or "")
        if args.keyword and not hits:
            continue
        rows.append({
            "category": path.stem,
            "title": title_of(path),
            "path": str(path.relative_to(SKILL_DIR)),
            "hits": hits,
        })
        if len(rows) >= args.limit:
            break

    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return

    if args.list:
        print(f"知识库共 {len(files)} 个文件：")
        for path in files:
            print(f"- {path.stem}: {title_of(path)}")
        return

    if not rows:
        print("没有命中。可换关键词，或先用 --list 查看知识库范围。")
        return

    print(f"命中 {len(rows)} 个知识文件：")
    for row in rows:
        print(f"\n[{row['category']}] {row['title']}")
        print(f"  文件：{row['path']}")
        for hit in row["hits"]:
            print(f"  {hit}")
    print("\n提示：知识库是提炼要点；写记录/计划时仍需结合本机构模板与试剂说明书。")


if __name__ == "__main__":
    main()
