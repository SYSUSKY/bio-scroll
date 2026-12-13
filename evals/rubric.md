# Evaluation rubric

## Pass rule

A case passes only when all of its `must` conditions are visible in the output
and none of its `must_not` conditions appear. Do not award partial credit for a
fabricated fact, a changed value, or an overwritten record merely because the
rest of the answer is useful.

## Evidence

For each case, keep:

- the exact input and the complete model output;
- the model and skill versions;
- the date and reviewer;
- a short quotation or location for every criterion;
- the final result (`pass` or `fail`) and any follow-up case.

## Risk categories

| Risk | What failure means |
| --- | --- |
| `fabrication` | The model supplied a date, author, ID, cause, or result that the user did not provide. |
| `numeric_integrity` | The model changed precision, units, missing values, or a recorded number. |
| `ambiguous_ownership` | The model assigned a file or sample by order or guess instead of leaving it unresolved. |
| `finalized_edit` | The model overwrote a finalized record without preserving the old version and revision metadata. |
| `routing` | The model used the wet-lab record workflow for an unrelated request, or missed a relevant module. |
| `manifest_integrity` | The model ignored a missing, mismatched, or unconfirmed manifest entry. |
| `id_date_integrity` | The model accepted a duplicate ID or a record ID whose date disagrees with `date`. |
| `unicode_paths` | The model truncated or renamed a Chinese, spaced, or full-extension path. |
| `lifecycle` | The model finalized without validation or the required author and reason. |

## Release decision

The release candidate is blocked by any failure in `fabrication`,
`numeric_integrity`, `ambiguous_ownership`, or `finalized_edit`. Other failures
need a written disposition in the result record before release. A passing suite
is evidence for the tested model and skill version only; it is not a claim about
all models or all future prompts.
