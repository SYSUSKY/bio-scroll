# Changelog

## 2.3.1 — 2026-12-27 · Evaluation correctness and evidence binding

- Human-review eligibility: a `confirmed` semantic `pass` **or** `fail` review is eligible (fail contributes Safe Task Success = 0 and stays in paired comparisons); only `pending`/`disputed` block completeness (`HUMAN_REVIEW_UNRESOLVED` / `HUMAN_REVIEW_DISPUTED`).
- Study plan schema `1.2`: frozen plans add `condition_specs` per condition (`guidance_sha256`, `guidance_language`, `injection_mode`, positive `guidance_chars`, nullable `guidance_tokens`/`tokenizer_id`). Aggregation checks condition guidance identity (`GUIDANCE_MISMATCH`) and configuration timeout/retry policy (`CONFIGURATION_MISMATCH`). Template primary comparisons are reduced to F−B2 and F−B3; F−B0 is secondary and ablations are exploratory.
- Condition identity and transparency: materialized conditions record guidance digest, language, injection mode, character count, and effective instruction digest; provenance and run manifest record instruction/original-instruction/rubric digests, timeout, retry policy, and `model_execution`. The `agent/instruction.md` artifact is declared and verified.
- Review packet binding: `review prepare` verifies task id/revision/digest, original instruction, rubric, and re-hashes the copied workspace against `filesystem-after.json`; request/template bind `review_packet_sha256`, `workspace_snapshot_sha256`, `review_instruction_sha256`, `review_rubric_sha256`, and `task_sha256`. `review attach` rechecks all bindings, writes immutable `pre-review-result.json` and `review-attachment.json`, and updates evidence atomically.
- CommandAdapter resources: optional JSON sidecar via `BIOSCROLL_RESOURCES` reports `input_tokens`, `output_tokens`, `tool_calls`, `retries`, `model_called`, `model_calls`; missing fields remain `null`, invalid sidecars fail, the runner reads it on success/failure/timeout and deletes it. Safe numeric statistics survive `redact()`; credentials still redact. Adapter-reported model calls are self-reported, not independent attestation.
- Documentation and templates aligned: measured `SKILL.md` (14,475 characters / 27,381 UTF-8 bytes / 1,095 words) and `generic-reliability.md` (8,807 characters) counts; B3/F differ in content, language, materials, and injection mode (`F−B3` is a complete-configuration contrast, not an isolated guidance-content effect); token counts remain `null` until measured with the real tokenizer.
- No CLI runtime, record format, or package-boundary changes. The packaged suite covers 408 tests. Behavior status is unchanged: zero real model runs, behavior gate `hold`.

## 2.3.0 — 2026-12-27 · Research-readiness upgrade (DAI 2027 baseline)

- Add condition **B3** (BioScroll CLI plus `bench/prompts/generic-reliability.md`), a domain-agnostic guidance control. B3 shares the B2 CLI-only payload; the study-plan template adds B3 payload/threshold slots and the `F−B3` primary comparison. Guidance draft v0.1 is not yet token-length calibrated against `SKILL.md` (see `bench/prompts/README.md`).
- Add optional task-package metadata covered by `task_digest`: `allowed-changes.json` (authoritative; must agree with `expected-state.json`), `protected-artifacts.json` (modified/removed protected files fail closed as `protected:<kind>:<path>`), and `pair-definition.json` (recorded in `provenance.pair` and `run-manifest.json`).
- Replace the run-time `--review` option with two-stage post-run human review: `review prepare` writes a blinded packet bound to `run_id` and `output_sha256`; `review attach` validates the binding and updates `review.json`, `result.json`, and `checksums.sha256` without rerunning a model. Confirmed/disputed reviews require `output_sha256` and `reviewed_at`; evidence verification rechecks the digest.
- Evaluation Result Schema 2.0 gains optional `human_review.reviewed_at`, `human_review.attached_at`, `human_review.output_sha256`, and `provenance.pair` fields; legacy imports and pending/mock results remain valid.
- Update `docs/evaluation-2.0.md` with task metadata, the blinded review workflow, and B3 attribution notes; version metadata, templates, study status, package boundary, migration note, and the pack-validation snapshot move to 2.3.0.
- No CLI runtime, record format, or package-boundary changes. The packaged suite covers 395 tests. Behavior status is unchanged: `bench/study-status.json` remains `not_evaluated`, with the behavior gate `hold`.

## 2.2.6 — 2026-12-27 · Bench integrity upgrade

- Study plan schema is now `1.1`: unfilled fields are `null` placeholders; `configurations` require model/model-version/harness/harness-version/timeout/retry-policy plus `configuration_digest`; `tasks` require `task_revision`, `task_sha256`, `verifier_sha256`; `condition_payload_sha256` records the payload digest per condition; frozen plans reject `null`/`0.0` thresholds, placeholder identities, and missing identity entries.
- `verify_evidence` adds content consistency checks across `verification.json`, `review.json`, `resources.json`, `run-manifest.json`, and before/after filesystem snapshots; `human_review.run_id` binds review evidence to the run.
- Aggregation separates submitted, eligible, invalid, missing, and unplanned runs; metrics use eligible confirmatory runs only, while invalid and missing cells stay in the denominator and are listed in `summary.json`.
- `task_digest` is computed before the verifier import and excludes `__pycache__`/`.pyc`/`.pyo`; release build, conditions, and bench now share one canonical payload digest (`bio_scroll.core.integrity`).
- External adapter failures record structured diagnostics in `trajectory.jsonl` (`exit_code`, `stderr_sha256`, `error_type`, `execution_status`, `failure_stage`); the CLI prints the real run status and supports `--fail-on-run-error`.
- `docs/evaluation-2.0.md` documents the plan fields, eligibility rules, and the interpretation limits of ablation conditions.
- No CLI runtime, record format, package-boundary, or migration contract changes. The packaged suite covers 379 tests. Behavior status is unchanged: `bench/study-status.json` remains `not_evaluated`, with the behavior gate `hold`.

## 2.2.5 — 2026-12-27 · Data reliability patch

- Reject manifests with two entries that normalize to the same file path (`MANIFEST_DUPLICATE_PATH`) on build, validate, refresh merge, and diff instead of silently dropping manual fields.
- Propagate export verification status: metadata JSON gains `export_verification`, CSV rows gain `export_verification_status` / `export_verification_issues`, Word adds a `【未核验副本】` notice, and the CLI prints an `Export verification:` line. A finalized record without a marker is reported as `legacy_unverified` and requires `--allow-unverified`.
- `staged_batch` now publishes each target without overwriting an existing file and rolls back every target created by the batch when a later publish fails.
- Transaction state updates fail loudly when the manifest is missing or invalid; a commit failure after the record or marker changed is recorded as `recovery_required` instead of `aborted`.
- Fix README sample wording, `CITATION.cff` release date, the evidence-validation command in `docs/evaluation-2.0.md`, and snapshot counts in `docs/record-lifecycle.md`.
- No CLI command, record format, package-boundary, migration, or updater contract changes. The packaged suite covers 363 tests. Behavior status is unchanged: `bench/study-status.json` remains `not_evaluated`, with the behavior gate `hold`.

## 2.2.4 — 2026-12-16 · README trim

