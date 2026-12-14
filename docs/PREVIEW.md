# BioScroll Quick Start and Upgrade Notes

Run all commands from the skill root. BioScroll never starts a network update on its own. Preview an update with `python scripts/update_skill.py --dry-run`, then install with `--apply`. These two flags require BioScroll 1.5.0 or newer; a 1.4.x install can update once with `--apply` and use them afterwards. An update ships bundled documentation with the new version and preserves local configuration, private templates, personal files, and private evaluation results. During a 1.x-to-2.x update, an official development file is retired only when the previous install inventory or the bundled 1.10.1 official-file hash manifest authenticates it and its current SHA-256 still matches. Local-only files and modified retired development files remain. If a locally modified official file is detected, the updater stops before changing the installation unless `--accept-official-overwrites` is supplied; the pre-update backup retains the old bytes. `--dry-run` reports the same classification that `--apply` uses. The installer verifies required files before swapping directories and restores the previous install if its post-install check fails. Keep any project copy outside the skill directory before upgrading.

If GitHub CLI, authentication, or network access is unavailable, do not retry the automatic updater. Download the release archive from the public repository in a browser, or manage the checkout through Git; compare `VERSION` and `docs/CHANGELOG.md`, and back up local records and institution settings before replacing the installation.

On Windows, use a UTF-8 terminal before recording Chinese output: CMD can run `chcp 65001`, and PowerShell can run `[Console]::OutputEncoding = [Text.Encoding]::UTF8`. The repository itself stores files as UTF-8; garbled console text indicates a terminal encoding-chain issue, not a data corruption issue. Verify the downloaded Agent or source ZIP against its own public `.sha256` sidecar; a locally rebuilt archive is only for self-checking.

## First run

Use Python 3.11–3.15 in a virtual environment and install the requirements. In a skill client, select the directory that contains `SKILL.md`, `scripts/`, and `assets/`. The same record commands also work in a terminal. Create every project outside the installation directory.

```sh
python -m pip install -r requirements.txt
python -m bio_scroll quickstart ../bioscroll-demo
```

`quickstart` copies one anonymous record, its manifest, and a small data file into `experiments/` and `data/`, creates `plans/`, `analysis/`, and `lab-ledger.csv`, runs strict validation, exports `example-record.docx`, and finishes with a deep project `doctor` check. It refuses an existing target, does not use the network, does not read a local inventory, and does not write into the installation.

Expected output ends with a summary like this:

```text
Created: /path/to/bioscroll-demo
Record:  /path/to/bioscroll-demo/experiments/example-record.md
Manifest: /path/to/bioscroll-demo/experiments/data-manifest.json
Word:    /path/to/bioscroll-demo/example-record.docx
Ledger:  /path/to/bioscroll-demo/lab-ledger.csv
Doctor:  passed (records: 1, warnings: 0)
```

Open the Word file and run the two printed next commands. The demo is disposable; delete the whole directory when finished.

If you only want to inspect the shipped examples, run these read-only commands:

```sh
python scripts/bioscroll.py validate references/examples --json
python scripts/bioscroll.py word references/examples/compliant-record.md -o ../demo.docx
python scripts/bioscroll.py export --record references/examples/compliant-record.md --out ../example.json
```

`init` creates the four project directories and an empty `lab-ledger.csv`, prints the next commands, and keeps an existing ledger. Plans and records live in separate directories; even if a plan is placed in `experiments/`, project commands do not treat it as a record.

A validation report with `passed: true` means every file in that check passed. Review `suggestions` manually. Before finalizing, also check attachments and sources that are not listed in the manifest. Inspect wide tables and page breaks in Word before printing.

## Migrating an older project

1. Make every record's ID date match its record date. A missing ID, duplicate ID, or date mismatch fails strict validation. Use one record root per project; when separate directories were numbered independently, run the project check before merging them.
2. Manifest paths are relative to the manifest's own directory. For an older manifest in a different location, correct the paths against the original files and keep the old hashes. Do not recompute hashes for files that changed just to make validation pass.
3. For file names with spaces, use backticks or Markdown links. Assign multi-sample membership item by item. Create separate entries when one file belongs to several samples. Automatic extraction is a draft and needs a completeness check.
4. When a manifest exists, the record front matter is authoritative. Explicit paths must agree. Missing, damaged, mismatched, empty, unconfirmed, or locally changed entries block metadata export. Remote links are references only; their content is not verified.
5. Back up old records and ledgers first. `rebuild` writes a new file; carry over manual notes and cancelled records from the old ledger by hand.
6. The updater is for a standalone installation. Use version control for a Git worktree. It updates the directory passed as `--install-dir` and does not search for or replace other copies on disk. Close programs using that directory before upgrading and move records to an external project. Once the new version has been checked, `python scripts/update_skill.py --prune-backups 3` keeps only the newest three `*.backup-<number>` folders; it never touches other directories.
7. The public `references/institution/lab-inventory.md` is replaced on upgrade. Keep local equipment, catalog numbers, or recipes in `references/institution/lab-inventory.local.md`. That file is excluded from release archives, preserved across updates, and read before the public inventory.

## Project commands

```sh
python -m bio_scroll list ../bioscroll-demo/experiments
python -m bio_scroll search ../bioscroll-demo/experiments LAB-
python -m bio_scroll validate ../bioscroll-demo/experiments --json
python -m bio_scroll rebuild ../bioscroll-demo/experiments --out ../bioscroll-demo/experiments/rebuilt.csv
python -m bio_scroll doctor ../bioscroll-demo --deep
python -m bio_scroll backup ../bioscroll-demo --out ../bioscroll-demo-backup.zip
python -m bio_scroll restore ../bioscroll-demo-backup.zip ../bioscroll-demo-restored
```

