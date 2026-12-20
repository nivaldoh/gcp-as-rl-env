# Agent interface: action spaces and the docs to mirror

Give the agent the tools it would use on the real cloud. Then the same policy can run against the emulator during training and against the real cloud during evaluation.

## Official tool surfaces per cloud

| Cloud | CLIs and SDKs | Official MCP servers |
|---|---|---|
| GCP | `gcloud`, `bq`, client libraries | [Remote MCP servers](https://docs.cloud.google.com/mcp/supported-products) for 69 Google Cloud products (2026-12-19), including Cloud Run, Cloud Storage, Compute Engine, IAM, Pub/Sub, Spanner, Firestore, GKE, Logging, Monitoring, BigQuery, and a Google Cloud CLI server (Preview). Local, open-source [gcloud-mcp](https://github.com/googleapis/gcloud-mcp) (Apache-2.0): one `run_gcloud_command` tool behind a default deny list (ssh, interactive commands), plus observability, storage and Backup and DR servers; no evals. Firebase's local MCP server (`npx firebase-tools mcp`) covers Firestore, Auth, Storage, Functions and SQL Connect (Data Connect until 2026-04), and validates Security Rules; firebase-tools v16 replaced its canned prompts with Firebase agent skills |
| AWS (background) | `aws`, SDKs | The AWS-hosted AWS MCP Server ([agent toolkit](https://github.com/aws/agent-toolkit-for-aws); preview: API calls plus docs). The open-source, local [AWS API MCP Server](https://github.com/awslabs/mcp/tree/main/src/aws-api-mcp-server) exposes `call_aws` and `suggest_aws_commands`, and shows a deprecation notice as of 2026-12 |
| Azure, OCI (background) | `az`, `oci`, SDKs | [Azure MCP Server](https://github.com/microsoft/mcp) accepts only named clouds, not custom endpoints, so it can't target an emulator without DNS and TLS interception. Oracle's [OCI API MCP server](https://github.com/oracle/mcp) is a CLI passthrough (`run_oci_command`) whose endpoint, region and credentials are fixed in server config: commands can't pass `--endpoint`, `--profile` or `--auth`, and a shipped deny list refuses many mutating commands |

- **Hosted MCP servers always call the real cloud.** To use their tools in training, snapshot their schemas (`tools/list`) and re-implement them locally over the emulator, as the rest of this note does for BigQuery.
- **Local servers and CLIs can target an emulator directly** through endpoint overrides ([runtime-and-isolation.md](runtime-and-isolation.md#client-wiring-offline-fail-closed)). Pin endpoint, project and credentials in the tool server's configuration, as OCI's does, and reject agent-supplied overrides (`--project`, `--impersonate-service-account`, endpoint flags).
- Keep snapshots of the schemas we mirror in [`reference/`](reference/), and re-snapshot periodically to catch drift. So far only BigQuery's are captured.

## Action spaces for the whole API

GCP has thousands of REST methods. Five ways to expose them have been tried; none is proven best, so **make the interface a task variable** and measure it on the same tasks. The interface alone moved success 1.27–1.38× in [CloudFS](https://arxiv.org/abs/2612.23711), and a resolver-based design raised full success from 68% to 77% in the Oracle study below.

| Option | Precedent | Trade-off |
|---|---|---|
| CLI passthrough | `run_gcloud_command` (gcloud-mcp; Google's remote CLI server); aws-rl-env's single `aws` command | What engineers use, and the pretraining prior. Text output to parse; needs a deny list |
| One tool per REST method | [TheMCPCompany](https://arxiv.org/abs/2510.19286): ~17k Azure tools generated from OpenAPI specs | Faithful names and schemas, but the catalog exceeds any context and needs tool retrieval. Composite tasks collapsed (1 of 7) |
| Resolver trio | `find_operations` / `describe_operation` / `invoke_api` over ~8k SDK operations ([Oracle, 2612.15536](https://arxiv.org/abs/2612.15536)) | Small, stable tool list; buildable from GCP Discovery documents; validates arguments before calling. Cut tokens 54% and tool errors 52% |
| Code mode | [Cloudflare API MCP](https://github.com/cloudflare/mcp): search the spec, then execute code; ~2,600 endpoints in ~1.1k tokens (vs 1.17M for one tool each) | The agent scripts against client libraries; needs a sandboxed runtime wired to the emulator |
| Filesystem view | [CloudFS](https://arxiv.org/abs/2612.23711): cloud resources as files and directories | Best measured gains, on AWS; no code released |

For IaC tasks, `terraform providers schema -json` gives an offline schema-lookup tool.

Lint each tool profile before training. EvalBench's `mcp_readability` mode counts a tool list's tokens against a budget and has an LLM review it against a style guide ([EvalBench notes](evalbench.md#reusable-data-and-tools)).

## BigQuery: the worked example

Agent tool surfaces for BigQuery have converged on a small core. The sections below copy it exactly.

### Default action space: Google's BigQuery remote MCP server

- Endpoint: `https://bigquery.googleapis.com/mcp` ([reference](https://docs.cloud.google.com/bigquery/docs/reference/mcp), [usage and limits](https://docs.cloud.google.com/bigquery/docs/use-bigquery-mcp)).
- **GA since 2026-04-20.** Since 2026-03-17, enabling the BigQuery API also enables it.
- An unauthenticated JSON-RPC `tools/list` returns the exact tool schemas.

Snapshot from 2026-12-19, in [`reference/`](reference/):
- [`bigquery-mcp-tools-list.json`](reference/bigquery-mcp-tools-list.json): descriptions, input schemas, annotations, and the list tools' output schemas.
- [`bigquery-mcp-query-response.schema.json`](reference/bigquery-mcp-query-response.schema.json): the output schema the three query tools share.

Reuse the descriptions verbatim so prompts match production (but see the `AI.*`/`ML.*` note below). Re-snapshot with:

```bash
curl -s -X POST https://bigquery.googleapis.com/mcp -H 'content-type: application/json' \
  -H 'accept: application/json, text/event-stream' -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

| Tool (official name) | Args (`*` required) | Returns | REST method behind it | goccy backs it? | Facade work needed |
|---|---|---|---|---|---|
| `list_dataset_ids` | `projectId*`, `pageSize`, `pageToken` | `{datasets: [{id, friendlyName, location, type}], nextPageToken}` | `datasets.list` | yes | trim to this shape; pagination |
| `get_dataset_info` | `projectId*`, `datasetId*` | REST `Dataset` | `datasets.get` | yes | access list (no IAM in goccy) |
| `list_table_ids` | `projectId*`, `datasetId*`, `pageSize`, `pageToken` | `{tables: [{id, type}], nextPageToken}` | `tables.list` | yes | trim; pagination |
| `get_table_info` | `projectId*`, `datasetId*`, `tableId*` | REST `Table` | `tables.get` | yes | `numBytes`, partition metadata |
| `execute_sql_readonly` | `projectId*`, `query*`, `dryRun`, `labels`, `jobTimeoutMs`, `timeoutMs` | **MCP QueryResponse** | `jobs.query` | partly | statement classifier (goccy reports every job as `SELECT`) |
| `execute_sql` | same | **MCP QueryResponse** | `jobs.query` | DDL/DML partly (some ALTER/OPTIONS/RENAME are silent no-ops, `CREATE OR REPLACE` breaks tables, no DML row counts; see [bigquery.md](bigquery.md#partial-or-silently-wrong)); DCL, BQML, time travel, snapshots no | error mapping, `statementType` and `numDmlAffectedRows` recompute, DDL fences, bytes/cost model, `maximumBytesBilled`, row caps |
| `get_query_results` | `projectId*`, `jobId*`, `location*`, `startIndex`, `pageToken`, `maxResults`, `timeoutMs` | **MCP QueryResponse** | `jobs.getQueryResults` | yes | page caps |
| `get_job` | `projectId*`, `jobId*`, `location*` | REST `Job` | `jobs.get` | yes (synthetic stats) | realistic statistics |
| `cancel_job` | `projectId*`, `jobId*`, `location*` | REST `JobCancelResponse` | `jobs.cancel` | yes (jobs are already DONE) | async job simulation |

**The query tools do not return REST's `QueryResponse`.** The MCP shape has 13 flat fields:
- `errors`, `jobComplete`, `jobId` (a flat string, not `jobReference`), `location`;
- `numDmlAffectedRows`, `pageToken`, `queryId`;
- `rows` as **JSON objects keyed by column name** (REST uses `{f: [{v: …}]}`);
- `schema`, `totalBytesBilled`, `totalBytesProcessed`, `totalRows`, `totalSlotMs`.

REST fields such as `cacheHit`, `statementType` and `dmlStats` are absent. The list tools are trimmed too. The facade has to translate goccy's REST output into these shapes.

Behavior worth emulating, from the tool descriptions and docs:

- **Synchronous wait:** `timeoutMs` defaults to 20 s.
  - A fast query returns `jobComplete: true` with rows, and may omit `jobId` (no persistent job).
  - A slow query returns `jobComplete: false` plus `jobId` and `location`; the agent then polls `get_query_results` or calls `cancel_job`.
- **Argument types:** `jobTimeoutMs` and `startIndex` are int64 strings, while `timeoutMs` and `maxResults` are integers. `pageSize` defaults to 5,000.
- **Result limits:** at most 3,000 rows per response, with `totalRows` and a `pageToken`. Query processing is capped at 3 minutes.
- **Job labels:** jobs carry the label `goog-mcp-server: true`.
- **Annotations:** `execute_sql` and `cancel_job` have `destructiveHint: true`.
- **No create or grant tools:** all DDL, DML and DCL goes through `execute_sql`.
- **Descriptions push in-warehouse `AI.*` / `ML.*` functions,** which no emulator supports. Trim those sentences in the emulator profile, or fence the functions with a clear `notImplemented`.

### Alternate tool profiles (same backend)

Randomizing the profile per episode helps transfer.

- [MCP Toolbox for Databases](https://github.com/googleapis/mcp-toolbox) (renamed from `genai-toolbox`):
  - Tools ([prebuilt config](https://github.com/googleapis/mcp-toolbox/blob/main/internal/prebuiltconfigs/tools/bigquery.yaml)): snake_case `execute_sql{sql, dry_run}`, `list_dataset_ids`, `list_table_ids`, `get_dataset_info`, `get_table_info` and `search_catalog`.
  - Guardrails, which should be task configuration: `writeMode` (blocked / protected / allowed), `allowedDatasets`, `maximumBytesBilled`, and a 50-row result cap.
  - It can target the emulator through the `apiEndpoint` option. Credentials need care; see [runtime-and-isolation.md](runtime-and-isolation.md#client-wiring-offline-fail-closed).
- [ADK `BigQueryToolset`](https://github.com/google/adk-python/tree/main/src/google/adk/integrations/bigquery) (`google.adk.integrations.bigquery`):
  - Uses `project_id`/`dataset_id`/`table_id` and adds `get_job_info`.
  - Its config defaults to `write_mode=BLOCKED` and 50 result rows.
  - It builds on `google-cloud-bigquery`, so `BIGQUERY_EMULATOR_HOST` redirects it, but it still needs (fake) credentials.
- Defer the AI and conversational tools (`forecast`, `analyze_contribution`, `detect_anomalies`, `ask_data_insights`): no emulator can back them.
- Google also runs BigQuery Data Transfer Service and Migration Service MCP servers (both GA). They are later slices.

### Raw channels (optional)

- **CLI:** `run_bq_command{project, command, inputFiles}`, following Google's [Cloud CLI remote MCP](https://docs.cloud.google.com/sdk/reference/mcp/tools_list/run_bq_command) (Preview).
  - It returns `{response: {stdout, stderr, exitCode}, outputFiles}`; `exitCode` is a string.
  - Back it with the real `bq` CLI: `bq --api=http://<proxy> --project_id=P --oauth_access_token=placeholder …` (why: [runtime-and-isolation.md](runtime-and-isolation.md#client-wiring-offline-fail-closed)).
  - Deny `bq init/shell/pyshell`.
  - goccy cannot back `bq cp`, `bq partition` or the IAM-policy commands.
- **REST:** a generic `bigquery_rest{httpMethod, path, body}` tool, validated against the discovery document.
- **Code:** a Python sandbox with `google-cloud-bigquery` wired to the proxy and fake credentials.
- **Discovery:**
  - a `search_catalog` / `search_entries` tool over a local metadata index ([Knowledge Catalog MCP](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp): `search_entries`, `lookup_entry`, `lookup_context`; Dataplex Universal Catalog was renamed Knowledge Catalog on 2026-04-10, and a separate Data Lineage MCP server exposes `search_lineage`);
  - optionally, docs search over a frozen snapshot of the BigQuery docs ([Developer Knowledge MCP](https://developers.google.com/knowledge/mcp) schema). Append `.md.txt` to any docs URL to get Markdown.

### Facade responsibilities (between tools and emulator)

The facade is the MCP-facing side of the [fidelity proxy](bigquery.md#fidelity-proxy), which owns error mapping (to BigQuery's [error reasons](https://docs.cloud.google.com/bigquery/docs/errors)), the cost model, the call journal and IAM. On top of that, the MCP tools need (per-tool details in the table's last column):

- **Translate shapes:**
  - REST → MCP QueryResponse (rows as objects, flat `jobId`);
  - trimmed list items;
  - camelCase args and string-typed int64s.
- **Classify statements,** so `execute_sql_readonly` and write modes can be enforced.
- **Handle pagination and async jobs.**
- **Surface the proxy's IAM denials** as `403 accessDenied` with the permission name.

### Official docs to mirror (BigQuery)

| Topic | Link |
|---|---|
| REST API v2 + discovery doc (note the `$`) | [reference](https://docs.cloud.google.com/bigquery/docs/reference/rest) · [discovery](https://bigquery.googleapis.com/$discovery/rest?version=v2) |
| Error reasons and HTTP codes | [errors](https://docs.cloud.google.com/bigquery/docs/errors) |
| Jobs, dry runs, caching, priority | [running queries](https://docs.cloud.google.com/bigquery/docs/running-queries) |
| Cost model inputs | [pricing](https://cloud.google.com/bigquery/pricing) · [estimate costs](https://docs.cloud.google.com/bigquery/docs/estimate-costs) · [data type sizes](https://cloud.google.com/bigquery/docs/reference/standard-sql/data-types) |
| Quotas and limits | [quotas](https://docs.cloud.google.com/bigquery/quotas) |
| IAM | [roles and permissions](https://docs.cloud.google.com/iam/docs/roles-permissions/bigquery) |
| GoogleSQL (the real action language) | [query syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/query-syntax) · [DDL](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/data-definition-language) · [DML](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/dml-syntax) · [scripting](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/procedural-language) |
| Metadata and audit trails | [INFORMATION_SCHEMA](https://docs.cloud.google.com/bigquery/docs/information-schema-intro) · [audit logs](https://docs.cloud.google.com/bigquery/docs/reference/auditlogs) |
| CLI | [bq reference](https://docs.cloud.google.com/bigquery/docs/reference/bq-cli-reference) |
| Python client | [google-cloud-bigquery](https://docs.cloud.google.com/python/docs/reference/bigquery/latest) |
| Storage Read/Write API | [storage API](https://docs.cloud.google.com/bigquery/docs/reference/storage) |
| Seed data | [public datasets](https://docs.cloud.google.com/bigquery/public-data) |
| Other GCP MCP servers (next slices: Storage, IAM, Logging, …) | [supported products](https://docs.cloud.google.com/mcp/supported-products) |

Housekeeping, as of 2026-12:
- Google Cloud docs moved to `docs.cloud.google.com`. Their text is CC BY 4.0 and their code samples Apache-2.0, so mirrored snippets need attribution.
- `python-bigquery` now lives in the `google-cloud-python` monorepo.
- `python-bigquery-dataframes` is now [google/bigframes](https://github.com/google/bigframes).
- The Gemini CLI BigQuery extensions moved to `GoogleCloudPlatform/*-plugin` repos.
