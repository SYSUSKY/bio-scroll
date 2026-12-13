# History Chain

The history chain connects live records, finalized markers, raw-data manifests, and immutable revision snapshots.

## Commands

```bash
# Show the record revision chain and marker-linked snapshot.
python -m bio_scroll history index <record.md> [--json]

# Analyze every live record and orphan history directory in a project.
python -m bio_scroll history --project <project> [--json]
```

## Reported issues

- `HISTORY_MISSING_INTERMEDIATE`: a finalize transaction is missing its pre- or post-state snapshot, or a committed transaction manifest references a snapshot that is no longer on disk.
- `HISTORY_MARKER_UNLINKED`: the final marker does not point at any committed snapshot.
- `HISTORY_ORPHAN`: a history directory belongs to a record that no longer exists.
- `HISTORY_HASH_MISMATCH`, `HISTORY_MANIFEST_MISMATCH`, and `HISTORY_TRANSACTION_PENDING` are inherited from the existing history verification.

## Compatibility

Older finalized records may predate the snapshot history. They remain compatibility warnings, not hard errors. Snapshots are sorted by version and carry `previous_version` / `next_version` so the chain can be followed without guessing. A finalize transaction writes both pre- and post-state snapshots; an amend transaction writes its pre-state snapshot, and the live record is the post-state until the next finalize. `doctor --deep` reuses the same checks and reports `HISTORY_MARKER_UNLINKED` and `HISTORY_MISSING_INTERMEDIATE` without double-counting equivalent issues. The chain is built on demand from local Markdown and JSON files; 1.7.0 shares a read-only in-memory snapshot and does not introduce a search database or persistent search index.
