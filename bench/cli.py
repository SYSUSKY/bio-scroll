"""Unified development CLI for the independent BioScroll benchmark harness."""
from __future__ import annotations

import sys

from bench import aggregate, results, review, runner

COMMANDS = {
    "run": runner.main,
    "validate": lambda argv: results.main(["validate", *argv]),
    "import-legacy": lambda argv: results.main(["import-legacy", *argv]),
    "aggregate": aggregate.main,
    "review": review.main,
}


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if not arguments or arguments[0] in {"-h", "--help"}:
        print("Usage: python scripts/bioscroll_bench.py {run|validate|import-legacy|aggregate|review} [options]")
        print("Mock runs are software tests only and are ineligible for confirmatory metrics.")
        return 0
    command = arguments.pop(0)
    if command not in COMMANDS:
        print(f"Unknown bench command: {command}", file=sys.stderr)
        return 2
    return COMMANDS[command](arguments)


if __name__ == "__main__":
    sys.exit(main())