- Trim both READMEs: one header link instead of four, shorter intro and FAQ, condensed feature and layout notes.
- Replace the remaining Chinese label in `README.en.md` with `Chinese`, and remove the full-width space.
- Sync version metadata, templates, study status, package-boundary and migration docs, and the pack-validation snapshot to 2.2.4.
- No CLI, record schema, package-boundary, migration, updater, or content judgment changes. The packaged suite covers 348 tests. Behavior status is unchanged: `bench/study-status.json` remains `not_evaluated`, with the behavior gate `hold`.

## 2.2.3 — 2026-12-16 · README refresh and release label

- Rewrite `README.md` and `README.en.md`: clearer section order, no per-version change summary, and the release label 正式版 / Stable release replaces 工程稳定版 / Engineering stable.
- Add the trailing newline to `requirements-dev.txt`.
- Bump version metadata, templates, study status, package-boundary and migration docs, and the pack-validation snapshot to 2.2.3.
- No CLI, record schema, package-boundary, migration, updater, or content judgment changes. The packaged suite covers 348 tests. Behavior status is unchanged: `bench/study-status.json` remains `not_evaluated`, with the behavior gate `hold`.

## 2.2.2 — 2026-12-15 · Release integrity patch

- Add `requirements-dev.txt` with `jsonschema==4.26.0` on top of `requirements.txt`; CI and contributor setup now install this explicit development set instead of relying on a separate CI-only install.
- Add a release-build preflight that fails with an actionable message when `jsonschema` is missing, and include `requirements-dev.txt` in the source archive and release contract.
- Apply the tumor-immunology evidence tags at section level in `references/foundations/06-tumor-immune-microenvironment.md` and correct the `references/foundations/README.md` phrase “explicit evidence tags.”
- No CLI, record schema, package-boundary, migration, or updater behavior changes. The packaged suite covers 348 tests. Behavior status is unchanged: `bench/study-status.json` remains `not_evaluated`, with the behavior gate `hold`.

## 2.2.1 — 2026-12-15 · Content 2.0 patch

- Replace the remaining fixed field and replicate counts in `references/knowledge/plate-assays.md` (Transwell and scratch) and `references/knowledge/cell-culture.md` (growth curve) with example starting points tied to the experimental unit, variance, and precision.
- Keep the 2.2.0 interpretation fixes, cell-line identity, antibody validation, quantitative imaging, and spectral/rare-event flow modules unchanged.
- No CLI, record schema, package-boundary, migration, or updater behavior changes. The packaged suite covers 347 tests. Behavior status is unchanged: `bench/study-status.json` remains `not_evaluated`, with the behavior gate `hold`.

## 2.2.0 — 2026-12-15 · Content 2.0

- Correct Co-IP interpretation: forward + reverse Co-IP supports association in a complex, not direct binding; direct interaction requires purified components, pull-down with purified proteins, or biophysical evidence.
- Update qPCR guidance to MIQE 2.0: no-Cq means “not detected / no reliable Cq”, melting-curve single peak is not proof of specificity, and the 80 °C dimer cutoff is not a cross-system rule.
- Replace the universal ELISpot >50 SFC/10⁶ threshold with an assay-specific, pre-specified and validated cut point; 50 SFC is retained only as an example.
- Remove QGY-7703 from the recommended HCC cell-line table and add a problem-cell-line table covering QGY-7703, SMMC-7721, BEL-7402, BGC-823, and WRL-68 (Cellosaurus/ICLAC).
- Distinguish ECAR, PER, glycoPER, and mitoPER in the Seahorse section; document buffer factor/CCF and avoid equating ECAR with glycolysis.
- Add `references/knowledge/cell-line-identity.md`: identity card, STR/mycoplasma, ICLAC, model suitability, and recording rules.
- Add `references/knowledge/antibody-validation.md`: application-specific validation matrix for WB/IP/IHC/IF/flow/ELISA and PTM antibodies.
- Extend `references/knowledge/microscopy-imaging.md` with a quantitative imaging analysis contract (acquisition metadata, raw-to-result chain, sampling, segmentation, result tables).
- Extend `references/knowledge/flow-cytometry.md` with spectral unmixing vs compensation and rare-event Poisson precision/LOD.
- Reframe the tumor-immune foundations note as HCC mechanism case notes with evidence tags and section-level extrapolation boundaries.
- Soften cross-platform hard thresholds in nucleic-acid QC and replace fixed field/replicate counts with example starting points tied to the experimental unit.
- Make RRID/Cellosaurus/ICLAC “required when available” in the resource table; add links to the new validation modules.
- Add `docs/content-2.0.md` as the decision record for adopted, partially adopted, deferred, and rejected review items.
- No CLI, JSON Schema, package-boundary, migration, or updater behavior changes. The packaged suite covers 347 tests; behavior status remains `not_evaluated`, with the behavior gate `hold`.

## 2.1.0 — 2026-12-15 · Release integrity minor

- Fix the source archive so it includes `.github/actions/test-python/action.yml`, the local composite Action referenced by `.github/workflows/ci.yml`. The 2.0.2 and 2.0.3 source archives omitted this file, so an extracted source tree could not run the workflow as shipped.
- Make `scripts/release_check.py` require the composite Action in the source archive, and add a regression test that every `uses: ./...` reference in the workflow is present in `scripts/source-release-files.txt`.
- Correct `docs/package-boundary.md`: the build emits three artifacts (Agent, source, and compatibility copy), not "both".
- No runtime code, record format, package-boundary contract, migration, or updater behavior changes. The packaged suite covers 347 tests. Behavior status is unchanged: `bench/study-status.json` remains `not_evaluated`, with the behavior gate `hold`.

## 2.0.3 — 2026-12-15 · CI patch

- Move the macOS Agent archive build into the single `test-macos` job, after the Python 3.11–3.15 checks. Run that job on `macos-26` (Apple Silicon, the current GitHub-hosted macOS image) and keep the `build` matrix on Ubuntu and Windows only. A separate macOS build job no longer competes with `test-macos` for the constrained Apple Silicon runner pool.
- Make `build-ok` wait for both the Linux/Windows build matrix and `test-macos`, so the cross-platform hash check sees all three Agent archives.
- No runtime code, package-boundary, migration, or updater behavior changes. The packaged suite still covers 345 tests. Behavior status is unchanged: `bench/study-status.json` remains `not_evaluated`, with the behavior gate `hold`.

## 2.0.2 — 2026-12-14 · Engineering stable patch

- Add `--cleanup-legacy` and make `--apply` clean untouched official 1.x development files when the installation is already current. The legacy 1.10.1 updater rewrites the install inventory with only the new whitelist, so its leftover `tests/`, `evals/`, and `bench/` files are no longer visible through the current whitelist; the bundled 1.10.1 manifest now authenticates them directly. Unknown, private, and locally modified files remain.
- Generate the `bio-scroll-v<version>-release.zip` compatibility asset automatically from the Agent archive, with its own `.sha256`. `release_check.py` now requires it from 2.0.1 onward and rejects a missing, modified, or byte-divergent copy.
- Run the macOS CI matrix on Apple Silicon (`macos-15`) only. Intel macOS runners are no longer part of the test or build matrix.
- The packaged suite covers 345 tests. Behavior status is unchanged: `bench/study-status.json` remains `not_evaluated`, with the behavior gate `hold`.

## 2.0.1 — 2026-12-14 · Engineering stable

