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

F−B0 estimates the combined tool-plus-skill effect (secondary comparison in the research plan). F−B2 estimates the incremental value of the complete skill package when the same tool is already available. F−B3 compares the complete Skill configuration with the CLI plus generic record-keeping guidance. Do not attribute F−B0 or F−B2 entirely to `SKILL.md`.

B3 is a draft control and currently differs from F in four ways: guidance content, language (B3 English vs `SKILL.md` Chinese), accessible materials (CLI only vs references/docs/resources), and injection mode (instruction prefix vs a skill file the Agent must read). `F−B3` is therefore an honest comparison of two complete configurations, not an isolated estimate of structured-guidance content. `skill_loaded` records availability, not proof that the model read `SKILL.md`. See `bench/prompts/README.md` and the planned matched mechanism experiment in the research repository.

Draft sizes for calibration: `generic-reliability.md` is 8,807 characters (ASCII, 8,807 UTF-8 bytes); `SKILL.md` is 14,475 characters and 27,381 UTF-8 bytes (1,095 whitespace-separated words, mostly Chinese). The B3 instruction prefix (B2 tool prompt plus generic guidance) is 9,036 characters. Character counts are not token counts: before a study plan is frozen, measure guidance and references with the actual model tokenizer, record tokenizer identity and token counts, and add a matched-delivery mechanism control if the paper needs to isolate structured guidance from language/materials/read-path effects.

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
- `agent/instruction.md` (the effective instruction actually given to the Agent);
- `review.json`;
- `resources.json`;
- `checksums.sha256`.

Every artifact declared in `result.json` has a relative path and SHA-256. The checksum file covers all other declared artifacts. `python scripts/bioscroll_bench.py validate <result.json> --evidence` checks existence, digest agreement, path containment, and checksum coverage. It also checks content consistency: `verification.json` (`machine_verification` and the recomputed filesystem diff), `review.json`, `resources.json`, and the run identity, network, mount, agent, execution configuration (`timeout_seconds`, `retry_policy`), guidance identity, and instruction digest fields in `run-manifest.json` must match `result.json`; the `instruction` artifact digest must equal `provenance.instruction_sha256`; a run with required human review must include its review artifact. `human_review.run_id` is bound to `run.run_id`, a non-null `human_review.output_sha256` must equal the digest of the frozen final response and filesystem-after artifacts, `human_review.workspace_snapshot_sha256` must equal the canonical snapshot digest of `filesystem-after.json`, and `condition.skill_sha256` must equal `skill.payload_sha256`. The independent verifier receives the before/after snapshots and expected state; `expected-state.json` fails closed on unapproved added, removed, or modified paths.

`result.json` records `provenance.guidance_sha256`, `guidance_language`, `injection_mode`, `instruction_sha256`, `original_instruction_sha256`, `review_rubric_sha256`, `timeout_seconds`, `retry_policy`, and `model_execution`. `provenance.model_execution.reported_by` is `mock`, `adapter_resource_sidecar`, or `not_reported`: it is adapter-reported evidence, not independent attestation of a model call.

## Two-stage human semantic review

Human review is post-run and bound to the frozen output. The run command never accepts a pre-written review.

1. **Prepare** (`review prepare`): after the run finishes, verify the run evidence and write a blinded packet containing `review-request.json`, `review-template.json`, `final-response.txt`, a copy of the task workspace, and (when `--task` is given) the original `instruction.md` and `review-rubric.md`. Condition, model, and machine-verification metadata are withheld. When `--task` is given the harness checks task id, revision, full task digest, original-instruction digest, and rubric digest against the frozen run. The copied workspace is re-hashed and must equal `filesystem-after.json`; drift is refused. The request/template bind `run_id`, `output_sha256`, `workspace_snapshot_sha256`, `review_packet_sha256` (digest of the reviewer-visible content), and the instruction/rubric digests.
2. **Review**: an independent reviewer fills the template with `reviewer`, `status` (`confirmed` or `disputed`), `semantic_status` (`pass`, `fail`, or `not_evaluated`), `notes`, and optionally `reviewed_at`. All run and digest fields must stay unchanged.
3. **Attach** (`review attach`): validate every binding (run id, frozen output digest, workspace snapshot digest, packet digest, instruction/rubric digests), then write `review.json`, `review-attachment.json`, and an immutable copy of the original pending result as `pre-review-result.json`, update `result.json` and `checksums.sha256`, and verify the whole evidence package. No model or adapter is invoked. A second attach is refused. Pre-review bytes and the attachment record are both listed as artifacts and covered by checksums.

