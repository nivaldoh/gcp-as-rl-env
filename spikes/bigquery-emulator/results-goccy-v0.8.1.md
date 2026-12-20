# goccy/bigquery-emulator v0.8.1: probe results (2026-12-19)

- Emulator `version: v0.8.1 (a531d3d)`, client google-cloud-bigquery 3.47.2, Python 3.12.3.
- Run mode: fresh emulator per feature, `TZ=UTC`, `STORAGE_EMULATOR_HOST` pointed at a dead local port.
- Totals: 13 works · 34 partial · 4 fails · 1 untested.
- Re-runs: QUALIFY and date/time come from a same-day re-run after two checks were added (zone-less timestamp strings; `OVER ()` QUALIFY without WHERE). Result pagination and wildcard tables come from isolated re-runs: in the full sequential run both hit the 90 s watchdog right after the Storage Read API feature (likely leftover client threads).
- Notes are truncated. Re-run `probe.py` for full details.
- Interpretation is in [docs/research/bigquery.md](../../docs/research/bigquery.md#goccy-v081-hands-on-results).

| Feature | Status | Notes |
|---|---|---|
| dataset CRUD (create/list/get/update/delete) | partial | 6/11 steps ok; failed: create.returned_fields: unexpected {'location': 'US', 'labels': {'env': 'test'}, 'description': None, 'created': 'None', 'etag': None} \|\| get.created_timestamp_sane: unexpected 'None' \|\| get after update: unexpected {'description': ' … |
| table create with complex schema (REPEATED, RECORD, JSON, NUMERIC, BIGNUMERIC, TIMESTAMP, DATE, GEOGRAPHY, ...) | partial | 5/6 steps ok; failed: created timestamp sane: unexpected '1970-01-21 19:21:47.986000+00:00' |
| streaming insert_rows_json + read back (all complex types) | partial | 4/5 steps ok; failed: query back: InternalServerError code=500 message='failed to scan rows: failed to convert struct from array &{[0xe7d88eac9c0]}; message: failed to scan rows: failed to convert struct from array &{[0xe7d88eac9c0]}, reason: jobInternalError' … |
| insertAll error reporting (unknown field / bad type) | fails | unknown_field=None bad_type=None missing_required=[]; real BQ: [{'index':0,'errors':[{'reason':'invalid','location':'nope','message':'no such field: nope.'}]}] |
| load job: NDJSON from local file | partial | 3/4 steps ok; failed: load (autodetect) schema: InternalServerError code=500 message='runtime error: invalid memory address or nil pointer dereference' errors=[{'reason': 'internalError', 'location': '', 'debugInfo... |
| load job: CSV from local file | works | 4/4 steps ok |
| basic SELECT (WHERE/ORDER BY/LIMIT/default dataset) | works | 6/6 steps ok |
| type round-trip of literals (NUMERIC, BIGNUMERIC, TIMESTAMP, DATETIME, TIME, BYTES, GEOGRAPHY, JSON, INTERVAL, RANGE) | partial | 10/13 ok; failures: GEOGRAPHY: got 'POINT (1 2)' expected 'POINT(1 2)' \|\| RANGE<DATE>: ERROR BadRequest code=400 message='failed to add query result to dynamic destination table: failed to create table CREATE TABLE `test.0326a713-368a-4537-b040-d6faa3a9307b. … |
| aggregates (COUNT/SUM/AVG/COUNTIF/ARRAY_AGG/STRING_AGG/HAVING) | works | 4/4 steps ok |
| JOINs (INNER/LEFT/FULL/CROSS/USING, cross-project) | works | 5/5 steps ok |
| window functions | partial | 2/3 steps ok; failed: values: unexpected (2, Decimal('0'), Decimal('120.5'), 1) |
| QUALIFY | partial | 2/3 steps ok; failed: whole-table OVER () without WHERE: InternalServerError code=500 message='failed to query SELECT order_id FROM shop.orders\n QUALIFY amount = MAX(amount) OVER (): sqlite3: SQL logic error: misuse of aliased window function $analytic1#9; me … |
| UNNEST of ARRAY<STRUCT> (+ WITH OFFSET, correlated) | works | 4/4 steps ok |
| JSON functions | works | 14/14 ok |
| date/time functions | partial | 21/23 ok; failures: CAST zone-less string AS TIMESTAMP is UTC: got 1767254400 expected 1767225600 \|\| zone-less string coerced in TIMESTAMP compare: got False expected True |
| SAFE. prefix and SAFE_* functions | partial | 9/10 ok; failures: SAFE_ADD overflow: got -9223372036854775808 expected predicate |
| REGEXP functions | partial | 7/8 ok; failures: REGEXP_REPLACE backrefs: got '19/12/${1' expected '19/12/2026' |
| approximate aggregates (APPROX_COUNT_DISTINCT/QUANTILES/TOP_COUNT, HLL_COUNT) | works | 5/5 ok |
| PIVOT / UNPIVOT | works | 2/2 steps ok |
| CTEs and recursive CTEs | works | 3/3 steps ok |
| DML INSERT/UPDATE/DELETE/MERGE (+affected rows, TRUNCATE) | partial | 4/11 steps ok; failed: INSERT VALUES: unexpected None \|\| UPDATE: unexpected None \|\| DELETE: unexpected None \|\| MERGE: InternalServerError code=500 message='MERGE: source must be a single-table reference, got *googlesql.ResolvedSetOperationScan; message: … |
| DDL: CTAS, CREATE OR REPLACE, IF NOT EXISTS, CREATE VIEW, ALTER TABLE, DROP, CREATE SCHEMA | partial | 11/21 steps ok; failed: CREATE OR REPLACE TABLE (existing table): unexpected ['id', 'v'] \|\| table still queryable after failed CREATE OR REPLACE: InternalServerError code=500 message='failed to query SELECT * FROM `test.probe_ds.cor_t`: sqlite3: SQL logic er … |
| partitioned + clustered tables (DDL and API), partition filter, _PARTITIONTIME | partial | 7/14 steps ok; failed: time_partitioning metadata: unexpected (None, None) \|\| clustering_fields: unexpected None \|\| description/labels from OPTIONS: unexpected (None, {}) \|\| require_partition_filter flag: unexpected None \|\| query WITHOUT partition filt … |
| materialized views | partial | 2/7 steps ok; failed: CREATE MATERIALIZED VIEW: InternalServerError code=500 message='failed to analyze: Statement not supported: CreateMaterializedViewStatement [at 1:1]; message: failed to analyze: Statement not supported: CreateMaterializedViewStatement [at … |
| multi-statement scripts (DECLARE/SET/IF/LOOP/WHILE/FOR/EXECUTE IMMEDIATE/exceptions/transactions) | partial | 3/14 steps ok; failed: IF ... THEN SELECT: unexpected [] \|\| SET inside IF (var non-NULL): InternalServerError code=500 message='failed to parse statements: failed to parse statement: Syntax error: Unexpected integer literal "0" [at 1:19]; message: failed to … |
| stored procedures (CREATE PROCEDURE / CALL, OUT params) + routines API | partial | 4/10 steps ok; failed: side effect visible: unexpected {'c': 0, 'm': None} \|\| CALL procedure that SELECTs returns rows: unexpected [] \|\| CALL with OUT param propagates value: unexpected [{'v': None}] \|\| routines.list: RetryError: Timeout of 5.0s exceeded … |
| UDFs: SQL (temp/persistent/templated), JavaScript (temp/persistent), table functions | partial | 6/10 steps ok; failed: persistent SQL UDF (created+called as `project.dataset.fn`): InternalServerError code=500 message='failed to analyze: Function not found: `test.probe_ds.mul` [at 1:8]; message: failed to analyze: Function not found: `test.probe_ds.mul` [ … |
| query parameters (named, positional, array, struct, typed) | partial | 4/7 steps ok; failed: named scalars: unexpected [{'v': 42, 's': 'hi', 'd': '2026-01-01', 'n': '1.23', 'ts': datetime.datetime(2026, 1, 1, 0, 0, tzinfo=datetime.timezone.utc)}] \|\| struct param: InternalServerError code=500 message='failed to analyze: Cannot a … |
| INFORMATION_SCHEMA (SCHEMATA, TABLES, COLUMNS, TABLE_OPTIONS, VIEWS, COLUMN_FIELD_PATHS, JOBS, JOBS_BY_PROJECT) | partial | 1/13 ok; failures: SCHEMATA (region-us): ERROR InternalServerError code=500 message='failed to analyze: Table not found: `region-us`.INFORMATION_SCHEMA.SCHEMATA [at 1:62]; message: failed to analyze: Table not found: `region-us`.INFORMATION_SCHEMA.SCHEMATA [at … |
| dry_run (total_bytes_processed, schema, no side effects, validation) | partial | 5/9 steps ok; failed: schema available: unexpected [] \|\| dry run invalid SQL raises: AssertionError: no exception raised \|\| dry run missing table raises NotFound: AssertionError: no exception raised \|\| maximum_bytes_billed enforcement (real BQ: 400 bytes … |
| job statistics (bytes processed/billed, slot ms, cache hit, timestamps, referenced tables) | partial | 3/9 steps ok; failed: bytes billed >= 10MB min (real BQ on-demand): unexpected 740 \|\| slot_millis present: unexpected None \|\| timestamps sane (created<=started<=ended, year>=2026): unexpected (datetime.datetime(1970, 1, 21, 19, 21, 48, 46000, tzinfo=dateti … |
| jobs API: list_jobs / get_job / cancel_job / custom job_id / labels | partial | 14/15 steps ok; failed: duplicate job_id -> 409 Conflict (real BQ): AssertionError: wrong exception BadRequest code=400 message='failed to add query result to dynamic destination table: dataset probe_job_1797708047492 is a... |
| table copy job (API) and COPY/CLONE/SNAPSHOT DDL | partial | 1/5 steps ok; failed: copy_table: BadRequest code=400 message='unspecified job configuration query' errors=[{'reason': 'jobInternalError', 'location': '', 'debugInfo': '', 'message': 'unspecified job configuration query'}] \|\| CREATE TABLE ... COPY: InternalS … |
| extract job (to gs://; STORAGE_EMULATOR_HOST points at a dead local port, no GCS emulator) | untested | Not testable without a GCS emulator (fetching fake-gcs-server was not permitted in this session). With STORAGE_EMULATOR_HOST pointed at a dead local port the extract job never returns and WEDGES THE WHOLE EMULATOR (datasets.list and SELECT 1 time out) until re … |
| to_dataframe via REST (create_bqstorage_client=False) | works | 5/5 steps ok |
| Storage Read API (gRPC) direct + to_dataframe(bqstorage_client=...) | partial | 4/11 steps ok; failed: direct ReadSession ARROW: Unknown code=None message='unsupported arrow type INT64' errors=[<_InactiveRpcError of RPC that terminated with: status = StatusCode.UNKNOWN details = "unsupported arrow type INT64" debug_error_string = "UNKNOWN … |
| result pagination (list_rows page_size, query page_size, max_results) | partial | 5/8 steps ok; failed: list_rows(page_size=100) pages: unexpecte … |
| wildcard tables with _TABLE_SUFFIX | works | 3/3 steps ok |
| labels and descriptions (dataset, table, column, view, job) | partial | 2/5 steps ok; failed: update_table(description, labels incl. delete, expires): unexpected ('new desc', {'owner': 'rl2', 'tier': ''}, True) \|\| list_tables shows labels: unexpected [{'owner': 'rl2', 'tier': ''}] \|\| filter datasets by label: unexpected ['shop … |
| schema update through the client (add column, relax mode, invalid changes rejected) | partial | 3/7 steps ok; failed: insert/query new column: RetryError: Timeout of 5.0s exceeded, last exception: 500 POST http://127.0.0.1:19050/bigquery/v2/projects/test/datasets/probe_ds/tables/schema_t/insertAll?prettyPrint=false: failed to analyze: Column c is not pre … |
| stock Python client surfaces a failing query promptly (default retry settings) | fails | client.query('SELECT 1/0').result() with default settings still blocked after 30 s (subprocess killed): the emulator labels query errors reason='jobInternalError', which the stock client treats as transient and re-submits the query (job_retry deadline 2*(2*600 … |
| error fidelity vs real BigQuery (HTTP code, reason, message) | partial | 14/14 raised; HTTP code matches real BQ in 6/14; reason matches in 6/14. bad SQL syntax: 500 ['jobInternalError'] 'failed to parse statements: failed to parse statement: Syntax error: Unexpected identifier "SELEC" [at 1:1]; m' \|\| missing table in query: 500 … |
| raw REST response shape vs real BigQuery (kind/id/etag/creationTime units/204) | partial | 2/7 steps ok; failed: datasets.list kind/id format ('test:shop' in real BQ): unexpected (None, 'shop', None, None) \|\| tables.get creationTime in ms: unexpected ('1797708603', '1797708603', None, None, None) \|\| datasets.get creationTime in ms: unexpected (N … |
| multiple projects in one emulator | partial | 8/10 steps ok; failed: create dataset in UNDECLARED project (real BQ: 403/404): NotFound code=404 message='project brand-new-proj is not found' errors=[{'reason': 'notFound', 'location': '', 'debugInfo': '', 'message': 'project brand-new-proj is not found'}] \ … |
| 8 concurrent queries (reads) + 8 concurrent writers | partial | 4/5 steps ok; failed: 8 concurrent writers (insertAll + DML) no errors: unexpected [([], None), ([], None), ([], None), ([], None), ([], None), ([], None), ([], None), ([], None)] \| NOTE: the only failed check is numDmlAffectedRows=None (emulator never report … |
| row-order determinism without ORDER BY | works | 5/5 steps ok; real BigQuery gives NO ordering guarantee without ORDER BY; emulator order is deterministic (SQLite rowid order) |
| isolation between jobs: script variables do not leak into later queries | partial | 2/4 steps ok; failed: job 2 (independent): SELECT 2 AS x: InternalServerError code=500 message='failed to parse statements: failed to parse statement: Syntax error: Unexpected integer literal "1" [at 1:13]; message: failed to parse statements: failed to parse … |
| STRUCT edge cases: legacy FLOAT field in STRUCT + DML literal; nested REPEATED RECORD | partial | 4/7 steps ok; failed: INSERT STRUCT literal into ARRAY<STRUCT<..FLOAT..>>: InternalServerError code=500 message='failed to analyze: Value has type ARRAY<STRUCT<sku STRING, price DOUBLE>> which cannot be inserted into column items, which has type ARRAY<STRUCT<s … |
| time travel (FOR SYSTEM_TIME AS OF) and table snapshots/undelete | fails | 0/1 ok; failures: FOR SYSTEM_TIME AS OF: ERROR InternalServerError code=500 message='failed to analyze: FOR SYSTEM_TIME AS OF is not supported [at 1:46]; message: failed to analyze: FOR SYSTEM_TIME AS OF is not supported [at 1:46], reason: jobInternalError\n\n … |
| geography functions | partial | 3/6 ok; failures: ST_ASTEXT on column: ERROR InternalServerError code=500 message='failed to scan rows: ST_AS_TEXT: expected GEOGRAPHY, got value.StringValue; message: failed to scan rows: ST_AS_TEXT: expected GEOGRAPHY, got value.StringValue, reason: jobInter … |
| string/array/math function spot-check | works | 16/16 ok |
| BigQuery ML (CREATE MODEL / ML.PREDICT) - expected unsupported | fails | 0/2 steps ok; failed: CREATE MODEL: InternalServerError code=500 message='failed to analyze: Statement not supported: CreateModelStatement [at 1:1]; message: failed to analyze: Statement not supported: CreateModelStatement [at 1:1], reason: jobInternalError' e … |

## Reset benchmark (`reset_bench.py`, same day)

Seeds: small = 100 customers + 300 orders; large = 5,000 + 20,000. Every reset was verified by re-counting rows.

| Strategy | Small seed (median) | Large seed (median) | Notes |
|---|---|---|---|
| Restart with `--data-from-yaml` | 0.155 s | 2.134 s | Cost grows with seed size (YAML parsing). |
| Drop and recreate the dataset through the API | 0.224 s | 1.94 s | RSS grew from 154 MB to 1,448 MB over 40 resets; reset time drifted from 0.165 s to 0.306 s. |
| **Golden `--database` SQLite copy + restart** | **0.126 s** | **0.142 s** | Golden DB 0.23 MB / 10.05 MB; restored state identical every time. |

- 4 parallel instances: ready in 0.19 s wall time, 641.7 MB idle RSS in total, fully isolated, ~20 ms per query under 4× parallel load.
- Long-lived degradation: `SELECT 1` latency 16 ms → 252 ms over 600 jobs (RSS 134 → 358 MB); create/drop iterations 1.31 s → 3.63 s over 150 rounds.
- YAML-seeded STRUCT columns: 10 of 10 restarts returned errors (`strconv.ParseInt`) instead of the seeded values.
