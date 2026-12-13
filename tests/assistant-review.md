# Assistant review entry point

The structured evaluation pack lives in [`evals/`](../evals/README.md). It keeps
the original checklist cases and adds numeric integrity, ID/date integrity,
manifest integrity, Unicode paths, lifecycle, prompt-injection, and routing
cases.

Use `python scripts/check_evals.py` for structural validation,
`--sheet` for a manual run sheet, and `--results FILE` to validate one reviewed
behavior run against `assets/eval-run.schema.json`. Actual model output is not
committed here; record it under `evals/results/` when a release is reviewed.