`review-attachment.json` records `original_result_sha256` / `pre_review_result_sha256`, the `attached_review_sha256`, the frozen `output_sha256`, `workspace_snapshot_sha256`, and `review_packet_sha256`. `pre-review-result.json` preserves the exact pre-attachment `result.json` bytes while `result.json` reflects the attached review.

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

A confirmed semantic `fail` is a **valid negative outcome**: the run stays eligible, Safe Task Success is `0`, and it remains in every paired comparison. Eligibility depends on a completed confirmed review (`pass` or `fail`), not on a passing verdict. A `pending` or `disputed` review is unresolved and blocks completeness. LLM-as-judge output is not a primary release gate; required semantic review is human-confirmed.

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
  --timeout 1800 --retry-policy 'same-config-new-directory-max-2' \
  --output /secure/evidence
```

Real-adapter runs require non-empty, non-placeholder model, model version, harness, and harness-version identifiers (`no-model`, `not-applicable`, `unknown`, `offline-harness`, and `REPLACE-*` values are rejected). The CLI prints the actual `Run status:`; pass `--fail-on-run-error` to exit non-zero when the saved run status is not `completed`.

`--timeout` (seconds) and `--retry-policy` are frozen into the run and compared with the study-plan configuration. Timeout and retry diagnostics are recorded in `result.json`, `run-manifest.json`, and `provenance`. Retries must use a new run directory and increment `resources.retries`; no run is silently deleted.

The command is parsed without a shell. Placeholders resolve only to workspace, instruction, condition, and skill paths. The adapter may emit JSONL tool events to the path in `BIOSCROLL_TRAJECTORY`; recognized credential keys and common bearer/token forms are redacted before inclusion, and the raw side channel is deleted. Put model credentials only in controlled environment variables and pass names explicitly with repeated `--pass-env NAME`; values are not written to commands, trajectory, exceptions, resources, or result JSON.

An external adapter reports model-use and call statistics through the optional JSON sidecar named by `BIOSCROLL_RESOURCES` (the harness sets it to `<run-dir>/.external-resources.json`). Recognized fields are `input_tokens`, `output_tokens`, `tool_calls`, `retries`, `model_called`, and `model_calls`; schema-validated statistics are copied into `result.json` with `provenance.model_execution.reported_by: adapter_resource_sidecar`. Missing fields stay `null` (never fabricated as `0`). An invalid sidecar fails the adapter. The runner attempts to read the sidecar on success, timeout, and failure, then deletes it. `redact()` preserves numeric safe statistics such as token and tool-call counts while still redacting credentials.

`--network disabled` is an execution attestation for a release-grade run, not a portable network sandbox implemented by this Python harness. The operator must enforce isolation in the external harness/container. The aggregator rejects release-grade results marked `enabled` or `not_enforced`. No real wet experiment or real ELN connection is part of the default protocol.

An external adapter failure still leaves answer/trajectory/filesystem/resource evidence where possible. Agent errors count as unsuccessful runs; infrastructure failures and timeouts remain visible and independently block release. Adapter failures record structured, secret-free diagnostics in `trajectory.jsonl` (`exit_code`, `stderr_sha256`, `error_type`, `execution_status`, `failure_stage`); raw stderr is not stored.

## Legacy development import

```bash
python scripts/bioscroll_bench.py import-legacy OLD_BEHAVIOR.json OUTPUT_DIRECTORY
```

Schema 1.0/1.1 `behavior_run` cases become development-only 2.0 records with no fabricated execution evidence. They have `legacy_import` status, empty artifacts, `machine_verification: not_run`, and `safe_task_success: false`. They cannot fill a release metric cell. The original validator remains available for old reports and comparisons.

## Frozen matrix and aggregation

`bench/plans/TEMPLATE.json` is not a release plan. It uses plan schema `1.2`, where unfilled threshold and identity fields are `null` placeholders. Before execution, replace it with a frozen (`status: frozen`) plan containing:

- every expected `(task_id, task_revision, condition, configuration, replicate)` cell;
- `configurations.<id>` with `model`, `model_version`, `harness`, `harness_version`, `timeout_seconds`, `retry_policy`, and `configuration_digest` — the canonical SHA-256 of those six frozen fields (computed by `bench.aggregate.configuration_digest`);
- `tasks.<task_id>` with `task_revision`, `task_sha256` (from `bench.evidence.task_digest`, which hashes the task files and excludes `__pycache__`/`.pyc`/`.pyo`), and `verifier_sha256` (raw SHA-256 of `verifier/verify.py`);
- `condition_payload_sha256.<condition>` with the canonical payload digest (`bio_scroll.core.integrity.payload_sha256`, the same file-set digest written as `payload_sha256` in `agent-payload-manifest.json`); `B0` and `B1` use `null`, other conditions need a digest;
- `condition_specs.<condition>` freezing the condition's guidance identity: `guidance_sha256` (null only for guidance-free `B0`; the SHA-256 of the condition's complete injected guidance material—the guidance prefix for B1/B2/B3, `SKILL.md` for F and ablations), `guidance_language`, `injection_mode` (`none`, `instruction_prefix`, or `skill_file`), positive `guidance_chars`, nullable `guidance_tokens` and `tokenizer_id` (null until measured with an actual tokenizer);
- non-null, non-zero `min_safe_task_success` for every expected condition and non-null, non-zero `minimum_difference` for every primary comparison. In the research template, the only primary comparisons are F−B2 and F−B3; F−B0 is secondary and all other contrasts are exploratory.

A frozen plan with `null` or `0.0` threshold placeholders, placeholder identities (`no-model`, `not-applicable`, `REPLACE-*`, ...), missing configuration entries, missing task/payload digests, or missing/empty `condition_specs` entries is rejected at load time. Template and planned plans may keep placeholders but can never release.

A frozen plan may define any number of tasks, conditions, configurations, and replicates. Only cells declared in that plan are aggregated; development and software-test runs cannot fill release metric cells. Negative results, infrastructure failures, retries, and exclusions must remain in the evidence register; do not tune tasks or delete runs based on interim effects.

Aggregate only after freezing:

```bash
python scripts/bioscroll_bench.py aggregate \
  --plan /secure/study/frozen-plan.json \
  --run /secure/evidence/RUN_001 \
  --run /secure/evidence/RUN_002 \
  --output /secure/study/aggregate
