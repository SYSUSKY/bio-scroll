# Changelog

## 1.1.3 — 2026-12-13

- Refactored the implementation into the `bio_scroll` package: shared parsing lives in `core`, record services in `records`, exporters in `exporters`, protocol lookup in `protocols`, and release tooling in `release`.
- Kept every `scripts/*.py` path as a compatibility entry point for 1.2.x. Existing command names, arguments, stdout, exit codes, and JSON/CSV shapes are unchanged.
- Removed duplicate `parse_frontmatter`, `resolve_profile`, and `parse_tables` implementations. The CLI now calls services in process instead of spawning child scripts.
- Split the 975-line regression runner into domain modules under `tests/`; `run_regression.py` is now a thin orchestrator.
- Moved Word page, font, field, and table-style helpers into `bio_scroll/exporters/docx_style.py`; document assembly remains in `docx.py` with identical output.
- Added `python -m bio_scroll` as an equivalent project CLI entry point.
- Added `docs/refactor-1.1.3.md` with the package boundaries, dependency rules, and compatibility contract.
- Release staging now supports directory entries, so `bio_scroll/` ships as one reviewed package without weakening the release whitelist.

## 1.1.2 — 2026-12-13

- Finalized the 1.1.2 release after the 1.1.2rc1 preview.
- Excluded `doc_type: experiment-plan` files from project record discovery, so `bioscroll list/validate/rebuild` do not treat plans as records. `bioscroll init` now creates `experiments/`, `plans/`, `data/`, and `analysis/`.
- Added a shared resource schema for validation and metadata export. Instrument columns may use `型号`; reagent records accept `批号/克隆号` or `版本`; `export_metadata` uses the same aliases.
- Made the public lab inventory a generic anonymized reference. Removed the public-boundary/fingerprint/consent paragraph. Added optional `references/institution/lab-inventory.local.md`, which is excluded from release archives, preserved across updates, and read before the public inventory.
- Added regression coverage for plan filtering, resource aliases, local inventory preservation, release boundaries, manifest association, Unicode paths, duplicate IDs, and version consistency.
- Updated README, PREVIEW, and SKILL routing for 1.1.2.

## 1.1.2rc1 — 2026-12-13 · unpublished preview

- Check record identity, dates, duplicate IDs, sample membership and content digests across the record, manifest and export.
- Share Markdown parsers. Add JSON reports, project search, ledger rebuilding, manual revisions and project backups.
- Keep per-record IDs out of notebook headers and preserve strikethrough in Word.
- Stage only reviewed release paths. Keep private settings and templates across managed updates.
- Add portable regression cases and a Windows CI matrix. See PREVIEW.md for migration notes.

## 1.1.1 — 2026-12-12

- Fixed `update_skill.py`: `INSTALL_EXCLUDES` now applies only at the release root, so nested indexes such as `references/foundations/README.md` survive an in-place upgrade; cache exclusions remain recursive. Added an extracted-archive install regression that checks root exclusions, nested index retention, and `__pycache__` removal.
- Corrected the virus-waste inactivation wording in `cell-culture.md`: use a locally validated method for the target pathogen, with final effective concentration, contact time, and organic load; 75% ethanol is not a universal substitute for non-enveloped viruses.
- Corrected foundational science notes: PPP no longer carries a spurious ATP/NADH yield; `Km` is distinguished from `Kd` and `Vmax/Km` is no longer presented as a general cross-enzyme metric; Syn3.0 now records 149 genes with no assigned function.
- Corrected `nucleic-acid-prep.md`: TRIzol and TRI Reagent are no longer treated as one fixed protocol; the isopropanol volume is 0.5 mL per mL lysate, with product-specific phase-separation and manual checks.
- Qualified over-generalized statements in experimental design, RNA-seq, HCC immunology, cloning, ultracentrifugation, and RNAi notes (block size, multiple-comparison stringency, missing-data bias, Pearson assumptions, detection-rate promises, cohort-specific percentages, 1:100 scale-up, ultracentrifuge fill volume, and siRNA 5′ phosphorylation/IFN response).
- Added content guards in the regression suite for each corrected statement.
- `build_docx.py` now prints a post-export layout checklist based on the actual table column counts: wide tables, 6–7-column tables without width presets, page breaks, image-embedding limits, and PDF verification.
- Added `references/record/docx-layout-checklist.md`: concrete fixes for 16-column loading tables, 11-column resource tables, antibody/reagent tables, column-width post-processing with `python-docx`, page breaks, image placeholders, and PDF inspection.
- Routed the checklist from `SKILL.md` flow A (new record) and flow D (institutional template); updated the `references/record/` index.
- Added regression checks for the checklist output and reference file.

