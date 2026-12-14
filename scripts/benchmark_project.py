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
from bio_scroll.records.history import snapshot as save_snapshot
from bio_scroll.records.history_chain import project_chain
from bio_scroll.records.manifest import init_manifest
from bio_scroll.records.project import rebuild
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


def _identity(index: int) -> tuple[str, str]:
    day, offset = divmod(index - 1, 99)
    date = dt.date(2020, 1, 1) + dt.timedelta(days=day)
    return f"LAB-{date:%Y%m%d}-{offset + 1:02d}", date.isoformat()


def _synthetic_record(root: Path, index: int, with_history: bool = False) -> None:
    experiments = root / "experiments"
    experiments.mkdir(parents=True, exist_ok=True)
    record_id, date = _identity(index)
    path = experiments / f"record-{index:04d}.md"
    manifest = path.with_suffix(".manifest.json")
    extra = f"manifest: {manifest.name}\nsample_ids: S1\n" if with_history else ""
    frontmatter = (
        "---\n"
        f"record_id: {record_id}\n"
        f"date: {date}\n"
        "experiment_type: Western blot\n"
        "status: 草稿\n"
        "recorder: synthetic\n"
        f"{extra}---\n\n"
    )
    body = BODY.format(index=index)
    if with_history:
        data = path.with_suffix(".csv")
        data.write_text("index\n" + str(index) + "\n", encoding="utf-8")
        body += "\n" + data.name + "\n"
    path.write_text(frontmatter + body, encoding="utf-8")
    if with_history:
        init_manifest(path, manifest)
        save_snapshot(path, "benchmark", "Synthetic history", manifest=manifest.read_bytes())


def _generate(root: Path, records: int, history_every: int = 0) -> None:
    for index in range(1, records + 1):
        _synthetic_record(root, index, bool(history_every and index % history_every == 0))
    rebuild(root, load_snapshot(root).records, root / "lab-ledger.csv")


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
    # Use the same discovery policy for both warm-up and timed runs.
    policy = {"list": "metadata", "history": "metadata"}.get(command, "text")
    _run_command(command, root, load_snapshot(root, body_policy=policy))

    elapsed: list[float] = []
    peak_kb = 0
    snapshot = None
    success = True
    error = ""

    for _ in range(runs):
        tracemalloc.start()
        started = time.perf_counter()
        try:
            snapshot = load_snapshot(root, body_policy=policy)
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
    parser.add_argument("--root", type=Path, help="Parent directory for an isolated benchmark run")
    parser.add_argument("--history-every", type=int, default=0,
                        help="Include an attachment, manifest and revision every N records (default: off)")
    parser.add_argument("--out", type=Path, help="Write JSON benchmark report to this path")
    args = parser.parse_args()

    try:
        counts = [int(item) for item in args.records.split(",") if item.strip()]
    except ValueError:
        parser.error("--records requires comma-separated positive integers")
    if not counts or min(counts) < 1 or args.runs < 1 or args.history_every < 0:
        parser.error("Require positive record and run counts, and a nonnegative history interval")
    scales: list[dict] = []

    def run_scales(output_root: Path) -> None:
        for number, records in enumerate(counts):
            scale_root = output_root / f"records-{records}-{number}"
            _generate(scale_root, records, args.history_every)
            scales.append(_benchmark_scale(scale_root, records, args.runs))

    if args.root:
        args.root.mkdir(parents=True, exist_ok=True)
        output_root = Path(tempfile.mkdtemp(prefix="bioscroll-bench-", dir=args.root))
        run_scales(output_root)
    else:
        with tempfile.TemporaryDirectory(prefix="bioscroll-bench-") as temp_name:
            output_root = Path(temp_name)
            run_scales(output_root)

    report = {
        "schema_version": "1.0",
        "skill_version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(),
        "generated_at": dt.datetime.now(dt.UTC).isoformat(),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
        },
        "root": str(output_root),
        "history_every": args.history_every,
        "includes_discovery": True,
        "scales": scales,
    }

    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text)
    return int(any(not item["success"] for scale in scales for item in scale["commands"]))


if __name__ == "__main__":
    raise SystemExit(main())
