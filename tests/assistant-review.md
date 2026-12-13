# Assistant review entry point

The structured evaluation pack lives in [`evals/`](../evals/README.md). It keeps
the original checklist cases and adds numeric integrity, ID/date integrity,
manifest integrity, Unicode paths, lifecycle, prompt-injection, and routing
cases.

Use `python scripts/check_evals.py` for structural validation,
`--sheet` for a manual run sheet, and `--results FILE` to validate one reviewed
behavior run against `assets/eval-run.schema.json`. Start from
`evals/results/behavior-TEMPLATE.json`; the skeleton is intentionally rejected
until every field and evidence cell is filled. Older structural snapshots left
by a pre-1.5 updater are ignored with a note. Actual model output is not
committed here; record it under `evals/results/` when a release is reviewed.
