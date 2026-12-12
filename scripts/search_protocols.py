#!/usr/bin/env python3
"""Search the local protocol catalog.

Only the local catalog is read; copyrighted materials are not downloaded.
Link-only sources return citation metadata and the original URL.

Usage:
    python scripts/search_protocols.py --keyword "Western blot"
    python scripts/search_protocols.py --category "flow cytometry" --grade A
    python scripts/search_protocols.py --action include --limit 20
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SKILL_DIR = Path(__file__).resolve().parent.parent
CATALOG = SKILL_DIR / "assets" / "protocol-library" / "catalog" / "sources.csv"


def load_rows() -> list[dict[str, str]]:
    if not CATALOG.exists():
        raise SystemExit(f"Protocol catalog not found: {CATALOG}")
    with CATALOG.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def matches(row: dict[str, str], keyword: str, category: str, grade: str, action: str, status: str, due_only: bool) -> bool:
    if category and row["category"] != category:
        return False
    if grade and row["quality_grade"] != grade:
        return False
    if action != "all" and row["github_action"] != action:
        return False
    if status and status != "all" and row.get("lifecycle_status", "active") != status:
        return False
    if due_only:
        next_review = (row.get("next_review_date") or "").strip()
        if not next_review:
            return False
        try:
            if dt.date.fromisoformat(next_review) > dt.date.today():
                return False
        except ValueError:
            return False
    if not keyword:
        return True
    hay = " ".join(
        row.get(k, "") for k in ("id", "category", "title", "authors", "publisher", "use_for", "limitations")
    ).lower()
    return keyword.lower() in hay


def fmt(row: dict[str, str]) -> dict[str, str]:
    local = row["github_path"] if row["github_action"] == "include" else "link-only: original URL; not bundled with the skill"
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
        "limitations": row.get("limitations", ""),
        "url": row["doi_or_url"],
        "local_path": local,
        "citation": row["citation"],
        "owner": row.get("owner", ""),
        "review_date": row.get("review_date", ""),
        "next_review_date": row.get("next_review_date", ""),
        "lifecycle_status": row.get("lifecycle_status", "active"),
        "superseded_by": row.get("superseded_by", ""),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Search the local protocol catalog")
    parser.add_argument("--keyword", help="Keyword in title, authors, use, or category")
    parser.add_argument("--category", help="Exact catalog category")
    parser.add_argument("--grade", choices=["A", "A-", "B+"], help="Quality grade")
    parser.add_argument("--action", choices=["include", "link-only", "all"], default="all")
    parser.add_argument("--status", choices=["active", "deprecated", "superseded", "archived"], default="all")
    parser.add_argument("--due", action="store_true", help="List only sources due for review")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()

    rows = load_rows()
    hits = [r for r in rows if matches(r, args.keyword or "", args.category or "", args.grade or "", args.action, args.status, args.due)]
    hits = hits[: args.limit]

    if args.json:
        print(json.dumps([fmt(r) for r in hits], ensure_ascii=False, indent=2))
        return

    print(f"Matched {len(hits)} sources (catalog total: {len(rows)})")
    for row in hits:
        item = fmt(row)
        print("\n" + f"[{item['id']}] {item['title']}")
        print(f"  Category: {item['category']}; Grade: {item['grade']}; License: {item['license']}")
        print(f"  Authors/Organization: {item['authors']}; Year: {item['year']}")
        print(f"  Use: {item['use_for']}")
        if item["limitations"]:
            print(f"  Limits: {item['limitations']}")
        print(f"  Local material: {item['local_path']}")
        print(f"  URL: {item['url']}")
        print(f"  Lifecycle: {item['lifecycle_status']}; Owner: {item['owner'] or 'not set'}; Review: {item['review_date'] or 'not set'}; Next review: {item['next_review_date'] or 'not set'}")
        if item["superseded_by"]:
            print(f"  Superseded by: {item['superseded_by']}")
    if len(hits) == args.limit and len(rows) > args.limit:
        print("\nNote: results are truncated; narrow the keyword or increase --limit.")


if __name__ == "__main__":
    main()