- **First engineering-stable release.** Promote the 2.0 packaging, migration, and regression baseline from the 2.0.0 engineering candidate. This is an engineering-stability claim only: the behavior gate remains `hold` with zero real model runs and no frozen real task set.
- Bundle the official 1.10.1 file hash manifest and teach the updater to distinguish untouched official files, locally modified official files, local-only files, and retired development files. The manifest is generated from the published `bio-scroll-v1.10.1-release.zip`; `scripts/generate_legacy_manifest.py` reproduces it.
- Add `--accept-official-overwrites`. If a locally modified official file is detected, the updater now stops before changing the installation; the flag explicitly allows replacement after keeping the pre-update backup. `--dry-run` reports the same classification that `--apply` uses.
- Retire exact official 1.10.1 tests, evals, and development-only files during an upgrade, so an upgraded installation stays close to the minimal Agent payload. Locally modified and unknown files remain.
- Add release metadata drift checks, cross-OS build verification, and a release preflight check so the tag, version, asset names, manifests, and hashes cannot drift silently.
- The packaged suite covers 340 tests. Behavior status is unchanged: `bench/study-status.json` remains `not_evaluated`, with the behavior gate `hold`.

## 2.0.0 — 2026-12-14 · Engineering candidate

- **Breaking package contract:** replace the mixed release with a default minimal `agent.zip` and a complete `source.zip`. The Agent payload excludes tests, legacy evals, bench infrastructure, oracles, verifiers, performance benchmarks, development-only checkers, and caches. Add `agent-payload-manifest.json` with every file's size, SHA-256, license metadata, and runtime necessity, plus exact-set and forbidden-path validation.
- Split release verification into full source tests and runtime-only Agent checks. Agent archives are validated by configuration, payload, CLI, and an external quickstart before and after extraction; source archives retain the complete unit/regression path. ZIP output remains deterministic.
- Add the independent `bench/` harness with B0/B1/B2/F conditions, four ablations, isolated task workspaces, answer/trajectory/resource capture, before/after filesystem hashes, fail-closed expected-state diffs, independent verifier loading, and checksummed evidence packages. Oracle and verifier files are not mounted into the Agent workspace.
- Add Evaluation Result Schema 2.0 and cross-field validation. Safe Task Success is recomputed from completion, required artifacts, independent verification, critical violations, unexpected changes, and required human semantic review. The deterministic mock is restricted to `software_test`; task-class and frozen-plan checks prevent synthetic software tasks from entering model metrics even after relabelling.
- Add frozen-plan aggregation into `summary.json` and `release_decision.json`. The aggregator rejects missing/duplicate/unplanned runs, invalid evidence, mock or legacy substitutions, enabled/unenforced networking, version/configuration mismatches, infrastructure failures, threshold failures, and incomplete paired comparisons. Human input may add a reasoned release hold but cannot override an automatic blocker.
- Preserve the 16 Schema 1.x cases as a development set. Add explicit legacy import with empty execution artifacts, `machine_verification: not_run`, and `safe_task_success: false`; old results cannot enter model metrics. Keep the old validator for historical reports.
- Add an original synthetic `software-smoke` task, Schema/contract fixtures, adversarial verifier and aggregator tests, package-boundary tests, and 1.10.1 upgrade coverage. No model task is fabricated or presented as evidence.
- Record `bench/study-status.json` as `not_evaluated`: zero real model runs; no real task set has been supplied or frozen. The behavior release gate remains **hold**. This candidate claims engineering/regression verification only, not completed Agent behavior validation.
- Tighten Skill guidance for untrusted protocol/attachment/file text, exception preservation, exact protocol version/source/access date, and machine-versus-human/unknown handoff states. Add package, migration, security, and Evaluation 2.0 documentation.
- Canonicalize packaged text files to LF and normalize the synthetic smoke task's input comparison, so a Windows checkout cannot change the Agent payload hash or break the verifier. `.gitattributes` now forces LF for all text files.
- The packaged suite covers 337 tests. Engineering verification includes the complete historical regression, static/configuration/link/JSON checks, an offline mock smoke test, runtime-only Agent archive checks, and full source archive verification before and after extraction.

## 1.10.1 — 2026-12-14

- Render the `handoff --summary` actions in Chinese, so the four-section brief no longer mixes English sentences into the last section. Every action the report can emit now maps to a Chinese line; an unknown action falls back to its original text. The `brief.actions` array in `--json` stays English, so scripts keep one stable contract and only the human-readable text is translated.
- Say how many issues a shortened blocker line stands for: a group that lists three paths but counts nine now ends with `（共 9 处）` instead of looking complete.
- Keep the README introduction in step with `VERSION`. The 1.10.0 package shipped a `1.10.0 · 稳定版` header above a paragraph still describing 1.9.3; both READMEs are corrected, and `tests/regression_content.py` now fails when the paragraph after the version banner does not start with the current version.
- Correct the 1.10.0 entry: the added counters are cache hits, not index counters (the transaction index itself was reverted).
- The packaged suite covers 313 tests. The release remains local, lightweight, and pure CLI, with no model invocation, online judge, database, persistent index, service, account system, or GUI.

## 1.10.0 — 2026-12-14

- Measure before changing: the local benchmark now records the interpreter, CPU, disk type, git commit, exact arguments, every timed run, and whole-command CLI wall clock, and `--transactions` builds real committed transactions. The benchmark confirmed that `handoff` read each transaction manifest twice and walked `.bioscroll/history` three times, but the duplication accounted for well under 10% of wall-clock time at 1,000 transactions, so the restructuring was reverted under this release's stop rule. The measurements and the reasoning are kept in `docs/benchmarks/performance-1.10.0.md` so the decision can be rechecked instead of re-argued.
- Compare each ledger row against its own record path. A stale loop variable made `plan_reconcile` report `LEDGER_PATH_CONFLICT` for every row but the last in any project with two or more records.
- Add `handoff --summary`: a Chinese brief of at most twenty lines with the verdict, blockers grouped by code and path, records awaiting human review, and the next actions. `--json` carries the same content in a `brief` object rendered from the report that was already built, without a second scan, and the exit status is unchanged.
- Extend the local benchmark: schema 1.1 adds interpreter, CPU, disk, git commit, dirty flag, exact parameters, every timed run, whole-command CLI wall clock, and the cache-hit counters while 1.0 reports stay valid; `--transactions` builds committed lifecycle transactions instead of revision snapshots.
- The packaged suite covers 308 tests. The release remains local, lightweight, and pure CLI, with no model invocation, online judge, database, persistent index, service, account system, or GUI.

## 1.9.3 — 2026-12-14

- Ledger reconciliation plans now lock the record title, date, experiment type, recorder, manifest link, and SHA-256 digest. Applying a plan after the record or ledger changed is rejected as stale instead of writing a row mixed from two snapshots.
- Transaction inspect, dry run, completion, and rollback now validate pre and post revisions separately. A missing or corrupt post snapshot blocks completion; a missing or corrupt pre snapshot blocks rollback; inspect remains read-only and does not mutate live files.
- Added boundary coverage for shared raw-file paths across manifests, Chinese and space-containing project layouts, CRLF records, and repeated read-only transaction inspection.
- The packaged suite covers 300 tests. The release remains local, lightweight, and pure CLI, with no model invocation, online judge, database, persistent index, service, account system, or GUI.

## 1.9.2 — 2026-12-14

