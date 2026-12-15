# BioScroll 2.2.2 package boundary

BioScroll 2.2.2 separates the artifact an Agent installs from the artifact researchers use to develop and evaluate it. This release is a release-integrity and wording patch on 2.2.1; the package boundary is unchanged.

## Artifacts

`python scripts/build_release.py` builds the Agent and source archives, plus the compatibility copy:

- `bio-scroll-v2.2.2-agent.zip`: the default minimal Agent payload and update asset.
- `bio-scroll-v2.2.2-source.zip`: public source, tests, development evals, independent bench harness, synthetic task, schemas, study templates, and the local composite Action used by CI.
- `bio-scroll-v2.2.2-release.zip`: a byte-identical compatibility copy of the Agent archive for the 1.10.1 updater, with its own `.sha256` sidecar. It is generated automatically; it is not a second payload.

The source archive also includes `requirements-dev.txt` for the release-test toolchain. The Agent payload continues to include only `requirements.txt`; runtime installs do not need `jsonschema`.

Use `--artifact agent` or `--artifact source` to build only one. `--artifact agent` also emits the compatibility copy. Every ZIP has a `.sha256` sidecar and fixed member timestamps and permissions. A source build runs the full suite before and after extraction. An Agent build runs manifest, configuration, link/JSON, CLI, and quickstart runtime checks; it never expects development files to exist. Before publishing, run `python scripts/release_check.py --dist release-dist` to verify sidecars, the Agent boundary and manifest, the compatibility copy, and the current source snapshot.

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

The updater prefers the `agent.zip` asset and retains compatibility with pre-2.0 `release.zip` assets. Because the 1.10.1 updater only recognizes `-release.zip`, the release build emits a byte-identical compatibility copy under that name and `release_check.py` rejects a missing or divergent copy. Existing record projects, raw data, local configuration, private templates, and local inventories remain outside the shipped set and are preserved by the backup/rollback installer. During a 1.x-to-2.x update, an old development file is retired only when the previous install inventory or the bundled 1.10.1 official-file hash manifest authenticates it and its current SHA-256 still matches. Local-only files, private eval/bench results, and modified retired development files are preserved. Locally modified official files are detected; the update stops before changing the installation unless `--accept-official-overwrites` is supplied, and the pre-update backup retains the old bytes. `--dry-run` reports additions, retirements, overwrites, modified official files, and preserved paths without modifying the installation; its classification matches the apply path. Because the 1.10.1 updater runs its own old code and rewrites the inventory with only the new whitelist, it cannot delete its own leftovers during that run. After such an upgrade, run `python scripts/update_skill.py --apply` once; when the installation is already current, it performs the legacy cleanup and reports the retired files. `--cleanup-legacy` runs the same cleanup directly, and `--dry-run` previews it.

See the repository's `docs/evaluation-2.0.md` in the source artifact for the independent behavior gate. This is a release-integrity minor on the engineering-stable 2.x line; the behavior gate is not evaluated and no real model matrix has been executed.
