#!/usr/bin/env python3
"""Compare Agent archive checksums produced by multiple build jobs."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare Agent archive checksums across build outputs")
    parser.add_argument("--dir", default="agents", type=Path, help="directory containing downloaded checksum files")
    parser.add_argument("--min-count", default=2, type=int, help="minimum number of checksum files to compare")
    args = parser.parse_args(argv)

    checksums = sorted(args.dir.expanduser().resolve().rglob("*.sha256"))
    if len(checksums) < args.min_count:
        print(f"Expected at least {args.min_count} Agent checksum files, found {len(checksums)}", file=sys.stderr)
        return 1

    hashes: dict[str, list[str]] = {}
    for path in checksums:
        line = next((item.strip() for item in path.read_text(encoding="utf-8").splitlines() if item.strip()), "")
        if not line:
            print(f"Empty checksum file: {path}", file=sys.stderr)
            return 1
        digest = line.split()[0]
        hashes.setdefault(digest, []).append(str(path))

    if len(hashes) != 1:
        print("Agent archive hashes differ across build outputs:", file=sys.stderr)
        for digest, paths in hashes.items():
            print(f"  {digest}: {', '.join(paths)}", file=sys.stderr)
        return 1
    print(f"Agent archive hashes match across {len(checksums)} build outputs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())