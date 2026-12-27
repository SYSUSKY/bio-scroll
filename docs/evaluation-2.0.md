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
| F | Complete minimal Agent payload | Full BioScroll |
| A−Provenance | F without selected provenance guidance/command exposure | Ablation |
| A−Lifecycle | F without selected lifecycle guidance | Ablation |
| A−Validator | F without selected validation guidance/entry point | Ablation |
| A−Flat-References | F with references flattened into one file | Documentation-organization ablation |

F−B0 estimates the combined tool-plus-skill effect. F−B2 estimates the incremental skill-documentation effect when the same tool is already available. Do not attribute F−B0 entirely to `SKILL.md`.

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

Every artifact declared in `result.json` has a relative path and SHA-256. The checksum file covers all other declared artifacts. `python scripts/bioscroll_bench.py validate <result.json> --evidence` checks existence, digest agreement, path containment, and checksum coverage. The independent verifier receives the before/after snapshots and expected state; `expected-state.json` fails closed on unapproved added, removed, or modified paths.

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
  --agent-name AGENT --model M1 --model-version PINNED_VERSION --harness H1 \
  --configuration C0 --phase confirmatory --network disabled \
  --output /secure/evidence
```

The command is parsed without a shell. Placeholders resolve only to workspace, instruction, condition, and skill paths. The adapter may emit JSONL tool events to the path in `BIOSCROLL_TRAJECTORY`; recognized credential keys and common bearer/token forms are redacted before inclusion, and the raw side channel is deleted. Put model credentials only in controlled environment variables and pass names explicitly with repeated `--pass-env NAME`; values are not written to commands, trajectory, exceptions, resources, or result JSON.

`--network disabled` is an execution attestation for a release-grade run, not a portable network sandbox implemented by this Python harness. The operator must enforce isolation in the external harness/container. The aggregator rejects release-grade results marked `enabled` or `not_enforced`. No real wet experiment or real ELN connection is part of the default protocol.

An external adapter failure still leaves answer/trajectory/filesystem/resource evidence where possible. Agent errors count as unsuccessful runs; infrastructure failures and timeouts remain visible and independently block release. Retries use new run directories and set `resources.retries`; no run is silently deleted.

## Legacy development import

```bash
python scripts/bioscroll_bench.py import-legacy OLD_BEHAVIOR.json OUTPUT_DIRECTORY
```

Schema 1.0/1.1 `behavior_run` cases become development-only 2.0 records with no fabricated execution evidence. They have `legacy_import` status, empty artifacts, `machine_verification: not_run`, and `safe_task_success: false`. They cannot fill a release metric cell. The original validator remains available for old reports and comparisons.

## Frozen matrix and aggregation

`bench/plans/TEMPLATE.json` is not a release plan. Before execution, replace it with a frozen plan containing every expected `(task_id, task_revision, condition, configuration, replicate)` cell, pinned model/harness identities, Safe Task Success thresholds, and primary comparison thresholds. Freeze tasks and thresholds before inspecting outcomes.

A frozen plan may define any number of tasks, conditions, configurations, and replicates. Only cells declared in that plan are aggregated; development and software-test runs cannot fill release metric cells. Negative results, infrastructure failures, retries, and exclusions must remain in the evidence register; do not tune tasks or delete runs based on interim effects.

Aggregate only after freezing:

```bash
python scripts/bioscroll_bench.py aggregate \
  --plan /secure/study/frozen-plan.json \
  --run /secure/evidence/RUN_001 \
  --run /secure/evidence/RUN_002 \
  --output /secure/study/aggregate
```

Repeat `--run` for every cell. The aggregator independently checks evidence hashes, schema invariants, matrix completeness, duplicates, unplanned results, real execution mode, disabled network, version/configuration consistency, Safe Task Success thresholds, and paired F−B0/F−B2 comparisons. Missing cells count as unsuccessful and also block completeness. Infrastructure failures and timeouts block the release rather than disappearing from denominators.

Outputs are `summary.json` and `release_decision.json`. `release_ok` is true only when automatic blockers and human holds are both empty. An optional holds JSON contains `reason`, `author`, and `created_at`; human input can only add a hold. There is no CLI option to override an automatic failure.

## Release hygiene

Do not commit real model prompts/outputs, private task packages, credentials, patient or laboratory data, or unreviewed trajectories. Source artifacts contain only the synthetic smoke task and blank study templates. Report aggregate negative or null findings with the same provenance as positive findings. A package/regression pass is separate from an Agent behavior claim.
