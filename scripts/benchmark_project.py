#!/usr/bin/env python3
"""Run local read-only project benchmarks for BioScroll commands."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bio_scroll.records import doctor, handoff, lifecycle
from bio_scroll.records.history import snapshot as save_snapshot
from bio_scroll.records.history_chain import project_chain
from bio_scroll.records.ledger_reconcile import apply_reconcile, plan_reconcile
from bio_scroll.records.manifest import init_manifest
from bio_scroll.records.project import init_project, rebuild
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

VALID_BODY = """# {compact}——合成基准记录 {index}

实验人：synthetic    记录时间：{date}    实验地点：合成实验室

## 一、实验基本信息

样本编号 S-{index:03d}。本实验目的是确认样本离心后的上清回收体积。

## 二、实验材料与仪器

| 类别 | 名称 | 供应商/来源 | 货号/编号 | 批号/克隆号 | 工作条件/稀释比 | 种属/类型 | 验证方式 |
|---|---|---|---|---|---|---|---|
| 试剂 | 示例缓冲液 | 示例公司 | BUF-001 | L20200101 | 1× | 不适用 | 批号已记录 |

## 三、实验步骤

1. 取 S-{index:03d} 样本 100 µL，加入 900 µL 缓冲液，混匀 10 s。
2. 室温静置 5 min 后转移 200 µL 至新管。
3. 4 °C、12000 × g 离心 3 min，取上清 150 µL。

## 四、注意事项

- 全程冰上操作，避免反复冻融。

## 五、异常点

本次无异常。

## 六、实验结果

上清体积 150 µL，肉眼未见沉淀；原始数据记录于 `bench-{index:04d}.csv`。

## 七、结果小结

本次取样与离心按计划完成，上清回收体积为 150 µL，略低于 180 µL 的预期值。未见沉淀或溶血，样本仍可用于后续检测；回收体积偏低可能与吸取损失有关。

## 八、讨论思考

