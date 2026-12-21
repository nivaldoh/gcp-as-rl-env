# Cloud emulators: the backends

*Checked 2026-12-20; hosting beyond data engineering added 2026-12-21.* An emulator re-implements a cloud's APIs locally. It accepts the same requests, returns the same response shapes and keeps its own state. It is not the provider's production service, though some reuse parts of it (goccy and Google's Spanner emulator run Google's GoogleSQL analyzer), so how faithful it is varies by service and has to be measured.

This note is the overview: who makes what, which backends we pick, how they connect, and the risks they share. Per-emulator detail is in [emulator-catalog.md](emulator-catalog.md), the inventory in [reference/gcp-emulators.csv](reference/gcp-emulators.csv), and the BigQuery deep dive (with hands-on results) in [bigquery.md](bigquery.md). Other clouds' emulators are kept as background.

## TL;DR

- **Google makes emulators for five services:** Pub/Sub, Bigtable, Datastore (legacy), Firestore and Spanner (`gcloud emulators`), plus the Firebase Emulator Suite for app backends and local *runtimes* (Functions Framework, Composer images, the Dataform CLI; Beam's runners are Apache projects). Nothing for BigQuery, Cloud Storage or IAM. Google-owned repos also hold unsupported test tools: storage-testbench, Config Connector (KCC) `mockgcp`, the client libraries' in-process fakes.
- **[floci-gcp](https://github.com/floci-io/floci-gcp) is the most-adopted multi-service emulator** (27 services, MIT, ~528k image pulls), not the only one: CloudBurrow, groundfog, JaisCloud and others are newer, mostly one-person projects. None publishes a fidelity score against real GCP (evanmarshall/gcp-local at least replays 83 recorded real-GCP scenarios in CI), so we measure it ourselves.
- **Few emulators authenticate callers (Noctaxris-GCP, CloudBurrow and evanmarshall/gcp-local do), and none evaluates GCP IAM faithfully.** The enforce modes of floci-gcp, groundfog and CloudBurrow all let credential-less callers through (floci-gcp skips them; the others treat them as owner). Permission tasks need our proxy.
- **Wiring is the biggest practical risk.** Several clients and emulators silently reach real Google when a variable is missing or unsupported (`SECRET_MANAGER_EMULATOR_HOST` is read by no Google library; Java ignores `PUBSUB_EMULATOR_HOST` and `STORAGE_EMULATOR_HOST`; fake-gcs-server publishes to real Pub/Sub). Wire everything fail-closed and test egress ([runtime-and-isolation.md](runtime-and-isolation.md#client-wiring-offline-fail-closed)).
- **Platform floor rose:** the Firestore and Datastore emulators need Java 25 (gcloud 592.0.0), and so do Firebase CLI v16's Firestore, Realtime Database and Storage-rules emulators; Pub/Sub needs Java 11. Spanner and Bigtable are native binaries.
- **Licenses need reading:** the Pub/Sub, Firestore and Datastore JARs are closed source with no published license file; Spanner Omni, AlloyDB Omni and LocalCloud forbid publishing benchmark results without consent, and LocalStack's terms forbid benchmarking at all.
- **Recommended combination:**
  - floci-gcp as the multi-service base;
  - goccy for BigQuery SQL;
  - Google's emulators for single-service tasks and as reference behavior for floci-gcp's versions of the same services;
  - specialists that execute what floci-gcp doesn't: Functions Framework, the Cloud Tasks emulator, Beam runners;
  - our proxy for error shapes, unsupported features, IAM and admin-route blocking.
- **Config Connector's golden HTTP logs, mostly recorded from real GCP, are a free offline fidelity corpus** ([below](#mocks-tooling-and-watch-list)): the first pass of a fidelity suite, before any billed project.
- **Beyond data engineering, real engines carry the data plane** (Postgres, Valkey, Google's database emulators, Prometheus). The gaps are managed AI, ANN search, Kubernetes nodes and GPUs, plus four blockers to running a task the same in both modes ([below](#hosting-beyond-data-engineering)).
- **Other clouds are background only** ([below](#other-clouds-background)). The official AWS Emulator shows what measured fidelity looks like, and we copy that test design.

## Coverage by service

Who can serve each GCP service locally. **Google** means a documented Google product; **Google org** means a Google-owned repo that is not a supported product. Details and links: [emulator-catalog.md](emulator-catalog.md).

| Service | Google | Google org | Third party | Our pick |
|---|---|---|---|---|
| BigQuery | — (the GoogleSQL analyzer only) | — | goccy and its forks, zigquery, floci-gcp, CloudBurrow | goccy behind the proxy ([bigquery.md](bigquery.md)) |
| Cloud Storage | Firebase Storage emulator (partial JSON API) | storage-testbench | fake-gcs-server, floci-gcp | floci-gcp in multi-service slices; fake-gcs-server beside goccy; testbench for fault injection |
| Pub/Sub | gcloud emulator (Java) | pstest (Go, in-process) | floci-gcp, Firenook | floci-gcp when linked to other services; Google's otherwise |
| Firestore, Datastore | gcloud emulator (Java 25), also in Firebase | — | floci-gcp, Firenook, guibeira (Datastore) | Google's (Datastore mode replaces the legacy emulator) |
| Spanner | Spanner emulator (C++); Spanner Omni (restrictive terms) | — | spanbolt, handy-spanner | Google's; watch spanbolt |
| Bigtable | cbtemulator (Go) | — | little_bigtable, Fullstory, floci-gcp (unreleased) | cbtemulator behind an RPC allowlist |
| Cloud SQL, AlloyDB, Memorystore | AlloyDB Omni (restrictive terms) | — | Stock PostgreSQL, MySQL, Valkey; floci-gcp for the admin API; CloudBurrow and groundfog for the connector handshake | Stock engines plus the proxy |
| Cloud Run, Cloud Run functions | Functions Framework (runtime only) | — | floci-gcp (v2 API; Cloud Run with Docker; functions stored only); CloudBurrow (the v1 API `gcloud run deploy` uses) | floci-gcp plus Functions Framework targets |
| Cloud Tasks | Firebase (task queues) | — | aertje/cloud-tasks-emulator, mwpryer and ken109 emulators, floci-gcp (stores only) | mwpryer (MIT; gRPC, REST and gcloud; [README Q7](../../README.md#key-decisions-answer-before-m0)); aertje where clients use gRPC only |
| Cloud Scheduler | — | — | floci-gcp | floci-gcp, with manual `RunJob` |
| Eventarc | Firebase (custom events only) | — | floci-gcp | floci-gcp |
| Workflows | — | — | gcw-emulator, CloudBurrow | Evaluate both |
| IAM | — | — | floci-gcp (no `actAs`), groundfog, CloudBurrow (`actAs`, deny, boundaries, org policies), Noctaxris (wrongly grants `actAs` through Token Creator) | Our proxy, seeded from iam-dataset; CloudBurrow as a differential oracle |
| Secret Manager, KMS | — | — | floci-gcp, Blackwell | floci-gcp |
| Logging, Monitoring | — | — | floci-gcp (subset) | floci-gcp; journal in the proxy |
| Dataflow, Dataproc, Composer, Dataform | composer-local-dev, Dataform CLI (runtimes; no control-plane APIs) | Spark connectors | Beam runners (ASF); CloudBurrow (executes, unmeasured) | Runtimes for execution tasks; KCC mocks for the job APIs, or fence them |
| GKE, Compute Engine | — | — | kind/k3s (privileged), kwok (unprivileged); floci-gcp; Vera (Compute) | kwok for API and scheduling; kind only where privileged containers run ([Kubernetes](emulator-catalog.md#kubernetes)); control planes stored |
| Metadata server, ADC | — | LUCI gcemeta | gce_metadata_server | gce_metadata_server (static mode) |
| Vertex AI, Gemini | — | genai replay client; KCC `mockaiplatform` | aimock; LiteLLM in front of llama.cpp | aimock fixtures; a local model only behind fixture or invariant graders ([AI services](emulator-catalog.md#ai-services)) |
| Everything else | — | `mockgcp` (~150 control-plane CRUD mocks) | — | Record and replay, or fence ([no local option](emulator-catalog.md#no-local-option)) |

## GCP backends compared

| | floci-gcp | Google's gcloud emulators | Firebase Emulator Suite | goccy (BigQuery) |
|---|---|---|---|---|
| **Maker, license** | Floci project (independent: one lead maintainer, 47 contributors); MIT | Google's service teams. Spanner and Bigtable are Apache-2.0 open source; the Pub/Sub, Firestore and Datastore JARs are closed source with no published license file | Google (Firebase). The CLI is MIT; the Firestore, Realtime Database, Storage-rules and Pub/Sub JARs are closed source | Independent (one maintainer); MIT |
| **Services** | 27, incl. Cloud Storage, Pub/Sub, Firestore, Datastore, Secret Manager, KMS, IAM, Logging, Monitoring, Cloud Run, Cloud Functions, Eventarc, Tasks, Scheduler, Cloud SQL, GKE, Compute Engine, BigQuery | [`gcloud emulators`](https://docs.cloud.google.com/sdk/gcloud/reference/emulators) (GA): Firestore, including Datastore mode, and Spanner. `gcloud beta emulators`: Pub/Sub, Bigtable, and the legacy Datastore emulator (frozen since 2023; use Firestore in Datastore mode) | [Firestore, Realtime Database, Cloud Storage for Firebase, Auth, Hosting, Functions, Pub/Sub, Extensions](https://firebase.google.com/docs/emulator-suite), plus Eventarc, Cloud Tasks (task queues), App Hosting and SQL Connect | BigQuery (REST, Storage Read/Write) |
| **Services trigger each other** | Partly: Cloud Storage notifications publish to Pub/Sub, Pub/Sub pushes to HTTP, Eventarc delivers to Cloud Run or HTTP, Scheduler jobs fire, Logging sinks export. Cloud Functions and Cloud Tasks store their configuration but never execute | No | Yes, into Functions: Firestore, Realtime Database, Storage, Auth, Pub/Sub and Eventarc events. Storage never publishes Pub/Sub notifications; scheduled functions never fire | Not applicable (BigQuery reads `gs://` through `STORAGE_EMULATOR_HOST`) |
| **Fidelity evidence** | No suite against real GCP (a few service docs record spot checks). Its [compatibility tests](https://github.com/floci-io/floci-gcp/tree/main/compatibility-tests) check that SDKs, gcloud and Terraform work with it; the Terraform suite creates 30 resource types. Firestore and Datastore are gRPC-only, so Terraform can't manage them | Built by the service teams; no published scores. Spanner ships a conformance suite that can target production, but publishes only emulator runs. **Documented gaps to fence:** see the [catalog](emulator-catalog.md#googles-gcloud-emulators) | No published scores | Our probe: 13 of 52 features fully work, with silent wrong answers in places ([bigquery.md](bigquery.md#goccy-v081-hands-on-results)) |
| **IAM** | Opt-in `enforce` mode on a subset (Resource Manager, IAM, Pub/Sub, Secret Manager, most of Cloud Storage, Scheduler, Cloud Run CRUD, Logging, Firebase Auth). **It evaluates only Floci-issued tokens:** requests with no or foreign credentials skip it, except Cloud Storage, which treats them as `allUsers`; the docs say it is "not an authentication/security boundary". No `actAs`, deny policies, org policies or folders ([docs](https://github.com/floci-io/floci-gcp/blob/main/docs/services/iam.md)) | None | Security Rules, not IAM; any `Bearer owner` token bypasses them | None |
| **Reset and state** | `POST /_floci/state/reset` wipes all projects at once; in-memory, persistent, hybrid or WAL storage | Firestore Native: `DELETE …/documents`; Datastore mode and legacy Datastore: `POST /reset`; Spanner: a fresh database per episode (memory is freed on drop since v1.5.59); Bigtable: a fresh instance name; Pub/Sub: restart | Firestore, Auth, Storage and Realtime Database reset endpoints; Pub/Sub, Tasks and Functions need a restart; import and export for golden state | Golden SQLite copy per episode, ~0.13 s (measured) |
| **How it runs** | Docker image only (amd64 needs an x86-64-v3 CPU); all APIs on one port (4588). Cloud Run, Cloud SQL, Kafka, GKE and its BigQuery engine start extra containers through the Docker socket, unless per-service `*_MOCK` flags keep them metadata-only | One process per service, from `gcloud` or the `:emulators` image. Pub/Sub, Firestore and Datastore need Java (25 for the latter two since gcloud 592); Spanner (C++) and Bigtable (Go) are native, but the Spanner gcloud component is Linux x86_64 only | Started together by the Firebase CLI (Node ≥ 22; Java ≥ 25 since v16, except Pub/Sub) | Static Linux binary |
| **Pace** | Created 2026-05; v0.16.0 on 2026-12-16; releases twice a month; ~40 merged PRs a week | Spanner monthly or faster (16 releases in 2026); Firestore five releases in 2026; Pub/Sub about monthly; Bigtable gets security rebuilds; legacy Datastore is frozen | CLI weekly | Upstream dormant since mid-2026; active forks |

**A pipeline that spans services (Cloud Storage → Pub/Sub → Cloud Run) should run inside floci-gcp:** separate emulators link only where one calls another ([integration map](#how-the-pieces-connect)).

## What each makes possible

| Backend | Good RL task families | Avoid |
|---|---|---|
| floci-gcp | Multi-service operations: event-driven pipelines (Cloud Storage → Pub/Sub → Cloud Run), Secret Manager and KMS, Scheduler, Logging sinks, permission tasks on the services its enforce mode covers (behind our proxy) | Executing Cloud Functions or Cloud Tasks (it only stores them; use the specialists below). BigQuery SQL (use goccy) |
| Google's gcloud emulators | Single-service data tasks: Spanner schemas and queries, Pub/Sub subscriber behavior, Firestore or Datastore data modeling, Bigtable row design | Cross-service tasks, permission tasks, the documented gaps above |
| Firebase Emulator Suite | App-backend tasks: Firestore data plus triggered functions, Security Rules (graded with `@firebase/rules-unit-testing`) | Infrastructure operations, IAM |
| goccy | BigQuery analytics and data engineering ([tasks-and-rewards.md](tasks-and-rewards.md#datasql-task-taxonomy-bigquery)) | Features listed as [partial, silently wrong or unusable](bigquery.md#partial-or-silently-wrong) |

## Single-service specialists (GCP)

The components worth slotting in beside floci-gcp and goccy. Maker codes as in the [catalog](emulator-catalog.md): G Google product, g Google org but unsupported, C community, V vendor.

| Emulator | Covers | Notes |
|---|---|---|
| [goccy/bigquery-emulator](https://github.com/goccy/bigquery-emulator) (C) | BigQuery | Runs Google's GoogleSQL analyzer; usable with guardrails ([bigquery.md](bigquery.md)) |
| [fake-gcs-server](https://github.com/fsouza/fake-gcs-server) (C, BSD-2) | Cloud Storage | Needed for BigQuery loads and extracts from `gs://` when floci-gcp isn't in use. Run it with `-external-url`/`-public-host` matching the published port (vfs-bench's [compose](https://github.com/agentvfs/vfs-bench/blob/main/vfs-bench-1/docker/compose.yml) is a working example). No IAM; a resumable-upload bug corrupts data silently; set `PUBSUB_EMULATOR_HOST` or its notifications reach real Pub/Sub |
| [storage-testbench](https://github.com/googleapis/storage-testbench) (g) | Cloud Storage, REST and gRPC | Google's client-library test bench: fault injection (Retry Test API), but few checks and no notifications |
| [Spanner emulator](https://github.com/GoogleCloudPlatform/cloud-spanner-emulator) (G, Apache-2.0) | Spanner | The most faithful of Google's emulators; [PGAdapter](https://github.com/GoogleCloudPlatform/pgadapter) adds the PostgreSQL wire protocol. [spanbolt](https://github.com/strise/spanbolt) (V, one month old) adds clones, snapshots and a settable clock: watch |
| [cbtemulator](https://github.com/googleapis/google-cloud-go/tree/main/bigtable/cmd/emulator) (G, Apache-2.0) | Bigtable data API, table admin | Native Go; crashes on RPCs it doesn't implement, so allowlist them |
| [aertje/cloud-tasks-emulator](https://github.com/aertje/cloud-tasks-emulator) (C, MIT) | Cloud Tasks | v2 validation and errors are checked against goldens recorded from real Cloud Tasks. It dispatches tasks, which floci-gcp doesn't. gRPC only, so no gcloud or Terraform; the newer [mwpryer emulator](https://github.com/mwpryer/cloud-tasks-emulator) adds REST and gcloud |
| [Functions Framework](https://github.com/GoogleCloudPlatform/functions-framework) (G, Apache-2.0) | Runs Cloud Run functions code locally (HTTP, CloudEvents) | Use it as the Pub/Sub-push or Eventarc target behind floci-gcp, so function tasks execute. Runtime only: no deploy, IAM or retries |
| [gcw-emulator](https://github.com/lemonberrylabs/gcw-emulator) (C, Apache-2.0) | Workflows and Executions APIs | Never tested against real Workflows; deploys may fail in gcloud and Terraform (no long-running operations). CloudBurrow also serves Workflows |
| [Beam Prism and DirectRunner](https://beam.apache.org/documentation/runners/prism/) (ASF), [composer-local-dev](https://github.com/GoogleCloudPlatform/composer-local-dev), [Dataform CLI](https://github.com/dataform-co/dataform) (G) | Run Dataflow pipelines, Composer (Airflow) images and Dataform locally | Runtimes, not API emulators. Prism downloads its binary at first use; composer-local-dev mounts the host's gcloud credentials; `dataform run` writes metadata to real Knowledge Catalog. Pin and fence each ([catalog](emulator-catalog.md#data-and-analytics-besides-bigquery)) |
| [Blackwell](https://github.com/blackwell-systems/gcp-iam-emulator) IAM, Secret Manager and KMS (C, Apache-2.0) | IAM policy engine, Secret Manager, KMS | Small; the IAM engine's semantics are wrong in places (substring "CEL", nearest-policy only), so read it as a design sketch, not a reference ([our evaluator](bigquery.md#fidelity-proxy)) |
| [gce_metadata_server](https://github.com/salrashid123/gce_metadata_server) (C, Apache-2.0) | Metadata server, ADC tokens | Lets unmodified clients authenticate as the episode's principal. Use static mode only: the default modes mint real Google tokens |
| [Spanner Omni](https://docs.cloud.google.com/spanner-omni/editions-overview), [AlloyDB Omni](https://docs.cloud.google.com/alloydb/omni/docs/overview) (G, proprietary) | Google's production database engines, run locally | Closer to production than the Spanner emulator, but the free terms forbid redistribution (so they can't ship in our images), hosted use, and publishing benchmark results without Google's consent. Private fidelity references at most, after legal review |

## How the pieces connect

Cross-service behavior exists only where one component calls another. A task that crosses a missing edge needs the proxy to supply it, or must be fenced.

| From → to | Mechanism | Caveat |
|---|---|---|
| Inside floci-gcp: Storage → Pub/Sub → HTTP; Eventarc → Cloud Run or HTTP; Scheduler → Pub/Sub or HTTP; Logging sinks → Storage, Pub/Sub, BigQuery | In-process | Outbound HTTP is real: a no-egress network is required |
| Inside Firebase: Firestore, Realtime Database, Storage, Auth, Pub/Sub, Eventarc → Functions | The Firebase CLI's hub | Only when the CLI starts the emulators; gcloud-started Firestore fires nothing |
| goccy → Cloud Storage | `STORAGE_EMULATOR_HOST` | Unset, it reads real GCS |
| fake-gcs-server → Pub/Sub | Notification configs; `PUBSUB_EMULATOR_HOST` | Unset, it publishes to real Pub/Sub with ADC |
| Pub/Sub push, Cloud Tasks, Scheduler → Functions Framework or any HTTP target | HTTP | The same mechanism is an SSRF relay: block the metadata and grader addresses |
| Spanner remote UDFs → Functions Framework | `--remote-functions-host-port` | — |
| PGAdapter → Spanner emulator | `-e`, `autoConfigEmulator` or `SPANNER_EMULATOR_HOST` | Without any of them, it connects to real Spanner with ADC |
| groundfog, CloudBurrow → Google's emulators | They start and forward to them | Inherit the same gaps |
| Beam, Spark, Dataform, Airflow, dbt → goccy and fake-gcs-server | Endpoint options or `*_EMULATOR_HOST` | Partial: Spark's BigQuery connector needs TLS gRPC, which goccy lacks; Airflow's BigQuery DB-API cursor and dbt's Python models reach real Google ([wiring](runtime-and-isolation.md#client-wiring-offline-fail-closed)) |
| Terraform, Pulumi, gcloud → any backend | Per-product custom endpoints and `CLOUDSDK_API_ENDPOINT_OVERRIDES_*` | Any product left unset reaches production, including Terraform's implicit Resource Manager, Service Usage and Billing calls |

Missing edges to fence or emulate: Pub/Sub BigQuery subscriptions (Google's emulator and floci-gcp store them and deliver nothing) and Cloud Storage subscriptions (undocumented; assume none); Firebase Storage → Pub/Sub notifications; floci-gcp Cloud Functions and Cloud Tasks execution; Scheduler outside floci-gcp; IAM across separate emulators (each has none, or its own).

## Risks across emulators

| Risk | Where | Mitigation |
|---|---|---|
| Silent fallback to real GCP | Unsupported variables (`SECRET_MANAGER_EMULATOR_HOST`; `PUBSUB_EMULATOR_HOST` in Java, C# and Rust; `STORAGE_EMULATOR_HOST` outside Go, Python and Node; .NET without `EmulatorDetection`); emulator-to-emulator calls (goccy, fake-gcs-server); runtimes (Prism download, Dataform metadata, composer-local-dev credentials, gce_metadata_server default modes); Firebase Hosting's Cloud Run rewrites, which reach the live service | Fail-closed wiring, no credentials in the sandbox, `demo-*` Firebase projects, and a DNS/TCP egress test ([runtime-and-isolation.md](runtime-and-isolation.md#client-wiring-offline-fail-closed)) |
| Unauthenticated admin and control routes | floci-gcp `/_floci/*` and `/_floci-gcp/*`; fake-gcs-server `/_internal/*`; Firestore wipe and the `Bearer owner` admin token; Datastore `POST /reset`; Firebase hub exports; spanbolt's Control service (its snapshot calls write arbitrary server paths); Firenook's console; fakegcp `/mock/*`; LocalCloud `/seed` and `/mcp`; CloudBurrow's `clock:advance` | Emulator ports unreachable from the agent; the proxy forwards only an allowlist of API routes |
| Forged identity | Firebase Auth's emulator accepts unsigned tokens, and so does any Admin SDK with `FIREBASE_AUTH_EMULATOR_HOST` set; the Functions emulator skips ID-token and App Check verification; floci-gcp enforce mode skips non-Floci credentials, and groundfog and CloudBurrow treat credential-less callers as owner | Keep emulator variables out of graders; enforce IAM in the proxy |
| SSRF | Pub/Sub push, Eventarc, Scheduler and Cloud Tasks targets the agent can set | No-egress network; block metadata and grader IPs |
| Crashes and leaks | cbtemulator panics on unimplemented RPCs; Spanner wedges on some session deletes and slows as sessions leak; goccy memory growth | Allowlist RPCs; recycle processes; health-check between episodes |
| Licensing | Closed JARs with no license file (Pub/Sub, Firestore, Datastore, Firebase); Spanner and AlloyDB Omni, LocalCloud and Microsoft's Kusto emulator bar publishing benchmark results, and LocalStack bars benchmarking itself; Vyomi is BSL. GCP's General Service Terms §7 also govern publishing differential results measured on real GCP (replication details, reciprocal testing, and no third party running the tests) | Read terms before adopting; keep proprietary engines out of published images; legal review before publishing fidelity scores |
| Platform | Java 25 for Firestore, Datastore and Firebase v16 (Pub/Sub: Java 11); Spanner's gcloud component is x86_64 only; floci-gcp needs x86-64-v3; the Docker socket (floci-gcp compute services, composer-local-dev, CloudBurrow) is root-equivalent | Pin a JDK in the image; prefer mock modes or a separate container runtime for compute |
| Supply chain | Firebase skips checksums when `*_EMULATOR_VERSION` is set; Prism downloads unpinned; floci-gcp images unsigned; gcw-emulator ships no checksums; the Flip-to fork uses a mutable tag | Pin by digest or checksum, vendor binaries into images, no runtime downloads |
| Maintenance | goccy upstream dormant; most third-party emulators have one maintainer, several largely written by coding agents; floci-gcp changes fast | Pin versions, re-run parity tests on every upgrade, keep each backend swappable |

## Hosting beyond data engineering

*Checked 2026-12-21; desk research, nothing run; footprints and live latencies unmeasured.* Which of these v1 may use is [README Q7](../../README.md#key-decisions-answer-before-m0)'s pool. Per-emulator detail is in the [catalog](emulator-catalog.md); task shapes in [ml-ai-engineering.md](ml-ai-engineering.md#task-shapes) and [backend-infra.md](backend-infra.md#task-shapes); live prices in [runtime-and-isolation.md](runtime-and-isolation.md#live-cost-per-trial).

| Domain | Emulator mode | Live mode | Gaps |
|---|---|---|---|
| ML engineering | CPU training (scikit-learn, XGBoost, CPU PyTorch); prediction server as a process under Vertex's `AIP_*` contract; KFP `SubprocessRunner`; KCC mocks for job and endpoint CRUD | Vertex custom jobs, endpoints, Pipelines; Cloud Run GPUs | No GPU locally; KFP-to-Vertex parity unmeasured; goccy has no BigQuery ML; endpoints bill while deployed (scale-to-zero is Preview) |
| AI engineering | aimock fixtures, or LiteLLM → llama.cpp with an Apache-2.0 CPU model; pgvector 0.8.5 or valkey-search; ADK sessions on Postgres | Gemini API, Agent Platform, Cloud SQL or AlloyDB Express, Memorystore | Model quality differs by mode; CPU decoding not batch-invariant; no local ScaNN or Vector Search ANN; Agent Runtime and Memory Bank live only; the Gemini configuration's inference host is the task's API too |
| Backend | Stock Postgres, and Valkey behind a `NOPERM` fence; Google's Firestore, Spanner, Bigtable emulators; agent containers as Cloud Run; mwpryer or aertje (Cloud Tasks); floci-gcp (Pub/Sub, Scheduler, Eventarc) | Cloud Run, Cloud SQL, Memorystore, Firestore, Cloud Tasks | Blockers 1–3 below; Firestore locking and indexes; Spanner serializes writers; Bigtable's eager GC; TTLs unmodeled |
| Infrastructure, SRE | kwok for the Kubernetes API; Terraform → floci-gcp or KCC's mockgcp-server; Prometheus and `promtool`; OTel Collector | GKE Autopilot, Cloud Run, Terraform on a disposable project, Cloud Monitoring PromQL | kind fails under gVisor; no Autopilot mutation, Workload Identity or GKE Ingress; traffic splits only on CloudBurrow; floci-gcp stores PromQL without evaluating it |
| Security | IAM evaluator in our proxy, CloudBurrow as reference; CloudBurrow for time travel, soft delete, part of DLP | A sandbox org; IAM changes take 2–7 min or more to propagate | floci-gcp lacks `actAs`; policy tags, masking and VPC-SC enforced nowhere faithfully; live retention windows outlast any trial |
| App backends (Firebase) | Google's suite with `demo-*` projects; `@firebase/rules-unit-testing` run by the grader | Rules API `projects.test` (no deploy); Identity Platform for tenants and blocking functions | Triggers never redeliver; Functions skip token checks; SQL Connect shares one session; no App Check, AI Logic, Remote Config or FCM emulator |

**Four blockers.** No service beyond BigQuery, Cloud Storage and Pub/Sub has a client path proven to run the same in both modes (2026-12-21). [README Q31](../../README.md#defaults-to-confirm-before-building-m2)'s third exception allows blocker 1's DNS/TLS interception (for services without an emulator env var, such as Secret Manager), while explicitly fencing Cloud SQL connectors in v1 in favor of plain Postgres; [README Q28](../../README.md#defaults-to-confirm-before-building-m2) already pre-provisions Cloud SQL; the rest are post-v1 proposals, not README questions. The `--no-build` executor would be ours, which Q31 otherwise rules out.

| Blocker | Evidence | Proposed default |
|---|---|---|
| 1. Client control paths | Connectors and `gcloud sql connect` need `generateEphemeralCert` and TLS on 3307 (CloudBurrow and groundfog only); Secret Manager has no emulator variable; AlloyDB connectors speak only TLS gRPC | DNS plus TLS interception of the task's `*.googleapis.com` hosts in the proxy, with a per-task CA, in both modes; the proxy answers the Cloud SQL handshake and relays 3307 ([wiring](runtime-and-isolation.md#proposal-dns-and-tls-interception)) |
| 2. Deploys | `gcloud run deploy` speaks Cloud Run's v1 Knative API, served only by CloudBurrow on kind; `--source` adds Cloud Build, Artifact Registry and Cloud Storage | The grader builds the agent's Dockerfile, or a `--no-build` source tree, outside the sandbox and runs it beside the emulators (live: deploys it). Deploy and build commands are fenced in both modes; an alternative to [README Q8](../../README.md#key-decisions-answer-before-m0)'s deploy path |
| 3. Instance lifecycle and cost | Cloud SQL create takes "several minutes" (third parties: 3–20 min); Spanner and Bigtable bill a 1-hour minimum; local instance admin executes only on CloudBurrow | Pre-provision instances: sidecars in emulator mode; live, README Q28 keeps one per pool project and resets databases per trial (creating per trial would end idle billing but add minutes of setup). Fence instance create, resize, patch and delete in both modes; databases, users, schemas and indexes stay open where an executor exists |
| 4. Live networking | Memorystore for Valkey is reachable only through Private Service Connect | The ops project is a Shared VPC host, or each instance registers a PSC endpoint in the live VM's VPC ([details](runtime-and-isolation.md#live-cost-per-trial)) |

## Other clouds (background)

Other clouds (AWS, Azure, OCI, Alibaba) are not targets for now. They are tracked for two reasons: their emulators have designs worth copying, and the backend adapter should leave room to add them later.

| Emulator | Key facts |
|---|---|
| [AWS Emulator](https://github.com/aws/aws-emulator) | Amazon's official emulator (CC0, free). 380 services; native Linux package. Publishes per-service [fidelity scores](https://github.com/aws/aws-emulator/releases) from 69,723 public tests against real AWS: 78% pass overall, DynamoDB 93%, SQS 88%, Lambda 82%, S3 81%, EC2 62%, CloudFormation 35% (release v1.0.1332). IAM is not faithful. In memory only |
| [LocalStack](https://www.localstack.cloud/) | Mature, services trigger each other. Commercial since 2026-03-23: the free plan is non-commercial, and automated use goes through sales ([plans](https://docs.localstack.cloud/aws/licensing/)). IAM enforcement and snapshots on paid plans. The open-source repo is archived (last push 2026-03-23) and 2026.03.0 needs an auth token; [LocalEmu](https://github.com/localemu/localemu) forks the archived code (Apache-2.0 per its README; GitHub: NOASSERTION) |
| [floci](https://github.com/floci-io/floci) | floci-gcp's AWS sibling. MIT, 120+ services documented, 32.6k★, v2.7.0 (2026-12-15). Same `/_floci` harness API as floci-gcp. Its docs claim SQS FIFO dedup, a 60 s DynamoDB TTL sweep that writes stream records, and Lambda in Docker with AWS's retry defaults; Lambda and ElastiCache need the Docker socket. No fidelity published against AWS |
| [MiniStack](https://github.com/ministackorg/ministack) | MIT, 60+ services, multi-account and multi-region |
| [moto](https://github.com/getmoto/moto) | Python mocks of AWS APIs with a server mode (Apache-2.0; 5.2.7, 2026-12-07). S3 notifications cover 6 event types, no lifecycle events |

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
- **Fidelity is never free:** an academic study of AWS and Azure emulators found discrepant behavior in 94 of 255 APIs (37%) across five services ([Mazhar et al.](https://tianyin.github.io/pub/cloudtest.pdf)).

## Mocks, tooling and watch list

- [Config Connector (KCC) `mockgcp`](https://github.com/GoogleCloudPlatform/k8s-config-connector/tree/master/mockgcp): ~150 control-plane CRUD mocks (148 on 2026-12-20, growing almost daily), with a standalone server since 2026-12-09; details in the [catalog](emulator-catalog.md#mocks-and-test-tooling).
  - **A ready offline fidelity corpus:** 1,868 checked-in golden `_http.log` traces (full CRUD sequences with exact URLs, bodies, status codes, error payloads and long-running-operation shapes) and 120 `gcloud` scenarios (counted 2026-12-20). 1,721 fixtures pair a real-GCP log with the mock's log for the same steps, a ready-made differential test; about 28 are skipped as stale or unrecordable. Replay them against any backend and diff.
- **Record and replay, request-shape validators and in-process fakes** (httpreplay, go-vcr, WireMock, GripMock, `pstest`): for long-tail reads, grader fixtures and proxy tests, not as backends ([catalog](emulator-catalog.md#mocks-and-test-tooling)).
- [stackshy/cloudemu](https://github.com/stackshy/cloudemu): shallow control planes for GCP, AWS, Azure and OCI. Copy its state API design: seed, snapshot, rewind, fork, record/replay.
- [floci-ui](https://github.com/floci-io/floci-ui): an MCP server and UI for floci emulators.
- [Vera](https://github.com/project-vera/vera): a Compute Engine emulator synthesized from documentation by [CloudEmu](https://arxiv.org/abs/2608.23842) and scored against real GCP (after alignment, on 45 Terraform cases); no license, dormant. A possible second Compute backend, or a differential oracle against floci-gcp ([catalog](emulator-catalog.md#serverless-compute-and-orchestration)).
- **Young multi-service GCP emulators** (CloudBurrow, groundfog, JaisCloud, evanmarshall/gcp-local, Noctaxris-GCP and a long tail): watch; details in the [catalog](emulator-catalog.md#multi-service-emulators). Exclude LocalCloud and Vyomi on license grounds.
- **LocalStack for GCP:** a waitlist for a private preview opening early 2027 (2026-12-20). Cloud Storage, IAM and KMS come first, then Pub/Sub, Secret Manager, Tasks and Scheduler; BigQuery is in no announced phase. Proprietary, and its terms bar benchmarking.
- **Long-tail APIs** with no emulator ([list](emulator-catalog.md#no-local-option)):
  - record real traces with the tools above or KCC's, and replay them as stubs;
  - mine [gcpdiag](https://github.com/GoogleCloudPlatform/gcpdiag) rules for realistic misconfiguration tasks;
  - or synthesize mocks from specs and docs: [MockMaster](https://arxiv.org/abs/2611.38887) mocks a service's REST dependencies from TypeSpec specs for under $0.20 per service (a runnable package is on Zenodo); [MetaEnv](https://arxiv.org/abs/2612.17495) built 779 environments, two-thirds from API or tool descriptions (no code released). They are cheap but unmeasured, so admit tasks on them only after differential checks. LLM world models are looser still ([design-checklist.md](design-checklist.md#fidelity-sim-to-real) item 14).

## Checklist for a new emulator

Score any new candidate on these points before building tasks on it:
1. **Provenance:** who makes it (Google product, Google repo but unsupported, vendor, community, research) and whether the source is open.
2. **Coverage:** the services and operations our task families use.
3. **Links:** whether the cross-service triggers those tasks rely on actually fire, and what happens when a peer is missing (fails, or reaches real Google).
4. **Fidelity evidence:** published tests against the real cloud, or our own differential run. Tests against another emulator don't count.
5. **Errors:** the same status, error code and message as the real cloud.
6. **IAM:** whether it is enforced, how faithfully, and whether unauthenticated requests bypass it. Without it, no permission tasks.
7. **Reset:** cost and completeness per episode (restart, snapshot, reset endpoint), and whether reset is per project or global.
8. **Isolation:** admin endpoints the agent must not reach; outbound calls it makes on the agent's behalf; separation per project.
9. **Client wiring:** which client libraries and tools reach it with the standard variables, and which silently fall back to production.
10. **Footprint and platform:** startup time, idle memory, Docker socket, JDK or CPU-level requirements, architectures.
11. **License:** whether automated, commercial training use is allowed, whether parity results may be published, and whether it may be redistributed in our images.
12. **Maintenance and supply chain:** who owns it, how fast it moves, bus factor, and whether releases are signed or checksummed.

## Backend specifics for RL use

General rules (isolation, no egress, parity tests, fidelity proxy, fresh state): [design-checklist.md](design-checklist.md) items 7, 8, 11, 12 and 16. What they mean for these backends:
- **Reset:** restart, restore a golden copy, or call a reset endpoint (floci-gcp: `POST /_floci/state/reset`, which wipes every project, so one instance per concurrent episode), but only once a test shows it clears everything. fake-gcs-server's reset keeps notification configs, so restart it with `-backend memory` (on the default filesystem backend a restart keeps the data). Measure reset cost. Pooled instances are fine, but recycle them: long-lived goccy and Spanner processes slow down ([bigquery.md](bigquery.md#long-lived-processes-degrade)).
- **Strictness:** floci-gcp's defaults are lenient. Turn on `FLOCI_GCP_PROJECTS_STRICT` (unknown project → 403) and `FLOCI_GCP_LOCATIONS_STRICT` (unknown location rejected); both match real GCP. Run Firestore in Datastore mode with `--require-indexes --index-file`.
- **Differential suite:** replay KCC's golden logs first ([above](#mocks-tooling-and-watch-list)), then run against a cost-capped real GCP project, in the AWS Emulator's style ([design](#other-clouds-background)). spanbolt's Spanner corpus (emulator results, with production's where they differ) and Firenook's Pub/Sub and Auth corpora (recorded against Google's emulators only) are reusable.
- **Proxy duties beyond checklist item 12:** fence unsupported features with an explicit "not implemented" error, block admin routes, and journal every call for graders ([BigQuery example](bigquery.md#fidelity-proxy)).
