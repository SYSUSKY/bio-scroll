# Transaction Recovery

BioScroll 1.6.0 keeps local transaction records under `.bioscroll/transactions/`. These are plain JSON files, not a database, and every recovery command remains read-only unless `--apply` is supplied.

## Commands

```bash
# List pending, aborted, or legacy snapshot-derived transactions.
python -m bio_scroll transaction status <project> [--json]

# Inspect one transaction without writing anything.
python -m bio_scroll transaction inspect <record.md> --transaction-id <id> [--json]

# Preview a rollback to the pre-transaction snapshot.
python -m bio_scroll transaction rollback <record.md> --transaction-id <id> --dry-run

# Apply a safe rollback.
python -m bio_scroll transaction rollback <record.md> --transaction-id <id> --apply

# Complete a transaction only when live record, marker, and manifest digests match.
python -m bio_scroll transaction complete <record.md> --transaction-id <id> --apply
```

## State model

- `committed`: the lifecycle transition completed and all digests match.
- `pending`: a transaction manifest exists but has not reached the committed state.
- `aborted`: the operation failed or was rolled back after review.
- `recovery_required`: a snapshot or manifest indicates an interrupted operation.
- `unknown`: a legacy snapshot-only transaction has no 1.6.0 transaction manifest.

Legacy snapshot-only transactions can be listed and inspected, but they cannot be rolled back or completed from a manifest.

## Safety rules

- `rollback` restores the pre-transaction record bytes and final marker when those bytes are recorded. It never deletes history snapshots.
- `complete` does not repair missing markers, missing snapshots, or drifted records. It only closes a transaction whose current state already matches the intended state.
- The ledger status is aligned with the restored pre-transaction record during rollback; notes and custom columns are preserved.
- If the live record, marker, or manifest differs from both the pre-state and intended state, the transaction is reported as a conflict and no automatic action is taken.
