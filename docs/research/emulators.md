# Cloud emulators: the backends

*Checked 2026-12-19.* An emulator re-implements a cloud's APIs locally. It accepts the same requests, returns the same response shapes and keeps its own state, but is not the provider's production service, though some reuse parts of it (goccy runs Google's GoogleSQL analyzer). How faithful it is therefore varies by service, and has to be measured.

This note compares the GCP emulators we can build on, and keeps other clouds' emulators as background. The BigQuery deep dive (goccy and its alternatives, with hands-on results) is in [bigquery.md](bigquery.md).

## TL;DR

- **[floci-gcp](https://github.com/floci-io/floci-gcp) is the only multi-service GCP emulator:**
  - 27 services, many of them wired together; MIT; very active;
  - its fidelity against real GCP is unmeasured, so we have to measure it ourselves;
  - it ships only as a Docker image.
- **Google's own emulators are built by the service teams but isolated, with documented gaps:** separate single-service programs (Pub/Sub, Spanner, Bigtable, Firestore incl. Datastore mode), with no links between them and no IAM.
  - Use them for single-service tasks, and as reference behavior to check floci-gcp's versions of the same services.
  - Google's Firebase Emulator Suite does link its services, but it targets app backends.
- **Specialists fill gaps per service:** goccy for BigQuery (tested hands-on), fake-gcs-server for Cloud Storage, a fake metadata server for credentials, and Google's local runtimes (Functions Framework, Beam Prism, Composer images) to execute what floci-gcp only stores.
- **Recommended combination:**
  - floci-gcp as the multi-service base;
  - goccy for BigQuery SQL;
  - Google's emulators as fidelity references and for single-service tasks;
  - our proxy for error shapes, unsupported features and IAM gaps.
- **Config Connector's (KCC) ~1,900 golden HTTP logs, mostly recorded from real GCP, are a free offline fidelity corpus** ([below](#mocks-tooling-and-watch-list)): the first pass of a fidelity suite, before any billed project.
- **Other clouds are background only** ([below](#other-clouds-background)). The official AWS Emulator shows what measured fidelity looks like, and we copy that test design for GCP.

## GCP backends compared

| | floci-gcp | Google's gcloud emulators | Firebase Emulator Suite | goccy (BigQuery) |
|---|---|---|---|---|
| **Maker, license** | Floci project (independent); MIT | Google; free | Google; free | Independent; MIT |
| **Services** | 27, incl. Cloud Storage, Pub/Sub, Firestore, Datastore, Secret Manager, KMS, IAM, Logging, Monitoring, Cloud Run, Cloud Functions, Eventarc, Tasks, Scheduler, Cloud SQL, GKE, Compute Engine, BigQuery | [`gcloud emulators`](https://docs.cloud.google.com/sdk/gcloud/reference/emulators) (GA): Firestore, including Datastore mode, and Spanner. `gcloud beta emulators`: Pub/Sub, Bigtable, and the legacy Datastore emulator (eventually consistent, no `IN`/`!=`; use Firestore in Datastore mode instead) | [Firestore, Realtime Database, Cloud Storage for Firebase, Auth, Hosting, Functions, Pub/Sub, Extensions](https://firebase.google.com/docs/emulator-suite), plus Eventarc, App Hosting and Data Connect | BigQuery (REST, Storage Read/Write) |
| **Services trigger each other** | Partly: Cloud Storage notifications publish to Pub/Sub, Pub/Sub pushes to HTTP, Eventarc delivers to Cloud Run or HTTP, Scheduler jobs fire. Cloud Functions and Cloud Tasks store their configuration but never execute | No | Yes, e.g. a Firestore write triggers a function | Not applicable (BigQuery reads `gs://` through `STORAGE_EMULATOR_HOST`) |
| **Fidelity evidence** | None against real GCP. Its [compatibility tests](https://github.com/floci-io/floci-gcp/tree/main/compatibility-tests) check that SDKs, gcloud and Terraform work with it. The Terraform and OpenTofu suites apply, update, re-plan (expecting no changes) and destroy 30 resource types. Firestore and Datastore are gRPC-only, so Terraform can't manage them | Built by the service teams; no published scores. **Documented gaps to fence:** Pub/Sub (no topic or snapshot updates, retention and expiration ignored, BigQuery subscriptions deliver nothing); Spanner (one read-write transaction at a time, accepts some GoogleSQL production rejects, different error text); Firestore (no composite-index checks, simplified locking, not all limits) | No published scores | Our probe: 13 of 52 features fully work, with silent wrong answers in places ([bigquery.md](bigquery.md#goccy-v081-hands-on-results)) |
| **IAM** | Opt-in `enforce` mode for a subset: Resource Manager, IAM, Pub/Sub, Secret Manager, Cloud Run, Scheduler, Logging sinks, Firebase Auth, most of Cloud Storage. Signed-JWT, token, impersonation and Workload Identity Federation flows are evaluated. **Gaps** ([docs](https://github.com/floci-io/floci-gcp/blob/main/docs/iam-enforcement.md), 2026-12-19): no `iam.serviceAccounts.actAs` check; delegated impersonation chains are rejected; no folders, deny policies or org-level IAM policy methods; Cloud Functions, Cloud Run jobs and BigQuery are not enforced; the predefined-role catalog is finite | None | Security Rules, not IAM | None |
| **Reset and state** | `POST /_floci/state/reset`; in-memory, persistent, hybrid or WAL storage; isolation per project | Firestore: a REST `DELETE …/documents` clears data; legacy Datastore: `POST /reset`; Spanner, Pub/Sub, Bigtable: restart | Restart; its test SDK can clear the database between tests | Golden SQLite copy per episode, ~0.13 s (measured) |
| **How it runs** | Docker image; all APIs on one port (4588). Cloud Run, Cloud SQL, Kafka, GKE and its BigQuery engine start extra containers, unless per-service `FLOCI_GCP_SERVICES_*_MOCK` flags keep them metadata-only (no Docker) | One process per service, started by `gcloud` | Started together by the Firebase CLI | Static Linux binary |
| **Pace** | Created 2026-05; v0.16.0 on 2026-12-16 | Stable | Stable | Upstream dormant since 2026-06; active forks |

**Links only work inside one emulator.** If a task's pipeline spans services (Cloud Storage → Pub/Sub → Cloud Run), serve all of them from floci-gcp. Use Google's emulators to check floci-gcp's behavior on the same services, not as replacements inside a pipeline. BigQuery is the exception: goccy reaches Cloud Storage through a standard API, so it could read load files from floci-gcp (untested).

## What each makes possible

| Backend | Good RL task families | Avoid |
|---|---|---|
| floci-gcp | Multi-service operations: event-driven pipelines (Cloud Storage → Pub/Sub → Cloud Run), Secret Manager and KMS, Scheduler, permission tasks on the services its enforce mode covers | Relying on it to run Cloud Functions or Cloud Tasks: it stores them without executing, so point push or HTTP targets at the specialists below. BigQuery SQL (use goccy) |
| Google's gcloud emulators | Single-service data tasks: Spanner schemas and queries, Pub/Sub subscriber behavior, Firestore or Datastore data modeling | Cross-service tasks, permission tasks, the documented gaps above |
| Firebase Emulator Suite | App-backend tasks: Firestore data plus triggered functions, Security Rules (graded with `@firebase/rules-unit-testing`) | Infrastructure operations |
| goccy | BigQuery analytics and data engineering ([tasks-and-rewards.md](tasks-and-rewards.md#datasql-task-taxonomy-bigquery)) | Features listed as [partial, silently wrong or unusable](bigquery.md#partial-or-silently-wrong) |

## Single-service specialists (GCP)

| Emulator | Covers | Notes |
|---|---|---|
| [goccy/bigquery-emulator](https://github.com/goccy/bigquery-emulator) | BigQuery | Runs Google's GoogleSQL analyzer; usable with guardrails ([bigquery.md](bigquery.md)) |
| [fsouza/fake-gcs-server](https://github.com/fsouza/fake-gcs-server) | Cloud Storage | Needed for BigQuery loads and extracts from `gs://` when floci-gcp isn't in use. Run it with `-external-url`/`-public-host` matching the published port (vfs-bench's [compose](https://github.com/agentvfs/vfs-bench/blob/main/vfs-bench-1/docker/compose.yml) is a working example) |
| [googleapis/storage-testbench](https://github.com/googleapis/storage-testbench) | Cloud Storage (Google's test bench) | Fault injection (Retry Test API) |
| [Spanner emulator](https://github.com/GoogleCloudPlatform/cloud-spanner-emulator) | Spanner | Google's; open source |
| [aertje/cloud-tasks-emulator](https://github.com/aertje/cloud-tasks-emulator) | Cloud Tasks | v2 matches production validation and errors. It dispatches tasks, which floci-gcp doesn't |
| [blackwell-systems](https://github.com/blackwell-systems/gcp-iam-emulator) IAM, Secret Manager and KMS emulators | IAM policy engine (CEL subset), Secret Manager, KMS | Small; a reference design for a proxy-side IAM evaluator ([BigQuery example](bigquery.md#fidelity-proxy)) |
| [salrashid123/gce_metadata_server](https://github.com/salrashid123/gce_metadata_server) | Metadata server, ADC tokens | Lets unmodified clients authenticate as the episode's principal |
| [Functions Framework](https://github.com/GoogleCloudPlatform/functions-framework-python) (Python, Node, Go) | Runs Cloud Functions / Cloud Run functions code locally (HTTP, CloudEvents) | Google's; Apache-2.0. Use it as the Pub/Sub-push or Eventarc target behind floci-gcp, so function tasks execute |
| [Beam Prism runner](https://beam.apache.org/documentation/runners/prism/) | Runs Beam (Dataflow) pipelines locally, streaming-first | Default for Go, built into Python. The Dataflow job API itself stays mocked |
| [composer-local-dev](https://github.com/GoogleCloudPlatform/composer-local-dev) | Real Cloud Composer 2/3 (Airflow) images, run locally | Google's; Apache-2.0; needs Docker or Podman |
| [gcw-emulator](https://github.com/lemonberrylabs/gcw-emulator) | Cloud Workflows and Executions APIs | Small (Apache-2.0); fidelity unverified. Workflows has no other emulator |
| [Spanner Omni](https://docs.cloud.google.com/spanner-omni/editions-overview), [AlloyDB Omni](https://hub.docker.com/r/google/alloydbomni) | Google's production database engines, runnable locally | Closer to production than the Spanner emulator, but the free editions are for non-commercial, non-production use: fidelity references only, after legal review |

## Other clouds (background)

Other clouds (AWS, Azure, OCI, Alibaba) are not targets for now. They are tracked for two reasons: their emulators have designs worth copying, and the backend adapter should leave room to add them later.

| Emulator | Key facts |
|---|---|
| [AWS Emulator](https://github.com/aws/aws-emulator) | Amazon's official emulator (CC0, free). 380 services; native Linux package. Publishes per-service [fidelity scores](https://github.com/aws/aws-emulator/releases) from 69,723 public tests against real AWS: 78% pass overall, DynamoDB 93%, SQS 88%, Lambda 82%, S3 81%, EC2 62%, CloudFormation 35% (release v1.0.1332). IAM is not faithful. In memory only |
| [LocalStack](https://www.localstack.cloud/) | Mature, services trigger each other. Commercial since 2026-03-23: the free plan is non-commercial, and automated use goes through sales ([plans](https://docs.localstack.cloud/aws/licensing/)). IAM enforcement and snapshots on paid plans |
| [floci](https://github.com/floci-io/floci) | floci-gcp's AWS sibling. MIT, about 100 services, ~33k★. Same `/_floci` harness API as floci-gcp |
| [MiniStack](https://github.com/ministackorg/ministack) | MIT, 60+ services, multi-account and multi-region |
| [moto](https://github.com/getmoto/moto) | Python mocks of AWS APIs with a server mode (Apache-2.0) |

| Azure, OCI, Alibaba (checked 2026-12-19) | Key facts |
|---|---|
| [floci-az](https://github.com/floci-io/floci-az) | Floci's Azure sibling (MIT, ~1k★). A single parity switch, `FLOCI_AZ_PARITY=compat\|azure\|strict`; strict returns real "not found" errors for unknown subscriptions and resource groups and checks storage keys and SAS. RBAC is stored, not enforced |
| [LocalStack for Azure](https://docs.localstack.cloud/azure/) | Free public preview (GA expected early 2027), auth token required. RBAC is off by default; `LS_AZURE_ENFORCE_RBAC` enforces it on ARM and several data planes. No snapshots in the preview |
| [Topaz](https://github.com/TheCloudTheory/Topaz), [miniblue](https://github.com/moabukar/miniblue) | Small independent multi-service emulators (24 and 28 services). Topaz claims enforced RBAC |
| Microsoft single-service emulators | Azurite (Storage; strict API checks by default; its OAuth mode skips signature and permission checks), Cosmos DB, Service Bus, Event Hubs, App Configuration, Kusto. [Lowkey Vault](https://github.com/nagyesta/lowkey-vault) (Key Vault) can shift time to age secrets and certificates. **The Kusto emulator's license forbids benchmark tests:** read every vendor emulator's terms |
| [floci-oci](https://github.com/floci-io/floci-oci) | Floci's OCI sibling (MIT). Request signatures are parsed but never verified; IAM policies are stored verbatim |
| [MaxCompute emulator](https://github.com/dingxin-tech/maxcompute-emulator) | Alibaba's warehouse on Go + DuckDB (Apache-2.0), the closest analogue to floci-gcp's DuckDB-backed BigQuery. Its capture proxy logs request metadata only, not bodies |

What to borrow now:
- **The AWS Emulator's fidelity design**, for our GCP differential suite ([fidelity docs](https://docs.aws.amazon.com/emulator/latest/userguide/fidelity.html), [test suite](https://github.com/aws/aws-emulator-evaluation-suite)):
  - short SDK workflows that assert results, resulting state and exact errors, recorded against the real cloud;
  - published per-service scores, failing tests included;
  - a manifest that maps operations to tests, which doubles as a task admission filter.
- **floci's shared harness API.** floci, floci-gcp, floci-az and floci-oci expose the same `/_floci` health and reset endpoints, so another cloud's backend would slot into the same pool adapter.
- **floci-az's one parity switch.** floci-gcp has only piecemeal strict flags ([below](#backend-specifics-for-rl-use)); a single compat → strict knob is worth requesting upstream.

## Mocks, tooling and watch list

- [Config Connector (KCC) `mockgcp`](https://github.com/GoogleCloudPlatform/k8s-config-connector/tree/master/mockgcp): Google-maintained Go mocks of 147 GCP services' control planes (create, read, update, delete; nothing executes). Apache-2.0. Comes with tooling that records real GCP traffic and compares it against the mocks.
  - **A ready offline fidelity corpus:** about 1,900 checked-in golden `_http.log` traces (full CRUD sequences with exact URLs, bodies, status codes, error payloads and long-running-operation shapes), plus 120 `gcloud` scenarios. Replay them against any backend and diff. Most were recorded against real GCP; some, for hard-to-run resources, against the mocks.
- [stackshy/cloudemu](https://github.com/stackshy/cloudemu): shallow control plane for GCP, AWS, Azure and OCI. Copy its state API design: seed, snapshot, rewind, fork, record/replay.
- [floci-ui](https://github.com/floci-io/floci-ui): an MCP server and UI for floci emulators.
- [Vera](https://github.com/project-vera/vera): emulators synthesized from documentation by [CloudEmu](https://arxiv.org/abs/2608.23842), with the real cloud as the test oracle. Covers AWS EC2 and **Google Compute Engine** (91 resource types; `gcloud` via endpoint override, Terraform test configs).
  - Measured against real GCP on 45 Terraform cases: error class 0.956, response fields 0.857, resulting state 0.734.
  - No license (read only), no IAM. Latency, rate limits, failures and concurrency are not modeled.
  - A possible second Compute backend, or a differential oracle against floci-gcp.
- **Solo multi-service GCP emulators** (kiri-gcp, groundfog, cloudbox): no traction yet; watch only.
- **LocalStack for GCP:** private preview behind a waitlist (2026-12-19). Cloud Storage, IAM and KMS come first, and BigQuery is in no announced phase. Proprietary.
- **Long-tail APIs** with no emulator:
  - record real traces with [httpreplay/rpcreplay](https://github.com/googleapis/google-cloud-go/tree/main/httpreplay) or KCC's tooling, and replay them as stubs;
  - validate request shapes against Discovery documents and [googleapis protos](https://github.com/googleapis/googleapis);
  - mine [gcpdiag](https://github.com/GoogleCloudPlatform/gcpdiag) rules for realistic misconfiguration tasks;
  - or synthesize mocks from specs and docs: [MockMaster](https://arxiv.org/abs/2611.38887) builds REST services from an API spec for under $0.20 each (code in BosqueCore, MIT); [MetaEnv](https://arxiv.org/abs/2612.17495) built 779 environments from public API specs (no code). They are cheap but unmeasured, so admit tasks on them only after differential checks. LLM world models are looser still ([design-checklist.md](design-checklist.md#fidelity-sim-to-real) item 14).

## Checklist for a new emulator

Score any new candidate on these points before building tasks on it:
1. **Coverage:** the services and operations our task families use.
2. **Links:** whether the cross-service triggers those tasks rely on actually fire.
3. **Fidelity evidence:** published tests against the real cloud, or our own differential run.
4. **Errors:** the same status, error code and message as the real cloud.
5. **IAM:** whether it is enforced, and how faithfully. Without it, no permission tasks.
6. **Reset:** cost and completeness per episode (restart, snapshot, reset endpoint).
7. **Isolation:** admin endpoints the agent must not reach; separation per project.
8. **Footprint:** startup time, idle memory, and whether it needs Docker.
9. **License:** whether automated, commercial training use is allowed.
10. **Maintenance:** who owns it, and how fast it moves.

## Backend specifics for RL use

General rules (isolation, no egress, parity tests, fidelity proxy, fresh state): [design-checklist.md](design-checklist.md) items 7, 8, 11, 12 and 16. What they mean for these backends:
- **Reset:** restart, restore a golden copy, or call a reset endpoint (floci-gcp: `POST /_floci/state/reset`), but only once a test shows it clears everything. Measure reset cost. Pooled instances are fine, but recycle them: long-lived goccy processes leaked memory and slowed down ([bigquery.md](bigquery.md#long-lived-processes-degrade)).
- **Strictness:** floci-gcp's defaults are lenient. Turn on `FLOCI_GCP_PROJECTS_STRICT` (unknown project → 403) and `FLOCI_GCP_LOCATIONS_STRICT` (unknown location rejected); both match real GCP.
- **Differential suite:** replay KCC's golden logs first ([above](#mocks-tooling-and-watch-list)), then run against a cost-capped real GCP project, in the AWS Emulator's style ([design](#other-clouds-background)).
- **Proxy duties beyond checklist item 12:** fence unsupported features with an explicit "not implemented" error, and journal every call for graders ([BigQuery example](bigquery.md#fidelity-proxy)).
