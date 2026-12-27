# Migration to BioScroll 2.3.1

## What changes

BioScroll 2.x changes release packaging and evaluation contracts, not the meaning of an experimental record.

- The default install/update archive is now the minimal `agent.zip`; the former mixed `release.zip` has been replaced by separate Agent and source artifacts.
- Tests, legacy evals, the independent bench, oracles, verifiers, and development caches are no longer part of a new Agent payload.
- Evaluation Result Schema 2.0 represents one task execution with answer, trajectory, filesystem, verifier, human-review, resource, and provenance evidence.
- A single result no longer has authority to release BioScroll. An independent aggregator writes `summary.json` and `release_decision.json` from a frozen matrix.
- Human reviewers can add a reasoned `release_hold`; they cannot edit an automatic failure into a pass.

Existing Markdown records, manifests, history snapshots, project directories, and lifecycle commands keep their previous formats. No record migration is required.

## Keeping a development checkout

Researchers who need tests or evaluation tools should use a Git checkout or the `source.zip` artifact. Do not copy `tests/` or `bench/` into a production Agent installation merely to make old instructions work.

From the source root:

```bash
python -m unittest discover -s tests
python tests/run_regression.py
python scripts/bioscroll_bench.py run --task bench/tasks/software-smoke --condition B0 --output /tmp/bioscroll-smoke
python scripts/build_release.py --artifact all
```

The smoke command is a deterministic mock software test. It is not a model run and cannot enter model metrics.

## Importing Schema 1.x behavior results

Old `behavior_run` results remain readable through `scripts/check_evals.py`. For a common 2.0 archive, import them explicitly:

```bash
python scripts/bioscroll_bench.py import-legacy evals/results/behavior-OLD.json /tmp/bioscroll-legacy-import
```

Each old case becomes a development-only 2.0 record with:

- `run.status: legacy_import`;
- `agent.execution_mode: legacy_import`;
- empty `artifacts` because answer, trajectory, and filesystem evidence are unavailable;
- `machine_verification.status: not_run`;
- `safe_task_success: false`;
- a `provenance.legacy_source` pointer and an ineligibility note.

The importer does not invent timestamps beyond the legacy review date, execution time, token counts, file hashes, tool calls, or final responses. Imported records cannot satisfy model metric cells. The original 16 public cases remain a Schema 1.x development set.

## Evaluation status at migration

The 2.x line is stable for packaging and regression behavior; 2.3.0 added condition B3 (BioScroll CLI plus domain-agnostic generic reliability guidance), optional task metadata (`allowed-changes.json`, `protected-artifacts.json`, `pair-definition.json`), and a two-stage post-run human semantic review (`review prepare` / `review attach`) bound to the run id and frozen output digest. 2.3.1 corrects evaluation semantics and evidence binding: confirmed pass/fail reviews are both eligible (fail STS = 0; pending/disputed block), frozen plans carry per-condition guidance identity and execution-config checks, review packets bind task/rubric/instruction/workspace digests and preserve immutable pre-review evidence, CommandAdapter reports model/tool resource statistics via an optional sidecar, and docs/templates align with measured counts and schema 1.2. Runtime, record formats, and migration behavior are unchanged. It is not a behavior-validated release: no real task set has been supplied or frozen, and no real model rollout has been executed. `bench/study-status.json` records zero executed runs and the behavior release gate as hold.

A software release can be reviewed for packaging and regression correctness while the behavior claim remains unevaluated. Do not describe this stable packaging release as having passed a behavior matrix.