## 1.1.0 — 2026-12-12

- Added `references/foundations/`: six English foundational theory notes plus an index, covering molecular biology and gene expression, synthetic biology and enzyme engineering, cell metabolism and metabolic engineering, experimental design and statistics, transcriptomics and cell-based assays, and the tumor immune microenvironment.
- Notes are organized by knowledge type, anonymized, and generic; they contain no course/lecture provenance, institution names, author names, DOI, or internal identifiers.
- Added `SKILL.md` route L and a cross-link from `references/knowledge/index.md`; updated the bilingual README and `NOTICE.md` for scope and license.
- Added regression checks for note presence, English-only content, banned provenance terms, minimum substance, index completeness, and routing.

## 1.0.6 — 2026-12-12

- Removed the unverified “五段工作法” section and its source row from `references/writing/theory.md`; the remaining two checklists are now numbered 14–15.
- Reworded the section introduction so it no longer promises a “round-of-work” framework that the file does not document.
- No template, script, or record-schema changes.

## 1.0.5 — 2026-12-12

- Merged `README.zh-CN.md` into `README.md`. The page opens in English; a collapsed `<details>` block labelled 中文 holds the full Chinese version, so one file serves both languages without a second document to keep in sync.
- Removed the `简体中文` label; the toggle reads 中文 only.
- Updated regression checks: one README must contain both language sections, the 中文 toggle, no `简体中文` label, and no `README.zh-CN.md`.
- Removed `README.zh-CN.md` from the updater's install excludes.

## 1.0.4 — 2026-12-12

- Merged `LICENSE-CODE` and `LICENSE-DOCS` into a single root `LICENSE`: Part A is the full Apache-2.0 text (code, configuration, JSON), Part B is the full CC BY 4.0 text (original Markdown docs, templates, inventory). Licensing terms are unchanged; only the file layout is simpler.
- Updated `NOTICE.md`, both READMEs, and `SKILL.md` to point to the corresponding part of `LICENSE`.
- Updated the regression check: `LICENSE` must contain both full texts and the retired split files must not reappear.

## 1.0.3 — 2026-12-12

- Added `references/knowledge/rna-interference.md`: siRNA/shRNA mechanism, 19–21 nt duplex and 3′ overhang conventions, target-site selection, seed-region off-target screening, transfection controls, and troubleshooting for failed knockdown.
- Expanded `cell-culture.md` with transfection method selection and controls, incubator water-pan maintenance, reagent ownership/stocking, and virus-waste inactivation; sections renumbered accordingly.
- Expanded `electrophoresis.md` with lysis-buffer selection, SDS/DTT denaturation conditions, and a two-antibody stripping protocol (1 M NaCl, 37 °C, 30 min).
- Expanded `primary-cells.md` with collagenase IV/DNase I stock dilutions (1:80 and 1:40), lymph-node lymphocyte isolation, and a stepwise low-yield troubleshooting order.
- Expanded `ihc-if.md` with PAP/ABC/polymer/TSA signal amplification, fluorophore species pairing, wet mounting, paraffin vs frozen section boundaries, and section-defect troubleshooting.
- Expanded `molecular-cloning.md` with the four functional parts of a vector, pGL3 reporter variants, retrovirus/lentivirus/adenovirus/AAV comparison, shRNA cassette structure, and 1:500–1:1,000 scale-up inoculation.
- Expanded `lab-safety.md` with RCF/rpm conversion, small-tube speed limits, and an ultracentrifuge section covering balance tolerance, density-based speed derating, buckets, tube materials, vacuum release, and rotor care.
- Expanded `microscopy-imaging.md` with whole-slide imaging practice and light-source/switch-off rules; added section-defect troubleshooting.
- Expanded `data-management.md` with server/shared-storage upload rules and the principle that internal addresses and credentials stay out of public repositories.
- Updated `references/knowledge/index.md` with the new RNA-interference note and two additional workflow routes.
- Sources: 2025 new-student training materials, distilled and anonymized (no names, room numbers, internal addresses, or internal construct codes); manufacturer parameters are cited as manufacturer claims, not local validation.