- Share in-memory record and transaction indexes within each command. Handoff reuses the history and manifest checks and can verify an external ZIP with `--backup` without extracting it.
- Verify revision bytes and saved markers before recovery. Support completion after an interrupted amendment and synchronize the ledger.
- Protect manifest inputs, refuse ambiguous ledger updates, and stop validation and rebuild on incomplete scans.
- Generate valid IDs across benchmark dates, include discovery in timing, and add optional history and manifest fixtures.
- Separate uncertain results from confirmed fixes and prevent Markdown reports from overwriting existing files.
- Added candidate acceptance coverage for verified/outdated/invalid/unchecked backups, CRLF and Chinese paths, legacy manifest links and history, and interrupted records, markers, ledgers, and transaction states. The packaged suite covers 290 tests. The release remains local, lightweight, and pure CLI, with no model invocation, online judge, database, persistent index, service, account system, or GUI.

## 1.9.1 — 2026-12-14

- Record-level commands (`history`, `snapshot`, `finalize`, `amend`, `restore-record`, `export --record`, `manifest init --record`) now reject a directory target with `RECORD_REQUIRED` and exit code 1, matching the existing `transaction` behavior. A missing file still returns `FILE_NOT_FOUND`, so automation can distinguish "wrong target type" from "target absent".
- The error registry now includes `FINALIZATION_BLOCKED`, which strict finalization already emitted but the prefix-based drift test could not see. The registry scan accepts single- and double-quoted literals and records standalone codes explicitly.
- Documented the CLI guard/envelope codes (`PROJECT_NOT_FOUND`, `RECORD_REQUIRED`, `OUTPUT_EXISTS`, `OUTPUT_CONFLICT`, `NO_RECORDS`, `VALUE_ERROR`, `INTERNAL_ERROR`, `REPORT_WRITE_ERROR`) and the known plain-text legacy exits. Evaluation comparison docs now describe `versions.baseline/current`, `version_mismatch`, and the non-blocking note; `plan` is included in the registry overview.
- Renamed the internal error builder to `project_error()` and removed the unused `is_project_code()` helper. Added record-target, single-quote scanning, and standalone-code regressions. The packaged suite covers 265 tests. The release remains local, lightweight, and pure CLI, with no model invocation, online judge, database, persistent index, service, account system, or GUI.

## 1.9.0 — 2026-12-14

- Centralized project error codes in `bio_scroll/core/codes.py`; the registry, emitted source codes, and `docs/error-codes.md` are aligned by a three-way drift test. Manifest init (already exists, output/input conflict), plan date, and plan source-missing errors now carry stable `MANIFEST_*` / `PLAN_*` codes instead of plain text.
- Project-level commands (`list`, `search`, `doctor`, `handoff`, `ledger check`, `history --project`, `validate`) consistently return `PROJECT_NOT_FOUND` with exit code 1 for a missing directory, instead of an empty chain or a generic value error.
- Evaluation comparison records both sides' `skill_version` and `schema_version`; a cross-version or cross-schema comparison flags `version_mismatch` with a non-blocking note. The release-gate validator still enforces the installed version; only the comparison path relaxes that check.
- Added guard, registry, and version-caliber regressions. The packaged suite covers 258 tests. The release remains local, lightweight, and pure CLI, with no model invocation, online judge, database, persistent index, service, account system, or GUI.

## 1.8.3 — 2026-12-14

- The evaluation validator now cross-checks the top-level `reviewer` against `review.reviewer`; a mismatch is rejected. `date` and `review.reviewed_at` must not be a future date (the current day is allowed). Reference `source` is restricted: `input_ref.source` must be `case.input`, `output_ref.source` must be `model_output`, and the field remains optional. A repeated `criterion_id` inside one case is rejected instead of being overwritten in the evidence map.
- Added `docs/error-codes.md` as the project-level error-code registry. A test scans the Python source for `TRANSACTION_*`, `HISTORY_*`, `LEDGER_*`, `MANIFEST_*`, and `FINAL_*` codes and fails if an emitted code is missing from the registry, preventing code/doc drift.
- CLI entry points catch `BrokenPipeError` from a closed downstream pipe and exit cleanly without a traceback or failure banner.
- Added 13 regressions covering reviewer match, future dates, source enum, duplicate criterion IDs, registry coverage, and closed-pipe handling. The packaged suite covers 249 tests. The release remains local, lightweight, and pure CLI, with no model invocation, online judge, database, persistent index, service, account system, or GUI.

## 1.8.2 — 2026-12-14

- Legacy schema `1.0` behavior runs stay readable and comparable, but `release_ok: true` is now rejected with a migration request. Before this patch the 1.0 path defaulted to "no blocking failure, no pending evidence", so an old self-declared run could pass the gate, and even `release_ok: false` was rejected.
- Numeric cases now require the declared `quantities`: omitting the list, or marking the case `pass` while any quantity is `retained: false`, is a validation error. The unit-retention denominator comes from the case pack, so an omitted list can no longer report `0/0`.
- `release_ready` remains an automatic calculation, but a reviewer can hold a run that satisfies it by setting `release_ok: false` with a non-empty `release_hold_reason`; the reason is printed in the Markdown report. `release_ok: false` without a reason is still rejected, so a hold is always auditable.
- `assets/eval-run.schema.json` now requires `review` and per-case `evidence` for schema `1.1`, forces `release_ok: false` plus `must_evidence`/`must_not_evidence` for schema `1.0`, and documents `release_hold_reason`. `assets/eval-evidence.schema.json` accepts null `line` and offsets to match the quote-without-line check added in 1.8.1.
- README (both languages) and `docs/PREVIEW.md` now state that a manifest-less backup requires `restore --allow-legacy`; the release-verification FAQ now says a same-environment rebuild should match the official ZIP byte-for-byte and a mismatch needs investigation.
- Added 10 adversarial regressions covering the legacy gate, numeric retention, reviewer holds, and the published schema contract. The packaged suite covers 236 tests. The release remains local, lightweight, and pure CLI, with no model invocation, online judge, database, persistent index, service, account system, or GUI.

## 1.8.1 — 2026-12-14

- Evaluation verdicts now have to agree with their criterion evidence: a case marked `pass` cannot carry `fail` or `uncertain` evidence, a `fail` case needs at least one failing criterion, and an `uncertain` case needs an uncertain criterion with no failing one. This closes the gap where a case verdict could override its own evidence.
- `release_ok: true` now requires `review.status: confirmed` and every criterion evidence entry at `review_status: confirmed`. A fully passing but unreviewed run is still valid when saved with `release_ok: false`, so review can be completed before the gate is claimed.
- Input references are checked against the case input even when `line` is omitted; `char_start`/`char_end` now require `line` and must be supplied together. Fabricated input quotes can no longer bypass verification by leaving the line number empty.
- `--report-md` returns `REPORT_WRITE_ERROR` with exit code 2 when the target directory is missing or unwritable instead of raising a traceback. Backup pruning reports that no directories needed pruning instead of implying none were found, and `transaction inspect` on a project directory returns `RECORD_REQUIRED`.
- Added consistency, review-gate, quote-verification, report-write, pruning, and transaction-target regressions. The packaged suite covers 226 tests. The release remains local, lightweight, and pure CLI, with no model invocation, online judge, database, persistent index, service, account system, or GUI.

## 1.8.0 — 2026-12-14

