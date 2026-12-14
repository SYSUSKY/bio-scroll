# Verified backups

BioScroll 1.5.3 writes a manifest into every new project backup and verifies it
on restore. The archive remains a normal ZIP file; the manifest is an extra
member named `backup-manifest.json`.

New archives are built in a temporary file, checked, and only then atomically
published. A failed backup therefore leaves no archive at the requested path.
The project write lock is held during backup, and runtime lock or in-progress
transaction directories are not included.

## What the manifest contains

```json
{
  "schema_version": "1.1",
  "format": "bioscroll-backup",
  "complete": true,
  "created_at": "2026-12-13T08:00:00Z",
  "directories": ["experiments", "plans", "data", "analysis"],
  "files": [
    {
      "path": "experiments/LAB-20261212-01.md",
      "size_bytes": 4210,
      "sha256": "..."
    }
  ]
}
```

Paths are relative to the backed-up project root and use forward slashes. Since 1.5.2
the optional `directories` list preserves the project layout, including empty
folders. Since 1.5.3 a new manifest must say `"complete": true`; schema 1.0
archives from 1.5.2 remain readable. Older backups without this list still
restore all file contents.
Files are sorted. Each project backup records its own creation time.

## Restore behavior

`restore` performs these checks before copying anything:

1. Every ZIP member path must stay inside the destination (no absolute paths
   and no `..`).
2. When `backup-manifest.json` exists, the archive member list must exactly
   match the manifest file list. Runtime lock and transaction paths are
   skipped with a warning.
3. Every file's uncompressed size and SHA-256 must match the manifest.
4. A schema 1.1 manifest must be marked `"complete": true`.
5. The restore destination must not already exist.

Extraction happens in a temporary sibling directory. Only after all checks and
extraction succeed is that directory renamed to the requested destination; a
failed restore leaves no partial destination behind.

A mismatch raises a `ValueError` with one of these codes:

- `BACKUP_MANIFEST_INVALID`
- `BACKUP_MANIFEST_MISMATCH`
- `BACKUP_SIZE_MISMATCH`
- `BACKUP_HASH_MISMATCH`

The manifest itself is not copied into the restored project.

## Legacy backups

Backups created before 1.2.3 have no manifest. They are not integrity-checked,
so 1.5.3 rejects them by default. Review the archive contents and then use:

```bash
python -m bio_scroll restore old-backup.zip ./restored --allow-legacy
```

This keeps old archives usable without letting a partial new backup silently
pass as a legacy archive. To gain per-file integrity checks, create a new
backup with 1.5.3 or later.

## Reserved name

`backup-manifest.json` is a reserved file name at the project root. `backup`
refuses to run if the project already contains that name, so a user file cannot
silently collide with the archive metadata.

## Read-only handoff verification

[Handoff](handoff.md) accepts an external archive with `--backup`. An unreadable or invalid archive returns `BACKUP_INVALID`. An archive that passes verification but differs from the project reports `BACKUP_OUTDATED` and fails under `--strict`. Runtime lock and in-progress transaction entries are ignored by the comparison; restore still skips them with an explicit warning.

## Related commands

```bash
python -m bio_scroll backup records/ --out ../records-backup.zip
python -m bio_scroll restore ../records-backup.zip ../records-restored
python -m bio_scroll doctor records/ --deep
```

`doctor --deep` verifies manifest files in the live project. `restore` verifies
the archive itself. Use both when moving a project between machines.
