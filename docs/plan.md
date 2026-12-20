# Project plan

*Draft, 2026-12-20. Proposals drawn from the [research notes](research/README.md); nothing is built yet. Open decisions are listed at the end.*

## Goal

An open-source RL training and eval environment in which LLM agents do real GCP work (build, repair and operate data pipelines first) against local emulators, with automatic graders. The first slice is BigQuery data engineering; multi-service pipelines and other GCP operations follow.

What sets it apart from existing work:
- **Measured fidelity.** Every operation a task uses passes parity tests against real GCP. The largest GCP task set, Skill2Env's 154 tasks, runs on per-task LLM-written mocks with unmeasured fidelity ([prior art](research/prior-art.md#gcp-closest-existing-work)).
- **GCP data-engineering coverage.** No public benchmark executes dbt or Dataform on BigQuery, Pub/Sub or Dataflow streaming, Composer operations, bytes-billed cost or governance ([unbenchmarked work](research/de-benchmarks.md#unbenchmarked-data-engineering-work)).
- **Graders that hold up:** end-state checks outside the sandbox, replay on hidden data, and every graded rule stated in the instruction. Spec gaps and grader defects cause most low scores on today's DE tasks ([DE study](research/de-agent-performance.md#why-agents-fail)).

## Why emulators, not real GCP

RL needs thousands of cheap, isolated episodes that each start from a known state. Real cloud fails on each count:

| Need | Real cloud | Emulator |
|---|---|---|
| Cost | A 3-run Snowflake sweep of data-eng-bench costs 6–9 warehouse-hours | Local compute only |
| Reset | Rebuild or clean up resources | goccy: restore a golden SQLite file, ~0.13 s |
| Availability | Spider 2.0's shared Snowflake account (2026-08) and Toolathlon's eval service (2026-12) were suspended | Pinned, local |
| Safety | Real credentials can delete, leak or overspend; Credential Access Boundaries can't narrow BigQuery access | No path to real Google if clients are wired fail-closed |

Real GCP keeps two roles: the oracle for fidelity tests, and a small production-mode eval track ([real-cloud track](research/runtime-and-isolation.md#real-cloud-track)).

## Build or reuse

**Rule: assemble existing emulators; write only control-plane mocks and our own proxy.**
- Control planes (create, read, update, delete) are cheap to mock: Google's Config Connector mocks cover ~150 services, and MockMaster generates a REST mock from a spec for under $0.20. A documentation-built Compute Engine emulator matched real GCP on 95.6% of error classes but only 73.4% of resulting states, so even these need measuring ([mocks](research/emulators.md#mocks-tooling-and-watch-list)).
- Data planes (query engines, streaming semantics, Spark) are not worth rewriting: reuse real engines. floci-gcp's hand-written GoogleSQL-to-DuckDB translator is ~21k lines and still accepts SQL that BigQuery rejects, while goccy runs Google's own GoogleSQL analyzer ([options](research/bigquery.md#options-compared)).

Coverage for data-engineering work:

| Work | Backend | We add | Status |
|---|---|---|---|
| BigQuery SQL, DDL/DML, loads | goccy v0.8.1, pinned | Fidelity proxy | Probed: 13 of 52 features fully work, some silently wrong ([results](research/bigquery.md#goccy-v081-hands-on-results)) |
| dbt on BigQuery | goccy via dbt-bigquery's `api_endpoint` | Proxy recomputes `statementType` (goccy reports `SELECT`) | Blocked until the proxy does; untested |
| Cloud Storage | fake-gcs-server or floci-gcp | — | goccy reading `gs://` from floci-gcp untested |
| Pub/Sub, event triggers | floci-gcp; Google's emulator as reference | Fence documented gaps | Untested here (floci-gcp needs Docker, Google's emulator a newer JDK) |
| Dataflow | Beam Prism runner (binary pre-staged; it has no Pub/Sub I/O) | Mocked Dataflow job API | Untested |
| Composer (Airflow) | composer-local-dev (Google's images) | Credential and endpoint fences: it mounts the host's gcloud credentials, and Airflow's BigQuery cursor reaches real BigQuery | Needs Docker; untested |
| IAM, policy tags | floci-gcp enforce mode (a subset, skipped without a Floci-issued token); none in goccy | IAM evaluator in the proxy | Not built |
| Dataproc, Dataform | Local Spark with Google's BigQuery and Storage connectors; the Dataform CLI (`compile` is offline; `run` writes metadata to real Knowledge Catalog, and goccy v0.8.1 fails on the DDL and `MERGE` it generates). Control-plane APIs only in CloudBurrow, JaisCloud (Dataproc) and KCC's CRUD mocks | Mocked control planes; fences | Untested |

Backend details: [emulators.md](research/emulators.md#coverage-by-service) and the [catalog](research/emulator-catalog.md).

## What we build

| Component | What it does | Design |
|---|---|---|
| Fidelity proxy | Remaps errors to BigQuery's, fences unsupported features with "not implemented", models bytes billed, evaluates IAM, journals every call for graders. Start from vfs-bench's MIT proxy (~700 lines) | [bigquery.md](research/bigquery.md#fidelity-proxy) |
| Fidelity suite | Offline first: Config Connector's ~1,870 recorded HTTP traces (1,721 paired real-GCP and mock logs) and Flip-to's 6,136 dbt queries with real BigQuery answers. Then 200–500 differential checks on a cost-capped real project | [bigquery.md](research/bigquery.md#fidelity-strategy-sim-to-real) |
| Episode runtime | Fresh state per episode, agent sandbox with tools only, graders and gold outside it, clients that fail instead of falling back to real Google | [runtime-and-isolation.md](research/runtime-and-isolation.md) |
| Tasks | Port existing sets in a fixed order, then synthesize from seeded data and by breaking working setups | [port order](research/tasks-and-rewards.md#port-order-bigquery-data-tasks), [synthesis](research/tasks-and-rewards.md#synthetic-task-pipeline) |
| Graders | End-state diff through the APIs, replay on hidden data, collateral checks, cost scored only when correct | [reward recipes](research/tasks-and-rewards.md#reward-recipes) |
| Interfaces | OpenEnv server for training, Harbor export for evals, thin `verifiers` adapter; agent tools mirror Google's (`gcloud`, `bq`, client libraries, MCP schemas) | [env-frameworks.md](research/env-frameworks.md), [export layout](research/harbor.md#export-layout-and-state-hand-off), [agent-interface.md](research/agent-interface.md) |
| Task QA | Admission suite on every task (oracle passes, no-op fails, cheat trial, two labs and two harnesses) | [design-checklist.md](research/design-checklist.md) |

## Milestones

**M0. Unblock and decide.**
- Enable Docker in WSL; floci-gcp and Composer need it. Install a Java 25 JDK for Google's Firestore and Datastore emulators and Firebase CLI v16 (this machine has Java 8).
- Run the floci-gcp spike and the BigQuery engine-lineage probe ([open questions](research/README.md#open-questions-to-settle-early) 1 and 6).
- Exit: an engine choice for BigQuery, and floci-gcp measured on one pipeline task.

**M1. BigQuery data-engineering slice.**
- Proxy v0; offline fidelity pass; golden-copy reset; fail-closed client wiring.
- 20–50 tasks: the Toolathlon/vfs-bench tasks, a re-audited subset of Spider 2.0-Lite's BigQuery split, and synthesized DE tasks (MERGE/SCD, loads, schema evolution; dbt once the proxy fix lands).
- Graders: end state, hidden-data replay, collateral checks.
- Harbor export and OpenEnv server; baseline runs with models from at least two labs in at least two harnesses.
- Exit: every task passes admission; every operation a task uses passes parity; baseline scores are neither 0 nor saturated.

**M2. Multi-service pipelines.**
- Cloud Storage → Pub/Sub → Cloud Run on floci-gcp (Functions Framework as the push target); Composer DAG tasks; Beam streaming with late, duplicate and retried delivery in the grader.
- Differential suite on a cost-capped real GCP project ([open question](research/README.md#open-questions-to-settle-early) 8).
- Exit: the same admission and parity bar as M1, across services.

**M3. Training and transfer.**
- RL runs on the M1–M2 tasks through the OpenEnv server.
- Evaluate trained policies on the real-BigQuery track, to check that gains transfer off the emulator.
- Exit: a measured train-on-emulator, test-on-real result.

**Later:** the other GCP operations families (provisioning, repair, permissions, IaC, security response; [taxonomy](research/tasks-and-rewards.md#taxonomy)), and Dataproc or Dataform once their local runtimes pass parity.

## Limits of the emulator track

| Not faithfully available locally | Handling |
|---|---|
| Real query performance and slot use (goccy reports no `slotMs`) | Score cost by modeled bytes billed only |
| BigQuery ML, scripting control flow, time travel, `ALTER`, copy jobs | Fence in the proxy with "not implemented" |
| Org-level IAM, folders, deny policies, `actAs` | Out of v1, or evaluate in the proxy ([open question](research/README.md#open-questions-to-settle-early) 5) |
| Latency, quotas, rate limits | Inject seeded faults from the proxy ([checklist item 13](research/design-checklist.md#fidelity-sim-to-real)) |
| Cloud Functions and Cloud Tasks execution in floci-gcp (stored only) | Functions Framework and the Cloud Tasks emulator as HTTP targets |

## Risks

| Risk | Mitigation |
|---|---|
| Emulators diverge from GCP, so agents learn wrong behavior | Admit only operations that pass parity; fence the rest loudly |
| goccy upstream is dormant (since 2026-06) | Pin it; keep the engine swappable behind the REST v2 contract |
| Most third-party emulators are young, one-person and partly agent-written; floci-gcp changes fast (two releases a month) | Pin versions, re-run parity on every upgrade, keep one adapter per backend ([emulators.md](research/emulators.md#risks-across-emulators)) |
| A client or emulator silently reaches real GCP (unsupported variables, emulator-to-emulator calls, runtime downloads) | Fail-closed wiring, no credentials in the sandbox, and an egress test in CI ([wiring](research/runtime-and-isolation.md#client-wiring-offline-fail-closed)) |
| Emulator licenses: closed JARs with no license file; proprietary emulators (Spanner and AlloyDB Omni, LocalCloud) bar publishing benchmark results, and LocalStack's terms bar benchmarking | Keep closed JARs and proprietary emulators out of published images until [open question](research/README.md#open-questions-to-settle-early) 9 is settled; legal review before publishing fidelity scores |
| Skill2Env covers GCP first, at larger scale | Compete on measured fidelity; run its tasks on our emulators ([open question](research/README.md#open-questions-to-settle-early) 7) |
| Task and grader defects (Terminal-Bench found them in 15–45% of reviewed tasks) | Admission CI, every graded rule in the instruction, audits of public splits |
| Training gains don't transfer to real GCP | The M3 transfer check |
| Public tasks and data were seen in pretraining, or can't be redistributed | Public-derived tasks are training-only; eval splits use regenerated data ([decisions](research/tasks-and-rewards.md#tasks-data-and-rewards)) |

## Decisions needed

- BigQuery engine: pinned goccy, the Flip-to fork, CloudBurrow's build, zigquery or our own fork (open question 6).
- Real-GCP budget for parity tests and the eval track (open question 8).
- Which permission tasks v1 hosts (open question 5).
- Whether multi-service DE (M2) or the other operations families come right after M1.
