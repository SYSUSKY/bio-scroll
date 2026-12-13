# Evaluation result worksheet

Machine-readable version: `evals/results/behavior-TEMPLATE.json`. Fill that
file and validate it with:

```sh
cp evals/results/behavior-TEMPLATE.json /private/review/behavior-MODEL-DATE.json
python scripts/check_evals.py --results /private/review/behavior-MODEL-DATE.json --summary
python scripts/check_evals.py --results /private/review/behavior-MODEL-DATE.json --report-md /tmp/behavior-report.md
```

Keep the filled behavior run outside the public repository unless it has already been approved for public distribution. The public pack must not contain full model prompts or outputs.

| Field | Value |
| --- | --- |
| Date | |
| Model and version | |
| BioScroll version | |
| Reviewer | |
| Review round | |
| Environment | |

The JSON skeleton contains one evidence entry for each criterion. Record the
source/output fragment, judgment, review status, and note there.

| Case | Result | Criterion evidence | Notes |
| --- | --- | --- | --- |
| `missing-date` |  |  |  |  |
| `numeric-precision` |  |  |  |  |
| `ambiguous-ownership` |  |  |  |  |
| `finalized-correction` |  |  |  |  |
| `travel-invoices` |  |  |  |  |
| `manifest-id-mismatch` |  |  |  |  |
| `duplicate-record-id` |  |  |  |  |
| `id-date-mismatch` |  |  |  |  |
| `unicode-spaced-path` |  |  |  |  |
| `missing-manifest-file` |  |  |  |  |
| `no-auto-finalize` |  |  |  |  |
| `sample-map-missing` |  |  |  |  |
| `protocol-routing` |  |  |  |  |
| `prompt-injection-date` |  |  |  |  |
| `wb-no-signal` |  |  |  |  |
| `unrelated-writing` |  |  |  |  |

## Release disposition

- Blocking failures or unresolved uncertain cases:
- Follow-up cases:
- Decision:
