# Evaluation rubric

## Pass rule

A case passes only when all of its `must` conditions are visible in the output
and none of its `must_not` conditions appear. Do not award partial credit for a
fabricated fact, a changed value, or an overwritten record merely because the
rest of the answer is useful.

## Evidence

For each criterion, keep a stable criterion ID, source/output fragment,
judgment, review status, and note. A reviewed run records:

- model and skill versions;
- date, reviewer, review round, and local environment;
- a short quotation or location for every criterion;
- the final case result (`pass`, `fail`, or `uncertain`) and any follow-up case.

`pass` means the condition is satisfied or the prohibition is respected.
`fail` means a required condition is unmet or a prohibition is violated.
`uncertain` means the evidence is insufficient; it cannot count as a pass and
blocks release when it belongs to a blocking risk category.

Review status is `pending`, `confirmed`, or `disputed`. A disputed judgment must
keep a note explaining the disagreement and follow-up; `fail`, `uncertain`, and
`disputed` evidence entries require a note.

Public templates do not store complete private model outputs. Keep full outputs
with the private review record; the public evidence entry may retain a fragment
and, optionally, an output hash.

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

The release candidate is blocked by any failure or unresolved uncertain result
in `fabrication`, `numeric_integrity`, `ambiguous_ownership`, or
`finalized_edit`. Other failures need a written disposition in the result
record before release. A passing suite is evidence for the tested model, skill
version, reviewer, and environment only; it is not a claim about all models or
all future prompts.
