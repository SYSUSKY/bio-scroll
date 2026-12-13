# Assistant review entry point

The structured evaluation pack is now [`evals/`](../evals/README.md). It keeps
the original checklist cases and adds numeric integrity, ID/date integrity,
manifest integrity, Unicode paths, lifecycle, prompt-injection, and routing
cases.

Use `python scripts/check_evals.py` for structural validation and
`python scripts/check_evals.py --sheet` for a manual run sheet. Actual model
output is not committed here; record it under `evals/results/` when a release is
reviewed.