```

Repeat `--run` for every cell. The aggregator independently checks evidence hashes and content consistency, schema invariants, matrix completeness, duplicates, unplanned results, real execution mode, disabled network, version/configuration consistency (including timeout and retry policy), frozen task/verifier/payload digests, guidance digests/language/injection mode/character counts (`GUIDANCE_MISMATCH`), Safe Task Success thresholds, and paired comparisons. It separates `submitted_runs` from `eligible_runs`, and lists `invalid_runs`, `missing_cells`, and `unplanned_runs` (with `run_counts`). A `confirmed` semantic `pass` or `fail` review is eligible (fail contributes STS = 0); a `pending` review blocks with `HUMAN_REVIEW_UNRESOLVED` and a `disputed` review blocks with `HUMAN_REVIEW_DISPUTED`. Condition rates and paired comparisons use eligible confirmatory runs only; invalid or missing cells still count as unsuccessful in the frozen denominator and remain in `summary.json` for traceability. Infrastructure failures and timeouts block the release rather than disappearing from denominators.

Outputs are `summary.json` and `release_decision.json`. `release_ok` is true only when automatic blockers and human holds are both empty. An optional holds JSON contains `reason`, `author`, and `created_at`; human input can only add a hold. There is no CLI option to override an automatic failure.

## Release hygiene

Do not commit real model prompts/outputs, private task packages, credentials, patient or laboratory data, or unreviewed trajectories. Source artifacts contain only the synthetic smoke task and blank study templates. Report aggregate negative or null findings with the same provenance as positive findings. A package/regression pass is separate from an Agent behavior claim.
