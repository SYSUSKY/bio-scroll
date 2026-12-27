# Error code registry

This registry lists the project-level relationship error codes emitted by `doctor`,
`history`, `ledger`, `manifest`, `transaction`, `plan`, and `handoff`. Codes for record
content validation (for example missing sections, placeholders, or vague procedure
text) are reported by the record validator and documented with the record rules;
they are not listed here. Backup codes live in `docs/backup-verification.md` (`BACKUP_*`),
search/index codes in `docs/project-index.md`, and evaluation codes in
`docs/eval-evidence.md` (`EVAL_*`, `REPORT_WRITE_ERROR`).

The test suite scans the Python source for codes matching the domain prefixes
below plus the standalone codes listed under "Finalization", and fails if an
emitted code is missing from this registry, so new codes must be added here when
they are introduced. The scan accepts both single- and double-quoted literals.

## Finalization

`FINAL_*` covers marker, hash, manifest, and status checks. `FINALIZATION_BLOCKED`
is the standalone code emitted when strict validation blocks a finalize request;
it belongs to this family even though it does not use the `FINAL_` prefix.

| Code | Meaning |
| --- | --- |
| `FINAL_MARKER_MISSING` | A finalized record has no final marker. |
| `FINAL_MARKER_INVALID` | The marker JSON or its required fields are invalid. |
| `FINAL_HASH_MISMATCH` | The live record changed after finalization. |
| `FINAL_STATUS_MISMATCH` | The record status and the marker disagree. |
| `FINAL_MANIFEST_MISMATCH` | The finalized record's manifest hash or link does not match. |
| `FINAL_MARKER_ORPHAN` | A marker has no matching record. |
| `FINALIZATION_BLOCKED` | The record cannot be finalized; see the validation report. |

## Revision history (`HISTORY_*`)

| Code | Meaning |
| --- | --- |
| `HISTORY_ORPHAN` | A history directory or snapshot is orphaned from its record. |
| `HISTORY_MARKER_UNLINKED` | The final marker does not point at a committed snapshot. |
| `HISTORY_MISSING_INTERMEDIATE` | A finalize or committed transaction references a pre/post snapshot that is absent. |
| `HISTORY_HASH_MISMATCH` | A snapshot hash does not match its stored digest. |
| `HISTORY_HASH_MISSING` | A snapshot digest is missing. |
| `HISTORY_ID_MISMATCH` | Snapshot metadata `record_id` disagrees with the record or directory. |
| `HISTORY_MANIFEST_MISMATCH` | The committed transaction manifest hash does not match. |
| `HISTORY_METADATA_MISSING` | Snapshot metadata is absent. |
| `HISTORY_METADATA_INVALID` | Snapshot metadata is malformed. |
| `HISTORY_STATE_INVALID` | A snapshot state is not one of the valid history states. |
| `HISTORY_TRANSACTION_PENDING` | A snapshot is tied to a still-pending transaction. |
| `HISTORY_TRANSACTION_ABORTED` | A snapshot is tied to an aborted transaction. |
| `HISTORY_VERIFICATION_FAILED` | Snapshot hash verification failed. |
| `HISTORY_MISSING` | An expected history snapshot is absent. |
| `HISTORY_VERSION_NOT_FOUND` | The requested history version does not exist. |
| `HISTORY_VERSION_AMBIGUOUS` | The requested history version matches more than one snapshot. |

## Ledger (`LEDGER_*`)

| Code | Meaning |
| --- | --- |
| `LEDGER_MISSING` | Records exist but no `lab-ledger.csv` was found. |
| `LEDGER_MULTIPLE` | More than one ledger was found in the project. |
| `LEDGER_READ_ERROR` | The ledger cannot be decoded or read. |
| `LEDGER_DUPLICATE_ID` | Multiple live records or ledger rows share a record ID. |
| `LEDGER_FIELD_CONFLICT` | A ledger field conflicts with the matching record. |
| `LEDGER_DATE_MISMATCH` | The ledger date disagrees with the record experiment date. |
| `LEDGER_STATUS_MISMATCH` | The ledger status disagrees with the record status. |
| `LEDGER_RECORDER_MISMATCH` | The ledger recorder disagrees with the record recorder. |
| `LEDGER_HEADER_DUPLICATE` | The header repeats a column. |
| `LEDGER_HEADER_INCOMPLETE` | A required header column is missing. |
| `LEDGER_ID_MISSING` | A ledger row has no record ID. |
| `LEDGER_ID_UNKNOWN` | A ledger row references a record that does not exist. |
| `LEDGER_INVALID` | The ledger row or content is invalid. |
| `LEDGER_PATH_MISSING` | The record path in a ledger row is missing. |
| `LEDGER_PATH_MISMATCH` | The ledger path does not match the record path. |
| `LEDGER_PATH_ABSOLUTE` | The ledger path is absolute where a relative path is expected. |
| `LEDGER_PATH_CONFLICT` | The ledger path resolves to another existing record. |
| `LEDGER_ROW_INVALID` | A row has the wrong width or header mismatch; reconcile `--apply` is blocked. |
| `LEDGER_CONFLICT` | Generic ledger conflict surfaced to the handoff report. |
| `LEDGER_RECONCILE_CONFLICT` | Conflicts remain; reconcile `--apply` is blocked. |
| `LEDGER_RECONCILE_STALE` | The ledger changed after the plan was built; rebuild the plan. |