`doctor` checks IDs and dates, duplicate IDs, final markers, history snapshots, manifest association, and the ledger. `--deep` also verifies manifest file sizes and SHA-256; `--strict` treats warnings as failures. `validate` still checks record content; the two commands are complementary.

For a machine-readable inventory, use `list --json`; for structured search, use `search --json`. Both are read-only and return `schema_version: "1.0"`. The index includes `record_id`, `date`, `experiment_type`, `status`, `path`, manifest presence, finalization state, and snapshot count. Each search match reports match count, matched text, offsets, and one-line context before and after the match. `search` supports `--context N`, `--limit N`, and `--case-sensitive`; one matching record is returned per record.

```sh
python -m bio_scroll list ../bioscroll-demo --json > ../project-index.json
python -m bio_scroll search ../bioscroll-demo "WB" --json > ../project-search.json
```

The contracts are documented in [docs/project-index.md](project-index.md) and in `assets/project-index.schema.json` plus `assets/project-search.schema.json`. These commands do not replace `doctor`: `manifest_exists` only checks presence, not ownership, hashes, or sizes.

In the source artifact, the local benchmark script `scripts/benchmark_project.py` generates anonymous synthetic records and measures read-only list, search, doctor, history-chain, and handoff scans. Its report records elapsed time per run, whole-command CLI wall clock, allocation peak, RSS when available, read counts, cache hits, and manifest, snapshot and transaction counts, together with the interpreter, CPU, disk type and git commit needed to reproduce the run. It runs entirely on local files; BioScroll does not write a persistent search index or database.

New backups contain `backup-manifest.json`. Restore verifies every member's size and SHA-256 before copying; a missing member, tampering, or an unsafe path is rejected. Older backups without a manifest still use the compatibility path, but require an explicit `restore --allow-legacy`. Archives are not encrypted; protect them like the source data.

Before revising a record, create a snapshot and compare the restored copy with the live file. Snapshots live in `.bioscroll/history` beside the record and record the author, reason, time, and digest. `history --verify` checks every snapshot; `restore-record --verify` refuses an unverified snapshot before copying.

```sh
python -m bio_scroll snapshot record.md --author "Editor" --reason "Fix typo"
python -m bio_scroll diff old.md record.md
python -m bio_scroll history record.md --verify
python -m bio_scroll restore-record record.md --version <version> --verify
```

The default restored copy is under `.bioscroll/restored/`. Use the printed path
for comparison. An explicit `--out` inside the visible project may introduce a duplicate ID.

## First-use checklist

- Install Python 3.11–3.15 and `requirements.txt`.
- Run `quickstart` outside the program directory, or run `init` and copy an example manually.
- Check that `Doctor: passed` and open the generated Word file.
- Keep real projects outside the installation directory and back them up regularly.
- Run `validate` and `doctor --deep` before handoff or finalization.

Only local files participate in hash checks. The optional updater requires GitHub CLI. To uninstall, delete the standalone program copy after preserving local changes; record projects elsewhere are unaffected.

## Source-only assistant evaluation

The commands in this section require the source artifact or a Git checkout; their scripts, schemas, and cases are not in the default Agent package. The source-only `bench/README.md` and `docs/evaluation-2.0.md` describe the independent 2.0 harness and its evidence gate.

The legacy `evals/` pack contains 16 structured development cases for model behavior, covering fabricated dates and authors, changed precision, ambiguous file ownership, finalized-record edits, manifest or ID mismatches, Unicode paths, lifecycle rules, prompt injection, and routing. `scripts/check_evals.py` validates the pack and the current `pack-validation-<VERSION>.json` snapshot, and prints a manual run sheet; it does not call a model or claim a pass. Older snapshots preserved by a pre-1.5 updater are ignored with a note. A reviewed run can be checked against `assets/eval-run.schema.json` and `assets/eval-evidence.schema.json`:

```sh
python scripts/check_evals.py
python scripts/check_evals.py --sheet > ../bioscroll-eval-sheet.md
python scripts/check_evals.py --results evals/results/behavior-example.json --summary
python scripts/check_evals.py --results evals/results/behavior-example.json --report-md /tmp/behavior-report.md
python scripts/check_evals.py --compare baseline.json current.json
```

A behavior record needs the model, model version, reviewer, review environment, a real calendar date, criterion-level evidence, and `release_ok` consistent with blocking failures or uncertain blocking cases. The validator recomputes pass rate, risk rates, numeric/unit retention, ownership ambiguity preservation, and routing accuracy. Start from `evals/results/behavior-TEMPLATE.json`, fill it, and validate the filled copy. Keep actual full model outputs private; never present a structural snapshot as a model pass.

## Source-only re-verification

Run these checks from the source artifact or a Git checkout, not the minimal Agent package:

```sh
python scripts/validate_configs.py
python scripts/check_evals.py
python -m unittest discover -s tests -v
python tests/run_regression.py
```

`scripts/release-files.txt` lists the minimal Agent payload, while `scripts/source-release-files.txt` lists the complete source artifact. Review and update the appropriate whitelist when adding public files. Packaging forces the public institution configuration and excludes private templates and run evidence. Re-run the checks from a clean checkout before release.
