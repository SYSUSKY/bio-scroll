## Summary

What changed and why.

## Checks

- [ ] `python -m unittest discover -s tests`
- [ ] `python tests/run_regression.py`
- [ ] `python scripts/validate_configs.py`
- [ ] `python scripts/check_evals.py`
- [ ] `python scripts/check_links.py && python scripts/check_json.py`
- [ ] `python -m compileall -q scripts bio_scroll && ruff check .`

## Compatibility and privacy

- [ ] No private records, ledgers, institution templates, credentials, or real paths are included.
- [ ] Existing JSON fields keep their meaning; any new field is additive and documented.
- [ ] `scripts/release-files.txt` and the changelog are updated when the public file set changes.

## Notes for reviewers

Anything a reviewer should verify manually (schema edge cases, upgrade path, Word layout).
