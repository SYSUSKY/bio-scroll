# Independent BioScroll bench

This directory is development infrastructure and is excluded from the default Agent payload. The BioScroll runtime does not import it.

See `docs/evaluation-2.0.md` for the full protocol. The main entry point is:

```bash
python scripts/bioscroll_bench.py --help
```

The only bundled task, `tasks/software-smoke`, is synthetic and uses a deterministic mock adapter. It verifies harness plumbing, not model behavior. `study-status.json` is the authoritative repository statement of whether real model runs have occurred.