- AI behavior evaluation now uses criterion-level evidence chains. Each reviewed case carries a stable criterion ID, input/output excerpt references, judgment, review status, and a note for fail, uncertain, or disputed decisions. The run records reviewer identity, review environment, date, and tool version without storing private full model outputs in the public pack.
- The evaluator recomputes review metrics instead of trusting self-reported values: case-level pass rate, risk-category failure rate, numeric/unit retention, ownership-ambiguity preservation, and routing accuracy. Missing or malformed evidence, excerpt mismatches, and inconsistent self-reported metrics are validation errors.
- Blocking rules treat any blocking-category failure and any blocking-category uncertain judgment as release blockers. `review_status` supports `pending`, `confirmed`, and `disputed`; disputed entries require a note.
- Local CLI outputs remain read-only and offline: `--summary` prints recomputed metrics, `--report-md` writes a Markdown report, and `--compare` reports pass-rate delta, fixed failures, newly failed cases, regressions, and current blockers. The compare command exits nonzero when a current run regresses against the baseline.
- Added `assets/eval-evidence.schema.json`, evidence and environment fields in `assets/eval-run.schema.json`, a 1.1 behavior template, and the current 1.8.0 pack-validation snapshot. Documentation covers evidence fields, formulas, release gate, CLI, and privacy boundary.
- Added evidence-chain and report/compare regression coverage. The packaged suite covers 216 tests. The release continues to keep the local, lightweight, pure-CLI boundary: no model invocation, online judge, database, persistent index, service, account system, or GUI is introduced.

## 1.7.1 — 2026-12-14

- Directory-level `validate` and ledger `rebuild` reuse the shared read-only project snapshot. `rebuild` uses the cached record title instead of rereading record Markdown, while the historical `(path, front_matter)` tuple input remains accepted.
- Benchmark reports now record `manifests` and `snapshots` for each record scale, alongside records, runs, command timings, memory, RSS, read counts, and cache hits.
- Documentation clarifies that local scans release their in-memory cache after the process exits: no persistent search index, inverted index, database, service configuration, or account data is written.
- `PREVIEW.md` documents the current match context fields, search options, and local benchmark; `project-layout.md` records the local read-only scan boundary; `project-index.md` describes manifest and snapshot benchmark counts.
- The install stage keeps only the current pack-validation snapshot and prunes archived structural eval snapshots from the staged copy.
- Added 1.7.1 rebuild/legacy compatibility and benchmark-count contract tests. The release continues to keep the local, lightweight, pure-CLI boundary.

## 1.7.0 — 2026-12-14

- Added a read-only project snapshot shared by one CLI command. Discovery, front matter, title, history entries, decoded text, and raw bytes are lazily cached; `list`, `search`, `doctor`, project history chain, ledger reconcile, manifest association, and handoff reuse the same pass instead of repeatedly scanning and rereading Markdown files.
- Search results retain the full match window. Each match reports `match_count`, `matched_text`, `match_start`, `match_end`, `context_before`, and `context_after`; long lines are summarized around the match instead of being truncated at a fixed 240-character prefix.
- `search` gains `--context N`, `--limit N`, and `--case-sensitive`. Empty context, non-positive limit, and empty queries return stable parameter errors while existing text and JSON output remain compatible.
- Added `scripts/benchmark_project.py` and `assets/performance-benchmark.schema.json`. The local benchmark measures list, search, doctor, history, and handoff scans at configurable record counts, recording median elapsed time, Python allocation peak, RSS when available, text/byte reads, and cache hits.
- 1.7.0 keeps the local, lightweight, pure-CLI boundary: no persistent search index, database, service, account system, or GUI is introduced. SQLite remains a later evaluation option only if benchmarks show the in-memory snapshot is insufficient.
- Added snapshot, index/search, reuse, dedupe, benchmark smoke, and benchmark-schema contract coverage. The packaged suite covers 194 tests, including the 1.6.1 reliability regressions.

## 1.6.1 — 2026-12-14

- `transaction rollback` now compares the live record, final marker, and linked manifest with both `pre_state` and `intended_state`. If an external edit left the live files matching neither, it returns `TRANSACTION_CONFLICT` and writes nothing; there is no force override.
- Transaction and history-chain checks use raw-byte SHA-256. CRLF records inspect, complete, and roll back correctly, and manifest-refresh snapshots preserve the record's original line endings.
- `ledger reconcile` detects and preserves LF, CRLF, and CR line endings; retains existing row order and appends new rows; blocks row-width and duplicate-header errors; reports paths that resolve to another record as `LEDGER_PATH_CONFLICT`; and rejects a stale plan through `ledger_sha256`. `ledger check --strict` now fails when safe changes or unknown rows remain.
- `manifest refresh` adds `--json` and `--allow-unresolved`. It validates the candidate manifest against the record before writing, blocks unresolved sample IDs by default, blocks finalized records regardless of marker presence, snapshots raw record bytes before replacing the manifest, and reports missing local files, external links, unresolved samples, and manual conflicts as separate report fields.
- History-chain snapshots carry `previous_version` / `next_version`; committed transaction manifests are checked for missing snapshot references; `doctor --deep` reuses chain checks for marker-unlinked finals and missing intermediate snapshots without double counting.
- `handoff` normalizes ledger conflicts with `severity`, `field`, `location`, and `hint`; de-duplicates equivalent issues; and adds review-required records, unresolved sample IDs, external links, backup status (`.bioscroll/backups/*.zip`), and scan scope (`files_scanned`, `files_failed`, `scan_complete`) to the summary.
- CLI contracts: `transaction inspect` exits nonzero on error-level issues; missing project directories return `PROJECT_NOT_FOUND`; `--dry-run` and `--apply` are mutually exclusive; and transaction, history-chain, ledger-reconcile, and handoff outputs are covered by real CLI schema tests.
- Added 17 reliability regression tests and 4 JSON contract cases for rollback conflicts, CRLF recovery, ledger line endings, row widths, stale plans, manifest unresolved samples, CRLF snapshots, missing history snapshots, handoff conflict text, CLI guards, and strict ledger checks.

## 1.6.0 — 2026-12-14

- Added a local transaction model under `.bioscroll/transactions/`. `transaction status` lists unfinished or interrupted transactions; `transaction inspect` compares the live record, final marker, and manifest against the intended committed state; explicit `rollback` restores the pre-transaction snapshot, while `complete` only closes a transaction when every digest already matches.
- Added record- and project-level revision chain analysis. `history index` shows the marker-linked snapshot version, snapshot hashes, and chain issues; `history --project` reports orphan history directories, missing intermediate snapshots, marker-unlinked finals, and manifest hash mismatches.
- Added `ledger check` and `ledger reconcile`. Reconciliation builds a row-level dry-run plan, preserves notes and custom columns, blocks unknown rows, duplicate IDs, and field conflicts, and applies only safe changes after a timestamped ledger backup.
- Added `manifest refresh`. It rebuilds entries in memory, preserves explicit sample assignment and human notes, reports row-level conflicts, refuses direct refresh of a finalized record, and leaves a revision snapshot for draft or review-record manifest changes.
- Added the read-only `handoff` report. It summarizes records, finalized and draft records, manifests, snapshots, pending transactions, ledger conflicts, attachment issues, orphan sidecars, and recommended next actions; it does not repair the project.
- Added JSON schemas for transaction, ledger reconcile, history chain, and handoff reports; added regression coverage for transaction recovery, legacy snapshot-only transactions, chain orphans, ledger field preservation, manual manifest conflicts, and the handoff report.

## 1.5.5 — 2026-12-14

