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

## Safe changes

A reconciliation may safely add a missing ledger row or correct a path that resolves to the matching record. New rows inherit date, experiment type, recorder, and status from the record when available.

## Protected and conflicting fields

- The `备注` column and any custom columns are preserved.
- Cancelled IDs are retained as legacy rows and are not treated as missing records.
- Unknown rows, duplicate IDs, malformed IDs, and row-width or header problems block `--apply`.
- Date, experiment type, recorder, and status differences remain conflicts unless `--sync-record-fields` is explicitly supplied.

## Backup

When `--apply` succeeds, the previous ledger bytes are copied to `.bioscroll/ledger-backups/<timestamp>.csv`. The ledger is written atomically and preserves UTF-8 BOM when the original file had one.
