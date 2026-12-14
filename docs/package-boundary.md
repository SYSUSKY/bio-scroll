# BioScroll 2.0 package boundary

BioScroll 2.0 separates the artifact an Agent installs from the artifact researchers use to develop and evaluate it.

## Artifacts

`python scripts/build_release.py` builds both:

- `bio-scroll-v2.0.0-agent.zip`: the default minimal Agent payload and update asset.
- `bio-scroll-v2.0.0-source.zip`: public source, tests, development evals, independent bench harness, synthetic task, schemas, and study templates.

Use `--artifact agent` or `--artifact source` to build only one. Every ZIP has a `.sha256` sidecar and fixed member timestamps and permissions. A source build runs the full suite before and after extraction. An Agent build runs manifest, configuration, link/JSON, CLI, and quickstart runtime checks; it never expects development files to exist.

## Default Agent payload

The Agent whitelist is `scripts/release-files.txt`. It contains the runtime package, skill routing, domain references, open protocol materials, record/project commands, agent metadata, and user documentation.

The default payload excludes:

- `tests/` and test fixtures;
- `evals/`, legacy behavior results, and model evidence;
- `bench/`, benchmark plans, task oracles, and task verifiers;
- performance benchmark tooling and development-only release/link/JSON checks;
- `__pycache__`, bytecode, Finder metadata, credentials, private records, local inventories, and institution templates.

`agent-payload-manifest.json` lists every included file with path, byte size, SHA-256, license metadata, and a `runtime_required` flag. `payload_sha256` commits to the path/hash entries. The build fails on an unlisted file, a digest mismatch, a forbidden path, or an incorrect file count. The manifest itself is not included in its own hash.

The manifest does not claim that an Agent used any file, that a model ran, or that behavior evaluation passed.

## Source and bench payload

`scripts/source-release-files.txt` controls the complete public source archive. It additionally includes `bench/` and the public development eval pack. Actual runs, model outputs, private task packages, credentials, and local evidence remain excluded even from the source archive.

The runtime CLI never imports `bench`. The bench harness imports release copying only to materialize equivalent conditions; this dependency is development-only.

## Upgrade behavior

The updater prefers the `agent.zip` asset and retains compatibility with pre-2.0 `release.zip` assets. Existing record projects, raw data, local configuration, private templates, and local inventories remain outside the shipped set and are preserved by the backup/rollback installer. During a 1.x-to-2.0 update, an old development file is retired only when the previous install inventory authenticates it as an official file and its current SHA-256 still matches that inventory. Locally modified files, unknown files, and private eval/bench results are preserved. `--dry-run` reports the exact additions, changes, retirements, and preserved paths without modifying the installation.

See the repository's `docs/evaluation-2.0.md` in the source artifact for the independent behavior gate. No real model matrix has been executed for this engineering candidate.