回收体积略低于预期，属于操作损失而非样本问题；与常规 Protocol 相比，第 3 步离心时间缩短了 2 min，可能影响沉淀紧实度。下一步将离心时间恢复为 5 min 并复测回收体积。
"""

COMMANDS = ("list", "search", "doctor", "history", "handoff")
CLI_ARGUMENTS = {
    "list": ("--json",),
    "search": ("Western", "--json"),
    "doctor": ("--json",),
    "history": ("--project", "--json"),
    "handoff": ("--json",),
}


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


def _transaction_record(root: Path, index: int) -> Path:
    """Write a record that passes strict validation, so it can be finalized."""
    experiments = root / "experiments"
    experiments.mkdir(parents=True, exist_ok=True)
    record_id, date = _identity(index)
    path = experiments / f"record-{index:04d}.md"
    manifest = path.with_name(f"record-{index:04d}.manifest.json")
    data = path.with_name(f"bench-{index:04d}.csv")
    frontmatter = (
        "---\n"
        f"record_id: {record_id}\n"
        f"date: {date}\n"
        "experiment_type: 合成基准\n"
        "status: 草稿\n"
        "recorder: synthetic\n"
        f'sample_ids: "S-{index:03d}"\n'
        f"manifest: {manifest.name}\n"
        "---\n\n"
    )
    data.write_text("index\n" + str(index) + "\n", encoding="utf-8")
    path.write_text(
        frontmatter + VALID_BODY.format(index=index, date=date, compact=date.replace("-", "")),
        encoding="utf-8",
    )
    init_manifest(path, manifest)
    return path


def _generate(root: Path, records: int, history_every: int = 0, transactions: int = 0) -> None:
    if transactions:
        init_project(root)
        paths = [_transaction_record(root, index) for index in range(1, records + 1)]
        _commit_transactions(root, paths, transactions)
        snapshot = load_snapshot(root)
        plan = plan_reconcile(root, snapshot=snapshot)
        apply_reconcile(root, plan, backup=False)
        return
    for index in range(1, records + 1):
        _synthetic_record(root, index, bool(history_every and index % history_every == 0))
    rebuild(root, load_snapshot(root).records, root / "lab-ledger.csv")


def _transaction_count(root: Path) -> int:
    directory = root / ".bioscroll" / "transactions"
    return len(list(directory.glob("*.json"))) if directory.is_dir() else 0


def _commit_transactions(root: Path, paths: list[Path], target: int) -> None:
    """Create exactly ``target`` committed transactions using the real lifecycle."""
    for path in paths:
        if _transaction_count(root) >= target:
            return
        lifecycle.finalize(path, "benchmark", "Synthetic baseline")

    cycles = 0
    while True:
        for path in paths:
            if _transaction_count(root) >= target:
                return
            lifecycle.amend(path, "benchmark", "Synthetic revision")
            with path.open("a", encoding="utf-8") as handle:
                handle.write(f"\n补充说明 {cycles}。\n")
            lifecycle.finalize(path, "benchmark", "Synthetic revision")
        cycles += 1
        if cycles > target + 1:
            raise RuntimeError("transaction generation did not converge")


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


def _run_cli(command: str, root: Path) -> tuple[float, bool, str]:
    started = time.perf_counter()
    completed = subprocess.run(
        [sys.executable, "-m", "bio_scroll", command, str(root), *CLI_ARGUMENTS[command]],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    elapsed = time.perf_counter() - started
    message = ""
    if completed.returncode != 0:
        message = (completed.stderr or completed.stdout).strip().splitlines()[-1:] or [""]
        message = str(message[0])[:200]
    return elapsed, completed.returncode == 0, message


def _rss_kb() -> int | None:
    try:
        import resource

        return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except Exception:
        return None


def _measure(command: str, root: Path, runs: int, warmups: int, measure_cli: bool) -> dict:
    # Use the same discovery policy for both warm-up and timed runs.
    policy = {"list": "metadata", "history": "metadata"}.get(command, "text")
    for _ in range(warmups):
        _run_command(command, root, load_snapshot(root, body_policy=policy))
        if measure_cli:
            _run_cli(command, root)

    elapsed: list[float] = []
    peak_kb = 0
    snapshot = None
    success = True
    error = ""
    cli_elapsed: list[float] = []
    cli_success = True
    cli_error = ""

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
        if measure_cli:
            value, ok, message = _run_cli(command, root)
            cli_elapsed.append(value)
            if not ok:
                cli_success = False
                cli_error = message

    return {
        "command": command,
        "success": success,
        "error": error,
        "warmups": warmups,
        "elapsed_seconds_median": statistics.median(elapsed),
        "elapsed_seconds_runs": [round(item, 6) for item in elapsed],
        "tracemalloc_peak_kb": round(peak_kb / 1024, 2),
        "rss_kb": _rss_kb(),
        "text_reads": snapshot.text_reads if snapshot else 0,
        "bytes_reads": snapshot.bytes_reads if snapshot else 0,
        "cache_hits": snapshot.cache_hits if snapshot else 0,
        "transaction_index_builds": snapshot.transaction_index_builds if snapshot else 0,
        "transaction_manifest_reads": snapshot.transaction_manifest_reads if snapshot else 0,
        "history_dir_walks": snapshot.history_dir_walks if snapshot else 0,
        "cli_measured": measure_cli,
        "cli_success": cli_success if measure_cli else True,
        "cli_error": cli_error,
        "cli_elapsed_seconds_median": statistics.median(cli_elapsed) if cli_elapsed else None,
        "cli_elapsed_seconds_runs": [round(item, 6) for item in cli_elapsed],
    }


def _benchmark_scale(
    root: Path,
    records: int,
    runs: int,
    warmups: int,
    history_every: int,
    measure_cli: bool,
) -> dict:
    snapshot = load_snapshot(root)
    index = build_index(root, snapshot=snapshot, body_policy="metadata")
    return {
        "records": records,
        "manifests": index["summary"]["manifests"],
        "snapshots": index["summary"]["history_snapshots"],
        "transactions": _transaction_count(root),
        "history_every": history_every,
        "runs": runs,
        "warmups": warmups,
        "commands": [_measure(command, root, runs, warmups, measure_cli) for command in COMMANDS],
    }


def _git(*arguments: str) -> str:
    try:
        completed = subprocess.run(
            ["git", *arguments],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    except OSError:
        return ""
    return completed.stdout.strip() if completed.returncode == 0 else ""


def _disk_type(path: Path) -> str | None:
    """Best-effort filesystem name for the benchmark root."""
    try:
        mounts = Path("/proc/mounts").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    resolved = str(path.resolve())
    best = ""
    kind = None
    for line in mounts:
        parts = line.split()
        if len(parts) < 3:
            continue
        mount = parts[1]
        if (resolved == mount or resolved.startswith(mount.rstrip("/") + "/")) and len(mount) >= len(best):
            best = mount
            kind = parts[2]
    return kind


def _environment(root: Path) -> dict:
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "implementation": platform.python_implementation(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "cpu_count": os.cpu_count(),
        "disk": _disk_type(root),
    }


def _repository() -> dict:
    return {
        "commit": _git("rev-parse", "HEAD"),
        "describe": _git("describe", "--tags", "--always"),
        "dirty": bool(_git("status", "--porcelain")),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark local BioScroll project scans")
    parser.add_argument("--records", default="100", help="Comma-separated record counts")
    parser.add_argument("--runs", type=int, default=3, help="Timed runs per command (default: 3)")
    parser.add_argument("--warmups", type=int, default=1, help="Warm-up runs per command (default: 1)")
    parser.add_argument("--root", type=Path, help="Parent directory for an isolated benchmark run")
    parser.add_argument("--history-every", type=int, default=0,
                        help="Include an attachment, manifest and revision every N records (default: off)")
    parser.add_argument("--transactions", type=int, default=0,
                        help="Create N committed lifecycle transactions instead of revision snapshots")
    parser.add_argument("--no-cli", action="store_true", help="Skip whole-command CLI wall-clock timing")
    parser.add_argument("--out", type=Path, help="Write JSON benchmark report to this path")
    args = parser.parse_args()

    try:
        counts = [int(item) for item in args.records.split(",") if item.strip()]
    except ValueError:
        parser.error("--records requires comma-separated positive integers")
    if not counts or min(counts) < 1 or args.runs < 1 or args.warmups < 0:
        parser.error("Require positive record and run counts, and nonnegative warm-ups")
    if args.history_every < 0 or args.transactions < 0:
        parser.error("Require a nonnegative history interval and transaction count")
    if args.history_every and args.transactions:
        parser.error("Choose either --history-every snapshots or --transactions, not both")
    if args.transactions and args.transactions < len(counts):
        pass
    scales: list[dict] = []

    def run_scales(output_root: Path) -> None:
        for number, records in enumerate(counts):
            scale_root = output_root / f"records-{records}-{number}"
            _generate(scale_root, records, args.history_every, args.transactions)
            scales.append(
                _benchmark_scale(
                    scale_root,
                    records,
                    args.runs,
                    args.warmups,
                    args.history_every,
                    not args.no_cli,
                )
            )

    if args.root:
        args.root.mkdir(parents=True, exist_ok=True)
        output_root = Path(tempfile.mkdtemp(prefix="bioscroll-bench-", dir=args.root))
        run_scales(output_root)
    else:
        with tempfile.TemporaryDirectory(prefix="bioscroll-bench-") as temp_name:
            output_root = Path(temp_name)
            run_scales(output_root)

    report = {
        "schema_version": "1.1",
        "skill_version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(),
        "generated_at": dt.datetime.now(dt.UTC).isoformat(),
        "environment": _environment(output_root),
        "repository": _repository(),
        "parameters": {
            "records": counts,
            "runs": args.runs,
            "warmups": args.warmups,
            "history_every": args.history_every,
            "transactions": args.transactions,
            "cli": not args.no_cli,
        },
        "root": str(output_root),
        "history_every": args.history_every,
        "transactions": args.transactions,
        "includes_discovery": True,
        "scales": scales,
    }

    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text)
    failed = any(
        not item["success"] or not item["cli_success"]
        for scale in scales
        for item in scale["commands"]
    )
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())