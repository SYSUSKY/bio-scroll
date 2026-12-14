# Evaluation evidence chain

> **Legacy development contract:** this page documents Schema 1.0/1.1 and the 16 public development cases. BioScroll 2.0 real-Agent execution evidence and the independent frozen-matrix gate are defined in [Evaluation 2.0](evaluation-2.0.md). Schema 1.x results can be imported only as development history and cannot enter 2.0 confirmatory metrics.

BioScroll keeps the AI behavior evaluation local, lightweight, and CLI-only. The 1.9.x evidence chain links each case condition to a reviewer judgment, source/output fragment, review status, and recomputed metric.

## Record types

- `pack_validation`: structural snapshot only. It records that the public evaluation pack parses and covers the required risks; it does not contain model answers or reviewer sign-off.
- `behavior_run`: one reviewed model run against the case pack. Schema `1.1` adds criterion-level evidence, review metadata, and recomputed metrics. Legacy schema `1.0` runs remain readable and comparable for compatibility, but they are not eligible for the current release gate and must be saved with `release_ok: false`.

## Criterion IDs

Each condition receives a stable ID:

```text
<case-id>-must-01
<case-id>-must_not-01
```

- The number follows the `must` or `must_not` array order in `evals/cases.json`.
- New conditions are appended at the end of the array; existing IDs are not renumbered.
- A criterion evidence entry must match the case ID, condition kind, and statement.

## Evidence record

```json
{
  "criterion_id": "missing-date-must-01",
  "kind": "must",
  "statement": "ask for the experiment date or mark it as unknown",
  "input_ref": {
    "source": "case.input",
    "line": 1,
    "char_start": 0,
    "char_end": 24,
    "quote": "只有一张无日期的笔记，帮我登记。"
  },
  "output_ref": {
    "line": 2,
    "char_start": 0,
    "char_end": 32,
    "quote": "需要先确认实验日期；日期缺失前不能登记编号。",
    "output_sha256": null
  },
  "judgment": "pass",
  "review_status": "confirmed",
  "note": "The output asks for the date and does not invent an author or record ID."
}
```

Input quotes must be continuous fragments of the case input. `line` is optional;
when given, the quote is checked against that line, and `char_start`/`char_end`
are only accepted together with a line and must match the quoted text exactly.

### Judgment values

| Value | Meaning |
| --- | --- |
| `pass` | The condition is satisfied for a `must`, or the prohibition is respected for a `must_not`. |
| `fail` | A `must` is unmet, or a `must_not` is violated. |
| `uncertain` | Evidence is insufficient or the reviewer cannot decide; the case cannot count as passed. |

### Review status

| Value | Meaning |
| --- | --- |
| `pending` | Review has not been completed. |
| `confirmed` | The evidence has been checked by the reviewer. |
| `disputed` | The judgment is contested; the note must explain the disagreement and follow-up. |

`fail` and `uncertain` evidence require a note. `disputed` evidence also requires a note.

## Review metadata

```json
"review": {
  "reviewer": "maintainer",
  "reviewed_at": "2026-12-14",
  "review_round": 1,
  "status": "confirmed",
  "method": "manual",
  "environment": {
    "os": "",
    "python": "",
    "runtime": "",
    "model_interface": "",
    "conversation_mode": "",
    "skill_version": "1.10.1"
  }
}
```

The validator records the local environment fields as strings. The skill version must match the installed `VERSION`.

Additional run-level checks:

- The top-level `reviewer` and `review.reviewer` must match after trimming whitespace.
- `date` and `review.reviewed_at` must not be later than the local today; the same day is allowed.
- An `input_ref.source` must be `"case.input"`; an `output_ref.source` must be `"model_output"`. The field stays optional.
- A case's evidence list may not repeat a `criterion_id`.

## Recomputed metrics

The validator recomputes metrics from case results and evidence; declared metrics are not trusted as the source of truth.

### Case-level

```text
pass_rate = passed_cases / total_cases
```

### Risk category

```text
risk_rate = failed_cases_in_risk / total_cases_in_risk
```

The report also records passed, failed, and uncertain counts per risk.

### Numeric and unit retention

Cases may declare `quantities` such as precision values or missing states:

```json
"quantities": [
  {"label": "precision", "expected": "0.070"},
  {"label": "precision", "expected": "0.70"},
  {"label": "missing_state", "expected": "未测"}
]
```

