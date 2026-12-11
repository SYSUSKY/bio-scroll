# Changelog

## 0.8.2 — 2026-12-12

- Added `scripts/update_skill.py` to check the SYSUSKY private repository for a newer release and install a verified, backup-preserving update when requested. Network or authentication failures fall back to an English latest-version message without blocking the workflow.
- Added `scripts/build_release.py` to stage a clean copy, run validation and regression tests, create the ZIP archive and SHA-256 checksum, and re-test the extracted package.
- Prepared a GitHub Actions workflow definition under `ci/workflow.yml` that runs configuration validation, compilation, and the regression suite on Python 3.11 and 3.13. Publishing it to `.github/workflows/` requires a token with the `workflow` OAuth scope.
- Added a versioned metadata schema and documentation for the JSON/CSV export fields.
- Expanded regression coverage for validator error cases, relative manifest initialization, metadata schema compatibility, and semantic version comparison.

## 0.8.1 — 2026-12-12

- Added a Word document generation smoke test to the regression suite.
- Extended configuration validation for catalog IDs, bundled paths, license/action consistency, tail sections, and profile-key references.
- Fixed manifest initialization so relative raw-data paths resolve against the record file directory.
- Clarified strict-mode semantics: errors and warnings block validation; suggestions are advisory and reviewed before finalization.
- Removed the unused direct `lxml` requirement; `python-docx` remains the only direct Python dependency.

## 0.8.0 — 2026-12-12

- Added `scripts/validate_configs.py` to check record profiles, reporting guidelines, design checklist, and protocol catalog schema, lifecycle values, and date formats.
- Expanded regression coverage for missing front matter, unknown plan source IDs, metadata CSV/JSON export, and bundled configuration validity.
- Made metadata resource and design extraction accept English aliases for bilingual or mixed-language records.
- Added an evidence-claim checklist to result analysis: evidence before claim, observation vs inference, traceable quantification, uncertainty, and retained negative/failed results.
- Converted validator diagnostic messages to English while preserving Chinese section names, placeholders, and record schemas.

## 0.7.0 — 2026-12-12

- Added `scripts/export_metadata.py` to export record header, resources, design items, and manifest entries as JSON or split CSV files.
- Added Protocol lifecycle fields to the local catalog: owner, review date, next review date, status, superseding source, and change note; search supports status and due-review filters.
- Added `assets/design-checklist.json` and `references/protocol/design-checklist.md` for experimental unit, groups, replicates, controls, randomization, blinding, statistics, and raw-data exclusion rules.
- Added lifecycle guidance in `references/protocol/protocol-lifecycle.md`, covering active, deprecated, superseded, archived states, review cadence, and reference-protection rules.
- Updated planning generation, record validation, regression fixtures, SKILL routing, bilingual READMEs, and version metadata.

## 0.6.0 — 2026-12-12

- Added a standard key-resource table for antibodies, cells, plasmids, reagents, instruments, and software, with supplier, catalog/lot, clone/version, condition, validation, and optional identifiers.
- Added `assets/reporting-guidelines.json` and concise checklist mappings for MIQE, MIFlowCyt, ARRIVE 2.0, REMBI, and basic MDAR items.
- Added `scripts/manifest.py` to initialize, verify, and export a raw-data manifest with file role, path, type, size, SHA-256, and processed-file provenance.
- Added project-layout and ID-traceability guidance, plus optional record header fields for issue ID, sample IDs, and manifest path.
- Added minimal regression fixtures and `tests/run_regression.py` for record validation, manifest verification, knowledge/protocol search, and planning smoke tests.
- Updated SKILL routing, field dictionary, reproducibility checklist, data-management guidance, bilingual README, and version metadata.

## 0.5.0 — 2026-12-12

- Added `references/writing/theory.md`: a compact guide to FINER, PICOT, SMART, Fisher's design principles, PDCA, ALCOA+, GLP, IMRaD, Gopen & Swan, MEAL, PDSA, 5 Whys/Ishikawa, and FAIR.
- Added `agents/roles/theory-advisor.md`: an optional writing-theory role for diagnosing plans, records, and discussion paragraphs.
- Added Flow K and lightweight theory checkpoints to record writing, experiment planning, and result analysis.
- Updated `SKILL.md`, `VERSION`, README files, and `NOTICE.md` to 0.5.0.
- No changes to record schemas, protocol catalog entries, or bundled third-party materials.

## 0.4.0 — 2026-12-11

- Added six record profiles: molecular cloning, PCR amplification, prokaryotic expression and purification, cell proliferation and toxicity, cell migration and invasion, and apoptosis detection.
- Added the wet-lab knowledge base under `references/knowledge/` and the `search_knowledge.py` helper.
- Added data-management guidance and anonymized institutional training notes.
