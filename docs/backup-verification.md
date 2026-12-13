# Verified backups

BioScroll 1.2.3 writes a manifest into every new project backup and verifies it
on restore. The archive remains a normal ZIP file; the manifest is an extra
member named `backup-manifest.json`.

## What the manifest contains

```json
{
  "schema_version": "1.0",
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
folders. Older backups without this list still restore all file contents.
Files are sorted. Each project backup records its own creation time.

## Restore behavior

`restore` performs these checks before copying anything:

1. Every ZIP member must be a file, not a directory or symlink.
2. The member path must stay inside the destination (no absolute paths and no
   `..`).
3. When `backup-manifest.json` exists, the archive member list must exactly
   match the manifest file list.
4. Every file's uncompressed size and SHA-256 must match the manifest.
5. The restore destination must not already exist.

A mismatch raises a `ValueError` with one of these codes:

- `BACKUP_MANIFEST_INVALID`
- `BACKUP_MANIFEST_MISMATCH`
- `BACKUP_SIZE_MISMATCH`
- `BACKUP_HASH_MISMATCH`

The manifest itself is not copied into the restored project.

## Legacy backups

Backups created before 1.2.3 have no manifest. They still restore with the
original CRC and path-traversal checks. This keeps existing archives usable. To
gain per-file integrity checks, create a new backup with 1.2.3 or later.

## Reserved name

`backup-manifest.json` is a reserved file name at the project root. `backup`
refuses to run if the project already contains that name, so a user file cannot
silently collide with the archive metadata.

## Related commands

```bash
python -m bio_scroll backup records/ --out ../records-backup.zip
python -m bio_scroll restore ../records-backup.zip ../records-restored
python -m bio_scroll doctor records/ --deep
```

`doctor --deep` verifies manifest files in the live project. `restore` verifies
the archive itself. Use both when moving a project between machines.
