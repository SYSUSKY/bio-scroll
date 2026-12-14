# Project index and search

BioScroll 1.4.0 adds machine-readable project inventory commands. They are
read-only and use the same record discovery rules as `validate`, `rebuild`, and
`doctor`: Markdown files with a `record_id` or `experiment_type`, excluding
`doc_type: experiment-plan` and files under dot directories.

## Commands

```bash
python -m bio_scroll list ../bioscroll-demo --json > project-index.json
python -m bio_scroll search ../bioscroll-demo "WB" --json > project-search.json
```

The human-readable forms keep the original tab-separated shape:

```bash
python -m bio_scroll list ../bioscroll-demo
python -m bio_scroll search ../bioscroll-demo "WB"
```

`list` and `search` never write to the project and never use the network.

## Index contract

```json
{
  "schema_version": "1.0",
  "root": "/path/to/project",
  "summary": {
    "records": 1,
    "files_scanned": 1,
    "files_failed": 0,
    "scan_complete": true,
    "draft": 1,
    "finalized": 0,
    "other": 0,
    "manifests": 1,
    "history_snapshots": 0
  },
  "records": [
    {
      "record_id": "LAB-20261212-01",
      "date": "2026-12-12",
      "experiment_type": "Western blot",
      "status": "草稿",
      "recorder": "Example",
      "title": "Example record",
      "path": "experiments/example.md",
      "manifest": "experiments/data-manifest.json",
      "manifest_exists": true,
      "finalized": false,
      "history_count": 0
    }
  ]
}
```

Fields:

- `path` is relative to the project root and always uses forward slashes.
- `manifest` is the declared path normalized against the record directory,
  relative to the project root when possible. It is empty when no manifest is
  declared.
- `manifest_exists` only checks presence. It does not validate ownership,
  entries, hashes, or sizes; use `doctor --deep` for that.
- `finalized` reflects `status: 定稿`, not the presence of a marker. Use
  `doctor` to check lifecycle markers.
- `history_count` counts readable snapshot directories for that record.
- `summary.draft` counts `草稿`; `summary.finalized` counts `定稿`; `other`
  includes `待复核`, `补记`, and missing or unknown status values.
- `summary.manifests` counts records that declare a manifest.
- `summary.history_snapshots` is the sum of `history_count`.
- `files_scanned` counts Markdown candidates visited by discovery;
  `files_failed` counts files that could not be read or decoded.
- `scan_complete` is true only when no scanned Markdown file failed. A failed
  file is omitted from `records`, but the other readable records remain indexed.

The JSON Schema is
[assets/project-index.schema.json](../assets/project-index.schema.json).
Minor releases may add optional fields; existing field names and meanings stay
stable in the 1.x line.

## Search contract

One match is returned per record. The first matching line, match offsets,
matched text, and one-line context on each side are reported.

```json
{
  "schema_version": "1.0",
  "root": "/path/to/project",
  "query": "WB",
  "summary": {"records": 2, "matches": 1},
  "matches": [
    {
      "record_id": "LAB-20261212-01",
      "date": "2026-12-12",
      "experiment_type": "Western blot",
      "status": "草稿",
      "path": "experiments/example.md",
      "title": "Example record",
      "line": 42,
      "excerpt": "WB 曝光 30 s，目的条带可见。",
      "match_count": 2,
      "matched_text": "WB",
      "match_start": 0,
      "match_end": 2,
      "context_before": "一抗孵育过夜。",
      "context_after": "二抗室温 1 h。"
    }
  ]
}
```

Search is a case-insensitive substring match over the full Markdown file,
including front matter. It is intended for local discovery, not full-text
ranking. The excerpt is whitespace-normalized; long lines are summarized around
the match instead of being truncated to a fixed prefix. Search reads file
content only: a string that appears only in a file path does not match. A blank
or whitespace-only query returns `SEARCH_QUERY_EMPTY` with exit code 1.

CLI options:

- `--context N`: matching-line context on each side; default `1`.
- `--limit N`: maximum matching records; default `20`.
- `--case-sensitive`: match case literally instead of folding case.

The JSON Schema is
[assets/project-search.schema.json](../assets/project-search.schema.json).

## Local performance benchmark

`scripts/benchmark_project.py` generates anonymous synthetic records and measures
the read-only list, search, doctor, history chain, and handoff scans. It records
median elapsed time, every timed run, Python allocation peak, RSS when available,
text/byte reads, cache hits, declared manifest count, committed history-snapshot
count, and committed transaction count.

Record paths and IDs are indexed in memory for one command. Duplicate IDs retain every matching path. History checks group committed transaction references once per project root. Handoff reuses the history and manifest scans for deep checks.

```bash
python scripts/benchmark_project.py --records 100,1000,10000 --runs 3 --out ../performance.json
python scripts/benchmark_project.py --records 1000 --history-every 10 --runs 3 --out ../with-history.json
python scripts/benchmark_project.py --records 100 --transactions 100 --runs 3 --out ../with-transactions.json
```

Schema 1.1 reports also record the interpreter, CPU and disk type, the git commit
and whether the tree was dirty, the exact arguments, one warm-up run, and the
wall-clock time of the whole CLI command, so a measurement can be reproduced from
the report alone. `--transactions` builds the third dataset with real
`finalize`/`amend` transactions instead of borrowing revision snapshots; it
generates records that pass strict validation and reconciles the ledger
afterwards. The target count is honoured where the lifecycle allows it, and the
report always states the count that actually reached disk.

The 1.10.0 measurements in `docs/benchmarks/performance-1.10.0.md` also record
what was measured and deliberately not changed: `handoff` reads each transaction
manifest twice and walks `.bioscroll/history` three times, but at 1,000
transactions that duplication stays below 10% of wall-clock time, so this release
keeps the simpler implementation.

Each date covers 99 sequential IDs. The timer starts before project discovery and excludes data generation. Compare only runs with matching settings and timing boundaries. The optional history interval creates a CSV, manifest and snapshot for every Nth record. `--root` retains generated data in a new isolated subdirectory for each run.

The benchmark runs entirely on local files and does not call the network. The
report schema is
[assets/performance-benchmark.schema.json](../assets/performance-benchmark.schema.json).
10,000-record runs are a local release check; the default CI matrix keeps small
record counts to avoid platform noise.

## Errors

Invalid input exits with code 1 and prints `PROJECT_NOT_FOUND` for a missing
directory or `SEARCH_QUERY_EMPTY` for a blank query. The same
`PROJECT_NOT_FOUND` guard applies to the other project-level commands
(`doctor`, `handoff`, `ledger`, `history --project`, `validate`). JSON output is
only printed for a successful scan; unreadable discovery files are counted in
the summary rather than aborting the whole index.

## Compatibility

`list --json` and `search --json` are new optional surfaces. The normal
tab-separated `list` and `search` output is unchanged; an empty search query
now returns `SEARCH_QUERY_EMPTY` with exit code 1 instead of listing every
record. `validate`, `doctor`, and lifecycle command behavior is unchanged. A
project with no records returns an empty `records` array and zero counts; it is
not an error for the index command. Since 1.5.4, one unreadable Markdown file
is isolated in the scan summary instead of failing the whole index.
