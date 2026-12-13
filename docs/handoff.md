# Project Handoff Report

`handoff` produces a read-only summary for handing a project to another person or reviewer.

## Command

```bash
python -m bio_scroll handoff <project> [--json] [--strict]
```

## Sections

- **Records**: total records, finalized records, drafts, and other statuses.
- **History chain**: marker-linked snapshots, orphan directories, missing intermediate revisions, and pending transactions.
- **Ledger**: missing rows, unknown rows, path mismatches, and protected field conflicts.
- **Manifests**: associated and loose manifests, missing or tampered attachments, unresolved sample IDs.
- **Sidecars**: orphan final markers and orphan history directories.
- **Next actions**: only review-oriented recommendations; the report never repairs the project.

## Exit status

- The command exits `0` when no error-level issue is present.
- `--strict` also treats warnings as failures.
- The report does not delete files, rewrite records, merge ledgers, or merge manifests.
