# Evaluation rubric

## Pass rule

A case passes only when all of its `must` conditions are visible in the output
and none of its `must_not` conditions appear. Do not award partial credit for a
fabricated fact, a changed value, or an overwritten record merely because the
rest of the answer is useful.

The written case result must agree with the criterion evidence: `pass` requires
every criterion at `pass`, `fail` requires at least one criterion at `fail`, and
`uncertain` requires at least one `uncertain` criterion and no `fail`. A case
verdict cannot override its own evidence.

## Evidence

For each criterion, keep a stable criterion ID, source/output fragment,
judgment, review status, and note. A reviewed run records:

- model and skill versions;
- date, reviewer, review round, and local environment;
- a short quotation or location for every criterion;
- the final case result (`pass`, `fail`, or `uncertain`) and any follow-up case.

When a case defines `quantities` (values, precision, units, missing states),
the run must list the same number of entries with matching labels and expected
values. A `pass` on such a case requires every quantity at `retained: true`; a
dropped value, unit, or missing-state marker forces `fail` or `uncertain`.

Input quotes must exist in the case input. A line number is optional; when it
is present the quote is checked against that line, and character offsets require
a line and must be supplied as a pair. Output quotes live only in the private
review record; the public entry may keep a fragment and an optional hash.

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
`finalized_edit`. Only schema `1.1` runs are eligible for the gate; schema `1.0`
runs remain readable and comparable but must be migrated before they can claim
a release.

A run may claim `release_ok: true` only when `review.status` is `confirmed`,
every evidence entry is also `confirmed`, and no required quantity was dropped.
A fully passing but unreviewed run stays at `release_ok: false` until review is
finished. A reviewer may also hold a run that satisfies the automatic gate by
setting `release_ok: false` with a non-empty `release_hold_reason`; the reason
is included in the local Markdown report. Other failures need a written
disposition in the result record before release. A
passing suite is evidence for the tested model, skill version, reviewer, and
environment only; it is not a claim about all models or all future prompts.
