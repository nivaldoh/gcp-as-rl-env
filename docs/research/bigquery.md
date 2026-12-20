# BigQuery: emulator options, hands-on results, fidelity

*Checked 2026-12-19; probe run the same day.* A service deep dive. The GCP backends (floci-gcp, Google's emulators, the Firebase suite) are compared in [emulators.md](emulators.md), which also holds the [backend specifics for RL use](emulators.md#backend-specifics-for-rl-use); the general rules are in [design-checklist.md](design-checklist.md).

## TL;DR

- **Google ships no BigQuery emulator.** The de-facto standard is **[goccy/bigquery-emulator](https://github.com/goccy/bigquery-emulator)** (MIT, ~1.2k★; upstream dormant since 2026-06-14).
  - It runs **Google's own GoogleSQL analyzer**, so SQL that BigQuery rejects is rejected here too.
  - It serves REST v2 plus the Storage Read/Write gRPC APIs.
  - Official clients, `bq` and Testcontainers (Java, Go, Node and .NET modules; none for Python) support it; vfs-bench and DTAP, the closest prior art, run on it (Dataline has an unused goccy profile).
- **It is usable only with guardrails.** Our hands-on probe of v0.8.1 found:
  - wrong error reasons, which make the stock client hang for up to 40 minutes;
  - silent no-ops and silently wrong values;
  - two time-zone bugs;
  - unbounded memory and latency growth in long-lived processes.
- **Plan:**
  - Pin v0.8.1 for now and run **one process per episode** (reset by restoring a golden SQLite file, about 0.13 s).
  - Put a **fidelity proxy** in front, starting from vfs-bench's MIT proxy.
  - **Restrict tasks** to features that pass parity tests.
  - Keep the engine **swappable** behind the REST v2 contract.
- **Decide the engine lineage with the probe ([spike](../../spikes/bigquery-emulator/))** before forking. Candidates:
  - the **Flip-to fork**;
  - **CloudBurrow's patched build**;
  - **zigquery** as the fast challenger;
  - **floci-gcp**'s DuckDB engine as a fallback.
- **Oracles:** start with offline corpora of recorded real-BigQuery answers (free). Then run differential tests on real BigQuery, which is cheap (dry runs free, first 1 TiB/month free) but needs a billed project for DML.

## Options compared

| Option | Engine | Strengths | Weaknesses | Verdict |
|---|---|---|---|---|
| [goccy/bigquery-emulator](https://github.com/goccy/bigquery-emulator) v0.8.1 | GoogleSQL analyzer (C++ → WASM → Go via wasm2go, CGO-free) + [googlesqlite](https://github.com/goccy/googlesqlite) on SQLite | Broadest API surface; real GoogleSQL parsing; static binaries (amd64/arm64); SQLite-file persistence | See hands-on results below. No merges since 2026-06-14; ~40 PRs waiting; fixes merged after v0.8.1 are unreleased | **Primary for now (pinned, behind a proxy)** |
| [Flip-to fork](https://github.com/Flip-to/bigquery-emulator/tree/flipto/main) ([changelog](https://github.com/Flip-to/googlesqlite/blob/flipto/main/FLIPTO.md)) | Same stack; 137 (emulator) and 190 (googlesqlite) commits ahead | Fixes checked against real BigQuery (6,136 dbt golden probes, GoogleSQL compliance suite); zone-dependent literals re-evaluated in UTC; read/write lock; bounded memory; prebuilt binaries as a rolling [`flipto` prerelease](https://github.com/Flip-to/bigquery-emulator/releases/tag/flipto) | One company's fork, driven by its dbt needs; container image is private | **Evaluate first** |
| [CloudBurrow patched build](https://github.com/cloudburrow/cloudburrow/blob/main/third_party/bigquery-emulator/PROVENANCE.md) | goccy v0.8.1 + 57 emulator / 70 googlesqlite / 4 go-googlesql patches, checksum-pinned | Patches for memory past 2 GiB, growth through DDL, NaN/Inf, table functions and more; [offline client-wiring tests](https://github.com/cloudburrow/cloudburrow/blob/main/test/compat/bq_test.go) | 2★, one agent-driven contributor (~6.9k commits in 3 months); v1.0.1 (2026-12-20); its BigQuery state is in memory and excluded from `state save` | **Evaluate** alongside Flip-to |
| [Recidiviz/zigquery](https://github.com/Recidiviz/zigquery) | Zig + natively linked GoogleSQL + SQLite | Fastest in its self-published [benchmark](https://github.com/Recidiviz/zigquery/blob/main/docs/bench/emubench.md) (startup and latency only; measured on v0.0.4); Apache-2.0; spec corpus (749/1,012 pass); [differential runner vs BigQuery](https://github.com/Recidiviz/zigquery/blob/main/tools/vsbq.py) | Very young (v0.0.9); no scripting, Storage Write API or wildcard tables yet | **Challenger**: probe now, revisit in 2027 Q1 |
| [floci-gcp](https://github.com/floci-io/floci-gcp) BigQuery | Hand-written GoogleSQL→DuckDB translator (~21k lines) + floci-duck sidecar ([docs](https://github.com/floci-io/floci-gcp/blob/main/docs/services/bigquery.md)) | Part of a ~27-service GCP emulator; copy jobs, dry-run bytes, partition decorators, 7 INFORMATION_SCHEMA views, Storage APIs; reset endpoint; very active | Sidecar auto-start needs the Docker socket, or point it at a running floci-duck; translation can accept SQL that BigQuery rejects (needs an analyzer gate) | **Fallback engine**. Multi-service slices use floci-gcp for the other services and keep BigQuery on goccy |
| [SQLGlot](https://github.com/tobymao/sqlglot) + DuckDB (DIY) | Transpile, then execute | In our probe, 10 of 16 analytic queries came out right | "A transpiler, not a validator"; no API surface | **Component only** (answer cross-check; SQL analysis for graders) |
| [google/googlesql](https://github.com/google/googlesql) (formerly ZetaSQL) | Parser/analyzer + reference evaluator | Exact parse, name resolution and type checks; compliance test suite | No storage or API | **Validation gate** and realistic error messages |
| Real BigQuery ([sandbox](https://docs.cloud.google.com/bigquery/docs/sandbox) / billed) | Production | Ground truth | Sandbox has no DML or streaming; quotas; cost | **Oracle** and production-mode eval track ([runtime-and-isolation.md](runtime-and-isolation.md#real-cloud-track)) |

- **Watch (solo projects, unverified claims):** [jjviscomi/bqemulator](https://github.com/jjviscomi/bqemulator) (SQLGlot→DuckDB; modified Apache-2.0 text; [NovaMart Bench](https://github.com/susnato/novamart-bench) runs on it, with a parity harness against real BigQuery; last commit 2026-11-02); [vantaboard/bigquery-emulator](https://github.com/vantaboard/bigquery-emulator) (GoogleSQL + DuckDB; publishes a bench vs goccy and real BigQuery; dormant since 2026-08); [Crucible](https://github.com/CallumWalterWhite/crucible) (pre-alpha, DuckDB; its design, with explicit unsupported errors and a recorded-answer corpus, mirrors our proxy plan); [adrpino/bq-lite](https://github.com/adrpino/bq-lite) (Rust GoogleSQL engine that also serves the Storage Read/Write gRPC API, where goccy is weak). [jtwebman/bigquery-local](https://github.com/jtwebman/bigquery-local) (DuckDB; v1.0.4 with a Storage Read gRPC API and a five-language client conformance suite, the most mature of these); [glassmonkey/bigquery-emulator](https://github.com/glassmonkey/bigquery-emulator) (a goccy fork running ZetaSQL as WASM, so it builds without a C++ toolchain); [satks/bigquery-emulator](https://github.com/satks/bigquery-emulator) (DuckDB; claims IAM, row-level security and column masking, off by default). Too small to evaluate: [smallquery](https://github.com/firstpromoter/smallquery) (Rust, DuckDB; a goccy-compatible CLI), simota/devcloud (a deliberately small SQL subset; no license).
- **Not candidates:** [cloudemu](https://github.com/stackshy/cloudemu) (BigQuery metadata only), [localgcp/LocalBQ](https://github.com/slokam-ai/localgcp) (regex rewriting to DuckDB; stale since 2026-04), [vera](https://github.com/project-vera/vera) (no BigQuery).

## goccy v0.8.1: hands-on results

Probe run 2026-12-19 on a UTC−3 host: 52 features, each on a fresh emulator, graded 13 works, 34 partial, 4 fails, 1 untested. Setup, re-run notes, the raw table and the reset benchmark are in [results-goccy-v0.8.1.md](../../spikes/bigquery-emulator/results-goccy-v0.8.1.md). The groups below are by practical impact, not probe grade; the 4 graded fails are `insertAll` error reporting, the stock-client hang, time travel and BigQuery ML. Findings from reading the source only are marked *(source)*.

### Performance

- Startup takes 0.1–0.2 s to the first REST answer (about 2 s with a 25k-row YAML seed).
- Idle RSS is about 130–160 MB.
- Query execution is single-threaded per process: 8 concurrent queries gave a 1.02× speed-up. Scale with processes, not threads.
- 4 instances run fully isolated, about 640 MB total.

### Works

- Read-only analytics:
  - basic SELECT, aggregates, joins including cross-project;
  - `UNNEST` of `ARRAY<STRUCT>`, PIVOT/UNPIVOT, recursive CTEs, wildcard tables with `_TABLE_SUFFIX`;
  - functions: JSON (14/14), string/array/math spot check (16/16), approximate aggregates.
- CSV loads, and `to_dataframe` over REST.

### Mostly works

- The jobs API (14/15 checks; a duplicate `job_id` gives 400 instead of 409).
- Multiple declared projects.
- Temp SQL and JS UDFs; persistent UDFs and table functions are "not found".
- Query parameters (4/7): STRUCT parameters fail, and DATE/NUMERIC named parameters come back as strings.
- NDJSON loads with an explicit schema; autodetect crashes the handler.
- Streaming inserts: flat `ARRAY<STRUCT>` rows work (the probe seeds `shop.orders` this way), but a STRUCT holding a repeated STRUCT fails to read back.
- `getQueryResults` paging.
- `SAFE.` functions (9/10) and REGEXP functions (7/8).
- Date/time functions (21/23 with `TZ=UTC`): zone-less timestamp strings are misread (see Time zones under [Partial or silently wrong](#partial-or-silently-wrong)).
- QUALIFY: a whole-table `OVER ()` window fails unless the query has a WHERE clause ([#502](https://github.com/goccy/bigquery-emulator/issues/502)); `WHERE TRUE` avoids it.

### Partial or silently wrong

Fence these off or fix them in the proxy.

- **Errors** (code and reason matched real BigQuery in 6 of 14 cases):
  - **Every SQL error comes back as HTTP 500 (sometimes 400) with reason `jobInternalError`:** syntax errors, missing tables, type errors and division by zero. Real BigQuery uses `400 invalidQuery` or `404 notFound`.
  - The stock Python client retries `jobInternalError` (job retry deadline 2,400 s), so a bad query looks like a **~40-minute hang**.
  - A duplicate table or dataset returns 500 instead of 409.
  - `insertAll` silently accepts rows with unknown fields or wrong types.
- **DML** (final state is correct):
  - `num_dml_affected_rows` is `None`, and `statementType` is always `SELECT` (fix [PR #518](https://github.com/goccy/bigquery-emulator/pull/518) is unmerged).
  - MERGE from a subquery source fails.
- **DDL and schema changes** (CTAS, views and `IF [NOT] EXISTS` work):
  - `ALTER TABLE ADD COLUMN`, `SET OPTIONS`, `RENAME TO` and `CREATE SCHEMA` **succeed and do nothing**.
  - Schema updates through `tables.patch` are accepted but not applied, and invalid ones (adding a REQUIRED column, changing a type, dropping a column) are not rejected.
  - `CREATE OR REPLACE TABLE` on an existing table errors **and corrupts the table**.
  - `PARTITION BY`, `CLUSTER BY`, `OPTIONS` and `require_partition_filter` are not stored, and nothing is pruned.
  - Unsupported: `RENAME COLUMN`, `SET DATA TYPE`, MATERIALIZED VIEW DDL.
- **Values:**
  - `SUM(NUMERIC) OVER (...)` returns 0.
  - INT64 overflow wraps silently (`9223372036854775807 + 1` gives the minimum INT64), and `SAFE_ADD` overflow wraps instead of returning NULL.
  - `\1` backreferences in `REGEXP_REPLACE` are broken.
  - `ST_*` output formatting differs (`POINT (1 2)`), and GEOGRAPHY columns seeded from YAML are stored as STRING.
  - RANGE types and `CAST('inf' AS FLOAT64)` fail.
- **Time zones** (two bugs):
  - **Host time zone:** on a host west of UTC, DATE results come back a day early (`FORMAT_DATE`, `EXTRACT(DAYOFWEEK)`, `GENERATE_DATE_ARRAY`). `TZ=UTC` fixes it.
  - **Zone-less timestamp strings are read as America/Los_Angeles, even with `TZ=UTC`.** This hits `CAST('2026-01-01 00:00:00' AS TIMESTAMP)`, inserting such a string into a TIMESTAMP column, and `WHERE ts = '…'`. Values land 8 h late, and comparisons miss correctly stored rows. Typed literals (`TIMESTAMP '…'`) are read correctly as UTC ([googlesqlite #107](https://github.com/goccy/googlesqlite/issues/107)). Fix with a fork patch that sets the default zone to UTC, or use the Flip-to fork (its [PR #21](https://github.com/Flip-to/googlesqlite/pull/21) leaves gaps for ARRAY/STRUCT literals and DDL), or allow only zone-explicit timestamp strings in tasks.
- **Scripting and routines** (scripts passed 3 of 14 checks):
  - `SET` inside IF, LOOP, WHILE or FOR fails to parse.
  - Procedures run, but their side effects and OUT parameters are lost.
  - `routines.list` is unsupported.
  - **`DECLARE`d variable names leak into later, unrelated jobs**, which then fail to parse.
- **Cost and job stats:**
  - `dry_run` does not detect invalid SQL or missing tables, and returns no schema.
  - `totalBytesProcessed` equals billed bytes and reflects the *result*, not the data scanned.
  - There is no 10 MB minimum, and `maximumBytesBilled` is not enforced.
  - `slotMs`, `cacheHit`, `referencedTables` and DDL fields are missing.
  - Job and table timestamps are in seconds instead of milliseconds, so they show up as 1970.
- **Metadata:**
  - INFORMATION_SCHEMA: the source implements SCHEMATA, TABLES, TABLE_OPTIONS and COLUMNS, but only project-level `SCHEMATA` answered in our probe. `` `project.dataset`.INFORMATION_SCHEMA.TABLES/COLUMNS `` and every `region-…` form failed; JOBS, PARTITIONS, VIEWS and ROUTINES are absent.
  - `tabledata.list` ignores `maxResults` and `startIndex`.
  - Dataset `update` is not persisted.
  - Removing a label leaves `''`, and filtering by label is ignored.
  - REST shapes differ: no `kind`/`etag`, and `datasets.delete` returns 200 instead of 204.
- **GCS, loads, extracts** *(source)*:
  - With `STORAGE_EMULATOR_HOST` unset, goccy talks to **real GCS** (anonymously, or with `GOOGLE_APPLICATION_CREDENTIALS` if set).
  - Load sources must be `gs://` with at most one `*`.
  - Extract auto-creates the destination bucket (real BigQuery fails) and omits the CSV header.
  - External tables are snapshotted once at creation.
  - The resumable-upload `Location` header is goccy's own listen address.
  - Extract against a dead GCS host hangs the whole server.
- **Determinism:**
  - Row order without `ORDER BY` is insertion order, which real BigQuery does not guarantee. Agents could learn to rely on it, so shuffle it in the proxy.
  - `CURRENT_*` follows the wall clock.
- **Seeding:**
  - In `--data-from-yaml`, only *unquoted, flow-style* `mode: REPEATED` is honored; quoted or block-style values silently become NULLABLE.
  - YAML-seeded STRUCT values decode wrongly on every restart (10/10). Seed STRUCT data with `insertAll` (flat `ARRAY<STRUCT>`) or an NDJSON load with an explicit schema instead; GEOGRAPHY seeding through the API is untested.

### Unusable (use a workaround)

- Copy jobs, `CREATE TABLE … COPY/CLONE`, `CREATE SNAPSHOT TABLE`: use CTAS instead.
- Time travel (`FOR SYSTEM_TIME AS OF`).
- Sessions (`create_session`, `session_id` connection properties) *(source)*: they appear only in the generated API schema, with no handler code. Reset the emulator instead of relying on session rollback.
- BigQuery ML.
- Storage Read API (gRPC, plaintext only):
  - ARROW, the client default, fails on `INT64` columns.
  - AVRO works only for tables with legacy type names (`INTEGER`, `FLOAT`) and no GEOGRAPHY column.
  - Use `to_dataframe(create_bqstorage_client=False)`.

### Long-lived processes degrade

- `SELECT 1` latency rose from 16 ms to 252 ms over 600 jobs.
- Dropping and recreating a dataset through the API grew RSS from 154 MB to 1.4 GB over 40 resets.
- One shared instance reached 6.2 GB and later crashed with a go-googlesql panic (upstream [#512](https://github.com/goccy/bigquery-emulator/issues/512), [#535](https://github.com/goccy/bigquery-emulator/issues/535)).

## Operating model

1. **One emulator process per episode, never shared between episodes.**
   - Build a **golden `--database` SQLite file** once per task family:
     - seed scalar tables with `--data-from-yaml`;
     - add STRUCT data with `insertAll` (flat `ARRAY<STRUCT>`) or an NDJSON load (see Seeding above);
     - SIGTERM the process.
   - Each reset: SIGTERM, copy `golden.db` to a working path, then exec. This took **0.12–0.15 s** for seeds from 400 to 25k rows, and the restored state was identical every time.
   - Never overwrite the file while the server runs. Never reset by dropping and recreating datasets through the API.
2. **goccy has no authentication:** anything that reaches its port controls it, so only the proxy and the grader may reach it, and its SQLite files stay outside the agent sandbox ([topology](runtime-and-isolation.md#episode-topology)).
3. **Launch flags and environment variables:**
   - `TZ=UTC`;
   - `STORAGE_EMULATOR_HOST` pointing at fake-gcs-server, or at a dead port when GCS features are fenced off, never unset;
   - no `GOOGLE_APPLICATION_CREDENTIALS`;
   - `--host=127.0.0.1` or a private network, with a unique HTTP/gRPC port pair;
   - declare every project at startup (unknown projects return 404).
4. **Frozen clock (fork patch):**
   - googlesqlite already has a `WithCurrentTime` hook for `CURRENT_*`, but it is [exported only in tests](https://github.com/goccy/googlesqlite/blob/main/export_test.go).
   - Export it and set it per request (header or flag).
   - Patch the analyzer's default time zone to UTC in the same fork.
5. **Watchdogs:** restart mid-episode when RSS passes about 1 GB or the job count passes a few hundred. Treat a process crash as an infrastructure error, not an agent failure.
6. **Pool:** keep a tmpfs-backed pool of warm processes. Expect about 160 MB idle per environment instance.

```bash
# fetch + verify (no Docker needed)
gh release download v0.8.1 -R goccy/bigquery-emulator -p 'bigquery-emulator_v0.8.1_linux_amd64.tar.gz' -p checksums.txt
grep ' bigquery-emulator_v0.8.1_linux_amd64.tar.gz$' checksums.txt | sha256sum -c - && tar -xzf bigquery-emulator_v0.8.1_linux_amd64.tar.gz
# run (golden DB copied per episode)
cp golden.db /tmp/ep1.db
TZ=UTC STORAGE_EMULATOR_HOST=http://127.0.0.1:1 ./bigquery-emulator --host=127.0.0.1 --port=19050 --grpc-port=19060 \
  --project=test --database=/tmp/ep1.db
```

```python
from google.api_core.client_options import ClientOptions
from google.auth.credentials import AnonymousCredentials
from google.cloud import bigquery

client = bigquery.Client(project="test", credentials=AnonymousCredentials(),
                         client_options=ClientOptions(api_endpoint="http://127.0.0.1:19050"))
# REQUIRED until errors are remapped: otherwise a failing query is resubmitted for up to 40 min
job = client.query("SELECT 1", job_retry=None, retry=bigquery.DEFAULT_RETRY.with_deadline(5))
rows = list(job.result(timeout=30))
```

Fail-closed wiring for every other client: [runtime-and-isolation.md](runtime-and-isolation.md#client-wiring-offline-fail-closed).

## Fidelity proxy

Run a thin REST proxy between every agent-facing surface and the engine. **Start from [vfs-bench's proxy](https://github.com/agentvfs/vfs-bench/blob/main/vfs-bench-1/server/bq/proxy.py)** (MIT, ~700 lines). It already:
- relabels `jobInternalError` as `invalidQuery`;
- turns queries past a deadline into a `timeout` error;
- converts job times from seconds to milliseconds;
- rebuilds `INFORMATION_SCHEMA.TABLES/COLUMNS` from the live catalog;
- restores dataset fields the emulator drops;
- adds the missing extract CSV header.

[Dataline's proxy](https://github.com/OhhMoo/Dataline/blob/main/gateway/src/alkera_gateway/native/services/bigquery.py) adds dry-run and legacy-SQL fences and DDL preflight, but has no license: read it, don't copy it.

Our proxy also needs to:
- **Remap all errors** to BigQuery reasons and messages: `invalidQuery`, `notFound`, `duplicate`, `accessDenied`, `bytesBilledLimitExceeded`.
- **Recompute** `statementType` and DML row counts, using the GoogleSQL analyzer or sqlglot.
- **Model cost:** estimate bytes processed, then bill them with the 10 MB per-table minimum, enforce `maximumBytesBilled`, and simulate the cache (estimator: [tasks-and-rewards.md](tasks-and-rewards.md#cost)).
- **Fence unsupported features loudly** with `501`/`notImplemented` instead of silently diverging: ALTER, scripting control flow, copy jobs, time travel, ML. Some can be rewritten instead (`OVER ()` QUALIFY gets `WHERE TRUE`).
- **Simulate production behavior:**
  - shuffle row order when there is no `ORDER BY`;
  - freeze `CURRENT_*`;
  - inject seeded faults;
  - rewrite resumable-upload `Location` headers.
- **Translate** REST responses into the MCP tool shapes ([agent-interface.md](agent-interface.md#facade-responsibilities-between-tools-and-emulator)).
- **Own IAM and ACL state**, returning `403 accessDenied` with the permission name. No open-source tool evaluates GCP IAM faithfully (resource hierarchy, deny policies, CEL conditions), so build a minimal evaluator from:
  - [iam-dataset](https://github.com/iann0036/iam-dataset/tree/main/gcp)'s `gcp/map.json` (API method → permission → roles). 12 of its 47 BigQuery methods are empty (10 unmapped, 2 with an empty list), including `jobs.query`, `datasets.list` and `jobs.cancel`; fill those in from the docs. IAM v3 Unified Access Policies add deny and allow rules that the evaluator must also read.
  - [BigQuery roles](https://docs.cloud.google.com/iam/docs/roles-permissions/bigquery).
  - cel-go or cel-python for conditions.
  - [Policy Troubleshooter](https://docs.cloud.google.com/policy-intelligence/docs/troubleshoot-access) semantics as the reference.
- **Journal every call** as `INFORMATION_SCHEMA.JOBS`-shaped rows and [BigQuery audit-log](https://docs.cloud.google.com/bigquery/docs/reference/auditlogs)-shaped entries, for graders and forensics.

## Fidelity strategy (sim-to-real)

1. **Offline oracles first (free):**
   - Flip-to's [dbt golden probes](https://github.com/Flip-to/googlesqlite/tree/flipto/main/testdata/dbt_golden): 6,136 queries with the answers or errors real BigQuery returned, plus `known_divergences.txt`. MIT.
   - Google's GoogleSQL compliance suite, through Flip-to's runner.
   - zigquery's spec corpus (1,012 cases).
   - Google's [google-cloud-bigquery system tests](https://github.com/googleapis/google-cloud-python/tree/main/packages/google-cloud-bigquery/tests/system), pointed at the emulator, as an API-surface conformance suite.
2. **Differential corpus on real BigQuery:**
   - Build 200–500 queries and API calls from our task families.
   - Run them on the emulator(s) and on a billed project (the sandbox has no DML), capped with `maximumBytesBilled` and custom quotas.
   - Admit a task only if its reference solution matches.
   - Reuse zigquery's [`vsbq.py`](https://github.com/Recidiviz/zigquery/blob/main/tools/vsbq.py).
3. **Engine bumps:** re-run steps 1–2 (offline oracles, differential corpus) and the probe.
   - For calibration, a [published compliance run](https://github.com/Flip-to/googlesqlite/blob/flipto/main/docs/compliance_run_results.md) passed 59.9% of 4,797 runnable cases, with 653 silent wrong answers.
   - That run used an early Flip-to build already ~27 fixes ahead of stock goccy. The same run on a UTC−3 host passed 57.5%.
4. **During training:** replay a small sample of the policy's final queries against real BigQuery to monitor reward noise.
5. **Cost:**
   - A 1,000-task differential run on small tables stays inside the free 1 TiB/month.
   - Real quotas (e.g. 5 dataset updates per 10 s) bind before cost does ([pricing](https://cloud.google.com/bigquery/pricing), [quotas](https://docs.cloud.google.com/bigquery/quotas)).
