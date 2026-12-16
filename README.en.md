# BioScroll

**Biology Experiments: Records & Protocols**

[简体中文](README.md) | **English**

[Quick start & upgrade](docs/PREVIEW.md) · [Changelog](docs/CHANGELOG.md) · [Package boundary](docs/package-boundary.md) · [2.2 migration](docs/migration-2.0.md)

**2.2.3 · Stable release**　Python 3.11–3.15, local-only CLI. Use the bundled examples; keep outputs outside the skill directory.

Version 2.2.3 is the current stable release: a wet-lab skill with two modules — experimental records and result analysis, protocol lookup and experiment planning — plus a shared knowledge base, foundational theory notes, writing guidance, and reproducibility aids.

The core reads and writes local project files only: it does not call a model, and needs no database, server, account system, or GUI. The default Agent payload is separate from the source, tests, and independent evaluation package, and runtime dependencies stay light. **The behavior gate is not evaluated: zero real model runs have been executed and no real task set has been frozen. Software tests do not establish model behavior.**

## Three-minute quickstart

Run this from the skill directory and keep the demo project outside the program directory:

```bash
python -m pip install -r requirements.txt
python -m bio_scroll quickstart ../bioscroll-demo
```

`quickstart` copies one anonymous record with its manifest and a small sample TIF image, creates `experiments/`, `plans/`, `data/`, `analysis/`, and a ledger, runs strict validation, exports `example-record.docx`, and finishes with project `doctor --deep`. It refuses an existing target, never uses the network, never reads a local inventory, and never writes into the installation. After `Doctor: passed`, open `../bioscroll-demo/example-record.docx` and run the printed next command.

For an empty project, run `python -m bio_scroll init ../bioscroll-project`; it creates the four directories and an empty ledger, then prints the next command.

For scripts or an agent that need a project inventory, run `python -m bio_scroll list ../bioscroll-demo --json`; `search ../bioscroll-demo <query> --json` returns matching records, match positions, and context lines.

Read-only examples (no project is created):

```bash
python scripts/bioscroll.py validate references/examples --json
python scripts/bioscroll.py word references/examples/compliant-record.md -o ../demo.docx
```

You can also start from [docs/PREVIEW.md](docs/PREVIEW.md); keep every record project outside the program directory.

## Common commands

All of these read and write local project files only; they need no database, server, or GUI.

### Finalize and revise records

```bash
python -m bio_scroll finalize <record.md> --author <reviewer> --reason <reason>
python -m bio_scroll amend <record.md> --author <editor> --reason <reason>
python -m bio_scroll history <record.md> --verify
python -m bio_scroll doctor <record-directory> --deep
```

`finalize` validates again, saves an immutable snapshot, and writes a SHA-256 marker; `amend` keeps the finalized version and unlocks the record for review. `history --verify` checks every snapshot's metadata and SHA-256; `doctor` checks project-level IDs, final markers, snapshots, manifests, and the ledger. See [record lifecycle](docs/record-lifecycle.md) and [project doctor](docs/project-doctor.md).

### Transactions, ledger, and handoff

```bash
# List interrupted transactions; inspect, roll back, or mark complete
python -m bio_scroll transaction status ../bioscroll-project --json
python -m bio_scroll transaction inspect ../bioscroll-project/experiments/<record>.md --transaction-id <id> --json
python -m bio_scroll transaction rollback ../bioscroll-project/experiments/<record>.md --transaction-id <id> --dry-run
python -m bio_scroll transaction complete ../bioscroll-project/experiments/<record>.md --transaction-id <id> --apply

# Preview and safely apply the ledger; --strict requires a clean ledger
python -m bio_scroll ledger check ../bioscroll-project --strict --json
python -m bio_scroll ledger reconcile ../bioscroll-project --apply --json

# Generate a read-only handoff report without modifying the project
python -m bio_scroll handoff ../bioscroll-project --json

# One-line verdict: a Chinese handoff summary of at most 20 lines, blockers grouped by code
python -m bio_scroll handoff ../bioscroll-project --summary

# Compare an existing external backup with the project; no extraction, no write-back
python -m bio_scroll handoff ../bioscroll-project --backup ../project.zip --strict --json
```