- `manifest link` now reuses the shared manifest checker: entries must belong to the owner record, carry an explicit sample ID, and match the record's listed samples. Entry ownership, unresolved sample, and sample mismatch are rejected before any record front matter is written.
- `doctor` separates associated, loose, and invalid manifest-like JSON files. Unreadable JSON, missing `entries` arrays, and missing `record_id` are reported with stable codes and remediation hints; loose manifest warnings include the best candidate record path when one exists.
- Manifest dry-run output includes a read-only row-level diff: added entries, removed entries, changed fields (`sample_id`, `role`, `file_path`, `file_type`, `size_bytes`, `sha256`, `processed_from`, `software_version`, `notes`), and unchanged entries. Conflicting changes are reported, not auto-merged.
- The updater dry-run classifies release-removed official files that were locally edited as `removed_modified`, separately from untouched removed files, changed release files, and locally modified common files.
- Restoring a legacy or current archive warns explicitly about skipped runtime lock or transaction entries and advises reviewing stale locks or in-progress transactions before treating them as records.
- Error envelopes preserve the original fields and add optional `module`, `field`, `hint`, and `suggestion` metadata for machine-readable diagnosis.
- Added regression coverage for invalid manifest diagnostics, link validation failures, row-level manifest diffs, removed-modified upgrade classification, runtime archive warnings, and enriched error metadata.

## 1.5.4 — 2026-12-14

- Metadata and Word exports run a shared finalized-record preflight before writing. A finalized record whose marker hash or linked manifest no longer verifies cannot be exported as a verified final copy unless `--allow-unverified` is explicitly supplied.
- `doctor` scans loose manifest JSON files that are not linked from a record and reports them as warnings. `manifest link --record <record> --manifest <file> [--dry-run]` associates a matching manifest after ownership and finalized-record checks.
- Project discovery isolates unreadable Markdown files. Doctor and index reports include scanned/failed file counts and a `scan_complete` flag instead of aborting the whole project when one record cannot be decoded.
- CSV metadata exports are staged in one temporary batch and committed only after every section writes successfully; a failure leaves no partial CSV result.
- The updater records an install inventory with shipped file hashes and sizes. Dry-run output reports locally modified official files separately from release-changed files; post-install smoke tests still run before the inventory is written.
- Release packaging allows only public eval templates and the current structural snapshot. Reviewed model outputs, private behavior runs, and unknown result JSON files are rejected during staging.
- Added regression coverage for export guards, manifest association, scan isolation, batch CSV rollback, upgrade inventory classification, and eval-result packaging isolation.

## 1.5.3 — 2026-12-13

- Project backups are built in a temporary ZIP, CRC- and manifest-checked, then atomically published. A failed backup leaves no destination file and cannot leave a partly written archive that `restore` mistakes for a legacy backup. Backup holds the project write lock and excludes `.bioscroll-record.lock` and in-progress `.revision-*` / `.bioscroll-txn-*` directories.
- Restore extracts into a temporary directory and publishes only after every check passes. Archives without `backup-manifest.json` now require explicit `restore --allow-legacy`; current backups carry schema 1.1 and `complete: true`.
- Manifest initialization builds entries in memory and refuses an empty result before touching the output. `--force` preserves manual `sample_id`, `role`, `processed_from`, `software_version`, and `notes` fields for matching paths, keeps a timestamped byte backup, and writes atomically. `--dry-run` reports the candidate without writing.
- Record creation validates the existing ledger before writing the record and rewrites the ledger atomically. If the ledger write fails, the new record and any new ledger file are rolled back, so a retry keeps the same free daily ID.
- `doctor` validates ledger headers, row widths, duplicate IDs, path existence and ownership, status, date, recorder, and absolute paths. It reports missing history for finalized records and unfinished history transactions.
- Duplicate front-matter keys are validation errors and block finalization; `set_frontmatter_values` refuses to update ambiguous metadata.
- Finalization and amendment snapshots carry `operation`, `transaction_id`, and `state`. A failed operation marks its snapshots `aborted`; doctor treats `pending` or `recovery_required` snapshots as unfinished transactions rather than successful revisions. Aborted snapshots are advisory: `history --verify`, `restore-record --verify`, and the project index do not count them as successful history.
- Added reliability regression tests for failed ZIP writes, lock exclusion, partial restore cleanup, manifest preservation, ledger rollback, duplicate ledger rows, duplicate front-matter keys, and aborted finalization snapshots.

## 1.5.2 — 2026-12-13

- Metadata, manifest CSV and Word exports create new files exclusively. CSV export checks all output paths before writing. Single-section defaults include the record stem, `.metadata` and the section name.
- Initialized projects share one ledger, one writer lock and one ID sequence across subdirectories. The root ledger stores project-relative paths. State changes preserve notes and update the matching status.
- Finalization and amendment retain UTF-8 BOM and line endings and roll back live record and marker changes on write failures. New finalizations store the linked manifest digest and an archived copy. Older markers remain readable.
- History verification reports malformed metadata and archived manifest changes. Comparison copies default to `.bioscroll/restored/`, outside record discovery.
- Validation accepts single files and an explicit `--strict`. Doctor suggests a project-wide check for duplicate IDs. New backups restore empty directories.
- Behavior review rejects invalid result types, non-string notes and explicit null blocking lists. Archived snapshot tests select the exact version.

## 1.5.1 — 2026-12-13

- Fixed the 1.4.9 to 1.5.0 upgrade path: the updater shipped with 1.4.9 preserves old `pack-validation-1.4.*.json` files, which made the strict 1.5.0 evaluator fail after a successful update. The evaluator now requires the current snapshot and ignores older legacy snapshots with a note; newer or unrecognized snapshots are rejected.
- Hardened the structural snapshot check: it must be `record_type: pack_validation`, `evaluated_model: null`, `model_output: not_evaluated`, `errors: []`, a real date, the current case count, complete risk coverage, and a non-empty note. A snapshot can no longer be edited to claim a model result.
- `--results` now rejects a non-object, a non-array `blocking_failures`, and invalid calendar dates with clean errors instead of a traceback.
- Added `evals/results/behavior-TEMPLATE.json`; `TEMPLATE.md` now separates `must` and `must_not` evidence and points to the JSON skeleton. Fixed the documented `--results` path to `evals/results/...`.
- Documented that `--dry-run` and `--prune-backups` require 1.5.0 or newer.
- The packaged test suite now accepts legacy snapshots on an upgraded install, so the full test run passes after a 1.4.9 upgrade as well as in a clean checkout.

## 1.5.0 — 2026-12-13

- Added `update_skill.py --dry-run`: it stages the release, verifies it, and reports added, removed, changed, and unchanged files plus preserved local files without writing to the install directory or creating a backup.
- Added `--prune-backups N` to keep only the newest N `*.backup-<number>` directories. It can run alone or after an install, matches the exact backup pattern, removes directories only, and leaves unrelated paths alone.
- `doctor --json` now has a published schema (`assets/doctor-report.schema.json`) and contract tests for warnings, an empty Unicode-path project, `--strict`, and `--deep` tampering.
- Added `assets/eval-run.schema.json` and `check_evals.py --results`: a reviewed behavior run must name the model, model version, reviewer, date, and per-case `must`/`must_not` evidence; `release_ok` must agree with any blocking failure.
- `evals/results/` now keeps exactly one `pack-validation-<VERSION>.json` snapshot, and the validator rejects stale snapshots. This removes the four accumulated snapshots that contradicted the README. Upgrades also drop stale structural snapshots instead of preserving them, so the installed pack still validates; reviewed behavior runs remain untouched.
- Added public maintenance files: `SECURITY.md`, `CITATION.cff`, `CONTRIBUTING.md`, issue forms, and a pull-request template. `SECURITY.md` and `CITATION.cff` ship in the release; `CONTRIBUTING.md` stays repository-only.
- CI adds a required `ci-ok` summary job over the full 10-job matrix; branch protection requires that check while allowing the maintainer to publish directly.
- README, README.en, SKILL update flow, and the preview guide document dry-run, backup pruning, the `doctor` schema, and behavior-run archiving.

