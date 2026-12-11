#!/usr/bin/env python3
"""Search the local wet-lab knowledge base.

The knowledge base contains distilled general guidance, not copyrighted full texts.
For original sources, follow the citations at the end of each note or check
assets/protocol-library/catalog/sources.csv.

Usage:
    python scripts/search_knowledge.py --list
    python scripts/search_knowledge.py --keyword "mycoplasma"
    python scripts/search_knowledge.py --category cell-culture --keyword "trypsin"
    python scripts/search_knowledge.py --keyword "homologous recombination" --json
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
        raise SystemExit(f"Knowledge-base directory not found: {KNOWLEDGE_DIR}")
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
    parser = argparse.ArgumentParser(description="Search the local wet-lab knowledge base")
    parser.add_argument("--keyword", help="Case-insensitive keyword")
    parser.add_argument("--category", help="File stem, such as cell-culture or molecular-cloning")
    parser.add_argument("--list", action="store_true", help="List all knowledge files")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()

    files = load_files()
    if args.category:
        files = [p for p in files if p.stem == args.category]
        if not files:
            raise SystemExit(f"Category not found: {args.category} (use --list to see available categories)")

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
        print(f"Knowledge base contains {len(files)} files:")
        for path in files:
            print(f"- {path.stem}: {title_of(path)}")
        return

    if not rows:
        print("No matches. Try another keyword or use --list to inspect the knowledge base.")
        return

    print(f"Matched {len(rows)} knowledge files:")
    for row in rows:
        print(f"\n[{row['category']}] {row['title']}")
        print(f"  File: {row['path']}")
        for hit in row["hits"]:
            print(f"  {hit}")
    print("\nNote: the knowledge base gives distilled guidance; follow local templates and reagent manuals for final records and plans.")


if __name__ == "__main__":
    main()
