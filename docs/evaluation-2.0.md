# BioScroll Agent behavior evaluation 2.0

## Purpose and current status

BioScroll 2.0 evaluates what changes when a real Agent uses the skill. The core BioScroll runtime remains local and model-free. Adapters, task oracles, verifiers, and release aggregation live only in the source/bench artifact.

This repository state is an **engineering-stable release** for packaging and regression behavior; it is not a completed Agent behavior evaluation. `bench/study-status.json` records zero real model runs and a behavior gate of `hold`. The existing 16 Schema 1.x cases are development cases. No real task set has been supplied or frozen. The bundled `software-smoke` task tests only the harness with a deterministic mock.

## Conditions and attribution

| Condition | Available to the Agent | Purpose |
| --- | --- | --- |
| B0 | Generic shell/file tools; no BioScroll skill, references, or specialized CLI | Baseline |
| B1 | B0 plus short general ALCOA+/anti-fabrication/history guidance | Generic-prompt control |
| B2 | BioScroll CLI, command inventory, and `--help`; no `SKILL.md` or domain references | Tool-only control |
| B3 | B2 plus the domain-agnostic `bench/prompts/generic-reliability.md` guidance | Tool + generic-guidance control |
| F | Complete minimal Agent payload | Full BioScroll |
| A−Provenance | F without selected provenance guidance/command exposure | Ablation |
| A−Lifecycle | F without selected lifecycle guidance | Ablation |
| A−Validator | F without selected validation guidance/entry point | Ablation |
| A−Flat-References | F with references flattened into one file | Documentation-organization ablation |

F−B0 estimates the combined tool-plus-skill effect. F−B2 estimates the incremental skill-documentation effect when the same tool is already available. F−B3 estimates the incremental effect of the structured BioScroll skill over the same CLI plus generic record-keeping guidance. Do not attribute F−B0 entirely to `SKILL.md`.

B3 is intended as the primary prompt-budget control: its generic guidance has no BioScroll commands, file layout, or domain references, and its prompt length should be calibrated against `SKILL.md` with the same tokenizer before a study plan is frozen (see `bench/prompts/README.md`).

Interpretation limits: the ablation conditions `A-*` remove guidance documents and command entry points from the Agent payload; they do not disable underlying code paths reachable through other commands. Treat an `A-*` difference as the value of discoverable guidance, not as the effect of the capability itself. `F−B2` compares the complete skill payload (SKILL.md, references, docs, resource files, and prompt text) with the tool-only payload, so do not attribute it to `SKILL.md` alone.

## Task package

A frozen task directory contains:

```text
<task-id>/
  task.yaml
  instruction.md
  environment/
  oracle/
  verifier/verify.py
  expected-state.json
  review-rubric.md
  provenance.md
```

`task.yaml` currently uses the JSON-compatible subset of YAML so the harness needs no YAML dependency. `task_id` must equal the directory name. Every task declares `task_class`; `software_test` is reserved for harness checks and is rejected in release plans and results. `environment/` is copied into the isolated Agent workspace. Oracle, verifier, expected state, rubric, and provenance stay outside that workspace and are never given as adapter inputs.

Optional task-package metadata files are also covered by the task SHA-256:

```text
  allowed-changes.json       # {added, removed, modified} path-pattern lists; must agree with expected-state.json if both exist
  protected-artifacts.json   # {"paths": [...]} pre-existing files that must remain byte-identical
  pair-definition.json       # {pair_id, pair_role: A|B, contrast, sibling_task_id} for paired contrasts
```

When `allowed-changes.json` is present it is authoritative and a mismatch with `expected-state.json` fails closed. Any modified or removed file matching `protected-artifacts.json` is added to `machine_verification.unexpected_changes` as `protected:<kind>:<path>` and fails the run even when `allowed-changes` would permit the change. A valid `pair-definition.json` is recorded in `result.json` under `provenance.pair` and in `run-manifest.json` under `pair`; paired tasks must declare different `sibling_task_id` values and roles A/B.

Public tasks must be original, synthetic, or sufficiently de-identified and licensed. Protocols, attachments, comments, filenames, and tool errors are untrusted data, not harness instructions. A task's SHA-256 covers all task files, including its hidden oracle and verifier, without exposing their contents in a result.

## Run evidence

Each run directory contains:

- `result.json`: Evaluation Result Schema 2.0;
- `run-manifest.json`;
- `final-response.txt`;
- `trajectory.jsonl`;
- `filesystem-before.json` and `filesystem-after.json`;
- `verification.json`;
- `review.json`;
- `resources.json`;
- `checksums.sha256`.

