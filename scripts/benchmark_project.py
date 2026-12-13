#!/usr/bin/env python3
"""Run local read-only project benchmarks for BioScroll commands."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import platform
import statistics
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bio_scroll.records import doctor, handoff
from bio_scroll.records.history_chain import project_chain
from bio_scroll.records.project_index import build_index, search_project
from bio_scroll.records.project_snapshot import load_snapshot

BODY = """# Synthetic record {index}

## Experiment purpose

Western blot validation of the target protein expression.

## Results and summary

Western blot bands are visible; qPCR results are retained as a control.

## Discussion

Repeat the Western blot to confirm the signal.
"""


def _synthetic_record(root: Path, index: int) -> None:
    experiments = root / "experiments"
    experiments.mkdir(parents=True, exist_ok=True)
    record_id = f"LAB-20261212-{index:02d}"
    path = experiments / f"record-{index:04d}.md"
    frontmatter = (
        "---\n"
        "record_id: " + record_id + "\n"
        "date: 2026-12-12\n"
        "experiment_type: Western blot\n"
        "status: 草稿\n"
        "recorder: synthetic\n"
        "---\n\n"
    )
    path.write_text(frontmatter + BODY.format(index=index), encoding="utf-8")


def _generate(root: Path, records: int) -> None:
    for index in range(1, records + 1):
        _synthetic_record(root, index)


def _run_command(command: str, root: Path, snapshot) -> dict:
    if command == "list":
        return build_index(root, snapshot=snapshot, body_policy="metadata")
    if command == "search":
        return search_project(root, "Western", snapshot=snapshot)
    if command == "doctor":
        return doctor.scan(root, snapshot=snapshot)
    if command == "history":
        return project_chain(root, snapshot=snapshot)
    if command == "handoff":
        return handoff.build_report(root, snapshot=snapshot)
    raise ValueError(f"Unknown command: {command}")


def _rss_kb() -> int | None:
    try:
        import resource

        return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except Exception:
        return None


def _measure(command: str, root: Path, runs: int) -> dict:
    # Warm up so file system and Python caches do not dominate the median.
    _run_command(command, root, load_snapshot(root))

    elapsed: list[float] = []
    peak_kb = 0
    snapshot = None
    success = True
    error = ""

    for _ in range(runs):
        tracemalloc.start()
        snapshot = load_snapshot(root, body_policy="text")
        started = time.perf_counter()
        try:
            _run_command(command, root, snapshot)
        except Exception as exc:
            success = False
            error = f"{type(exc).__name__}: {exc}"
        elapsed.append(time.perf_counter() - started)
        _, peak = tracemalloc.get_traced_memory()
        peak_kb = max(peak_kb, peak)
        tracemalloc.stop()

    return {
        "command": command,
        "success": success,
        "error": error,
        "elapsed_seconds_median": statistics.median(elapsed),
        "tracemalloc_peak_kb": round(peak_kb / 1024, 2),
        "rss_kb": _rss_kb(),
        "text_reads": snapshot.text_reads if snapshot else 0,
        "bytes_reads": snapshot.bytes_reads if snapshot else 0,
        "cache_hits": snapshot.cache_hits if snapshot else 0,
    }


def _benchmark_scale(root: Path, records: int, runs: int) -> dict:
    commands = ["list", "search", "doctor", "history", "handoff"]
    snapshot = load_snapshot(root)
    index = build_index(root, snapshot=snapshot, body_policy="metadata")
    return {
        "records": records,
        "manifests": index["summary"]["manifests"],
        "snapshots": index["summary"]["history_snapshots"],
        "runs": runs,
        "commands": [_measure(command, root, runs) for command in commands],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark local BioScroll project scans")
    parser.add_argument("--records", default="100", help="Comma-separated record counts")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--root", type=Path, help="Reusable benchmark root; defaults to a temp directory")
    parser.add_argument("--out", type=Path, help="Write JSON benchmark report to this path")
    args = parser.parse_args()

    counts = [int(item) for item in args.records.split(",") if item.strip()]
    scales: list[dict] = []

    if args.root:
        args.root.mkdir(parents=True, exist_ok=True)
        for records in counts:
            _generate(args.root, records)
            scales.append(_benchmark_scale(args.root, records, args.runs))
        output_root = args.root
    else:
        with tempfile.TemporaryDirectory(prefix="bioscroll-bench-") as temp_name:
            output_root = Path(temp_name)
            for records in counts:
                scale_root = output_root / f"records-{records}"
                _generate(scale_root, records)
                scales.append(_benchmark_scale(scale_root, records, args.runs))

    report = {
        "schema_version": "1.0",
        "skill_version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(),
        "generated_at": dt.datetime.now(dt.UTC).isoformat(),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
        },
        "root": str(output_root),
        "scales": scales,
    }

    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
