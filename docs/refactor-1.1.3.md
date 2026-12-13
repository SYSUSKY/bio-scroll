# BioScroll 1.1.3 architecture

## Goal

1.1.3 is an internal refactor. It does not add user-facing features and does not
change any command contract. The release is successful only when existing
records, scripts, outputs, and upgrades behave exactly as they did in 1.1.2.

## Package layout

```text
bio_scroll/
├── __main__.py              # python -m bio_scroll
├── cli.py                   # project commands and in-process dispatch
├── core/
│   ├── frontmatter.py       # front matter, samples, level-2 sections
│   ├── paths.py             # the single skill-root definition
│   ├── profiles.py          # experiment-profile resolution
│   ├── resources.py         # resource aliases and required fields
│   └── tables.py            # Markdown pipe-table parsing
├── records/
│   ├── create.py            # new record creation
│   ├── discovery.py         # record discovery, with plan filtering
│   ├── history.py           # immutable revision snapshots
│   ├── manifest.py          # raw-data manifest init/verify/export
│   ├── plan.py              # experiment-plan creation
│   ├── project.py           # backup, restore, ledger rebuild
│   └── validate.py          # strict record and manifest validation
├── exporters/
│   ├── docx.py              # Word rendering and document assembly
│   ├── docx_style.py        # page, font, field, and table-style helpers
│   └── metadata.py          # JSON/CSV metadata export
├── protocols/
│   ├── catalog.py           # protocol catalog search
│   └── knowledge.py         # knowledge-base search
└── release/
    ├── build.py             # whitelisted release archive builder
    ├── config_check.py      # configuration and catalog validation
    └── update.py            # managed update installer
```

## Dependency direction

```text
cli
 ├── records/{create,discovery,history,manifest,plan,project,validate}
 ├── exporters/{docx,metadata}
 └── release/{build,config_check,update}

records / exporters / protocols / release
 └── core

core
 └── standard library only
```

Rules:

- `core` must not import a CLI, access a project directory, or depend on a
  third-party package.
- Record services may read and write files, but must use `core` for shared
  parsing and path resolution.
- `cli.py` orchestrates services. It must not reimplement parsing, validation,
  or export logic.
- `scripts/*.py` are compatibility entry points only. They may re-export the
  package implementation, but must not become a second implementation.

## Compatibility contract

The following are frozen for 1.1.x:

- every existing `scripts/<name>.py` path;
- command names and options;
- stdout messages used by tests and automation;
- exit codes;
- JSON and CSV field names and shapes;
- project and record file layouts;
- release whitelist behavior and update preservation rules.

The `scripts` wrappers stay in place through 1.2.x. Removing them requires a
major-version decision and a migration note.

Two import styles are supported:

```sh
python scripts/bioscroll.py validate records --json
python -m bio_scroll validate records --json
```

Tests may still import `scripts/<name>.py`; when imported, a wrapper resolves to
the package module object so module-level patching keeps working.

## Test layout

`tests/run_regression.py` is now a thin orchestrator. The checks are grouped by
domain:

- `regression_core.py`: records, plans, specialized tables;
- `regression_export.py`: metadata, Word, layout reports;
- `regression_config.py`: profiles, checklists, catalog, Skill metadata;
- `regression_project.py`: manifests, archives, updates;
- `regression_knowledge.py`: knowledge base and writing guidance;
- `regression_content.py`: version, licenses, foundational notes, wording guards.

`regression_support.py` owns the skill root, Python executable, and subprocess
helper. New checks should go into the matching domain module instead of growing
the runner.

## Release packaging

`scripts/release-files.txt` remains an explicit allowlist. A directory entry such as
`bio_scroll/` copies only regular files below that directory, skips caches and
private local files, and keeps the existing private-template rule. The staged
copy is validated, tested, zipped, extracted, and tested again before a release
is published.

`clean_copy` does not follow symlinks and rejects paths outside the source root.
`update_skill` continues to preserve local configuration, private templates,
local inventory, and user records.

## Deliberate non-goals

1.1.3 does not add record lifecycle automation, structured validation reports,
AI behavior evaluation, a unified project workbench, or a visual interface.
Those belong to 1.2.0 and later. Keeping this release narrow makes the behavior
comparison against 1.1.2 meaningful.

## Verification gates

- `python -m unittest discover -s tests -v`
- `python tests/run_regression.py`
- Word exports for the fixture records match the 1.1.2 `word/document.xml`
  hashes.
- CLI validation output matches the 1.1.2 baseline.
- `scripts/*.py` and `python -m bio_scroll` both work.
- A release archive contains `bio_scroll/`, excludes local/private files, and
  passes its embedded tests after extraction.
- An upgrade from 1.1.1 or 1.1.2 preserves configuration, templates, records,
  and `lab-inventory.local.md`.
