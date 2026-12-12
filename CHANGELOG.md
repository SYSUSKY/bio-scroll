# Changelog

## 0.9.8 — 2026-12-12

- Moved the Chinese display name out of `SKILL.md`; `agents/openai.yaml` and `agents/doubao.yaml` remain the source for UI labels. `SKILL.md` now uses only generic frontmatter keys.
- Tightened the skill description: wet-lab records, result analysis, Protocol work, and experiment planning lead; writing-theory and de-AI-editing guidance are scoped as internal support for those tasks. The description is now under 600 characters.
- Renumbered the workflow map continuously from A to K: A new record, B rewrite/revision, C ledger and metadata, D institutional Word template, E result analysis, F Protocol lookup, G experiment planning, H teaching SOP, I knowledge lookup, J writing-theory check, K version check. Routing table, headings, and role-card references follow the new letters.
- Added `SKILL.md` frontmatter validation to `validate_configs.py`: allowed keys, hyphen-case name, description length, and angle-bracket checks. A regression test rejects `display_name` and other unexpected keys.
- Changed `update_skill.py` failure handling: a failed network, authentication, CLI, or release-asset check now prints the current version, states that a newer version may exist, and exits with status 1. It no longer reports a failed check as the latest version, and a local build ahead of the newest release is labeled separately.
- Added regression coverage for the failed update-check path and frontmatter validation.

## 0.9.7 — 2026-12-12

- Locked Word fonts for institutional-template output as well as built-in layouts: Chinese text uses 宋体, Latin text and digits use Times New Roman, and theme font attributes are removed from styles, runs, tables, headers, and footers while the template's layout is preserved.
- Added a regression fixture that fills a copied template and verifies every text run carries the explicit fonts.
- Activated the GitHub Actions workflow at `.github/workflows/ci.yml`; it runs configuration validation, compilation, and the regression suite on Python 3.11 and 3.13.
- Added protocol-map coverage for myeloid culture and multiplex IHC; the coverage matrix now tracks 29 specialized profiles and its gap list is numbered continuously.
- Documented metadata export `specialized_tables` and the long-format `*.tables.csv`; corrected table header shading and wide-table font-size documentation.
- Tightened record checks: flow-panel antibody tables require the species column only when clone and usage/test columns define a panel, and the procedure-section fallback no longer mistakes results, summaries, discussion, cautions, or anomaly sections for a procedure.

## 0.9.6 — 2026-12-12

- Restored Co-IP specialized operation tables: buffer/inhibitor recipe, transfection plasmids and reagents, IP antibody/beads, and wash/elution record.
- Split multiplex IHC into its own profile with sample matrix, antibody panel, reagent mix, per-round staining, and stripping tables; it no longer routes through the IHC/IF profile.
- Split myeloid culture into its own profile with donor plating, group/stimulation matrix, inhibitor dilution, plate layout, and multi-day morphology tables; fibroblast culture stays on the general cell-culture profile.
- Added a cell count/density column to the cell-culture status table.
- B and T cell profiles now include a material section, so their skeletons carry the standard resource table.
- Final-state records must fill each profile's specialized tables; an all-blank table is an error, while draft records get a warning.
- Metadata export schema 1.1 adds `specialized_tables` (id, title, section, columns, filled rows) and a long-format tables CSV; tables are matched by header and fall back to the bold table title for older records with custom columns.
- Resource extraction now recognizes only standard resource tables; Panel, recipe, and other operation tables are no longer duplicated as resource entries during validation and metadata export.
- Added regression coverage for Co-IP, multiplex IHC, and myeloid strict fixtures, plus a Word-export check that every declared specialized table reaches the generated document across all table-bearing profiles; updated the template index, field dictionary, and profile counts.

## 0.9.5 — 2026-12-12

- Restored original-lab-template specialized operation tables for supported wet-lab types: donor/sample recovery, treatment matrix, reagent dilution, antibody/flow panel, tissue extraction, plate/well layout, staining round, longitudinal observation, EM grid, and cloning/packaging recipe tables.
- Generated record skeletons now include the standard 11-column resource table in material sections; specialized tables remain attached to the section where the actual operation belongs.
- Extended the profile schema and validator to check table IDs, referenced sections, columns, and row widths; regression guards cover representative original-template profiles and malformed table configurations.
- Antibody recipe tables are no longer misread as antibody-panel tables: supplier, catalog, species, and dilution warnings apply to panel-style tables only.
- Updated shipped cell-culture fixtures and the compliant example for the new design-section layout and state log table.

## 0.9.3 — 2026-12-12