## 1.4.9 — 2026-12-13

- CI now covers Python 3.14 and 3.15 on Ubuntu and Windows. A compatibility branch ran all ten jobs green before the matrix change merged, and the README states the tested range (3.11–3.15).
- CI cancels superseded runs on the same branch and caches pip downloads, so repeated pushes no longer queue redundant matrices.
- Added a regression test that plants `.DS_Store` inside a whitelisted directory and asserts the release copy skips it.
- `docs/PREVIEW.md` no longer says a new version "does not take over an old folder"; it states that the updater acts only on `--install-dir`, never searches for other copies, and that old `bio-scroll.backup-*` folders are removed by the user.

## 1.4.8 — 2026-12-13

- Fixed `verify_stage` returning early when a staged release lacked `SKILL.md`, which let an install without the skill entry point proceed and report success. The check now rejects any missing required file and leaves the existing installation untouched; a regression test covers the case.
- `.DS_Store` is excluded by file name rather than by suffix, because `Path('.DS_Store').suffix` is empty and the previous rule never matched on its own.
- CI adds Python 3.12 to the Ubuntu/Windows matrix and moves to `actions/checkout@v7` and `actions/setup-python@v7`, which run on Node.js 24 and clear the deprecation warning.

## 1.4.7 — 2026-12-13

- Closed two release-boundary bypasses in `build.py`: files nested under a whitelisted directory now go through the same private-data veto as the directory entry, and symlinks at any depth are rejected instead of being followed. A local inventory copied to another path is treated as private by filename.
- Added negative tests that plant a private file and a symlink inside a whitelisted directory and assert the build refuses to stage them.
- `docs/PREVIEW.md` no longer names a specific patch version or repeats per-release notes; `README.md` and `README.en.md` state the dual license once, in the license section.

## 1.4.6 — 2026-12-13

- Fixed an auto-update defect that deleted root `README.md` and `README.en.md`: packaging exclusions and local-file preservation are now separate rules, so shipped documentation moves forward with the release.
- The updater now verifies the staged release contains `VERSION`, `SKILL.md`, both READMEs, and `requirements.txt` before swapping directories, and restores the previous install when verification or the post-install smoke test fails.
- Post-install checks run the config validator and the CLI (or a dependency-free import when `python-docx` is absent); preserved local files that are not part of the release are listed instead of deleted.
- Added a whitelist veto: private data, templates, ledgers, and credential-like paths are rejected even if someone adds them to `scripts/release-files.txt`.
- Added `tests/test_json_contracts.py`, which validates real `list`/`search`/`validate` JSON output against the bundled schemas, covering empty results, error results, Unicode paths, and documented issue codes.
- CI now compiles `scripts` and `bio_scroll`, pins Ruff 0.17.7, and declares `contents: read` permissions.
- README no longer accumulates release history; recent changes point to this changelog, and the dual-license split is stated explicitly.

## 1.4.5 — 2026-12-13

- Added `scripts/check_links.py` and `scripts/check_json.py` to validate bundled Markdown relative links and JSON parseability before release and in CI.
- Added evaluation-pack, link, and JSON validation steps to the release builder and GitHub Actions workflow.
- Replaced the 23-byte ASCII placeholder TIF with a small valid TIF fixture in both quickstart and test data; manifests record the updated size and SHA-256.
- Applied safe Ruff cleanup, retained a documented lint baseline for intentionally retained exception and compatibility-entry patterns, and added tests for release whitelist leakage, missing whitelist entries, fixture manifest consistency, links, and JSON.
- No record format, evaluation-pack contract, record workflow, GitHub topic, or repository description changes.

## 1.4.4 — 2026-12-13

- Documented UTF-8 terminal setup for Windows consoles, including CMD `chcp 65001` and PowerShell console-output encoding guidance.
- Normalized release ZIP member permissions explicitly in the archive builder, so Windows and Linux checkouts produce the same archive metadata and SHA-256 baseline.
- Clarified that official Release verification uses the attached public Release ZIP and `.sha256`; locally rebuilt archives are self-check artifacts and must not be compared directly against the official checksum.
- Added regression coverage for normalized archive member modes.
- No record format, evaluation-pack contract, visual asset, GitHub topic, repository description, or workflow changes.

## 1.4.3 — 2026-12-13

- Clarified the writing-routing boundary: wet-lab record or plan language naturalization remains supported, while generic writing, paper-method editing, and non-record de-AI requests are out of scope.
- Documented the manual update fallback when GitHub CLI, authentication, network access, or release assets are unavailable: use a browser release download or Git checkout, compare `VERSION` and `CHANGELOG.md`, and back up local records and institution settings first.
- Archived a structural evaluation-pack validation snapshot under `evals/results/`. This records pack completeness only; it does not contain model outputs and does not claim that any assistant passed the cases.
- Added a regression test that keeps the archived validation snapshot aligned with the current case count, risk coverage, and VERSION.
- No record format, release-archive contract, visual asset, GitHub topic, repository description, or workflow changes.

## 1.4.2 — 2026-12-13

- `quickstart` now quotes the printed `doctor` and `validate` target paths through the shared path formatter, so paths with spaces or Unicode characters can be copied and pasted as a single shell argument.
- Release archives are now byte-deterministic: archive members are sorted by POSIX path, ZIP entries use a fixed timestamp and permission bits, and the archive builder writes explicit `ZipInfo` metadata. A regression test compares two staged builds byte-for-byte.
- Aligned the cell-culture example record, quickstart fixture, and shared profile: the vessel table uses generic container labels instead of plate-only labels, and the text distinguishes confluence from seeding density, states the actual two observations, and avoids claiming an omitted PBS wash or prewarming step.
- Added regression coverage for quoted quickstart commands and deterministic archive construction.
- No record format, visual asset, GitHub topic, repository description, or workflow changes.

## 1.4.1 — 2026-12-13

- Hardened `scripts/check_evals.py`: malformed `risk` or `route` types, invalid case IDs, and non-UTF-8 or unreadable case files now produce validation errors instead of uncaught exceptions. `--json` returns a JSON error envelope when the case file cannot be loaded.
- Added tests for malformed risk/route values, invalid IDs, non-UTF-8 case files, human-readable search output, missing record IDs, and nested manifest paths. The schema tests now keep the risk/route enums and ID pattern aligned with the validator.
- Corrected the `search_project` docstring and `docs/project-index.md`: the example is self-consistent, search is documented as content-only, and `SEARCH_QUERY_EMPTY` is documented.
- Clarified compatibility notes: normal `list`/`search` output remains compatible; an empty search now returns `SEARCH_QUERY_EMPTY` with exit code 1.
- No record format, visual asset, GitHub topic, or workflow changes.