## Features

### Module 1: Experimental records and result analysis

- Generate record skeletons from 30 record profiles (including a generic fallback) and validate required fields, reproducibility, and traceability chains.
- Render records, compiled notebooks, and institutional-template outputs to lab-format Word with Chinese text pinned to SimSun and Latin text/digits to Times New Roman at style and run level, so theme or template fonts cannot override the output.
- Organize observations, measurements, source file names, negative results, anomalies, and rework records.
- Help analyze missing signals, contamination, abnormal bands, invalid controls, and other issues, then propose verifiable next steps.
- Cover cell culture, primary cells, molecular cloning, PCR, protein expression and purification, flow cytometry, IHC/IF, microscopy and image analysis, plate-based functional assays, and lab safety.

### Module 2: Protocol lookup and experiment planning

- Search the local compliance catalog for open materials, linked sources, and applicable restrictions.
- Track protocol lifecycle status, review dates, superseding sources, and references that should be retained until records are checked.
- Compare methods, reagents, sample requirements, and risks before drafting experiment plans, pilot studies, or teaching SOPs.
- Use the design checklist to record experimental units, groups, replicates, controls, randomization, blinding, statistics, and exclusion rules.
- Use the knowledge base to check key parameters, common omissions, and troubleshooting paths before committing to a plan.

### Shared writing guidance

- A short, task-based guide for framing questions, structuring records, and writing discussions. Frameworks stay as checklists, not templates.
- A plain-language pass that removes filler, formulaic symmetry, and unsupported claims without touching numbers, units, sample sizes, or conclusions.
- A decision guide for question choice, risk levels, gate experiments, and stop rules, linked to the decision log.

### Foundational theory

- Six English notes on molecular biology and gene expression, synthetic biology and enzyme engineering, cell metabolism and metabolic engineering, experimental design and statistics, transcriptomics and cell-based assays, and the tumor immune microenvironment.
- Organized by knowledge type, focused on concepts, mechanisms, quantitative relationships, and decision rules; operational parameters stay in the knowledge base, protocols, and current manuals.

### Shared reproducibility aids

- Standardize antibodies, cells, plasmids, reagents, instruments, and software in a key-resource table with supplier, catalog/lot, clone/version, condition, validation, and optional identifiers.
- Specialized operation tables preserve donor/sample recovery, treatment matrices, reagent recipes, antibody/flow panels, plate maps, tissue extraction records, staining rounds, longitudinal observations, EM grids, and cloning/packaging recipes.
- Map experiment types to relevant reporting checklists: MIQE, MIFlowCyt, ARRIVE 2.0, REMBI, and basic MDAR items.
- Generate and verify a raw-data manifest with file role, path, type, size, SHA-256, and processed-file provenance.
- Run project-level `doctor` to check record IDs and dates, duplicate IDs, final markers, history snapshots, manifest association, the ledger, and orphaned artifacts. `--deep` verifies manifest file size and SHA-256; `--strict` promotes warnings to errors.
- Write `backup-manifest.json` into new backups and verify every file's size and SHA-256 on restore; backups without a manifest still restore through the compatibility path, but only with an explicit `restore --allow-legacy`.
- Compare an existing external ZIP with the project using `python -m bio_scroll handoff <project> --backup <archive.zip> --strict --json`. This reads both inventories without extracting the archive. Add `--summary` for a Chinese brief of at most twenty lines with the verdict, blockers grouped by code, and the next actions.
- Export record, resource, specialized-table, design, and manifest metadata as JSON or CSV for later ledger or analysis use.
- Keep records, analysis, raw data, protocols, and materials traceable through a lightweight project layout and ID convention.
- Emit a stable project index with `list --json` and structured search results with `search --json` for scripts, agents, and external tools.
- Keep the 16 Schema 1.x `evals/` cases as a source-only development set, and add an independent `bench/` for real-Agent answers, tool trajectories, before/after filesystem evidence, resources, and human review. B0/B1/B2/F distinguish the overall tool-plus-skill effect from the documentation increment over B2. Schema 1.x imports are development-only; mock runs are software tests. The source-only `bench/study-status.json` records that no real model matrix has run.
- Record method substitutions, invalid-control outcomes, excluded samples, thresholds, and analysis-scope decisions in an optional lightweight decision log; ordinary routine choices stay in the discussion. The log captures rationale, evidence, and follow-up review.
- Validate bundled profiles, reporting guidelines, design checklist, and protocol catalog schema, lifecycle values, and date formats.
- Check the configured GitHub update source (default `SYSUSKY/bio-scroll`) for a newer release; on 1.5.0 or newer, preview added, removed, and changed files with `--dry-run`, then install with a verified backup, and optionally keep only the newest backups with `--prune-backups`.
- Build separate `agent.zip` and `source.zip` artifacts from the source tree with fixed ZIP permissions and SHA-256 sidecars. The Agent payload manifest records every file's size, hash, license, and runtime necessity; tests, evals, bench, oracles, verifiers, and development caches stay out.