- Clarified the decision-log boundary: ordinary routine choices stay in the discussion section; the optional log records only method substitutions, invalid-control outcomes, excluded samples, thresholds, or analysis-scope decisions. The compliant example no longer opens a decision-log section for a routine continuation choice.
- WB loading layout follows the original lab template: a two-row table with a 1–15 well-position row and a sample-name row; per-well loading amount and condition remain in the steps or notes.
- Refined the WB profile: result figure and white-light/total-protein control are required; Marker dilution/usage and band naming are recorded every time; multi-membrane layout, crop area, sample volume + LB volume, and Strip tables are optional. First-run records keep detailed gel recipes and buffers; later repeats record only deviations from the first protocol.
- Audited the skill outside the knowledge base and fixed the issues found: both shipped example records now pass `check_record.py --strict` (manifest reference, title format, discussion order, statistics fields); `search_protocols.py` returns matches for the default query instead of zero and prints `limitations`; section numbering, line spacing, unit and style rules now agree across documents; the coverage matrix includes the microscopy profile; a regression guard keeps the shipped examples strict-clean; `manifest.py init` refuses to overwrite without `--force`, release extraction rejects unsafe archive paths, and a knockdown/knockout terminology slip is corrected.
- Added `references/knowledge/restriction-flanking-bases.md`: the NEB end-protection table distilled into a design rule (6 bp default, 6–8 bp for Golden Gate), a per-enzyme lookup from the current NEB chart, primer write-ups, failure triage, and the full legacy 2 h/20 h cleavage table (109 oligonucleotides, cross-checked 1:1 against the NEB source).
- Corrected facts found during a source check: transformation now follows the NEB 5-alpha protocol (30 s heat shock for 50 µl, 5 min ice, 950 µl SOC, 60 min outgrowth); chloramphenicol listed as 25–34 µg/ml; end-protection guidance in `molecular-cloning.md` and `pcr-variants.md` now points to the new note.
- Full knowledge-base fact check against manufacturer and safety sources: MTT read at 570 nm with 630 nm reference (was 490/570); centrifuge g-force limits quoted per tube type in `cell-culture.md` and `lab-safety.md`; gel-filtration column aspect ratio written as length:diameter 25:1–100:1 and G-75 range as 3–80 kDa; macrophage phenotype corrected to CD14⁺; bleach dilution restated as 1:10–1:5 of 5% stock; chemical-burn first aid now irrigates only, without neutralizers.
- Propagated the corrected values to the rest of the skill: the primer table in `molecular-cloning.md` now defaults to 6 bp, `lab-protocols.md` quotes the same heat-shock/outgrowth standard as the knowledge note, and a broken relative link in `protocol-planning.md` now points to `../analysis/result-analysis.md`.
- Regression tests cover the new note and its Golden Gate lookup.
- Generated Markdown record filenames use a slugged experiment type, so spaces do not appear in the output file name.

## 0.9.2 — 2026-12-12

- Rewrote unnecessary defensive negations as direct positive statements: scope disclaimers such as “does not replace the SOP / manual” now state the governing source instead; capability denials in the knowledge notes are phrased as limits or positive actions. Safety and integrity red lines are kept intact.
- Added three optional role cards under `agents/roles/`: record-writer, protocol-planner, and stats-figure-reviewer, each wired into flows A, G, and I in `SKILL.md`.
- Kept the `bio-record` name; agents platform metadata structure unchanged.
- Regression README simplification checks skip installed packages, where READMEs are excluded from the update copy.

## 0.9.1 — 2026-12-12

- Editorial pass: removed the identical “generic summary, not a single source, no original text copied” caveat from all 13 knowledge notes. The rule now lives once in `references/knowledge/index.md`.
- Renamed knowledge-note footers from “依据与边界” to “依据”; kept sources and file-specific limits only.
- Trimmed repeated hedging in `SKILL.md`, `theory.md`, `plain-language.md`, and `experiment-strategy.md`.

## 0.9.0 — 2026-12-12

- Added four molecular-biology knowledge notes distilled from anonymized course materials and public methods: nucleic acid preparation and quality assessment, electrophoresis and blotting, PCR variants and quantification, and library construction and screening.
- Extended the plasmid and protein-purification notes with end-protection bases for restriction digestion, DEAE cycling and gel-filtration practice.
- Added `references/writing/plain-language.md`, an operational guide to removing formulaic AI phrasing from Chinese records without changing numbers, units, sample sizes, significance, or conclusions.
- Added `references/writing/experiment-strategy.md` for question choice, risk levels, gate experiments, parameter fixing, and stop rules, linked to the decision log.
- Extended `references/writing/theory.md` with the five-stage working cycle, six design principles, and a five-category failure-attribution table.
- Simplified the writing-guidance section in both READMEs: framework names are no longer enumerated, pointers live in the reference files.
- Kept the knowledge-base quality gate: course slides contribute principles and parameters only, with instructors, institutions, course codes, and student lists removed.

## 0.8.3 — 2026-12-12

- Added an optional lightweight decision log for method choices, invalid-control outcomes, excluded samples, thresholds, and analysis-scope decisions, with rationale, evidence, and follow-up review fields.
- Added anonymized public examples: a compliant record, a failed-control record, a teaching SOP, and a before/after wording comparison.
- Added a microscopy and image-analysis record profile, knowledge note, and REMBI-aligned checklist covering magnification, channels, exposure, raw images, ROI/threshold settings, software version, and controls.
- Extended plan generation with a decision-record section and updated bilingual READMEs, reference indexes, field dictionary, and project-layout guidance.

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
