# Ledger Reconciliation

`ledger reconcile` compares the local ledger with live records and produces a row-level dry-run plan before any file is written.

## Commands

```bash
# Read-only ledger check.
python -m bio_scroll ledger check <project> [--json] [--strict]

# Preview safe changes and conflicts.
python -m bio_scroll ledger reconcile <project> --dry-run [--json]

# Apply only safe changes after reviewing the plan.
python -m bio_scroll ledger reconcile <project> --apply [--json]
```

`--dry-run` and `--apply` are mutually exclusive. `--strict` makes `check` fail when the plan still contains safe changes or unknown rows, so it can be used as a clean-ledger gate before handoff.

## Safe changes

A reconciliation may safely add a missing ledger row or correct a path that resolves to the matching record. New rows inherit date, experiment type, recorder, and status from the record when available. Existing rows keep their position; new rows are appended; unknown and cancelled rows keep their relative order.

## Protected and conflicting fields

- The `备注` column and any custom columns are preserved.
- Cancelled IDs are retained as legacy rows and are not treated as missing records.
- Unknown rows, duplicate IDs, malformed IDs, duplicate headers, header-only rows, and row widths that differ from the header block `--apply` with stable `LEDGER_*` codes.
- A path that resolves to a different existing record is reported as `LEDGER_PATH_CONFLICT`; BioScroll does not silently rewrite it to the current record.
- Date, experiment type, recorder, and status differences remain conflicts unless `--sync-record-fields` is explicitly supplied.
- The plan records `ledger_sha256`. If the ledger changes between planning and `--apply`, the command returns `LEDGER_RECONCILE_STALE` instead of applying an old plan.

## Line endings and backups

The original line ending is detected and preserved: LF, CRLF, and CR are written back in the same style, and a UTF-8 BOM is retained when present.

When `--apply` succeeds, the previous ledger bytes are copied to `.bioscroll/ledger-backups/<timestamp>.csv`. The ledger itself is written atomically, so a failed write does not leave a partially written table.