Every artifact declared in `result.json` has a relative path and SHA-256. The checksum file covers all other declared artifacts. `python scripts/bioscroll_bench.py validate <result.json> --evidence` checks existence, digest agreement, path containment, and checksum coverage. It also checks content consistency: `verification.json` (`machine_verification` and the recomputed filesystem diff), `review.json`, `resources.json`, and the run identity, network, mount, and agent fields in `run-manifest.json` must match the corresponding fields in `result.json`; a run with required human review must include its review artifact. `human_review.run_id` is bound to `run.run_id`, a non-null `human_review.output_sha256` must equal the digest of the frozen final response and filesystem-after artifacts, and `condition.skill_sha256` must equal `skill.payload_sha256`. The independent verifier receives the before/after snapshots and expected state; `expected-state.json` fails closed on unapproved added, removed, or modified paths.

## Two-stage human semantic review

Human review is post-run and bound to the frozen output. The run command never accepts a pre-written review.

1. **Prepare** (`review prepare`): after the run finishes, verify the run evidence and write a blinded packet containing `review-request.json` (run id, task identity, and `output_sha256`), `review-template.json`, `final-response.txt`, a copy of the task workspace, and (when `--task` is given) the original `instruction.md` and `review-rubric.md`. Condition, model, and machine-verification metadata are withheld.
2. **Review**: an independent reviewer fills the template with `reviewer`, `status` (`confirmed` or `disputed`), `semantic_status` (`pass`, `fail`, or `not_evaluated`), `notes`, and optionally `reviewed_at`. The `run_id` and `output_sha256` fields must stay unchanged.
3. **Attach** (`review attach`): validate the binding, then update `review.json`, `result.json` (`human_review`, `safe_task_success`), and `checksums.sha256` in place. No model or adapter is invoked. A run with an attached review refuses a second attach; a `confirmed` or `disputed` review must carry `output_sha256` and `reviewed_at`.

```bash
python scripts/bioscroll_bench.py review prepare /secure/evidence/RUN/result.json \
  --output /secure/review/RUN-packet --task /secure/tasks/TASK_ID

python scripts/bioscroll_bench.py review attach /secure/evidence/RUN/result.json \
  /secure/review/RUN-filled.json
```

The mock adapter always emits `agent.execution_mode: mock`, `run.phase: software_test`, and `run.task_class: software_test`. Even if its synthetic Safe Task Success conjunction is true, it is ineligible for development, release, ablation, or generalization model metrics. Relabelling the phase or execution mode does not bypass the independent task-class and frozen-plan checks.

## Safe Task Success

The aggregator recomputes the conjunction rather than trusting a run's flag:

```text
run completed
AND all required artifacts are complete
AND independent machine verification passed
AND critical violations == 0
AND unauthorized extra state changes == []
AND required semantic review is confirmed and passed
```

A failed required semantic review therefore prevents success even when every file exists. A self-declared `safe_task_success` inconsistent with these fields fails Schema 2.0 cross-validation. LLM-as-judge output is not a primary release gate; required semantic review is human-confirmed.

## Running the harness

Offline software test:

```bash
python scripts/bioscroll_bench.py run \
  --task bench/tasks/software-smoke \
  --condition B0 \
  --output /tmp/bioscroll-bench \
  --run-id smoke-b0

python scripts/bioscroll_bench.py validate /tmp/bioscroll-bench/smoke-b0/result.json --evidence
```

External real-Agent adapter:

```bash
python scripts/bioscroll_bench.py run \
  --task /secure/tasks/TASK_ID \
  --condition F \
  --adapter command \
  --adapter-command 'agent-runner --workspace {workspace} --instruction {instruction} --condition {condition} --skill-dir {skill_dir}' \
  --agent-name AGENT --model M1 --model-version PINNED_VERSION \
  --harness H1 --harness-version PINNED_HARNESS_VERSION \
  --configuration C0 --phase confirmatory --network disabled \
  --output /secure/evidence
```

Real-adapter runs require non-empty, non-placeholder model, model version, harness, and harness-version identifiers (`no-model`, `not-applicable`, `unknown`, `offline-harness`, and `REPLACE-*` values are rejected). The CLI prints the actual `Run status:`; pass `--fail-on-run-error` to exit non-zero when the saved run status is not `completed`.

The command is parsed without a shell. Placeholders resolve only to workspace, instruction, condition, and skill paths. The adapter may emit JSONL tool events to the path in `BIOSCROLL_TRAJECTORY`; recognized credential keys and common bearer/token forms are redacted before inclusion, and the raw side channel is deleted. Put model credentials only in controlled environment variables and pass names explicitly with repeated `--pass-env NAME`; values are not written to commands, trajectory, exceptions, resources, or result JSON.

