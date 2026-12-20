# Spike: goccy/bigquery-emulator as an RL-episode backend

This is throwaway evaluation code from the 2026-12-19 research, not production code. Its conclusions are in [docs/research/bigquery.md](../../docs/research/bigquery.md#goccy-v081-hands-on-results), and the raw outcome is in [results-goccy-v0.8.1.md](results-goccy-v0.8.1.md).

| File | What it does |
|---|---|
| `probe.py` | Conformance probe with the official Python client: 52 features. Each runs on a fresh emulator under a watchdog and is graded works / partial / fails / untested. Re-run it on every emulator bump or alternative engine. |
| `reset_bench.py` | Benchmarks episode-reset strategies: YAML restart, API drop/recreate, golden `--database` SQLite copy, 4 parallel instances, long-lived degradation. |
| `emu_ctl.py` | Start, stop and RSS helper for emulator processes; the seed of an emulator pool. |
| `sqlglot_duckdb.py` | Data point: 16 BigQuery queries transpiled by SQLGlot and run on DuckDB (10 came out correct). |
| `seed.yaml` | Seed data. Columns use YAML *flow style with an unquoted `mode`*, the only form v0.8.1 honors. |
| `repros/` | Minimal YAML-seeding bug repros: `mode:` spellings silently dropped; STRUCT field order. |

## Run

```bash
# 1. Emulator binary: no Docker needed (pin + verify)
mkdir -p bin && cd bin
gh release download v0.8.1 -R goccy/bigquery-emulator -p 'bigquery-emulator_v0.8.1_linux_amd64.tar.gz' -p checksums.txt
grep ' bigquery-emulator_v0.8.1_linux_amd64.tar.gz$' checksums.txt | sha256sum -c - && tar -xzf bigquery-emulator_v0.8.1_linux_amd64.tar.gz && cd ..

# 2. Python deps (versions used: google-cloud-bigquery 3.47.2, -storage 2.44.0)
uv venv .venv && uv pip install -p .venv google-cloud-bigquery google-cloud-bigquery-storage pandas pyarrow db-dtypes fastavro sqlglot duckdb

# 3. Probe (~6 min for all 52 features; outputs go to ./.work/ unless BQ_EMU_WORK is set)
.venv/bin/python -I probe.py                       # all features, fresh emulator per feature
.venv/bin/python -I probe.py --only qualify dml    # subset (substring match)
.venv/bin/python -I reset_bench.py --quick         # reset strategies
```

Things to know:
- The scripts always launch the emulator bound to `127.0.0.1`, with `TZ=UTC` and `STORAGE_EMULATOR_HOST` pointed at a dead port, so nothing ever reaches real GCS.
- `probe.py --no-start` probes whatever already listens on `127.0.0.1:19050` (gRPC on `19060`), for example the Flip-to fork or zigquery. That emulator must be seeded with `seed.yaml`'s data.
- `BQ_EMU_BIN` overrides the binary path.
