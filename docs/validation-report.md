# Structured validation reports

BioScroll 1.2.0 adds a stable machine-readable shape to `check_record.py --json`.
The human-readable output and the process exit code are unchanged.

## Contract

```json
{
  "schema_version": "1.0",
  "passed": false,
  "summary": {"records": 1, "errors": 1, "warnings": 0, "suggestions": 3},
  "records": [
    {
      "path": "records/experiment.md",
      "record_id": "LAB-20261212-01",
      "passed": false,
      "summary": {"errors": 1, "warnings": 0, "suggestions": 3},
      "errors": [
        {
          "code": "RESOURCE_FIELDS_MISSING",
          "severity": "error",
          "field": "resources",
          "message": "Resource 'Primary antibody' is missing: lot, working dilution"
        }
      ],
      "warnings": [],
      "suggestions": ["Design checklist: controls"]
    }
  ]
}
```

Every issue has `code`, `severity`, `field`, and `message`. `location` and
`hint` are optional and only appear when the validator can provide them.
`field` is a front-matter key, a Markdown section, or a logical field such as
`resources`; it is empty when the issue cannot be localized.

The JSON Schema is [assets/validation-report.schema.json](../assets/validation-report.schema.json).
Minor releases may add optional fields. Existing field names and meanings are
kept for the 1.x line.

## Common codes

| Code | Meaning |
|---|---|
| `FILE_NOT_FOUND` | The record path does not exist. |
| `FRONTMATTER_MISSING` | The opening and closing `---` block is missing. |
| `RECORD_ID_MISSING` / `RECORD_ID_FORMAT` | The record identifier is absent or malformed. |
| `RECORD_DATE_MISMATCH` | The date inside the record ID differs from `date`. |
| `FINAL_HASH_MISMATCH` | A finalized record changed after its marker was written. |
| `RESOURCE_FIELDS_MISSING` | A resource-table row omits required fields. |
| `SECTION_MISSING` | A profile-required section is absent. |
| `PROFILE_ITEM_MISSING` | A profile-required item is not stated. |
| `MANIFEST_*` | The data manifest is missing, malformed, or inconsistent with the record. |
| `DUPLICATE_ID` | The same `record_id` appears more than once in one validation run. |

Unrecognized legacy messages fall back to `RECORD_VALIDATION` with an empty
`field`. This fallback is intentionally retained for compatibility with custom
checks; new checks should emit a specific code.

## Strict mode

`--strict` promotes warnings to errors before serialization and sets their
`severity` to `error`. Suggestions remain suggestions and do not change the exit
code.

## Automation examples

```bash
python scripts/check_record.py records/*.md --strict --json > report.json
python - <<'PY'
import json
report = json.load(open("report.json", encoding="utf-8"))
for record in report["records"]:
    for issue in record["errors"]:
        print(record["path"], issue["code"], issue["field"])
PY
```
