#!/usr/bin/env python3
"""检索合规 Protocol 目录。

只读取本地 catalog；不联网下载版权材料。link-only 来源只输出题录和原始链接。

用法：
    python scripts/search_protocols.py --keyword "Western blot"
    python scripts/search_protocols.py --category "流式细胞术" --grade A
    python scripts/search_protocols.py --action include --limit 20
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SKILL_DIR = Path(__file__).resolve().parent.parent
CATALOG = SKILL_DIR / "assets" / "protocol-library" / "catalog" / "sources.csv"


def load_rows() -> list[dict[str, str]]:
    if not CATALOG.exists():
        raise SystemExit(f"找不到 Protocol 目录：{CATALOG}")
    with CATALOG.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def matches(row: dict[str, str], keyword: str, category: str, grade: str, action: str) -> bool:
    if category and row["category"] != category:
        return False
    if grade and row["quality_grade"] != grade:
        return False
    if action != "all" and row["github_action"] != action:
        return False
    if not keyword:
        return True
    hay = " ".join(
        row.get(k, "") for k in ("id", "category", "title", "authors", "publisher", "use_for", "limitations")
    ).lower()
    return keyword.lower() in hay


def fmt(row: dict[str, str]) -> dict[str, str]:
    local = row["github_path"] if row["github_action"] == "include" else "link-only: 原始链接，不随技能分发"
    return {
        "id": row["id"],
        "category": row["category"],
        "title": row["title"],
        "authors": row["authors"],
        "year": row["year_version"],
        "grade": row["quality_grade"],
        "license": row["license"],
        "action": row["github_action"],
        "use_for": row["use_for"],
        "url": row["doi_or_url"],
        "local_path": local,
        "citation": row["citation"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="检索本地合规 Protocol 目录")
    parser.add_argument("--keyword", help="标题、作者、用途或类别关键词")
    parser.add_argument("--category", help="按目录类别精确匹配")
    parser.add_argument("--grade", choices=["A", "A-", "B+"], help="质量等级")
    parser.add_argument("--action", choices=["include", "link-only", "all"], default="all")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()

    rows = load_rows()
    hits = [r for r in rows if matches(r, args.keyword or "", args.category or "", args.grade or "", args.action)]
    hits = hits[: args.limit]

    if args.json:
        print(json.dumps([fmt(r) for r in hits], ensure_ascii=False, indent=2))
        return

    print(f"命中 {len(hits)} 条（目录共 {len(rows)} 条）")
    for row in hits:
        item = fmt(row)
        print("\n" + f"[{item['id']}] {item['title']}")
        print(f"  类别：{item['category']}；等级：{item['grade']}；许可：{item['license']}")
        print(f"  作者/机构：{item['authors']}；年份：{item['year']}")
        print(f"  用途：{item['use_for']}")
        print(f"  本地材料：{item['local_path']}")
        print(f"  链接：{item['url']}")
    if len(hits) == args.limit and len(rows) > args.limit:
        print("\n提示：结果被截断，可缩小关键词或提高 --limit。")


if __name__ == "__main__":
    main()