## 1.0.2 — 2026-12-12

- Corrected the AM9738 inventory entry: it is Invitrogen TRI Reagent Solution, not TRIzol Reagent. The manual RNA purity range is recorded as A260/280 1.8–2.2; any local release threshold is kept separate from the manufacturer range.
- Corrected the 317275 DMSO entry to ACS Reagent Grade and removed the unsupported cell-culture-grade claim. Cell-freezing use requires local sterile handling/validation and batch-level documentation.
- Softened the P1112-03 plasmid yield wording: the advertised maximum is not a guaranteed yield; typical yield and column binding depend on copy number, input volume, and operation.
- Added regression negative cases that reject AM9738/TRIzol and 317275/“cell culture grade” fact mismatches.
- Added a top-level `LICENSE` dual-license index pointing to `LICENSE-CODE` and `LICENSE-DOCS`; third-party attribution remains in `NOTICE.md`.
- Clarified the inventory's anonymization wording and local-inventory boundaries; this entry is superseded by the 1.1.2 public inventory cleanup.
- Clarified the updater wording: the source is the configured GitHub update source, defaulting to `SYSUSKY/bio-scroll` and switchable by parameter.

## 1.0.1 — 2026-12-12

- Added `references/institution/lab-inventory.md`: an anonymized local inventory of 21 equipment entries across 15 categories, 13 recipes, and 10 commercial reagent/product entries, with catalog numbers, key handbook parameters, and source links.
- Corrected the DMEM recipe to a 1 L basis: 13.4 g SH30003.01 powder, 2.35 g HEPES (10 mM), 110 mg sodium pyruvate (1 mM), 3.7 g NaHCO₃ (44 mM), penicillin 100 U/mL, and streptomycin 100 µg/mL. Antibiotic volumes now depend on the stock concentration rather than a fixed 0.5 mL.
- Clarified that 10% TEMED means a 10% working dilution of the stock, not a 10% stock solution.
- Documented Q5 `CLN-04` as an external NEB CC BY 4.0 reference, not a local SOP; local high-fidelity PCR uses TOYOBO KOD One PCR Master Mix (KMM-101).
- Added the GitHub CLI (`gh`) and authentication requirement for update checks to both READMEs.
- Kept the private-repository wording because both remotes are still private; no top-level `LICENSE` index was added. The `v1.0.0` tag and release remain unchanged.

## 1.0.0 — 2026-12-12

- Promoted BioScroll to 1.0.0 as a fresh-install release. `VERSION`, `SKILL.md` metadata, release archive, and tag all use the same version.
- Packaged the license and metadata cleanup: BioScroll attribution in `LICENSE-CODE`, `LICENSE-DOCS`, and `NOTICE.md`; `requirements.txt` identifies the BioScroll runtime dependency; the frontmatter validator accepts the standard `compatibility` key.
- Bumped the metadata schema to 1.3. New exports use `bio-scroll-metadata` only, and `legacy_metadata_types` is removed.
- Removed the legacy `bio-record-*` asset lookup from the updater. Release assets use `bio-scroll-*` only.
- Removed pre-1.0.0 releases and tags. Changelog entries start at 0.9.0.

## 0.9.9 — 2026-12-12

- Renamed the project to **BioScroll / 生物卷轴**; the skill name and default repository are now `bio-scroll`. Display labels use `BioScroll` on OpenAI-facing metadata and `生物卷轴` on Doubao-facing metadata.
- Updated the skill title, README titles, prompts, documentation, protocol-rubric references, and release archive layout to the new name. Release archives now extract to `bio-scroll/`.
- Bumped the metadata schema to 1.2; all new exports use `bio-scroll-metadata`.
- Updated the updater for `SYSUSKY/bio-scroll` and `bio-scroll-*` release assets. Fresh installations use the new asset names only; the `bio-record-*` compatibility asset was removed from the release.
- Removed the pre-BioScroll releases and changelog entries before 0.9.0; older notes remain in Git history.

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

Earlier release notes are kept in Git history.
