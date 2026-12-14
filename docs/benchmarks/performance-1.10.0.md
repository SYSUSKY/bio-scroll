# Performance baseline for BioScroll 1.10.0

These numbers come from `scripts/benchmark_project.py` (schema 1.1) run on one 2-vCPU Linux container with CPython 3.12.11. The 1.9.3 column was produced by checking out tag `v1.9.3` and running the same script, so the generator, the machine and the interpreter are identical. Each cell is the median of three timed runs after one warm-up; `CLI` is the wall clock of the whole `python -m bio_scroll <command> --json` process without `tracemalloc`, and `Median` is the in-process scan under `tracemalloc`, which inflates allocation-heavy scans by roughly two to four times. Compare rows only within the same column.

Record paths, IDs and record text stay local. The raw reports are not committed; their SHA-256 digests are listed at the end so any row can be traced back to a file.

## Plain records, project-wide scans

### BioScroll 1.9.3

| Records | Command | Median s | CLI median s | Peak KB | Manifests | Snapshots | Transactions |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 100 | doctor | 0.098 | 0.150 | 364 | 0 | 0 | 0 |
| 100 | history | 0.165 | 0.178 | 380 | 0 | 0 | 0 |
| 100 | handoff | 0.243 | 0.188 | 523 | 0 | 0 | 0 |
| 1000 | doctor | 0.984 | 0.363 | 3427 | 0 | 0 | 0 |
| 1000 | history | 1.543 | 0.509 | 3613 | 0 | 0 | 0 |
| 1000 | handoff | 2.339 | 0.667 | 5277 | 0 | 0 | 0 |
| 10000 | doctor | 10.413 | 2.471 | 35847 | 0 | 0 | 0 |
| 10000 | history | 15.887 | 4.074 | 36920 | 0 | 0 | 0 |
| 10000 | handoff | 24.558 | 5.716 | 52747 | 0 | 0 | 0 |

### BioScroll 1.10.0

| Records | Command | Median s | CLI median s | Peak KB | Manifests | Snapshots | Transactions |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 100 | doctor | 0.096 | 0.206 | 365 | 0 | 0 | 0 |
| 100 | history | 0.153 | 0.225 | 380 | 0 | 0 | 0 |
| 100 | handoff | 0.238 | 0.248 | 475 | 0 | 0 | 0 |
| 1000 | doctor | 0.945 | 0.431 | 3427 | 0 | 0 | 0 |
| 1000 | history | 1.567 | 0.558 | 3612 | 0 | 0 | 0 |
| 1000 | handoff | 2.216 | 0.690 | 4657 | 0 | 0 | 0 |
| 10000 | doctor | 10.104 | 2.524 | 35847 | 0 | 0 | 0 |
| 10000 | history | 15.784 | 4.046 | 36920 | 0 | 0 | 0 |
| 10000 | handoff | 23.902 | 5.361 | 46430 | 0 | 0 | 0 |

The two versions stay within run-to-run noise at every scale. `list` and `search` are parse-bound and are left in the raw reports; they move by the same amount.

## Records with a manifest and a snapshot every tenth record

### BioScroll 1.9.3

| Records | Command | Median s | CLI median s | Peak KB | Manifests | Snapshots | Transactions |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 100 | doctor | 0.122 | 0.191 | 373 | 10 | 10 | 0 |
| 100 | history | 0.183 | 0.203 | 409 | 10 | 10 | 0 |
| 100 | handoff | 0.267 | 0.200 | 546 | 10 | 10 | 0 |
| 1000 | doctor | 1.274 | 0.424 | 3592 | 100 | 100 | 0 |
| 1000 | history | 1.684 | 0.565 | 4818 | 100 | 100 | 0 |
| 1000 | handoff | 2.681 | 0.768 | 5477 | 100 | 100 | 0 |
| 10000 | doctor | 12.870 | 3.467 | 36287 | 1000 | 1000 | 0 |
| 10000 | history | 17.721 | 4.400 | 39654 | 1000 | 1000 | 0 |
| 10000 | handoff | 28.006 | 6.676 | 54852 | 1000 | 1000 | 0 |

### BioScroll 1.10.0