## Repository layout

- `SKILL.md`: main workflow and trigger rules for the skill.
- `docs/`: quick start, changelog, notice, validation, lifecycle, project doctor, project index, backup verification, and refactor notes.
- `scripts/`: record generation, strict validation, Word compilation, protocol lookup, knowledge search, planning, manifests, metadata export, configuration validation, and updates; the source artifact additionally contains AI evaluation and dual-package build tools.
- `assets/`: experiment-type profiles, anonymized legacy methods, reporting-guideline mapping, metadata schema, protocol catalog, and open materials.
- `references/`: recording rules, reproducibility checklist, result analysis, protocol planning, key-resource table, data manifest, decision log, project layout, generic anonymized equipment/reagent inventory with an optional local overlay, anonymized examples, knowledge base, foundational theory notes, and writing guidance.
- Source only: `tests/` regression fixtures and runner; `evals/` 16 development cases, rubric, and legacy templates; `bench/` independent real-Agent harness, Schema 2.0, synthetic software smoke task, and frozen-plan templates. None ships in the default Agent payload.
- Source repository/artifact only: `.github/workflows/ci.yml`: GitHub Actions workflow that runs Ruff, configuration/evaluation-pack/link/JSON validation, compilation, unit tests, and the regression suite on Python 3.11, 3.12, 3.13, 3.14, and 3.15, with a `ci-ok` summary over the full matrix; newer pushes to the same branch cancel stale runs, and pip downloads are cached.
- `agents/`: agent metadata configuration and optional role cards under `agents/roles/` (record writing, protocol planning, statistics and figure review, writing-theory advisor).

The repository root keeps only the skill entry point, READMEs, license, version, and dependency files; secondary documents live in `docs/`, and the release manifest lives in `scripts/`.

Layout notes live in [docs/refactor-1.1.3.md](docs/refactor-1.1.3.md); record lifecycle and validation reports are in [docs/record-lifecycle.md](docs/record-lifecycle.md) and [docs/validation-report.md](docs/validation-report.md); project-level checks and indexing are in [docs/project-doctor.md](docs/project-doctor.md) and [docs/project-index.md](docs/project-index.md).

## Requirements and examples

Install the Python dependencies listed in `requirements.txt`, then run the scripts from the skill directory. The record and analysis scripts require these Python packages; update checks additionally require GitHub CLI (`gh`) and a working GitHub authentication state. Examples:

```bash
python scripts/search_protocols.py --keyword "western blot"
python scripts/search_knowledge.py --list
python scripts/new_record.py --type "Western blot" --title "Record title" --recorder "Recorder" --outdir ./records
python scripts/manifest.py init --record ./records/<record>.md --out ./records/data-manifest.json
python scripts/manifest.py verify --manifest ./records/data-manifest.json
python scripts/export_metadata.py --record ./records/<record>.md --manifest ./records/data-manifest.json --out ./records/metadata.json
python scripts/export_metadata.py --record ./records/<record>.md --manifest ./records/data-manifest.json --format csv --out ./records/metadata
```

