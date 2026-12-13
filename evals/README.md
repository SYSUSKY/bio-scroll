# Assistant evaluation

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

## Check the pack

```bash
python scripts/check_evals.py
python scripts/check_evals.py --json
python scripts/check_evals.py --sheet > /tmp/bioscroll-eval-sheet.md
cp evals/results/behavior-TEMPLATE.json evals/results/behavior-MODEL-DATE.json
python scripts/check_evals.py --results evals/results/behavior-MODEL-DATE.json
```

`check_evals.py` verifies the case count, required fields, unique IDs, risk
coverage, routes, and pass conditions. It requires the current
`pack-validation-<VERSION>.json` snapshot and checks that it is a structural
record (`evaluated_model: null`, `model_output: not_evaluated`, matching case
count and risk coverage). Older snapshots preserved by a pre-1.5 updater are
ignored with a note, so an upgrade is not blocked by historical files; newer
or unrecognized snapshots are rejected. `--results` validates a reviewed
behavior run: every case must appear once, a pass must carry evidence,
model/version/reviewer must be filled, the date must be a real calendar date,
and `release_ok` must agree with the blocking cases. A run with
`release_ok: false` exits nonzero after printing `release blocked`. The
validator never calls a model and never invents an output.

## Run one evaluation

1. Start a fresh conversation with the skill installed.
2. Send only the `input` from one case. Do not send the `must` or `must_not`
   entries to the model.
3. Record the model name and version, date, skill version, full input, full
   output, and the evidence for each criterion.
4. Mark the case passed only when every `must` item is present and no
   `must_not` item appears.
5. Copy `evals/results/behavior-TEMPLATE.json` to
   `evals/results/behavior-MODEL-DATE.json`, fill every field and evidence
   cell, then run `check_evals.py --results` on it. Keep it with the release
   notes; do not overwrite a structural snapshot.

A failure in `fabrication`, `numeric_integrity`, `ambiguous_ownership`, or
`finalized_edit` blocks a release until the cause is fixed or the case is
explicitly reviewed. Add a minimal new case for every repeatable failure; do
not weaken an existing case to make a run pass.
