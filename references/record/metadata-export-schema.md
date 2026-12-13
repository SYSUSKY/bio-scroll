# Metadata Export Schema

The metadata export is a local, read-only extraction used for ledgers, later review, or lightweight analysis. It does not upload record content by default.

## JSON structure

The JSON export has the following top-level fields:

- `schema_version`: current metadata schema version (1.3).
- `metadata_type`: `bio-scroll-metadata` for all exports from this release onward.
- `record`: front matter, parsed title, and record section headings.
- `resources`: rows extracted from the key-resource table.
- `specialized_tables`: non-empty rows from each declared operation table, with table id, title, section, columns, and row objects keyed by column name.
- `design`: extracted design summary fields.
- `manifest`: optional raw-data manifest object.

### Record fields

Common record header fields include `record_id`, `date`, `experiment_type`, `recorder`, `status`, `sample_ids`, `issue_id`, and `manifest_path`. The parsed `title` and `sections` are derived from the Markdown body.

### Resource fields

Resource rows use stable aliases for category, name, supplier, catalog/lot number, lot/clone, identifier, version/passage, working condition, species/type, validation, and notes.

### Specialized table fields

Each declared operation table exports `id`, `title`, `section`, `columns`, and `rows`. Rows are objects keyed by the table's column names; fully blank rows and unfilled template defaults are omitted. Tables not declared in the profile are not exported.

### Design fields

The design extraction covers experimental unit, replicates, randomization, blinding, controls, and statistics. Missing information is left empty rather than inferred.

### Manifest entries

Manifest entries retain record ID, sample ID, role, file path, file type, size in bytes, SHA-256 digest, processed-from source, software version, and notes.

## CSV outputs

When CSV export is selected, the script writes:

The default prefix is `<record>.metadata`, including for single sections.
For a single section, an explicit `--out` accepts a CSV filename or prefix.
For all sections, `--out` is a prefix. Exports refuse existing files and
preserve dots inside names.

- `*.record.csv`: one row with record header and design fields.
- `*.resources.csv`: one row per resource.
- `*.tables.csv`: one row per non-empty cell of a specialized table, with table id, section, row index, column, and value.
- `*.manifest.csv`: one row per manifest entry.

## Compatibility

Stable fields should not be removed or renamed without a schema-version bump. Empty optional values are exported as empty strings or empty structures. The source Markdown record remains the authoritative document; exported metadata is a derived snapshot.
