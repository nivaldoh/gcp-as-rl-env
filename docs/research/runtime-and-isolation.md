# Runtime, isolation and client wiring

This note covers how an episode is laid out, how every client is kept offline (fail-closed), and how to run safely against a real cloud. These are the places where a misconfiguration silently costs money, leaks data or corrupts rewards.

## Episode topology

```
agent sandbox ──(tools: MCP / CLI / SDK)──▶ fidelity proxy ──▶ emulator(s) ◀── grader (after the episode)
     │ no egress, no route to the emulator      │ journals every call   │ fresh state per episode
     └── fake credentials / metadata server     └── IAM + cost model    └── e.g. goccy (golden.db copy, TZ=UTC) ──▶ fake-gcs-server
```

- **The agent reaches only the tool surface.** It has no route to:
  - the emulator itself or its admin routes (few emulators authenticate callers, and floci-gcp's IAM enforce mode skips requests that carry no Floci-issued token; [risks](emulators.md#risks-across-emulators));
  - its state files or snapshots, gold answers or grader code;
  - any reset endpoint.
- **The grader runs after the episode, in its own sandbox,** on frozen state: a copy of the emulator's state file, or an API dump for in-memory backends ([hand-off details](harbor.md#export-layout-and-state-hand-off)).
- **Fresh emulator state per episode,** never shared between concurrent episodes ([what counts as fresh](emulators.md#backend-specifics-for-rl-use)).

## Where it runs

| Track | Shape | Why |
|---|---|---|
| **RL training** | A long-lived env server per worker (OpenEnv `MCPEnvironment`) that **pools emulator instances** and resets them between episodes (goccy: ~0.13 s, measured) | Per-trial containers are too slow: cloud sandboxes run Harbor compose stacks through Docker-in-Docker (on Modal, Harbor allows `dockerd` ~60 s nominal, ~6 min worst case, to start) |
| **Evaluation** | Harbor task per trial; the emulators as compose sidecars; separate verifier sandbox | Standard, portable, matches Harbor-based leaderboards and Google's managed Harbor eval |

What matters here:
- **Compose support and network caveats differ by provider** ([harbor.md](harbor.md#network-policy-and-providers)). Local Docker under a restricted network breaks multi-service compose; test our compose variant under `no-network` on every target provider.
- **Docker inside the sandbox:** goccy runs as a plain Linux process. floci-gcp ships as a Docker image, and its container-backed services (Cloud Run, Cloud SQL, Kafka, GKE, its BigQuery engine) need a Docker socket, which means DinD or a privileged sidecar. Under gVisor, Docker needs runsc `--net-raw` (plus `--allow-packet-socket-write` for Docker 28+), dockerd `--iptables=false` and a tmpfs overlay upper layer; published ports then do nothing, so nested services need `--network=host` ([guide](https://gvisor.dev/docs/tutorials/docker-in-gvisor/), 2026-12-21).
- **Kubernetes in the sandbox:** kind needs privileged containers and cgroup namespaces, so it fails on every gVisor venue below; k3s in Docker also needs `--privileged` (untested under gVisor). Privileged containers run on local Docker and Harbor's GKE provider ([providers](harbor.md#network-policy-and-providers)); on Modal's VM runtime, kind is untested. Modal's GPU sandboxes are gVisor-only, so GPUs and Docker sidecars don't mix. kwok needs no privileges ([catalog](emulator-catalog.md#kubernetes)).
- **Sidecar sizing:** Harbor's Docker and Modal paths cap CPU and memory on `main` only, and TB's size lint checks only `[environment]` and `[verifier.environment]`, so set `cpus` and `mem_limit` on every sidecar. With no compose volumes allowed, model weights are baked into images (Gemma 4 E2B at Q4_K_M adds 3.1 GB).
- **Still unmeasured:** emulator density at 100+ instances per node, and gVisor/Firecracker overhead.

**Managed venues** (checked 2026-12-19). None supplies cloud environments; the first four consume Harbor or OpenEnv tasks.

| Venue | What it offers | Constraint for us |
|---|---|---|
| [GKE Agent Sandbox](https://github.com/kubernetes-sigs/agent-sandbox) (Apache-2.0) | gVisor sandboxes with warm pools on GKE; clients for Harbor, Gymnasium, NeMo Gym and OpenHands. Google's [RL post](https://cloud.google.com/blog/products/containers-kubernetes/accelerate-agentic-rl-with-gke-agent-sandbox) cut time to first command from 44–85 s to 1.1–8.8 s | Its Harbor backend runs one container per trial and **rejects Compose tasks**: emulators must live in the task image |
| [gke-labs/env-rl](https://github.com/gke-labs/env-rl) (alpha, on [Agent Substrate](https://github.com/agent-substrate/substrate)) | gVisor environments with memory-and-disk checkpoints, golden snapshots, forks and warm pools; Harbor, NeMo Gym, OpenHands, E2B and uni-agent providers; verl and TRL GRPO examples | Same one-container limit. The closest match to our reset model ([below](#env-rl-on-agent-substrate)) |
| [Harbor eval on the Gemini platform](https://developers.googleblog.com/evaluating-sandbox-agents-with-harbor-on-gemini-platform/) (Preview since 2026-12-15) | One gVisor VM per agent-and-model configuration, 10 tasks in parallel by default | Eval only; Compose service-name DNS "can fail under gVisor"; `network_mode` does **not** restrict egress in the Preview; Google's own agent harness only, for now |
| [Microsoft Foundry RL Environments](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/rl-infrastructure-in-foundry-own-your-intelligence/4580110) (private preview) | Managed RL over OpenEnv, Harbor or JSONL tasksets; graders in a separate pre-warmed sandbox pool | Azure-hosted |
| AWS [Nova Forge](https://aws.amazon.com/blogs/machine-learning/custom-reward-functions-for-multi-turn-reinforcement-learning-with-amazon-nova-forge/) "bring your own orchestration", SageMaker multi-turn RL | The customer hosts the environment and returns a reward per rollout | Nova Forge needs a subscription |

### env-rl on Agent Substrate

*Read at `main` `65f6bc1` (2026-12-19); latest release v0.3.0 (2026-12-17).* env-rl is an API (`ate-env-api`: gRPC, MCP and an HTTP port proxy) with Python and Go fleet SDKs over Substrate's gVisor actors. Callers never touch Kubernetes.

| Primitive | What it does | Use for us |
|---|---|---|
| `SuspendEnvironment` | Checkpoints **memory and filesystem** to `gs://`, or to the node first with the upload in the background. The next call wakes the environment | Running emulator processes (goccy, floci-gcp) survive parking between RL steps, in-memory state included |
| Golden snapshot | Baked once per template after its first boot. Later environments restore from it instead of booting | `--sidecar-readyz` holds the wake probe until a sidecar is healthy, so an emulator started as a sidecar should already be up in the snapshot (untested) |
| `ForkEnvironment` | Makes 1–64 copies of a live environment, each resuming from its current state; all or nothing | Seed a task once, then fork one copy per GRPO sample, or branch from a mid-episode state |
| Runtime layers and sidecars | `--layer` mounts an image read-only; `--sidecar` starts and restarts a daemon in the same actor | Ship the emulator and proxy as one layer; task images stay unmodified |
| Egress policy | Set per environment; denies everything by default. Rules allow `http`, intercepted `https` or `tls_passthrough` to named hosts and ports. `CheckEnvironmentEgress` verifies a policy through DNS | Our no-egress rule, enforced and checkable |
| Port proxy, MCP | Reaches any port inside an environment from outside. Built-in MCP tools: `read_file`, `write_file`, `shell` | The grader can read emulator state from outside the actor |

Gaps:
- **The agent shares the actor with the emulator.** Its shell sees the same network namespace and filesystem, so it can call `127.0.0.1:<emulator port>` or read state files and bypass the proxy. Two ways to keep [the topology rule](#episode-topology), both untested:
  - run the agent loop outside the actor, with tools only;
  - give the agent a separate Unix user and file permissions, and make the emulator accept only the proxy.
- **Needs a Substrate cluster.** That means GKE, or Kind for development. Kind on the WSL2 dev machine first needs cgroup v2: WSL defaults to v1, Kubernetes deprecated v1 in 1.35 and the kubelet now refuses it unless `failCgroupV1` is false ([cgroup docs](https://kubernetes.io/docs/concepts/architecture/cgroups/)), and kind's [known issues](https://kind.sigs.k8s.io/docs/user/known-issues/) list cluster-creation failures on WSL2. Snapshots go to object storage.
- **No documented Docker inside an actor.** floci-gcp's container-backed services (Cloud Run, Cloud SQL, Kafka, GKE, its BigQuery engine) can't run there; goccy and the other plain-process emulators can.
- **Harbor provider limits:**
  - one container per trial;
  - digest-pinned images only;
  - `allow-all` egress covers ports 80 and 443 only;
  - on Harbor 0.26 to 0.30, lost sandboxes are graded unless the job sets an error policy ([checklist item 17](design-checklist.md#determinism-isolation-and-throughput)).
- **Alpha.** The API rejects unknown fields, so build the client and server from one commit. Golden snapshots keep the guest build they baked, so register templates again after an upgrade.
- **Speed and scale (their numbers):**
  - Terminal-Bench `hello-world` on the Harbor provider: trial p50 6.4 s, environment setup p50 2.2–2.6 s. Our in-process goccy restore takes ~0.13 s; fork cost is unmeasured.
  - A [1M-concurrent-sandbox run](https://github.com/gke-labs/env-rl/blob/main/benchmarking/swebench/REPRODUCING_1M.md) on one GKE cluster (~12k vCPUs) used the `gke-labs/substrate-rl` fork.

## Client wiring (offline, fail-closed)

Several clients **silently fall back to real Google** when an override isn't applied. Use exactly one recipe per client, pin client versions, and enforce it with an egress test.

### GCP

Read from the client libraries' source on 2026-12-20. A variable works only in the languages listed; everywhere else, pass an explicit endpoint **and** anonymous credentials, or the client reaches real Google with the host's Application Default Credentials (ADC).

| Variable | Honored by | Not honored by (use an explicit endpoint) |
|---|---|---|
| `PUBSUB_EMULATOR_HOST` | Python, Go, Node, Ruby, PHP, C++ | Java (channel provider + `NoCredentialsProvider`), C#, Rust |
| `FIRESTORE_EMULATOR_HOST` | Python, Go, Java, Node, Ruby, PHP | C#, Rust |
| `DATASTORE_EMULATOR_HOST` | Python, Go, Node, Ruby, PHP, C++; Java only for loopback hosts (a compose service name gets TLS and ADC) | C#, Rust |
| `SPANNER_EMULATOR_HOST` | All but C#; Node rejects a value with a scheme | C# |
| `BIGTABLE_EMULATOR_HOST` | Python, Go, Java, Node, Ruby, PHP, C++ | C#, Rust |
| `STORAGE_EMULATOR_HOST` | Python (value includes the scheme; anonymous only if no credentials are passed), Go (`STORAGE_EMULATOR_HOST_GRPC` for gRPC), Node (used verbatim as the base URL, while Python and Go append `/storage/v1`, so one value can't serve both against fake-gcs-server) | Java, Ruby, PHP, Rust, C# (C++ reads `CLOUD_STORAGE_EMULATOR_ENDPOINT`) |
| `BIGQUERY_EMULATOR_HOST` | Node, Ruby; Python sets only the endpoint and still loads ADC | Go, Java, PHP, C# ([goccy recipes below](#bigquery-goccy)) |
| `SECRET_MANAGER_EMULATOR_HOST` (and KMS, Logging, Monitoring) | **No Google library.** It is a floci-gcp convention | All: explicit endpoint + anonymous credentials |

| Client | Recipe | Trap |
|---|---|---|
| .NET libraries | `EmulatorDetection = EmulatorDetection.EmulatorOnly` on each builder, which throws when no emulator variable is set ([docs](https://github.com/googleapis/google-cloud-dotnet/blob/main/docs/devsite-help/emulators.md)) | They ignore every variable by default, and `EmulatorOrProduction` connects to production when the variable is missing |
| Explicit-endpoint recipes (any language) | Pass anonymous or no credentials alongside the endpoint; for Spanner and Bigtable also turn off built-in metrics (`SPANNER_DISABLE_BUILTIN_METRICS`) | Node BigQuery with `apiEndpoint` but no variable, and Python Storage with `api_endpoint`, still authenticate with ADC. Some clients disable metrics export to Cloud Monitoring only when they see the emulator variable |
| Firebase Admin SDKs and the Firebase CLI | `FIREBASE_AUTH_`, `FIREBASE_DATABASE_`, `FIREBASE_STORAGE_` and `CLOUD_TASKS_EMULATOR_HOST` take bare `host:port`; `STORAGE_`, `CLOUD_EVENTARC_` and `FIREBASE_DATA_CONNECT_EMULATOR_HOST` take `http://`. Use **project IDs starting with `demo-`**, so calls to anything not emulated fail | Java's Admin SDK Storage ignores both storage variables and reaches real GCS. With `FIREBASE_AUTH_EMULATOR_HOST` set, the SDK accepts unsigned ID tokens: keep it out of graders |
| `gcloud` | `auth/disable_credentials true` (Google's Spanner recipe) or `CLOUDSDK_AUTH_ACCESS_TOKEN`, plus `CLOUDSDK_API_ENDPOINT_OVERRIDES_<SERVICE>` per API (for Storage, the bare host or `/storage/v1/` both work; [floci-gcp's tests](https://github.com/floci-io/floci-gcp/tree/main/compatibility-tests/sdk-test-gcloud)). Also disable usage reporting and update checks, and set `CLOUDSDK_CORE_SHOULD_PROMPT_TO_ENABLE_API=false` | gcloud ignores `*_EMULATOR_HOST` (it only prints them in `env-init`). Any API without an override, including implicit Resource Manager and Service Usage calls, goes to real Google. Google's Pub/Sub emulator docs say `gcloud pubsub` is unsupported against it |
| Terraform (google provider) | `<product>_custom_endpoint` per product (with the API version path), or its environment fallback `GOOGLE_<PRODUCT>_CUSTOM_ENDPOINT` (e.g. `GOOGLE_STORAGE_CUSTOM_ENDPOINT`; in the provider source, not the docs); a fake `GOOGLE_OAUTH_ACCESS_TOKEN`; `user_project_override = false` | HashiCorp calls custom endpoints "best-effort". Products without an override, including the implicit Resource Manager, Service Usage and Billing calls, reach production. Five legacy fields (`iam_`, `billing_`, `core_billing_`, `resource_manager3_`, `cloud_resource_manager_custom_endpoint`) are silently non-functional |
| ADC-based tools: ADK, MCP Toolbox (default mode) | Provide a **fake ADC**: a service-account JSON whose `token_uri` points at a local token stub (vfs-bench `token_stub.py`), or a fake metadata server (`GCE_METADATA_HOST`, plus `GCE_METADATA_IP` for Python; [CloudBurrow credentials doc](https://github.com/cloudburrow/cloudburrow/blob/main/docs/credentials.md), [gce_metadata_server](https://github.com/salrashid123/gce_metadata_server) in static mode). Its tokens can encode the episode's principal for the IAM layer | Without a fixture, libraries find the host's real ADC and refresh real tokens. Pin Python google-auth ≥ 2.63.0: versions 2.55.0 to 2.62.2 call `iamcredentials.googleapis.com` for any service-account credential, whatever the overrides ([CloudBurrow security doc](https://github.com/cloudburrow/cloudburrow/blob/main/docs/security.md)). See google-auth's [environment variables](https://github.com/googleapis/google-cloud-python/blob/main/packages/google-auth/google/auth/environment_vars.py) |
| Beam | Java: `--pubsubRootUrl`, `--bigQueryEndpoint`, `--gcsEndpoint`, `NoopCredentialFactory`. Python: `--bigquery_endpoint`, Storage through `STORAGE_EMULATOR_HOST`; pin Prism with `--prism_location` | Python passes pipeline credentials explicitly, so real tokens reach the emulator; Prism downloads its binary from GitHub unless pinned |
| Spark (Dataproc stand-in) | GCS connector `fs.gs.storage.root.url` (REST only) with `fs.gs.auth.type=UNAUTHENTICATED`; BigQuery connector `bigQueryHttpEndpoint` and `bigQueryStorageGrpcEndpoint` | The BigQuery connector needs TLS gRPC; goccy serves plaintext gRPC only ([#259](https://github.com/goccy/bigquery-emulator/issues/259)); untested |
| Airflow (Composer stand-in) | Connection field `is_anonymous`; `BigQueryHook.get_client` honors `BIGQUERY_EMULATOR_HOST` | `get_conn` (the DB-API cursor) ignores it and reaches real BigQuery; `api_endpoint_override` exists in only about 16 hooks. composer-local-dev mounts the host's gcloud credentials: set `CLOUDSDK_CONFIG` to an empty directory |
| Emulators that call other emulators | Set every peer variable explicitly (goccy → `STORAGE_EMULATOR_HOST`; fake-gcs-server → `PUBSUB_EMULATOR_HOST`), or point unused ones at a dead port | Unset, goccy reads real GCS and fake-gcs-server publishes to real Pub/Sub with ADC |
| Cloud SQL Auth Proxy, connectors, `gcloud sql connect` | `--sqladmin-api-endpoint` (Auth Proxy) or `sqladmin_api_endpoint` (Python) pointing at a backend that serves `connectSettings` and `generateEphemeralCert` ([which do](emulator-catalog.md#databases)). GA `gcloud sql connect` runs the Auth Proxy, so the image needs the `cloud-sql-proxy` component and `psql` | Every connector dials port 3307 on the address `connectSettings` returns (only Go's `WithDialFunc` can redirect it), so something must listen on 3307 there |
| AlloyDB connectors | The API endpoint of a backend serving `GetConnectionInfo` and `GenerateClientCertificate` over TLS (CloudBurrow only) | The Python connector (v1.16.0) speaks only TLS gRPC and dials 5433; plaintext emulator endpoints fail |
| google-genai SDKs, ADK | `GOOGLE_GEMINI_BASE_URL` or `GOOGLE_VERTEX_BASE_URL` to a [stand-in](emulator-catalog.md#ai-services), plus a fake ADC | Vertex mode skips the ADC lookup only when a base URL is set and no project is given (egress untested). The Gemini configuration's agent host is also the task's API ([README Q20](../../README.md#defaults-to-confirm-before-building-m2)) |
| Defense in depth (untested) | `GOOGLE_CLOUD_UNIVERSE_DOMAIN` set to an unresolvable domain, so a client that missed its override builds unreachable hostnames | Read by Python api-core, Python Storage and Bigtable, C++, Beam and Airflow, not by every client: the egress test stays mandatory. It also disables Airflow's `api_endpoint_override`, breaking Airflow's routing to emulators; CloudBurrow found it breaks some clients whichever way it is set |

### BigQuery (goccy)

| Client | Recipe | Trap |
|---|---|---|
| Python `google-cloud-bigquery` | `Client(project=P, credentials=AnonymousCredentials(), client_options=ClientOptions(api_endpoint=URL))`, or `BIGQUERY_EMULATOR_HOST=URL` *plus* explicit anonymous credentials | The env var sets only the endpoint: credentials still come from ADC. Pass `job_retry=None` until the proxy remaps errors. Storage API falls back to REST. |
| `bq` CLI | `bq --api=http://HOST:PORT --project_id=P --oauth_access_token=placeholder …` (measured with bq 2.1.38 by [CloudBurrow](https://github.com/cloudburrow/cloudburrow/blob/main/test/compat/bq_test.go); re-check on bq 2.1.40, installed here) | `CLOUDSDK_API_ENDPOINT_OVERRIDES_BIGQUERY` is honored **only with `--nouse_google_auth`**. Without that flag, bq calls `bigquery.googleapis.com:443`. The wrapper also refuses to run without some access token. |
| MCP Toolbox | `apiEndpoint` plus `useClientOAuth: true`, which skips ADC and takes the token from each call's header ([source](https://github.com/googleapis/mcp-toolbox/blob/main/internal/sources/bigquery/bigquery.go)) | `writeMode: protected` (session-based) cannot be combined with `useClientOAuth`. |
| dbt-bigquery | `api_endpoint` profile field plus `method: oauth-secrets` with a static `token:` and no refresh token, which avoids ADC and token refresh ([credentials.py](https://github.com/dbt-labs/dbt-adapters/blob/main/dbt-bigquery/src/dbt/adapters/bigquery/credentials.py)) | Needs `statementType` recomputed by the proxy (goccy hard-codes `SELECT`). dbt's GCS client ignores `api_endpoint` (only `STORAGE_EMULATOR_HOST` works); Python models go to the real Dataproc or Vertex AI endpoint whatever `api_endpoint` says, so fence them. Untested end to end. |
| Go / Java clients | Go: `option.WithEndpoint` + `option.WithoutAuthentication`. Java: `setHost` + `NoCredentials` | — |
| goccy → GCS | `STORAGE_EMULATOR_HOST=http://gcs:4443` pointing at fake-gcs-server, started with `-scheme http` (its default is HTTPS with a self-signed certificate) and `-external-url`/`-public-host` | Unset means **real GCS** (anonymous, or `GOOGLE_APPLICATION_CREDENTIALS`). Uploads follow `Location` headers, so host port = container port, or rewrite them in the proxy. |

### AWS (background)

| Client | Recipe | Trap |
|---|---|---|
| AWS CLI and SDKs → AWS Emulator | `AWS_ENDPOINT_URL=https://127.0.0.1:9297`, with `AWS_SHARED_CREDENTIALS_FILE`, `AWS_CONFIG_FILE` and `AWS_CA_BUNDLE` pointing at the files it writes to `~/.aws/emulator/<port>/`; also `AWS_EC2_METADATA_DISABLED=true` and `AWS_DISABLE_HOST_PREFIX_INJECTION=true` ([guide](https://docs.aws.amazon.com/emulator/latest/userguide/point-sdk-to-emulator.html)) | On a cloud VM, an SDK without `AWS_EC2_METADATA_DISABLED` can pick up the VM's real credentials. The emulator's keys are valid only for that run, so a request that misses the endpoint is rejected by AWS. It sends anonymous telemetry by default: turn that off. |
| AWS CLI and SDKs → LocalStack, floci, MiniStack | `AWS_ENDPOINT_URL=http://HOST:4566` with dummy credentials | The same metadata trap. Dummy credentials make a missed override fail at AWS instead of acting on a real account. |
| Local AWS API MCP Server | Runs AWS CLI commands, so the same variables should apply | Untested |

**Egress test (CI):** run each client recipe in a sandbox whose network denies everything except the proxy, and assert that no DNS lookup or TCP connection to `*.googleapis.com` happens (or `*.amazonaws.com`, if AWS backends are added). Missing credentials are not enough: anonymous paths (goccy, Python Storage reading public buckets) succeed without any. CloudBurrow's bq test is a template.

### Proposal: DNS and TLS interception

*Proposed 2026-12-21; untested. [README Q31](../../README.md#defaults-to-confirm-before-building-m2) allows it (third exception) when a chosen service has no emulator variable.* The sandbox resolves the task's `*.googleapis.com` hosts (and `*.run.app`) to the proxy and trusts a per-task CA through the system store, `REQUESTS_CA_BUNDLE` (requests uses certifi), `GRPC_DEFAULT_SSL_ROOTS_FILE_PATH`, `CLOUDSDK_CORE_CUSTOM_CA_CERTS_FILE` and `NODE_EXTRA_CA_CERTS`. Endpoint variables stay a fallback.
- **It reaches what overrides can't:** Secret Manager, AlloyDB's and Spanner's TLS-only gRPC, and Cloud Run invocations. Precedent: gcloud-rs's mock internet ([catalog](emulator-catalog.md#watch-list-and-skipped)).
- **Same in both modes:** the live proxy terminates TLS anyway to inject tokens ([README Q29](../../README.md#defaults-to-confirm-before-building-m2)), so the CA doesn't reveal the mode. For live Cloud SQL the proxy rewrites `ipAddresses` to itself and relays 3307 to the instance unterminated; connectors check the certificate's instance name, not the IP (unverified).
- **What changes:** README Q20's egress test would assert that task hosts resolve only to the proxy, not that none resolves. Model API hosts must pass through untouched under every README Q23 harness (untested).

## Real-cloud track

This covers production-mode evals and differential tests.

### GCP

- **Isolation comes from IAM, not downscoping.** [Credential Access Boundaries](https://docs.cloud.google.com/iam/docs/downscoping-short-lived-credentials) work **only for Cloud Storage**. They cannot narrow BigQuery access, so a downscoped token gets the runner account's BigQuery grants. Use **disposable per-trial projects or principals** with narrow roles:
  - `bigquery.jobUser` plus dataset-level `dataViewer`/`dataEditor`;
  - `mcp.toolUser` for the remote MCP server.
- **Cost caps:**
  - per-job `maximumBytesBilled`;
  - [custom quotas](https://docs.cloud.google.com/bigquery/docs/custom-quotas) (`QueryUsagePerDay`, `QueryUsagePerUserPerDay`). These are approximate, apply to on-demand pricing only, fail with `403 quotaExceeded`, and reset at midnight Pacific.
  - **Budgets are alerts, not caps**: notifications lag, and [disabling billing](https://docs.cloud.google.com/billing/docs/how-to/disable-billing-with-notifications) may delete resources.
- **Sandbox tier:** no DML or streaming, so DML parity tests need a billed project.
- **Reference design:** [gcloud-harbor-task-skill architecture](https://github.com/vladkol/gcloud-harbor-task-skill/blob/main/skills/create-google-cloud-task/references/architecture.md):
  - a metadata-server sidecar hands out stage-specific tokens;
  - provision / agent / verify / cleanup stages;
  - a credential-injecting proxy for remote MCP servers.
  - Note that its BigQuery "downscoping" is subject to the Credential Access Boundary limit above.
  - Its author's [gcloud-hosted-harbor](https://github.com/vladkol/gcloud-hosted-harbor) (Harbor on Cloud Run) blocks task containers from the real metadata server with iptables: do the same on any GCP-hosted runner.
- **VPC Service Controls and org-policy constraints need an organization** for real-cloud tests. Locally nothing models them faithfully: Noctaxris-GCP enforces two org-policy constraints and a light perimeter check, and KCC's mocks store both as CRUD only ([catalog](emulator-catalog.md#security-identity-and-observability)).

#### Live cost per trial

Smallest units at list price, us-central1, 2026-12-21, against [README Q10](../../README.md#key-decisions-answer-before-m0)'s $0.50 cap and README Q22's 8-hour limit. Google gives no creation times except AlloyDB Express's; Cloud SQL "can take several minutes" (third parties report 3–20), so M0's live spike measures them.

| Resource | Price | Minimum bill | 8-h trial | Within $0.50? |
|---|---|---|---|---|
| Cloud SQL `db-f1-micro` + 10 GB SSD | ~$0.013/h | One minute | ~$0.10 | Yes. Shared-core tiers exist only in the Enterprise edition: pass `--edition=enterprise` |
| + Memorystore for Valkey `shared-core-nano` | $0.0318/h; no free tier | None stated | ~$0.36 together | Yes |
| Cloud SQL Enterprise, 1 vCPU / 3.75 GB | ~$0.07/h | One minute | ~$0.56 | No; Enterprise Plus costs more (~$0.25/h for N2 2 vCPU) |
| Spanner Standard, 100 PU | ~$0.09/h | **One hour** | ~$0.72 | Only for trials up to 5 h |
| Bigtable, 1 node | $0.65/h | One hour | $5.20 | No |
| AlloyDB Express (Preview), 1 CU | $0.115/h (us-west1; no us-central1 row) | Scales to zero | ~$0.92 if busy throughout | Only if mostly idle. Ready in ~2 s over public DNS; no Terraform |
| Cloud Run L4 GPU | ~$0.67/h, GPU alone | One minute | ~$5.40 | No |
| GKE cluster fee | $0.10/h | — | $0.80 | No, except one zonal or Autopilot cluster per billing account, which a $74.40 monthly credit covers |

- **Memorystore for Valkey is reachable only through Private Service Connect.** A `gcp-memorystore` service connection policy must exist per network and region before create. The live VM reaches a trial project's instance through a Shared VPC host network, or through PSC endpoints registered in its own VPC (up to 20 VPCs per instance; [multi-VPC](https://docs.cloud.google.com/memorystore/docs/valkey/about-multiple-vpc-networking)). Create instances with cluster mode disabled: it is on by default, and cluster discovery returns node IPs a relay would have to rewrite.
- **Per-trial quotas:** Memorystore allows 10 creates or deletes a minute per project; Firestore 100 databases per project, with 5 minutes before an ID is reused; Cloud Tasks may block a deleted queue's name for up to 3 days, so use per-trial queue IDs.

### AWS (background)

Not researched yet. Read aws-bench's setup first: disposable real accounts in an AWS Organization, created with CDK and reset by snapshot and drift checks ([prior-art.md](prior-art.md)).
