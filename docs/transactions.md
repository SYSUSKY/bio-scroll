# Transaction Recovery

BioScroll keeps local transaction records under `.bioscroll/transactions/`. These are plain JSON files, not a database, and every recovery command remains read-only unless `--apply` is supplied.

## Commands

```bash
# List transactions in a project.
python -m bio_scroll transaction status <project> [--json]

# Inspect one transaction without writing anything.
python -m bio_scroll transaction inspect <record.md> --transaction-id <id> [--json]

# Preview a rollback to the pre-transaction snapshot.
python -m bio_scroll transaction rollback <record.md> --transaction-id <id> --dry-run

# Apply a rollback only when the live state is still recognisable.
python -m bio_scroll transaction rollback <record.md> --transaction-id <id> --apply

# Complete a transaction only when live record, marker, and manifest digests match.
python -m bio_scroll transaction complete <record.md> --transaction-id <id> --apply
```

`--dry-run` and `--apply` are mutually exclusive. `inspect` exits `1` when it reports an error-level issue, so scripts can gate recovery on a clean inspection.

## State model

- `committed`: the lifecycle transition completed and all digests match.
- `pending`: a transaction manifest exists but has not reached the committed state.
- `aborted`: the operation failed or was rolled back after review.
- `recovery_required`: a snapshot or manifest indicates an interrupted operation.
- `unknown`: a legacy snapshot-only transaction has no transaction manifest.

Legacy snapshot-only transactions can be listed and inspected, but they cannot be rolled back or completed from a manifest.

## Safety rules

- Digests are computed from raw file bytes. CRLF and LF records therefore compare correctly across finalize, inspect, complete, and rollback.
- `inspect` compares the live record, final marker, and linked manifest against both `pre_state` and `intended_state`, and reports `live_matches` as `pre`, `intended`, or `neither`.
- `rollback` is allowed only when the live state matches the pre-state or the intended state and the pre-state snapshot still exists. If an external program appended to the record, changed the marker, or replaced the manifest, the command returns `TRANSACTION_CONFLICT` and does not write. There is no `--force` override; copy the file aside and reconcile it manually first.
- Recovery holds the project write lock only during application. A rollback verifies the pre-state version, revision metadata, record bytes, archived manifest when present, and saved marker before writing.
- `complete` checks the recorded digests and required snapshots. Finalization needs both revisions and a matching marker. Amendment needs its pre-state revision and an absent marker. Completion synchronizes the ledger before committing the transaction.
- A rollback restores the pre-transaction record bytes and final marker, then aligns the ledger status. It never deletes history snapshots. If ledger synchronization fails, the record and marker are still restored and the warning is reported instead of aborting halfway.
- Reports include `schema_version`, `live_matches`, and `warnings`; `transaction status` returns the same `1.0` envelope with a `transactions` array.
