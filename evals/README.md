# Assistant evaluation

> **2.0 boundary:** these 16 Schema 1.x cases are a development set only. The independent real-Agent harness, Evaluation Result Schema 2.0, and frozen-matrix release aggregator live in `bench/` and are documented in [Evaluation 2.0](../docs/evaluation-2.0.md). Legacy results may be imported for development history, but cannot enter confirmatory metrics. No real 2.0 model matrix has been executed.

This directory replaces the former manual checklist with a repeatable
evaluation pack. It does not call a model and does not claim
that a model passed. The validator checks that the cases are complete and
well-formed; a human or an external evaluation runner records the actual result.

## Files

- `cases.json`: the evaluation inputs and their pass conditions.
- `cases.schema.json`: the JSON shape for tools that want to read the cases.
- `rubric.md`: what counts as a pass and what must block a release.
- `results/TEMPLATE.md`: a human worksheet for one model and one skill version.
- `results/behavior-TEMPLATE.json`: the machine-readable skeleton to fill in; it is intentionally incomplete and fails `--results` until every field and evidence cell is filled.
- `results/pack-validation-<VERSION>.json`: the structural validator snapshot for the current pack; it is not an assistant or model result. Older snapshots left by a pre-1.5 install are ignored with a note.
- `../assets/eval-run.schema.json`: the JSON shape for one reviewed behavior run.
- `../assets/eval-evidence.schema.json`: the JSON shape for one criterion-level evidence entry.

## Check the pack

```bash
python scripts/check_evals.py
python scripts/check_evals.py --json
python scripts/check_evals.py --sheet > /tmp/bioscroll-eval-sheet.md
cp evals/results/behavior-TEMPLATE.json /private/review/behavior-MODEL-DATE.json
python scripts/check_evals.py --results /private/review/behavior-MODEL-DATE.json --summary
python scripts/check_evals.py --results evals/results/behavior-MODEL-DATE.json --report-md /tmp/behavior-report.md
python scripts/check_evals.py --compare baseline.json current.json
```

`--compare` keeps both sides' versions under `versions.baseline` and
`versions.current`, and sets `version_mismatch: true` with a `version_note` when
the skill or schema versions differ. A mismatch is informational, not a failure:
the exit code follows regressions only.

`check_evals.py` verifies the case count, required fields, unique IDs, risk
coverage, routes, and pass conditions. It requires the current
`pack-validation-<VERSION>.json` snapshot and checks that it is a structural
record (`evaluated_model: null`, `model_output: not_evaluated`, matching case
count and risk coverage). Older snapshots preserved by a pre-1.5 updater are
ignored with a note, so an upgrade is not blocked by historical files; newer
or unrecognized snapshots are rejected. `--results` validates a reviewed
behavior run: every case must appear once, every criterion must have evidence,
model/version/reviewer must be filled, the date must be a real calendar date,
and each case verdict must agree with its criterion judgments. Input quotes must
exist in the case input; a line number is optional but, when present, narrows the
check to that line, and character offsets require a line. `release_ok: true`
requires `review.status: confirmed` and every evidence entry at
`review_status: confirmed`; a fully passing but not yet reviewed run must be
saved with `release_ok: false`. Legacy schema `1.0` runs stay readable and
comparable, but they cannot claim `release_ok: true`; migrate them to `1.1`
before using them as release evidence. When a case declares `quantities`, the
run must supply the same number of entries, and a `pass` verdict requires every
quantity at `retained: true`. A reviewer who wants to hold a run that already
meets the automatic gate records a non-empty `release_hold_reason`; it is only
valid together with `release_ok: false`. The validator recomputes pass rate, risk rates,
numeric/unit retention, ownership ambiguity preservation, and routing accuracy.
A run with `release_ok: false` exits nonzero after printing `release blocked`. The
validator never calls a model and never invents an output.

## Run one evaluation

1. Start a fresh conversation with the skill installed.
2. Send only the `input` from one case. Do not send the `must` or `must_not`
   entries to the model.
3. Record the model name and version, date, skill version, review environment,
   and the evidence fragment for each criterion.
4. Mark the case passed only when every `must` criterion is satisfied and no
   `must_not` criterion is violated; use `uncertain` when the evidence is
   insufficient.
5. Copy `evals/results/behavior-TEMPLATE.json` to a private review location
   outside the public pack, fill every field and evidence cell, then run
   `check_evals.py --results` on it. Do not overwrite a structural snapshot;
   do not commit full model prompts or outputs.

A failure in `fabrication`, `numeric_integrity`, `ambiguous_ownership`, or
`finalized_edit` blocks a release until the cause is fixed or the case is
explicitly reviewed. Add a minimal new case for every repeatable failure; do
not weaken an existing case to make a run pass.