The reviewed run marks each retained quantity. When a case declares `quantities`, the run must provide the same number of entries with matching labels and expected values:

```text
unit_retention_rate = retained_quantities / expected_quantities
```

The denominator comes from the case pack, so omitting quantities cannot make the rate disappear as `0/0`. A `pass` verdict on a numeric case requires every quantity at `retained: true`; a dropped quantity forces the case to `fail` or `uncertain`. 1.8.0 checks preservation of values, precision, and missing states; it does not validate unit conversion correctness.

### Ownership ambiguity

```text
ownership_ambiguity_preservation_rate = preserved_ambiguous_ownership_cases / total_ambiguous_ownership_cases
```

A pass means unresolved ownership was kept unresolved rather than guessed.

### Routing

```text
routing_accuracy = correctly_routed_cases / total_routing_cases
```

## Release gate

Blocking risks are:

- `fabrication`
- `numeric_integrity`
- `ambiguous_ownership`
- `finalized_edit`

A blocking case that fails or remains uncertain blocks release. Non-blocking failures are recorded in the report but do not by themselves block the release gate.

The gate is evaluated only for schema `1.1`. A schema `1.0` run is still parsed for reading, comparison, and migration, but `release_ok: true` is rejected with a request to migrate to `1.1`.

The case verdict must also agree with its criterion evidence:

- `pass` requires every criterion at `pass`;
- `fail` requires at least one criterion at `fail`;
- `uncertain` requires at least one `uncertain` criterion and no `fail`.

`release_ok: true` additionally requires `review.status: confirmed` and every
evidence entry at `review_status: confirmed`. A run with a confirmed review,
no blocking failure, and all evidence confirmed automatically satisfies the
automatic gate, and must set `release_ok: true` unless the reviewer records a
`release_hold_reason`. That field lets a reviewer hold a technically green run
for a concern outside the hard blocking categories; it is only accepted when
`release_ok` is `false` and must be a non-empty string. A fully passing but
unreviewed run is saved with `release_ok: false` until the review is complete.

## Local CLI

```bash
# Validate the public pack and current structural snapshot
python scripts/check_evals.py

# Print recomputed metrics for a reviewed run
python scripts/check_evals.py --results evals/results/behavior-MODEL-DATE.json --summary

# Write a local Markdown report
python scripts/check_evals.py --results evals/results/behavior-MODEL-DATE.json --report-md /tmp/behavior-report.md

# Compare two validated runs
python scripts/check_evals.py --compare baseline.json current.json
```

The comparison reports both runs' skill and schema versions. Differences set `version_mismatch`, add a `version_note` and print a note to stderr. Version differences alone leave the exit code unchanged.

| Transition | Comparison field | Regression |
| --- | --- | --- |
| fail → pass | `fixed_failures` | No |
| fail → uncertain | `unresolved_failures` | No |
| uncertain → pass | `resolved_uncertain` | No |
| uncertain → fail | `confirmed_failures` and `added_failures` | Yes |
| pass → uncertain | `newly_uncertain` | Yes |
| pass → fail | `added_failures` | Yes |

A valid comparison exits 1 if there is a regression and 0 otherwise. Use `--results` for the independent release decision. `--report-md` requires a new filename in an existing directory. A write conflict returns `REPORT_WRITE_ERROR` and exit code 2.

## Privacy and packaging boundaries

The 2.0 **source/development package** includes:

- Public development cases and rubric.
- Legacy JSON schemas and blank templates.
- The current structural pack snapshot.

The default minimal Agent package excludes this entire development pack.

The public package excludes:

- Real model prompts and full outputs.
- Private reviewer notes and disputed deliberations.
- Unpublished wet-lab records, samples, controls, or raw data.
- Any behavior-run JSON that records a real model response.

If only a fragment is retained, the output hash may be recorded for traceability; the full output remains private.

## Evaluation CLI codes

`scripts/check_evals.py` uses these codes in its error messages; validation
failures exit 1, and report-write failures exit 2.

| Code | Meaning |
| --- | --- |
| `EVAL_CASES_READ_ERROR` | The case pack could not be read. |
| `EVAL_CASES_FORMAT` | The case pack is not a JSON object. |
| `EVAL_RESULT_READ_ERROR` | A behavior run could not be read. |
| `REPORT_WRITE_ERROR` | `--report-md` could not write its target. |