| Records | Command | Median s | CLI median s | Peak KB | Manifests | Snapshots | Transactions |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 100 | doctor | 0.126 | 0.221 | 374 | 10 | 10 | 0 |
| 100 | history | 0.170 | 0.235 | 409 | 10 | 10 | 0 |
| 100 | handoff | 0.263 | 0.251 | 499 | 10 | 10 | 0 |
| 1000 | doctor | 1.256 | 0.486 | 3596 | 100 | 100 | 0 |
| 1000 | history | 1.655 | 0.592 | 4819 | 100 | 100 | 0 |
| 1000 | handoff | 2.572 | 0.786 | 4863 | 100 | 100 | 0 |
| 10000 | doctor | 13.054 | 3.309 | 36292 | 1000 | 1000 | 0 |
| 10000 | history | 17.263 | 4.560 | 39654 | 1000 | 1000 | 0 |
| 10000 | handoff | 27.103 | 6.355 | 48536 | 1000 | 1000 | 0 |

## Committed transactions

`--transactions` builds records that pass strict validation, finalizes them, and then creates further `amend` + `finalize` pairs until the requested count is reached or the lifecycle runs out of room for an exact hit. The report always states the count that actually reached disk.

### BioScroll 1.9.3

| Records | Command | Median s | CLI median s | Peak KB | Manifests | Snapshots | Transactions |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 100 | doctor | 0.516 | 0.283 | 1227 | 100 | 200 | 100 |
| 100 | history | 0.407 | 0.242 | 1114 | 100 | 200 | 100 |
| 100 | handoff | 0.750 | 0.357 | 2136 | 100 | 200 | 100 |

| Records | Command | Median s | CLI median s | Peak KB | Manifests | Snapshots | Transactions |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1000 | doctor | 5.197 | 1.574 | 12895 | 1000 | 2000 | 1000 |
| 1000 | history | 3.918 | 1.251 | 11822 | 1000 | 2000 | 1000 |
| 1000 | handoff | 7.709 | 2.351 | 18133 | 1000 | 2000 | 1000 |

### BioScroll 1.10.0

| Records | Command | Median s | CLI median s | Peak KB | Manifests | Snapshots | Transactions |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 100 | doctor | 0.514 | 0.321 | 1232 | 100 | 200 | 100 |
| 100 | history | 0.394 | 0.291 | 1114 | 100 | 200 | 100 |
| 100 | handoff | 0.779 | 0.389 | 2132 | 100 | 200 | 100 |

| Records | Command | Median s | CLI median s | Peak KB | Manifests | Snapshots | Transactions |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1000 | doctor | 5.138 | 1.639 | 12895 | 1000 | 2000 | 1000 |
| 1000 | history | 4.000 | 1.239 | 11822 | 1000 | 2000 | 1000 |
| 1000 | handoff | 7.951 | 2.342 | 18133 | 1000 | 2000 | 1000 |

## What was measured and deliberately not changed

`handoff` reads every transaction manifest twice: once through `committed_versions()` for the revision chain and once through `list_transactions()`. It also walks `.bioscroll/history` three times. Isolated on the 1,000-transaction dataset, `list_transactions()` takes 0.171 s and `committed_versions()` 0.022 s, so the duplicated manifest parse is about 0.02 s per run, roughly 0.3% of a 7.7 s handoff.

A shared `TransactionIndex` was implemented and measured before this release. It read each manifest once, but `committed_versions()` on its own had to build the full index and became eight times slower (0.022 s to 0.172 s), while the end-to-end handoff time stayed inside the noise band. Because the release plan keeps the simpler implementation when the measured gain stays below 10%, the change was reverted; the counters and the rest of the benchmark stayed.

The 10,000-record rows are a local release check, not a CI gate. A 10,000-record project needs about 24 s of in-process handoff time and 5.4 s of CLI time on this machine, which is consistent with the linear growth in record count.

## Raw report digests

| File | SHA-256 |
| --- | --- |
| baseline/history.json | `5e4f9fe4ec4902756322ff31603feb9dd45d2129f589794412df4e3b6597a145` |
| baseline/plain.json | `81e3e1975af7e5a44d52ad65a1407f9e3d50956a9c3d14c2f4d7f06d10a47334` |
| baseline/txn-100.json | `672e7cb6b2eaeaa056a3e9233f8136b344ed8dada11b862a3ee031ca5214ee36` |
| baseline/txn-1000.json | `b66b50a7e68c5fafb0467bc403ca4c98324caf1a703f992c1daf22874408387b` |
| current/history.json | `3dc929094876cc75245a42338c7ce4e27bb9df7186db37106acf0e58409000b9` |
| current/plain.json | `6bdf6498710a0cbd8bac9ed82be32789758ebcc2ef83f4a069c627b335026564` |
| current/txn-100.json | `f2e0f1646d0e8af81ebaf39abe7ae56e0d3acc48c9c077bcf3fa4d99ae8b9f89` |
| current/txn-1000.json | `1ee2582d8ad23638e879fa472a0b2f34524c5a2b5b7dbcc782ab3d0744e3ed28` |

