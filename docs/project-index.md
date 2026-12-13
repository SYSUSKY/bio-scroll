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
    "records": 2,
    "draft": 1,
    "finalized": 1,
    "other": 0,
    "manifests": 1,
    "history_snapshots": 3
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

The JSON Schema is
[assets/project-index.schema.json](../assets/project-index.schema.json).
Minor releases may add optional fields; existing field names and meanings stay
stable in the 1.x line.

## Search contract

One match is returned per record. The first matching line is reported.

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
      "excerpt": "WB 曝光 30 s，目的条带可见。"
    }
  ]
}
```

Search is a case-insensitive substring match over the full Markdown file,
including front matter. It is intended for local discovery, not full-text
ranking. The excerpt is whitespace-normalized and limited to 240 characters.
The search does not match a path unless the same text also appears in the file.

The JSON Schema is
[assets/project-search.schema.json](../assets/project-search.schema.json).

## Compatibility

`list --json` and `search --json` are new optional surfaces. Existing
`list`, `search`, `validate`, `doctor`, and lifecycle command behavior is
unchanged. A project with no records returns an empty `records` array and zero
counts; it is not an error for the index command.