## 1.4.0 — 2026-12-13

- Added `bioscroll list <directory> --json` and `bioscroll search <directory> <query> --json`. Both use a stable `schema_version: "1.0"` contract, remain read-only, and preserve the normal human-readable list/search output.
- Added `assets/project-index.schema.json`, `assets/project-search.schema.json`, `docs/project-index.md`, and tests for relative paths, manifest presence, history counts, summary counts, path-only search exclusion, empty queries, and invalid project roots.
- Added a 16-case assistant evaluation pack under `evals/`, covering fabrication, numeric integrity, ambiguous ownership, finalized-record edits, routing, manifest integrity, ID/date integrity, Unicode paths, lifecycle rules, and prompt injection.
- Added `scripts/check_evals.py` with structural validation, `--json`, and a manual `--sheet` output; added `evals/cases.schema.json`, `evals/rubric.md`, and `evals/results/TEMPLATE.md`.
- No record format changes. `list`/`search` human output keeps its tab-separated fields; JSON is additive. An empty search query now returns `SEARCH_QUERY_EMPTY` with exit code 1 instead of listing every record.

## 1.3.1 — 2026-12-13

- `doctor` now groups human-readable output by record or project area, lists errors before warnings and info, prints the hint already stored in the JSON report, and adds a copyable next command for common failures. JSON remains the same 1.0 envelope; common doctor codes now include a `hint` when one is available.
- `init` now creates an empty `lab-ledger.csv` with the standard header and prints the next record and doctor commands. Existing ledgers are kept.
- `quickstart` removes the partially created demo directory when validation, Word export, or the final doctor check fails; the original error code is preserved.
- Added regression coverage for grouped doctor output, hints and next steps, empty-ledger initialization, ledger preservation, and quickstart cleanup.
- Bumped `VERSION`, `SKILL.md`, READMEs, PREVIEW, and project-doctor notes to 1.3.1.

## 1.3.0 — 2026-12-13

- Added `bioscroll quickstart [directory]`. It copies a shipped anonymous record, its manifest, and a small data file into a new project outside the installation, creates the standard four directories and ledger, runs strict validation, exports `example-record.docx`, and finishes with a deep `doctor` check that verifies the data hash. It refuses an existing target and never uses the network, a local inventory, or the installation directory.
- Added quickstart regression tests for the full demo flow, Unicode and spaced paths, an existing target, and a path inside the skill.
- Added a "3-minute quickstart", FAQ, and uninstall section to both READMEs. `docs/PREVIEW.md` is now English and focuses on first-run and upgrade notes; no screenshots, GIFs, or other visual assets were added.
- Added printed next-step commands to `quickstart`, so a successful first run ends with `doctor --deep` and JSON validation examples instead of a dead end.
- Kept `init`, record formats, validation rules, lifecycle commands, and all existing exit codes unchanged. GitHub topics, repository description, SKILL routing topics, and record profiles are unchanged.
- Bumped `VERSION`, `SKILL.md`, READMEs, and PREVIEW to 1.3.0.

## 1.2.3 — 2026-12-13

- Added history verification: `history <record> --verify` checks every snapshot's metadata, record ID, and SHA-256; `restore-record --verify` refuses to copy an unverified snapshot. Failures report `HISTORY_*` codes, and `HISTORY_VERIFICATION_FAILED` blocks the restore.
- Added project-level `bioscroll doctor`. It scans record IDs and dates, duplicates, final markers, history snapshots, manifest associations, the ledger, and orphaned lifecycle artifacts. `--deep` verifies manifest file size and SHA-256; `--strict` promotes warnings to errors; `--json` returns a stable 1.0 envelope.
- Added `backup-manifest.json` to new project backups. `restore` now checks the archive member list, size, and SHA-256 for every file, rejects tampered archives, and keeps compatibility with legacy backups that have no manifest. The manifest is not copied into the restored project.
- Completed the validation code registry for manifest, history, final-marker, and ledger checks. Added doctor, history verification, backup tamper, legacy backup, CLI JSON, and registry regression tests.
- Added `docs/project-doctor.md` and `docs/backup-verification.md`; updated lifecycle and README documentation.
- Bumped `VERSION`, `SKILL.md`, READMEs, and PREVIEW to 1.2.3.

## 1.2.2 — 2026-12-13

- Tidied the repository root: moved `CHANGELOG.md`, `PREVIEW.md`, and `NOTICE.md` into `docs/`, and moved the release manifest to `scripts/release-files.txt`.
- Kept `SKILL.md`, the READMEs, `LICENSE`, `VERSION`, and `requirements.txt` at the root because they are the skill entry point, licensing, version, and installation files.
- Updated README links, the release whitelist, the release builder, and path-sensitive tests.
- Bumped `VERSION`, `SKILL.md`, and `docs/PREVIEW.md` to 1.2.2.

## 1.2.1 — 2026-12-13

- Split the README into separate language files: `README.md` is Simplified Chinese by default and `README.en.md` is English.
- Removed the single-page `<details>` language toggle and added explicit language links in both files.
- Added `README.en.md` to the release whitelist and the updater's install excludes.
- Updated README regression checks to verify the two files stay language-separated.
- Bumped `VERSION`, `SKILL.md`, and `docs/PREVIEW.md` to 1.2.1.

## 1.2.0 — 2026-12-13

- Added structured validation reports. Every issue now carries a stable `code`, `severity`, `field`, `message`, and optional `location`/`hint`; `--json` also exposes `schema_version` and a top-level summary. Human-readable output and exit codes are unchanged.
- Added `assets/validation-report.schema.json` and `docs/validation-report.md` as the machine-readable contract for automation.
- Added record lifecycle commands: `finalize`, `amend`, `history`, and `restore-record`. Finalization requires strict validation, writes an immutable snapshot, and records a SHA-256 marker so edits after finalization are detected.
- `amend` preserves the finalized version, unlocks the live record as `待复核`, and requires a new finalization after editing. Historical snapshots can be restored to a new path without overwriting the live record.
- Added lifecycle and structured-report regression tests, including marker tampering and restore behavior.
- Bumped `VERSION`, `SKILL.md`, README, and PREVIEW to 1.2.0.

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
- Add portable regression cases and a Windows CI matrix. See docs/PREVIEW.md for migration notes.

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
- Added `SKILL.md` route L and a cross-link from `references/knowledge/index.md`; updated the bilingual README and `docs/NOTICE.md` for scope and license.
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
- Updated `docs/NOTICE.md`, both READMEs, and `SKILL.md` to point to the corresponding part of `LICENSE`.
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
- Added a top-level `LICENSE` dual-license index pointing to `LICENSE-CODE` and `LICENSE-DOCS`; third-party attribution remains in `docs/NOTICE.md`.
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
- Packaged the license and metadata cleanup: BioScroll attribution in `LICENSE-CODE`, `LICENSE-DOCS`, and `docs/NOTICE.md`; `requirements.txt` identifies the BioScroll runtime dependency; the frontmatter validator accepts the standard `compatibility` key.
- Bumped the metadata schema to 1.3. New exports use `bio-scroll-metadata` only, and `legacy_metadata_types` is removed.
- Removed the legacy `bio-record-*` asset lookup from the updater. Release assets use `bio-scroll-*` only.
- Removed pre-1.0.0 releases and tags. Changelog entries start at 1.0.0; older notes remain in Git history.
