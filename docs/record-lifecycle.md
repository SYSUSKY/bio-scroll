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
- `finalize` writes two immutable snapshots under
  `.bioscroll/history/<record_id>/<timestamp>/`: one of the current draft before
  `status: 定稿` is written, and one of the finalized bytes afterwards.
- A successful finalization also writes a marker at
  `.bioscroll/final/<record_id>.json` containing the SHA-256 of the final file.
- `amend` verifies the marker and writes one snapshot of the final version,
  then removes the marker and changes the status to `待复核`. The author edits
  the record and finalizes it again when the revision is complete.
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

# Restore a comparison copy outside discovery
python -m bio_scroll restore-record records/experiment.md \
  --version 20261213T090000000000Z

# Refuse to restore if any snapshot fails verification
python -m bio_scroll restore-record records/experiment.md \
  --version 20261213T090000000000Z \
  --out ../comparison/experiment.restored.md --verify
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

### Comparing and verifying a restored copy

Omitting `--out` writes a byte-for-byte copy to
`.bioscroll/restored/<record_id>/<version>/<original-name>`. The command
prints its path. Use an explicit output outside the live project for a
standalone copy. A visible Markdown copy inside the project still carries
the original ID and will be detected as a duplicate. Relative links in a
comparison copy retain their original spelling.

## Export verification

Metadata JSON/CSV export and Word export run the same finalized-record
preflight before writing. A finalized record whose marker hash or linked
manifest no longer verifies cannot be exported as a verified final copy. The
export reports the marker or manifest issue code; use `amend --accept-drift` only
after the reviewed change is accepted, or supply `--allow-unverified` when the
export is intentionally an unverified working copy.

```bash
# Verified metadata export; stops on a finalized-record drift or manifest mismatch
python -m bio_scroll export --record records/experiment.md --out metadata.json

# Word notebook; same preflight applies to every input record
python -m bio_scroll word records/one.md records/two.md --compile --out notebook.docx
```

`--allow-unverified` marks the export as an unverified working copy: metadata
JSON carries `export_verification: {"status", "issues"}`, every metadata CSV row
gets `export_verification_status` and `export_verification_issues` columns, Word
adds a visible `【未核验副本】` notice, and the CLI prints an `Export verification:`
line to stderr. Status values are `verified`, `unverified_copy` (marker exists
but hash or manifest differs), `legacy_unverified` (declared `定稿` without a
marker) and `unfinalized` (normal draft). A declared-final record without a
marker needs `--allow-unverified` and reports `legacy_unverified`. Allowing the
export does not repair the marker, manifest, or record bytes.

## What is protected

Since 1.5.3 each finalization or amendment writes a transaction ID and an
initial `pending` state into both revision records. A completed operation marks
them `committed`; a failure before live bytes change marks them `aborted`; a
failure after the record or marker changed but before commit was confirmed
marks them `recovery_required`. Transaction state updates fail loudly with
`TRANSACTION_MANIFEST_MISSING` or `TRANSACTION_MANIFEST_INVALID`. Doctor reports `pending` or `recovery_required`
snapshots as unfinished transactions, not as successful revisions. An
`aborted` snapshot is advisory: `history --verify` and `restore-record
--verify` report it as info rather than fail, and the project index counts only
committed snapshots.

Since 1.6.0, finalization and amendment also write a transaction manifest under `.bioscroll/transactions/`. The manifest records pre- and intended-state digests, marker bytes, and snapshot references. Use `transaction inspect`, `transaction rollback`, and `transaction complete` after an interrupted operation; see [transactions.md](transactions.md). Since 1.6.1, recovery compares raw bytes, blocks rollback when the record, marker, or manifest no longer matches either pre-state or intended state, and preserves CRLF records through inspect, complete, rollback, and manifest-refresh snapshots.

Since 1.5.2, new markers include `manifest_sha256` for a declared manifest.
The finalized revision stores the exact bytes in `manifest.json`.
`doctor` and record validation flag a changed live manifest with
`FINAL_MANIFEST_MISMATCH`, even after data hashes have been recomputed.
Use `doctor --deep` to check the referenced files. `history --verify`
also verifies archived manifest bytes. Older markers certify the record only.
Review changes before using `amend --accept-drift`.

The commands preserve the original UTF-8 BOM and line endings. A failed
marker, snapshot or ledger write restores the live record and marker.
Completed snapshots remain available for review. Back up the project
before moving it or modifying files with other software.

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
