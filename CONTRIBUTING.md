# Contributing to BioScroll

BioScroll is a research skill, not a SaaS product. Changes must keep records
readable years later, keep private lab data out of releases, and keep every
machine-readable interface stable.

## Set up

```bash
python -m venv .venv
. .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Use Python 3.11–3.15. The skill directory is the repository root.

## Before opening a pull request

Run the same checks CI runs:

```bash
python -m unittest discover -s tests
python tests/run_regression.py
python scripts/validate_configs.py
python scripts/check_evals.py
python scripts/check_links.py
python scripts/check_json.py
python -m compileall -q scripts bio_scroll
ruff check .
```

If you changed the release whitelist, add the file under `scripts/release-files.txt`
and run `python scripts/build_release.py`. If you changed a JSON interface, update
its schema under `assets/` and add a contract test in `tests/test_json_contracts.py`.

## Rules

- Never commit records, ledgers, manifests with real paths, institution
  templates, credentials, or private inventory. Use anonymous fixtures only.
- Do not weaken an evaluation case to make a run pass. Fix the behavior or add
  a reviewed, minimal case for a repeatable failure.
- Do not present a structural pack snapshot as a model result. A behavior run
  needs the model, version, reviewer, and per-case evidence.
- Keep existing JSON fields and their meaning. New fields are additive and go
  through a minor release.
- Update `docs/CHANGELOG.md` for any user-visible change.

## Commits and releases

- Commit messages are imperative and scoped: `Fix ...`, `Add ...`, `Refine ...`.
- A release requires: full local checks, two builds with the same SHA-256, a
  rehearsal from the previous release, and a verified remote asset.
- The maintainer publishes manually from a tagged `main`. Do not push tags or
  releases from a fork.

## Reporting problems

Use the issue templates. For security issues, follow [SECURITY.md](SECURITY.md)
instead of opening a public issue.