## Manifest (`MANIFEST_*`)

| Code | Meaning |
| --- | --- |
| `MANIFEST_MISSING` | A declared manifest file is absent. |
| `MANIFEST_UNREADABLE` | The manifest cannot be decoded. |
| `MANIFEST_EXISTS` | The manifest output path already exists; use `--force` to overwrite. |
| `MANIFEST_OUTPUT_INPUT_CONFLICT` | The manifest path is the same file as the source record; choose another `--out`. |
| `MANIFEST_FORMAT` | The manifest JSON shape does not match the expected structure. |
| `MANIFEST_INVALID` | The manifest content is invalid. |
| `MANIFEST_ID_MISSING` | A manifest entry or record ID is missing. |
| `MANIFEST_ID_MISMATCH` | The manifest record ID does not match the record. |
| `MANIFEST_PATH_MISMATCH` | A manifest entry path does not resolve under the manifest directory. |
| `MANIFEST_SAMPLE_UNRESOLVED` | An entry sample ID is not resolved or assigned. |
| `MANIFEST_UNLINKED` | A manifest is not linked from any record. |
| `MANIFEST_EMPTY` | The manifest has no recognizable entries. |
| `MANIFEST_READ_ERROR` | A generic manifest read error occurred. |
| `MANIFEST_ALREADY_LINKED` | The record already links to another manifest. |
| `MANIFEST_CHANGED` | The manifest changed; retry after reviewing the manifest. |
| `MANIFEST_DUPLICATE_PATH` | Multiple entries resolve to the same normalized file path; resolve the ambiguity before refreshing or validating. |
| `MANIFEST_MANUAL_CONFLICT` | Manual manifest fields conflict; review before applying the refresh. |
| `MANIFEST_REFRESH_FINALIZED` | A finalized record cannot be refreshed; amend it first. |
| `MANIFEST_REFRESH_TARGET` | Provide `--out` or link an existing manifest before refreshing. |
| `MANIFEST_UNRESOLVED` | Assign `sample_id` before applying the manifest refresh. |

## Transaction (`TRANSACTION_*`)

| Code | Meaning |
| --- | --- |
| `TRANSACTION_CONFLICT` | The live state conflicts with recovery, or the saved revision or marker failed verification. |
| `TRANSACTION_MANIFEST_MISSING` | The committed transaction manifest is absent. |
| `TRANSACTION_MANIFEST_INVALID` | The committed transaction manifest is malformed. |
| `TRANSACTION_PENDING` | An unfinished transaction remains open. |
| `TRANSACTION_FORMAT` | The transaction manifest must be a JSON object. |
| `TRANSACTION_STATE_INVALID` | The transaction state is invalid. |
| `TRANSACTION_NOT_FOUND` | The requested transaction ID was not found. |
| `TRANSACTION_NOT_COMPLETABLE` | The live state does not match the intended committed state. |

## Draft plan (`PLAN_*`)

| Code | Meaning |
| --- | --- |
| `PLAN_DATE_INVALID` | The plan date is not a valid `YYYY-MM-DD` date. |
| `PLAN_SOURCE_NOT_FOUND` | One or more referenced Protocol catalog IDs do not exist. |

## CLI guard and envelope codes

These codes are not project-relationship checks, but they are part of the
machine-readable CLI contract and are stable for automation.

| Code | Meaning |
| --- | --- |
| `PROJECT_NOT_FOUND` | A project-level command was given a path that is not an existing directory. |
| `RECORD_REQUIRED` | A record-level command was given a directory; pass the record file instead. |
| `FILE_NOT_FOUND` | The target file does not exist. |
| `FILE_SYSTEM_ERROR` | The filesystem rejected the request (for example a path is a directory or unreadable). |
| `OUTPUT_EXISTS` | A requested output already exists and `--force` was not supplied. |
| `OUTPUT_CONFLICT` | The output path is also an input or a protected file. |
| `NO_RECORDS` | `validate` found no records to check. |
| `VALUE_ERROR` | A validation error was raised without a more specific code. |
| `INTERNAL_ERROR` | An unexpected internal failure occurred. |
| `REPORT_WRITE_ERROR` | `check_evals.py --report-md` could not write the report. |

### Known plain-text exits

A few legacy paths predate the envelope and intentionally keep their original
exit behavior; they are documented exceptions rather than missing codes:

- `new` (`records/create.py`) prints `Error: ...` and exits 2 for invalid input.
- `word` (`exporters/docx.py`) exits 2 for a missing template, config, or input.
- `search_protocols.py` and `search_knowledge.py` exit 1 with a plain message when
  the catalog, knowledge directory, or category is absent.
