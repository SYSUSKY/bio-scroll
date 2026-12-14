# Project doctor

BioScroll 1.2.3 adds `doctor`, a project-level integrity check for a directory of
records. BioScroll 1.3.1 adds grouped human-readable output, issue hints, and
copyable next steps. It complements strict record validation: `validate` checks the content
of each record, while `doctor` checks the relationships between records,
manifests, lifecycle markers, history snapshots, and the ledger.

In an initialized project, run doctor at the project root. All subdirectories
of `experiments/` share the root ledger, lock and daily ID sequence.
Existing secondary ledgers are read for reserved IDs and left untouched.
Back up and reconcile their notes and cancelled IDs before consolidation.

## Usage

```bash
# Structural checks only
python -m bio_scroll doctor records/

# Also verify every local manifest file's size and SHA-256
python -m bio_scroll doctor records/ --deep

# Treat warnings as errors, useful before handoff or release
python -m bio_scroll doctor records/ --strict

# Machine-readable report
python -m bio_scroll doctor records/ --json
```

The compatibility entry point is identical:

```bash
python scripts/bioscroll.py doctor records/ --deep --strict --json
```

`doctor` is read-only. It does not rewrite records, manifests, markers, or the
ledger, and it does not run a network request.

For a read-only project inventory without validation, use
[project-index.md](project-index.md) and the `list --json` / `search --json`
commands. For handoff-oriented aggregation, see [handoff.md](handoff.md);
transaction diagnosis and recovery are documented in [transactions.md](transactions.md).

## Human-readable output

The default output groups findings by record or project area. Errors come before
warnings and info inside each group, and groups containing errors come first.
When a finding has a `hint`, it is printed below the issue; common failures also
show a copyable `next` command.

```text
Doctor: /path/to/project
Summary: 2 records, 1 error, 1 warning, 0 info

Record: experiments/duplicate.md
  [Error] DUPLICATE_ID: LAB-20261212-01 appears in more than one record: experiments/example-record.md (experiments/duplicate.md)
    hint: Give each record a unique ID before handoff.
    next: python -m bio_scroll validate "/path/to/project" --strict

Ledger
  [Warning] LEDGER_MISSING: Records exist but no lab-ledger.csv was found
    hint: Run 'bioscroll rebuild' if the ledger was lost.
    next: python -m bio_scroll rebuild "/path/to/project/experiments" --out "/path/to/project/lab-ledger.csv"
```

`--json` is unchanged and remains the best interface for scripts. The optional
`hint` field is populated for more doctor codes, but no existing field or shape
changed.

## Checks

Structural checks (always on):

- Record identity: missing ID, malformed ID, and a date inside the ID that
  disagrees with `date`.
- Duplicate `record_id` values inside the same project.
- Finalized records without a marker, markers that cannot be read, a marker
  whose hash does not match the live record, and a status that disagrees with
  the marker.
- History snapshots with missing metadata, invalid metadata, an ID mismatch, a
  missing digest, a digest that no longer matches `record.md`, or an unfinished
  transaction state (`pending` / `recovery_required`). Finalized records with
  no history directory are reported.
- Manifest presence, readability, record-ID association, and sample
  association. Damaged JSON, a missing `entries` array, and a missing
  `record_id` are reported as invalid manifests. A manifest that exists but is
  not linked from any record is reported as `MANIFEST_UNLINKED` so it can be
  linked or reviewed for removal.
- `lab-ledger.csv` presence, required header columns, row width, duplicate
  IDs, read errors, path existence and ownership, status/date/recorder
  disagreements, absolute paths, record IDs that are not present in the
  project, and multiple ledger files.
- Duplicate front-matter keys are reported by record validation and also block
  finalization. `doctor` reports the same records through its record scan.
- One unreadable Markdown file does not abort the batch. Its error is recorded
  under `RECORD_FILE_UNREADABLE`; the summary counts scanned and failed files
  and marks `scan_complete` as false when any file could not be decoded.
- Orphaned final markers under `.bioscroll/final/` and orphaned history
  directories under `.bioscroll/history/`.

`--deep` adds manifest file checks and revision-chain checks:

