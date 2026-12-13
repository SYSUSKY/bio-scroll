# Assistant review entry point

The structured evaluation pack lives in [`evals/`](../evals/README.md). It keeps
the original checklist cases and adds numeric integrity, ID/date integrity,
manifest integrity, Unicode paths, lifecycle, prompt-injection, and routing
cases.

Use `python scripts/check_evals.py` for structural validation,
`--sheet` for a manual run sheet, and `--results FILE` to validate one reviewed
behavior run against `assets/eval-run.schema.json` and
`assets/eval-evidence.schema.json`. Start from
`evals/results/behavior-TEMPLATE.json`; the skeleton is intentionally rejected
until every field and criterion evidence entry is filled. `--summary` prints
recomputed metrics, `--report-md` writes a local Markdown report, and
`--compare` compares two validated runs. Older structural snapshots left
by a pre-1.5 updater are ignored with a note. Actual full model output is not
committed here; keep it with the private review record.