Single-section CSV exports default to `<record>.metadata.<section>.csv`. Pick a new output path for repeat exports.

Strict record and configuration validation (available in the default Agent payload):

```bash
python scripts/check_record.py <record.md> --strict
python scripts/validate_configs.py
```

Development checks below require the source artifact:

```bash
python scripts/check_evals.py
python scripts/check_links.py
python scripts/check_json.py
python tests/run_regression.py
python scripts/bioscroll_bench.py run --task bench/tasks/software-smoke --condition B0 --output /tmp/bioscroll-smoke
```

Release builds and the complete test suite require the development dependencies (runtime dependencies plus `jsonschema`):

```bash
python -m pip install -r requirements-dev.txt
```

Update checks (Agent payload) and dual-package builds (source artifact):

```bash
python scripts/update_skill.py --check
python scripts/update_skill.py --apply
python scripts/build_release.py --artifact all
```

## FAQ

- `quickstart` says the target exists: choose a new directory, or inspect and remove the old one yourself; the command never overwrites files.
- Word export fails: run `python -m pip install -r requirements.txt` and check that the output directory is writable.
- Windows console shows garbled Chinese output: switch the terminal to UTF-8. In CMD, run `chcp 65001`; in PowerShell, run `[Console]::OutputEncoding = [Text.Encoding]::UTF8`. Repository files are read and written as UTF-8; garbling is a terminal encoding-chain issue.
- Release verification: use `agent.zip` for installation and `source.zip` for development/evaluation, each with its own `.sha256`. A same-version rebuild in the same environment should match the corresponding official ZIP byte-for-byte; investigate a mismatch rather than editing the official digest.
- Word fields look stale: press `F9` in Word to update the table of contents and page fields; automatic update is enabled.
- Keep local equipment, catalog numbers, or recipes in `references/institution/lab-inventory.local.md`; do not edit the public inventory. The local file is excluded from release archives and preserved across updates.
- Multiple old ledgers: back up the project and reconcile notes and cancelled IDs before consolidating; upgrades never merge ledgers automatically.
- Auto-update: run `python scripts/update_skill.py --dry-run` to preview additions, retirements, overwrites, modified official files, and preserved paths, then `--apply`. If a locally modified official file is detected, `--apply` stops before changing the installation unless `--accept-official-overwrites` is supplied; the pre-update backup retains the old bytes. Bundled documentation follows the new version, while local configuration, private templates, and personal files are preserved; the installer verifies required files, runs config validation and a CLI smoke test, and rolls back on failure.
- Uninstall by deleting the standalone BioScroll copy. Record projects outside the program directory are unaffected; back up records, manifests, and history snapshots first.

## Material boundary

- `assets/protocol-library/corpus/open/` contains only redistributable open-license materials.
- `references/knowledge/` is an original synthesis of public manuals, standards, and anonymized training notes; it does not reproduce the source documents. See `docs/NOTICE.md` for provenance and limits.
- `references/foundations/` contains English foundational theory notes that reorganize concepts and mechanisms by knowledge type; it includes no paper citations or source files. Verify against textbooks, reviews, and primary literature before formal writing.
- Copyrighted materials, free-access web pages, and CC BY-NC-ND sources are retained as citations, links, and license judgments only; their text or PDFs are not copied into this repository.
- Third-party attribution, sources, and licenses are listed in `docs/NOTICE.md` and `assets/protocol-library/LICENSES/`.

## License

- Code, configuration, and JSON: Apache-2.0 (Part A of `LICENSE`).
- Original Markdown documents and templates: CC BY 4.0 (Part B of `LICENSE`).
- Third-party open materials retain their original licenses.

## Version

See `VERSION` for the current version.