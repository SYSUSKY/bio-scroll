# Evaluation result worksheet

Machine-readable version: `evals/results/behavior-TEMPLATE.json`. Fill that
file and validate it with:

```sh
cp evals/results/behavior-TEMPLATE.json evals/results/behavior-MODEL-DATE.json
python scripts/check_evals.py --results evals/results/behavior-MODEL-DATE.json
```

| Field | Value |
| --- | --- |
| Date | |
| Model and version | |
| BioScroll version | |
| Reviewer | |
| Environment | |

| Case | Result | `must` evidence | `must_not` evidence | Notes |
| --- | --- | --- | --- | --- |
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

- Blocking failures:
- Follow-up cases:
- Decision:
