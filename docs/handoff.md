# Project Handoff Report

`handoff` produces a read-only summary for handing a project to another person or reviewer. It never repairs the project.

## Command

```bash
python -m bio_scroll handoff <project> [--backup <archive.zip>] [--json] [--strict]
```

## Summary

The `summary` object reports record counts (`records`, `finalized`, `drafts`, `review_required`, `other`), manifest counts (`manifests`, `unlinked_manifests`, `invalid_manifests`), snapshots, transactions (`transactions`, `pending_transactions`), ledger conflicts, attachment issues, unresolved sample IDs, external links, orphan sidecars, backups, scan scope (`files_scanned`, `files_failed`, `scan_complete`), and error/warning/info counts.

`review_required` is a separate count rather than being folded into `other`. Unresolved sample IDs and external links are listed explicitly so a reviewer can act on them.

## Sections

- **doctor**: the project `doctor --deep` report, including missing or tampered attachments and chain checks.
- **history_chain**: marker-linked snapshots, orphan directories, missing intermediate revisions, and pending transactions.
- **ledger**: safe changes, conflicts, unknown rows, preserved custom columns, and the ledger digest.
- **manifests**: associated, loose, and invalid manifests.
- **unresolved_sample_ids** and **external_links**: manifest entries that still need an explicit sample ID, and `https://`, `http://`, or `link-only:` references that are not local files.
- **review_required**: records currently marked `待复核`, listed by record ID and path.
- **transactions**: transaction summaries and pending recovery items.
- **backup**: local ZIP and checksum counts, plus an optional external verification result. Local filenames alone never establish a verified backup.

## Check an external backup

```bash
python -m bio_scroll backup ../demo --out ../demo.zip
python -m bio_scroll handoff ../demo --backup ../demo.zip --strict --json
```

The archive must be outside the project. The check streams ZIP members and live files, compares their hashes and inventories, and never extracts or registers the archive. This can take time for large attachments. The report includes the archive name without its parent directory.

| `sections.backup.status` | Meaning |
| --- | --- |
| `unchecked` | No archive selected. Verification is optional. |
| `verified` | The selected archive passed verification and matches the current project. |
| `outdated` | The archive is valid but differs from the project. This warning fails strict mode. |
| `invalid` | The selected archive could not be verified. The check fails. |

`summary.backups` counts local ZIP files and any valid external archive checked. `summary.verified_backups` counts only a verified, matching external archive.

Ledger conflicts are normalized with `severity`, `field`, `location`, and a remediation hint, then de-duplicated against equivalent doctor issues. Text output uses a safe default if an older producer omits `severity`.

## Exit status

- The command exits `0` when no error-level issue is present.
- `--strict` also treats warnings as failures.
- The report does not delete files, rewrite records, merge ledgers, or merge manifests.
