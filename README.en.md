# BioScroll

**Biology Experiments: Records & Protocols**

[Chinese](README.md) | **English**

[Quick start](docs/PREVIEW.md)

**2.2.4 · Stable release**

Version 2.2.4 is a local CLI for wet-lab biology: experimental records and result analysis, protocol lookup, and experiment planning. It does not call a model and needs no database or GUI. **The behavior gate is not evaluated: zero real model runs have been executed; passing software tests does not establish model behavior.**

## Three-minute quickstart

Run this from the skill directory and keep the demo project outside the program directory:

```bash
python -m pip install -r requirements.txt
python -m bio_scroll quickstart ../bioscroll-demo
```

`quickstart` copies an anonymous example, creates directories and a ledger, runs strict validation, exports `example-record.docx`, and runs `doctor --deep`. It refuses an existing target, never uses the network, and never writes into the installation.

For an empty project, run `python -m bio_scroll init ../bioscroll-project`. Use `list --json` for a project inventory and `search ../bioscroll-demo <query> --json` for search.

Read-only examples (no project is created):

```bash
python scripts/bioscroll.py validate references/examples --json
python scripts/bioscroll.py word references/examples/compliant-record.md -o ../demo.docx
```

## Common commands

### Finalize and revise records

```bash
python -m bio_scroll finalize <record.md> --author <reviewer> --reason <reason>
python -m bio_scroll amend <record.md> --author <editor> --reason <reason>
python -m bio_scroll history <record.md> --verify
python -m bio_scroll doctor <record-directory> --deep
```

`finalize` validates and saves an immutable snapshot; `amend` keeps the finalized version and unlocks the record for review. `history --verify` and `doctor --deep` check snapshots and project consistency. See [record lifecycle](docs/record-lifecycle.md) and [project doctor](docs/project-doctor.md).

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

# Read-only handoff report; --summary prints a Chinese summary; --backup verifies an external backup
python -m bio_scroll handoff ../bioscroll-project --json
python -m bio_scroll handoff ../bioscroll-project --summary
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
- `doctor` checks project-level IDs, dates, duplicate IDs, final markers, history snapshots, manifest association, the ledger, and orphaned artifacts; `--deep` verifies manifest file size and SHA-256, and `--strict` promotes warnings to errors.
- Write `backup-manifest.json` into new backups and verify every file's size and SHA-256 on restore; backups without a manifest require `restore --allow-legacy`.
- Export record, resource, specialized-table, design, and manifest metadata as JSON or CSV; emit a project index with `list --json` and search results with `search --json`.
- Keep records, analysis, raw data, protocols, and materials traceable through a lightweight project layout and ID convention; use an optional decision log for method substitutions, invalid-control outcomes, exclusions, thresholds, and analysis scope.
- Validate bundled profiles, reporting guidelines, design checklist, and protocol catalog schema, lifecycle values, and date formats.
- Check the configured GitHub update source (default `SYSUSKY/bio-scroll`) for a newer release; on 1.5.0 or newer, preview with `--dry-run`, then install with a verified backup, and optionally keep only the newest backups with `--prune-backups`.
- Keep the 16 Schema 1.x `evals/` cases as a source-only development set, and an independent `bench/` for real-Agent answers, tool trajectories, before/after filesystem evidence, resources, and human review; B0/B1/B2/F separate the overall tool-plus-skill effect from the documentation increment over B2. The source-only `bench/study-status.json` records that no real model matrix has run.
- Build `agent.zip` and `source.zip` with SHA-256 sidecars; the Agent payload manifest records file size, hash, license, and runtime necessity, and excludes tests, evals, bench, oracles, verifiers, and development caches.

## Repository layout

- `SKILL.md`: main workflow and trigger rules for the skill.
- `docs/`: quick start, changelog, package boundary, record lifecycle, project checks, and related documents.
- `scripts/`: generation, validation, Word compilation, search, planning, manifests, export, configuration validation, and updates; the source artifact adds evaluation and build tools.
- `assets/`: experiment-type profiles, reporting-guideline mapping, metadata schema, protocol catalog, and open materials.
- `references/`: recording rules, reproducibility checklist, result analysis, protocol planning, key-resource table, data manifest, decision log, knowledge base, foundational theory notes, writing guidance, and anonymized examples.
- `agents/`: agent metadata and optional role cards.
- Source only: `tests/`, `evals/`, `bench/`, and `.github/workflows/ci.yml`; none ships in the default Agent payload.

## Requirements and examples

```bash
python -m pip install -r requirements.txt

python scripts/search_protocols.py --keyword "western blot"
python scripts/search_knowledge.py --list
python scripts/new_record.py --type "Western blot" --title "Record title" --recorder "Recorder" --outdir ./records
python scripts/manifest.py init --record ./records/<record>.md --out ./records/data-manifest.json
python scripts/manifest.py verify --manifest ./records/data-manifest.json
python scripts/export_metadata.py --record ./records/<record>.md --manifest ./records/data-manifest.json --out ./records/metadata.json
python scripts/export_metadata.py --record ./records/<record>.md --manifest ./records/data-manifest.json --format csv --out ./records/metadata
```

Single-section CSV exports default to `<record>.metadata.<section>.csv`; use a new path if the file exists. Update checks additionally require GitHub CLI (`gh`) and a working GitHub authentication state.

```bash
python scripts/check_record.py <record.md> --strict
python scripts/validate_configs.py
```

Commands below run from the source artifact only:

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
python scripts/build_release.py --artifact all
```

Update with `python scripts/update_skill.py --check` or `--apply`.

## FAQ

- `quickstart` says the target exists: choose a new directory, or inspect and remove the old one yourself; the command never overwrites files.
- Word export fails: confirm `requirements.txt` is installed and the output directory is writable.
- Windows console shows garbled Chinese output: switch the terminal to UTF-8, e.g. `chcp 65001` in CMD; repository files are always UTF-8.
- Release verification: use `agent.zip` for installation and `source.zip` for development/evaluation, each with its own `.sha256`.
- Local equipment, catalog numbers, or recipes: write them to `references/institution/lab-inventory.local.md` rather than editing the public inventory; the file is preserved across updates.
- Update: run `--dry-run` first, then `--apply`; locally modified official files block the update unless `--accept-official-overwrites` is passed, and a backup is kept first.
- Word fields look stale: press `F9` in Word to update the table of contents and page fields.
- Uninstall: delete the standalone BioScroll copy; record projects outside the program directory are unaffected.

## Material boundary

- `assets/protocol-library/corpus/open/` contains only redistributable open-license materials.
- `references/knowledge/` is an original synthesis of public manuals, standards, and anonymized training notes; it does not reproduce the source documents.
- `references/foundations/` contains English foundational theory notes with no paper citations or source files; verify against textbooks, reviews, and primary literature before formal writing.
- Copyrighted materials, free-access web pages, and CC BY-NC-ND sources are retained as citations, links, and license judgments only; their text or PDFs are not copied.
- Third-party attribution, sources, and licenses are listed in `docs/NOTICE.md` and `assets/protocol-library/LICENSES/`.

## License

- Code, configuration, and JSON: Apache-2.0 (Part A of `LICENSE`).
- Original Markdown documents and templates: CC BY 4.0 (Part B of `LICENSE`).
- Third-party open materials retain their original licenses.

## Version

See `VERSION` for the current version.