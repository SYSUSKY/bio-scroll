# Record lifecycle

BioScroll 1.2.0 added lifecycle commands for the moment a record moves from a
draft to a reviewed, immutable state. 1.2.3 adds snapshot verification and
`doctor` integration. Markdown remains the source of truth; Word is still an
output format.

## State model

```
草稿 / 待复核 / 补记  --finalize-->  定稿
        ^                              |
        |---------- amend -------------|
```

- `finalize` runs strict validation. It refuses to continue if any error remains.
- Before writing `status: 定稿`, BioScroll stores an immutable snapshot of the
  current draft under `.bioscroll/history/<record_id>/<timestamp>/`. After the
  final bytes are written, it stores a second snapshot of the finalized version.
- A successful finalization also writes a marker at
  `.bioscroll/final/<record_id>.json` containing the SHA-256 of the final file.
- `amend` verifies the marker, snapshots the final version, removes the marker,
  and changes the status to `待复核`. The author edits the record and finalizes it
  again when the revision is complete.
- `history` lists snapshots. `restore-record` copies one snapshot to a new file;
  it never overwrites the live record.

## Commands

```bash
# Finalize after strict validation
python -m bio_scroll finalize records/experiment.md \
  --author "Reviewer" --reason "Reviewed raw data and calculations"

# Reopen a finalized record for a correction
python -m bio_scroll amend records/experiment.md \
  --author "Recorder" --reason "Corrected the dilution factor"

# Recover after a reviewed edit made outside the lifecycle
python -m bio_scroll amend records/experiment.md \
  --author "Recorder" --reason "Accepted reviewed external edit" --accept-drift

# List revisions
python -m bio_scroll history records/experiment.md
python -m bio_scroll history records/experiment.md --json

# Verify every snapshot before restoring
python -m bio_scroll history records/experiment.md --verify
python -m bio_scroll history records/experiment.md --verify --json

# Restore a snapshot beside the live record, without overwriting it
python -m bio_scroll restore-record records/experiment.md \
  --version 20261213T090000000000Z \
  --out records/experiment.restored.md

# Refuse to restore if any snapshot fails verification
python -m bio_scroll restore-record records/experiment.md \
  --version 20261213T090000000000Z \
  --out records/experiment.restored.md --verify
```

`history --verify` checks that every snapshot directory contains readable
`revision.json` and `record.md`, that the metadata ID matches the live record,
and that the recorded SHA-256 matches the snapshot bytes. It returns 1 on any
error. `restore-record --verify` runs the same checks before copying a snapshot
and raises `HISTORY_VERIFICATION_FAILED` instead of restoring unverified data.

`history --json` without `--verify` keeps the original array shape. Adding
`--verify` returns an object with `schema_version`, `passed`, `revisions`, and
`issues` so automation can separate the listing from the verdict.

The compatibility wrapper `python scripts/bioscroll.py ...` exposes the same
commands as `python -m bio_scroll ...`.

## What is protected

The marker detects edits made outside the lifecycle:

```text
FINAL_HASH_MISMATCH: Record was modified after finalization; run 'bioscroll amend'
```

If the edit was intentional and has been reviewed, `amend --accept-drift` records
the current bytes as a new snapshot and unlocks the record. Without that flag,
`amend` refuses to hide an external edit.

If the marker is missing, validation still accepts older finalized records that
predate 1.2.0. This keeps existing projects usable. Re-finalizing an older record
creates a marker without changing its content.

`finalize` and `amend` never delete the live record. They write through a
temporary file and replace the record atomically. Snapshots are append-only:
BioScroll has no command that removes or rewrites them.

## Layout

```text
records/
├── experiment.md
└── .bioscroll/
    ├── final/
    │   └── LAB-20261212-01.json
    └── history/
        └── LAB-20261212-01/
            └── 20261213T090000000000Z/
                ├── record.md
                └── revision.json
```

`revision.json` records the author, reason, UTC time, record ID, status, source
file name, and SHA-256. The `.bioscroll` directory is excluded from record scans,
release packaging, and Word assembly.

Run [project doctor](project-doctor.md) when checking a whole project: it
verifies markers, snapshots, duplicate IDs, manifests, and the ledger together.

## Scope

This release does not add a visual interface, automatic Git commits, or a
multi-user approval workflow. Those remain separate decisions. The commands are
local, deterministic, and usable without a network connection.
