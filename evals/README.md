# Assistant evaluation

This directory replaces the former manual checklist with a repeatable
evaluation pack. It does not call a model and does not claim
that a model passed. The validator checks that the cases are complete and
well-formed; a human or an external evaluation runner records the actual result.

## Files

- `cases.json`: the evaluation inputs and their pass conditions.
- `cases.schema.json`: the JSON shape for tools that want to read the cases.
- `rubric.md`: what counts as a pass and what must block a release.
- `results/TEMPLATE.md`: a record for one model and one skill version.
- `results/pack-validation-*.json`: a structural validator snapshot for the current pack; it is not an assistant or model result.

## Check the pack

```bash
python scripts/check_evals.py
python scripts/check_evals.py --json
python scripts/check_evals.py --sheet > /tmp/bioscroll-eval-sheet.md
```

`check_evals.py` verifies the case count, required fields, unique IDs, risk
coverage, routes, and pass conditions. It does not inspect model output. A
malformed or unreadable case file returns `EVAL_CASES_READ_ERROR`; with
`--json`, that error is reported in the JSON envelope.

## Run one evaluation

1. Start a fresh conversation with the skill installed.
2. Send only the `input` from one case. Do not send the `must` or `must_not`
   entries to the model.
3. Record the model name and version, date, skill version, full input, full
   output, and the evidence for each criterion.
4. Mark the case passed only when every `must` item is present and no
   `must_not` item appears.
5. Copy the result into `results/` and keep it with the release notes.

A failure in `fabrication`, `numeric_integrity`, `ambiguous_ownership`, or
`finalized_edit` blocks a release until the cause is fixed or the case is
explicitly reviewed. Add a minimal new case for every repeatable failure; do
not weaken an existing case to make a run pass.
