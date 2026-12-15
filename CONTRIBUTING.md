# Contributing to BioScroll

BioScroll is a research skill, not a SaaS product. Changes must keep records
readable years later, keep private lab data out of releases, and keep every
machine-readable interface stable.

## Set up

```bash
python -m venv .venv
. .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
```

Use Python 3.11–3.15. The skill directory is the repository root. `requirements-dev.txt` includes the runtime dependencies plus the release-test toolchain; runtime-only installs should continue to use `requirements.txt`.

## Before opening a pull request

Run the same checks CI runs:

```bash
python -m unittest discover -s tests
python tests/run_regression.py
python scripts/validate_configs.py
python scripts/check_evals.py
python scripts/check_links.py
python scripts/check_json.py
python -m compileall -q scripts bio_scroll bench
python scripts/bioscroll_bench.py run --task bench/tasks/software-smoke --condition B0 --output /tmp/bioscroll-smoke
ruff check .
```

If you changed the Agent file set, update `scripts/release-files.txt`; if you changed
source/test/bench contents, also update `scripts/source-release-files.txt`. Run
`python scripts/build_release.py --artifact all`. If you changed a JSON interface,
update its schema and add a contract test. Evaluation Result 2.0 and study/release
schemas live under `bench/schemas/`; runtime schemas remain under `assets/`.

## Rules

- Never commit records, ledgers, manifests with real paths, institution
  templates, credentials, or private inventory. Use anonymous fixtures only.
- Do not weaken an evaluation case to make a run pass. Fix the behavior or add
  a reviewed, minimal case for a repeatable failure.
- Do not present a structural pack snapshot or mock software test as a model result.
  A 2.0 confirmatory run needs a real adapter, frozen task/plan, answer, trajectory,
  before/after filesystem state, independent verification, resources, and required
  human semantic review. Legacy 1.x imports are development-only.
- Keep existing JSON fields and their meaning within a major version. New fields
  are additive and go through a minor release; 2.0 contract removals belong only
  in the documented major migration.
- A behavior release requires the independent aggregator to emit `release_ok: true`.
  Human reviewers may add a reasoned hold but may not edit a machine failure to pass.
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