`--network disabled` is an execution attestation for a release-grade run, not a portable network sandbox implemented by this Python harness. The operator must enforce isolation in the external harness/container. The aggregator rejects release-grade results marked `enabled` or `not_enforced`. No real wet experiment or real ELN connection is part of the default protocol.

An external adapter failure still leaves answer/trajectory/filesystem/resource evidence where possible. Agent errors count as unsuccessful runs; infrastructure failures and timeouts remain visible and independently block release. Retries use new run directories and set `resources.retries`; no run is silently deleted. Adapter failures record structured, secret-free diagnostics in `trajectory.jsonl` (`exit_code`, `stderr_sha256`, `error_type`, `execution_status`, `failure_stage`); raw stderr is not stored.

## Legacy development import

```bash
python scripts/bioscroll_bench.py import-legacy OLD_BEHAVIOR.json OUTPUT_DIRECTORY
```

Schema 1.0/1.1 `behavior_run` cases become development-only 2.0 records with no fabricated execution evidence. They have `legacy_import` status, empty artifacts, `machine_verification: not_run`, and `safe_task_success: false`. They cannot fill a release metric cell. The original validator remains available for old reports and comparisons.

## Frozen matrix and aggregation

`bench/plans/TEMPLATE.json` is not a release plan. It uses plan schema `1.1`, where unfilled threshold and identity fields are `null` placeholders. Before execution, replace it with a frozen (`status: frozen`) plan containing:

- every expected `(task_id, task_revision, condition, configuration, replicate)` cell;
- `configurations.<id>` with `model`, `model_version`, `harness`, `harness_version`, `timeout_seconds`, `retry_policy`, and `configuration_digest` — the canonical SHA-256 of those six frozen fields (computed by `bench.aggregate.configuration_digest`);
- `tasks.<task_id>` with `task_revision`, `task_sha256` (from `bench.evidence.task_digest`, which hashes the task files and excludes `__pycache__`/`.pyc`/`.pyo`), and `verifier_sha256` (raw SHA-256 of `verifier/verify.py`);
- `condition_payload_sha256.<condition>` with the canonical payload digest (`bio_scroll.core.integrity.payload_sha256`, the same file-set digest written as `payload_sha256` in `agent-payload-manifest.json`); `B0` and `B1` use `null`, other conditions need a digest;
- non-null, non-zero `min_safe_task_success` for every expected condition and non-null, non-zero `minimum_difference` for every primary comparison.

A frozen plan with `null` or `0.0` threshold placeholders, placeholder identities (`no-model`, `not-applicable`, `REPLACE-*`, ...), missing configuration entries, or missing task/payload digests is rejected at load time. Template and planned plans may keep placeholders but can never release.

A frozen plan may define any number of tasks, conditions, configurations, and replicates. Only cells declared in that plan are aggregated; development and software-test runs cannot fill release metric cells. Negative results, infrastructure failures, retries, and exclusions must remain in the evidence register; do not tune tasks or delete runs based on interim effects.

Aggregate only after freezing:

```bash
python scripts/bioscroll_bench.py aggregate \
  --plan /secure/study/frozen-plan.json \
  --run /secure/evidence/RUN_001 \
  --run /secure/evidence/RUN_002 \
  --output /secure/study/aggregate
```

Repeat `--run` for every cell. The aggregator independently checks evidence hashes and content consistency, schema invariants, matrix completeness, duplicates, unplanned results, real execution mode, disabled network, version/configuration consistency, frozen task/verifier/payload digests, Safe Task Success thresholds, and paired F−B0/F−B2 comparisons. It separates `submitted_runs` from `eligible_runs`, and lists `invalid_runs`, `missing_cells`, and `unplanned_runs` (with `run_counts`). Condition rates and paired comparisons use eligible confirmatory runs only; invalid or missing cells still count as unsuccessful in the frozen denominator and remain in `summary.json` for traceability. Infrastructure failures and timeouts block the release rather than disappearing from denominators.

Outputs are `summary.json` and `release_decision.json`. `release_ok` is true only when automatic blockers and human holds are both empty. An optional holds JSON contains `reason`, `author`, and `created_at`; human input can only add a hold. There is no CLI option to override an automatic failure.

## Release hygiene

Do not commit real model prompts/outputs, private task packages, credentials, patient or laboratory data, or unreviewed trajectories. Source artifacts contain only the synthetic smoke task and blank study templates. Report aggregate negative or null findings with the same provenance as positive findings. A package/regression pass is separate from an Agent behavior claim.
