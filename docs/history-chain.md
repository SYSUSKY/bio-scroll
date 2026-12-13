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

- `HISTORY_MARKER_UNLINKED`: the finalized marker hash does not match any committed snapshot.
- `HISTORY_MISSING_INTERMEDIATE`: a finalization or amendment transaction is missing a pre- or post-state snapshot.
- `HISTORY_ORPHAN`: a history directory belongs to a record that no longer exists.
- `HISTORY_HASH_MISMATCH`, `HISTORY_MANIFEST_MISMATCH`, and `HISTORY_TRANSACTION_PENDING` are inherited from the existing history verification.

## Compatibility

Older finalized records may predate the snapshot history. They remain compatibility warnings, not hard errors. The chain is built on demand from local Markdown and JSON files; 1.6.0 does not introduce a search database or persistent search index.