- A missing local file (`PATH_MISSING`).
- A size mismatch (`SIZE_MISMATCH`).
- A SHA-256 mismatch (`HASH_MISMATCH`).
- An unreadable file (`FILE_UNREADABLE`).
- A final marker that does not point at a committed snapshot (`HISTORY_MARKER_UNLINKED`).
- A finalize or committed transaction whose pre/post snapshot is missing (`HISTORY_MISSING_INTERMEDIATE`). Equivalent issues already reported by the regular history scan are not counted twice.

Remote URLs are references only. BioScroll does not fetch or hash remote
content.

## Severity and exit codes

- `error`: a broken association or an integrity failure. The process exits 1.
- `warning`: a missing optional ledger or an orphaned artifact. The process
  exits 0 unless `--strict` is used.
- `info`: a neutral observation. It does not change the exit code.

`--strict` promotes warnings to errors before serialization and sets their
`severity` to `error`, matching `validate --strict`.

## JSON contract

```json
{
  "schema_version": "1.0",
  "root": "/absolute/path/to/records",
  "passed": false,
  "summary": {
    "records": 12,
    "files_scanned": 13,
    "files_failed": 1,
    "scan_complete": false,
    "history_snapshots": 18,
    "errors": 1,
    "warnings": 2,
    "infos": 0
  },
  "issues": [
    {
      "code": "HISTORY_HASH_MISMATCH",
      "severity": "error",
      "field": "history.sha256",
      "message": "Snapshot digest does not match record.md",
      "location": "LAB-20261212-01/20261213T090000000000Z",
      "hint": "Restore from a verified snapshot or document the change."
    }
  ]
}
```

`issues` uses the same serialized shape as the validation report. `location` is
relative to the scanned root. The schema is intentionally the same 1.0
envelope; `doctor` adds domain-specific codes but does not change existing
fields. The contract is published as
[`assets/doctor-report.schema.json`](../assets/doctor-report.schema.json); new
optional fields may appear in minor releases, existing fields keep their
meaning.

## Common codes

The full project-level code registry lives in [error-codes.md](error-codes.md);
record-content validator codes are documented with the record rules.

| Code | Meaning |
|---|---|
| `RECORD_FILE_UNREADABLE` | A Markdown record could not be decoded or read; other records still scan. |
| `RECORD_ID_MISSING` / `RECORD_ID_FORMAT` | The record has no ID or a malformed ID. |
| `RECORD_DATE_MISMATCH` | The date in the ID differs from `date`. |
| `DUPLICATE_ID` | Two records share one ID. |
| `FINAL_MARKER_MISSING` | A finalized record has no marker. |
| `FINAL_MARKER_INVALID` | The marker JSON or its fields are invalid. |
| `FINAL_HASH_MISMATCH` | The live file changed after finalization. |
| `FINAL_STATUS_MISMATCH` | `status` and the marker disagree. |
| `FINAL_MARKER_ORPHAN` | A marker has no matching record. |
| `HISTORY_*` | A snapshot is missing, malformed, mismatched, orphaned, or not linked to its marker. |
| `HISTORY_MISSING_INTERMEDIATE` | A finalize transaction or committed transaction manifest references a snapshot that is absent. |
| `MANIFEST_*` | The manifest is missing, unreadable, not associated with the record, not linked from any record, or has an unresolved sample ID. |
| `LEDGER_ROW_INVALID` / `LEDGER_HEADER_DUPLICATE` / `LEDGER_PATH_CONFLICT` | A ledger row has the wrong width, the header repeats a column, or a path resolves to another existing record. |
| `PATH_MISSING` / `SIZE_MISMATCH` / `HASH_MISMATCH` | A manifest file is absent or changed. |
| `LEDGER_*` | The ledger is missing, malformed, unreadable, duplicated, or inconsistent. |

## Recommended workflow

1. Run `doctor` after moving a project, before a handoff, and before a backup.
2. Run `doctor --deep` before archiving or publishing a dataset.
3. Run `doctor --strict` in a release or handoff gate when warnings should
   block acceptance.
4. If `doctor` reports a content problem rather than an association problem,
   run `validate <record> --strict` for field-level details.
