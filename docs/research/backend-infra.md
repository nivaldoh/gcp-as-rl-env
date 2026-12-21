# Backend, infrastructure and security engineering: work, benchmarks, task shapes

*Researched 2026-12-21, widening the research beyond data engineering (DE). Sources: angle reports on backend, infrastructure and Terminal-Bench's non-DE tasks, plus gap follow-ups on migrations, Firebase, GCP security, hosting and deep-codebase cruxes, each re-checked claim by claim against primary sources; gap follow-ups win where they disagree. Extends [task-authoring.md](task-authoring.md#choosing-the-crux), [adjacent-benchmarks.md](adjacent-benchmarks.md) and [tasks-and-rewards.md](tasks-and-rewards.md#cloud-operations-tasks). ML and AI engineering are in [ml-ai-engineering.md](ml-ai-engineering.md). Scores, versions and statuses drift; each carries its date.*

*Bare #N is a harbor-framework/terminal-bench issue or PR. TB 4.1 panel cells read G·O·F·Gm: GPT-6.3 Astra in Codex, Opus 5.5 and Fable 5.2 in Claude Code, Gemini 4 Carbon in Antigravity, 5 trials each. "Pre-panel" means no TB 4.1 panel configuration has run the benchmark.*

## Verdict

- **Issue resolution, app-from-spec, repo performance and single-fault SRE are saturated.** SWE-bench Pro V2 is at 99.4%, GSO at 88.2%, MirrorCode at 98.9%, and SREGym-Lite has 8 rows at 100%. Length alone no longer holds either: SWE-Marathon v1.2 runs 56–82% on the panel ([table](#benchmarks-in-late-2026)).
- **TB closes fully specified reliability contracts as too easy.** microservice-pipeline-repair (idempotency, confirms, recovery, redrive) went 6/6 and closed on 2026-11-26 (#1513). Crash recovery, an oversell race, a worker deadlock and replica reconciliation closed the same way. Of 22 TB5 PRs in or near these domains since 2026-09, none merged ([table](#what-saturated-and-what-holds)).
- **TB's non-DE hard tasks are mostly grader defects.** Each of TB 4.1's 22 tasks in GCP-relevant domains (ML, AI engineering, backend, systems, infra, security, frontend) has a reported grader or spec defect. No TB 4.1 task holds on a real-codebase bug without an open verifier defect. The one residual capability signal is uefi-bootkit's incomplete remediations in 2–3 Fable 5.2 trials.
- **Where signal remains, none of it is clean:**
  - evolving apps over dependent changes: VCB 1-100 best 55.16, but graded by a browser agent and an LLM;
  - database incidents under safety rules: DBA-Bench's persistent scenarios at 2/40, objectives code-graded but pre-panel;
  - recovery after partial writes: UndoBench 46.7%, mostly open-weight models;
  - greenfield builds score far below repairs: FDE-Bench 51.3% vs 82.0%, mid-tier models;
  - weak done-checks: in 102 of DeployBench's 181 failures, the agent stopped once a check it chose passed;
  - completeness in defensive security: no model fully remediates a SecRespond range, LLM-judged.
- **In migrations, conversion is automated and proving equivalence is the work.** Opus 5.5 fully passes 72.1% of ScarfBench's Java ports (2026-10-27), and Google's agents claim the translation step. No benchmark grades traffic-replay equivalence, cross-cloud semantics or a cutover under live traffic ([migrations](#migrations-between-services)).
- **Emulator mode fits** stock engines (Postgres for Cloud SQL, Valkey for Memorystore), Cloud Tasks, Pub/Sub, Firebase rules and the Kubernetes API on kwok (a real API server and scheduler over simulated nodes; no pods run). **It can't host** contention tests (the Firestore and Spanner emulators don't model it), `gcloud run deploy`, Cloud SQL connectors, IAM beyond allow policies, real pods under gVisor, or GPUs ([hosting](#hosting-in-both-modes)).
- **For v1,** five shapes use only README Q7's core pool and four also need its optional Cloud SQL. README Q8 names no backend track, so at most they could join its DE fallbacks. None has run the kill test ([shapes](#task-shapes)).

## The work

| Area | What engineers are paid to do in 2026 | Source |
|---|---|---|
| Backend services and data stores | Services and workers on Cloud Run over Cloud SQL, AlloyDB, Memorystore and Firestore; schema changes under traffic; idempotent handlers; moving session state out of monoliths | [Macromill](https://cloud.google.com/blog/ja/topics/customers/macromill-modernizes-its-core-systems-on-google-cloud) |
| Migrations between services and clouds | Parallel runs, dual writes, parity checks and a reversible flip; App Engine bundled services out (1st-gen runtimes lost deploys on 2026-01-31) | [Hermes Germany](https://cloud.google.com/customers/hermes-germany) |
| Platform and release engineering | Shared GKE clusters, service templates, Terraform kits, GitOps, upgrades, a move from one region to many under SOC 2 | [LegalOn](https://speakerdeck.com/toshi0607/continuous-improvement-of-gke-based-application-platform): 50+ services, 200 developers |
| SRE and recovery | Mitigation within runbooks over thousands of services; disaster recovery to a stated RTO and RPO | [MC Sonae](https://cloud.google.com/customers/mc-sonae) |
| Defensive security and data protection | Least privilege, service-account keys, misconfiguration cleanup, detection, erasure | [Datadog 2026](https://www.datadoghq.com/state-of-cloud-security/): 41% of GCP service accounts have active keys created in the past year |
| App backends on Firebase | Security Rules, Auth with tenants and blocking functions, trigger handlers, least-privilege function accounts, App Check | [Firebase](https://firebase.blog/posts/2026/07/three-layer-security) (2026-07-30): rules, service accounts and App Check as three layers |

Project scale and timelines, and Google's dated claims about its own agents for this work, are in [gcp-customer-projects.md](gcp-customer-projects.md#beyond-data-engineering).

## Benchmarks in late 2026

Backend and SWE rows that decide the verdict. The full list is in [reference/benchmarks-beyond-de.csv](reference/benchmarks-beyond-de.csv).

| Benchmark | Grades | Best score (config, date) | Status |
|---|---|---|---|
| [SWE-bench Pro V2](https://arxiv.org/abs/2610.24206) | Issue resolution, 642 tasks + 51 Hard | 99.4% (Opus 5 xhigh, Claude Code, 2026-10); Hard 98.0% | Saturated |
| [GSO](https://github.com/gso-bench/gso-bench.github.io/blob/main/assets/leaderboard.json) | Repo performance, 102 tasks | 88.24% (Fable 5.1 xhigh, OpenHands, 2026-09-27) | Near saturation |
| [Vibe Code Bench](https://www.vals.ai/benchmarks/vibe-code) | App from spec, browser-agent graded | v1.1 93.77% (Fable 5.2, 2026-11-19); v1.1.1 85.22% (GPT-6.3 Astra, 2026-12-20) | Saturated |
| [MirrorCode](https://epoch.ai/benchmarks/mirrorcode) (Epoch) | Reimplement programs, hidden tests | 98.9% (Fable 5.2 max); Opus 5.5 95.6% (2026-12) | Saturated |
| [SWE-Marathon](https://swe-marathon.org) v1.2 | 20 long tasks × 6 trials, binary | G·O·F·Gm 81.7 · 72.5 · 73.3 · 55.8 (2026-11-24) | Saturating |
| [VCB 1-100](https://www.vals.ai/benchmarks/vcb-1-100-v1-1) v1.1 | 10-step app evolution, 50 arcs; stops at the first failed step | 55.16 (GPT-6.2 Astra); Carbon 49.73, GPT-6.3 Astra 49.28, Opus 5.5 30.95 (2026-12-21) | Holds; browser agent plus LLM review |
| [ChainSWE](https://arxiv.org/abs/2607.02606) | 304 chained issues in 54 Python projects | Up to −70% as chains grow (2026-07) | Mid-2026 models |
| [SWE-Gate](https://arxiv.org/abs/2609.04167) | Review rules mined from real PR comments | 34% of test-passing repairs break one (2026-09-03) | Mid-2026 models |
| [BackendForge](https://github.com/PKU-ASE-RISE/BackendForge) | Whole backend from spec + OpenAPI, 56 | 55.4% → 28.6% on agent-hardened tests (GPT-5.5 xhigh, mid-2026) | Model results removed from the repo 2026-09-10 |
| [DBA-Bench](https://arxiv.org/abs/2607.22165) v2 | Database operations on PG16 and TiDB under load: objectives plus safety rules | PG Safe Pass 26.2% (Opus 4.8, 2026-07); persistent scenarios 2/40 (2026-10-10); humans 92.5% on bounded scenarios | Holds; pre-panel, one run each |
| [DDBench](https://github.com/USC-NSL/DDBench) | 60 distributed-system bugs, hidden reproducers | Tier 1 51.6% (Opus 4.6); protocol and recovery 27.7% (n=13) | Early-2026 models |
| [distsys-agent-eval](https://github.com/karthiknarayan01/distsys-agent-eval) | 15 Go services, Maelstrom under partitions | pass^2 1.00 (4 open-weight models, 2026-11) | Saturated |
| [ScarfBench](https://research.ibm.com/blog/ibm-and-kaggle-launch-leaderboard-for-java-framework-migration) | 204 Java framework ports | All-pass 72.1% (Opus 5.5, Claude Code, 2026-10-27); 1 of 204 in the May paper | Closing fast |
| [MigrationBench](https://amazon-science.github.io/MigrationBench/leaderboard/) v3 | Java 8 → 17/21 | 71.67% minimal, 53.33% maximal (Sonnet 4.5, 2026-02) | No late-2026 rows |
| [SusVibes](https://github.com/LeiLiLab/susvibes-leaderboard) | Secure feature work, 186 tasks | 43.5% secure (GPT-5.5, 2026-08-21) | No panel runs |

Infrastructure and security benchmarks are in adjacent-benchmarks.md: [SRE](adjacent-benchmarks.md#sre-kubernetes-and-aiops), [deploy, setup and recovery](adjacent-benchmarks.md#deploy-setup-and-recovery), [networking](adjacent-benchmarks.md#networking) and [cloud security](adjacent-benchmarks.md#cloud-security).

## What saturated and what holds

| Shape | Evidence | Verdict |
|---|---|---|
| Issue resolution, app from spec, repo performance, long tasks | SWE-bench Pro V2, Vibe Code Bench, GSO, MirrorCode, SWE-Marathon ([above](#benchmarks-in-late-2026)) | Saturated |
| Single-fault SRE, sysadmin, router root cause | SREGym-Lite, o11y-bench, NIKA (82–84%); TB 2.1's low infra scores traced to short budgets and broken verifiers | Saturated or close |
| Distributed protocols against a checker | distsys-agent-eval: open-weight models at pass^2 1.00 under Maelstrom partitions | Saturated: Jepsen-style checking alone doesn't keep a task hard |
| TB 4.1's 22 non-DE tasks in GCP-relevant domains (293 of 440 panel trials pass) | bun-sourcemap-leak 0/20 is a rule conflict (#2351, #2886). uefi-bootkit 12/20 (4·5·2·1) has a diff cap (#3013), but Fable's incomplete remediations are real. react-lead-form 12/20 (3·4·5·0) leaves "well-formed" undefined. formal-crypto 12/20 has constant plaintexts (#2660). vba-userform-port (#3050) and nextjs-performance (#3048) were deleted | Grader-driven, except uefi-bootkit's remediation gap |
| TB5 PRs closed as too easy | microservice-pipeline-repair 6/6 (#1513, 2026-11-26); crash-safe-vault 39/39 ×3 (#1127); idaas-expression-dsl 660/660 in 8 min (#2245); budgeted-replica-reconciliation 5/5 (#1969); oversell race (#689), worker deadlock (#544), ORM rewrite (#1082); log-self-healing (#2154); service-recovery "not sure it's hard enough" (#2467). The monolith-decomposition author found the explicit version too easy (#546) | Stated reliability, idempotency and race contracts saturate |
| TB5 PRs closed for other reasons | 402-idempotency 1/9, judged fair, closed for time (#490); lease-fencing-reaper too small (#2480); AI-written or underspecified (#2251, #2266, #2475). Maintainer bar: "isolate what's actually hard… smallest version" (#2877) | No merged evidence either way |
| Evolving apps over dependent changes | VCB 1-100 (LLM-graded), ChainSWE, SWE-Gate | Holds; no clean code-graded panel row |
| Database operations under safety rules | DBA-Bench persistent 2/40; agents clear single blockers but don't recheck earlier repairs | Holds; pre-panel |
| Recovery, greenfield, done-checks | UndoBench, FDE-Bench, DeployBench, TB's terraform-state-migration (#1882) ([deploy and recovery](adjacent-benchmarks.md#deploy-setup-and-recovery)) | Holds as patterns; mid-tier models |
| Durable incident repair | Incident-Arena (2026-09): pass^5 0.328 (GPT-6 Astra); repairs that didn't last in 26.5% of failures, damage left in 41.5% (counted inclusively) | Holds, but its SLI bounds are hidden |

In Incident-Arena, models from different labs fail differently: out-of-scope changes are 20–29% of failures for Claude models (Opus 5, Fable 5.1, Opus 5.5) against 8.7% for GPT-6 Astra, whose most common failure is never declaring done (31.8%; [2610.00648](https://arxiv.org/html/2610.00648), Tables 3 and 13). So a task states the permitted scope and grades it from the proxy log.

The only crux with panel evidence, stated rules over several cutoffs with irreversible commits, is decaying too: AutomationBench's top rose 28 points in 4 months ([what has held](task-authoring.md#what-has-held)).

README Q6 therefore puts idempotency and crash recovery behind a hinted kill test.

## Migrations between services

Benchmarks grade code ports ([ScarfBench, MigrationBench](#benchmarks-in-late-2026)), not behavior across a service change. No IaC-translation or cross-cloud migration benchmark exists. No benchmark grades equivalence by traffic replay: TB's proposal #1908 and [CutoverBench](https://github.com/FiSSel72/cutoverbench) (6 tasks, MIT, no baselines) come closest (2026-12-21). One person's Harbor task, Online Handle Migration (expand/contract while the old binary keeps serving, graded at semantic checkpoints instead of sleeps), has Sonnet 5 at 0/5 (2026-08). Google's guides map the APIs and skip most of the semantics below.

| Source behavior | GCP target | The gap a task can grade |
|---|---|---|
| SQS visibility timeout up to 12 h | Pub/Sub ack deadline 10–600 s per modack ([EOD](https://docs.cloud.google.com/pubsub/docs/exactly-once-delivery)) | Jobs over 10 minutes run twice without lease extension |
| SQS FIFO drops a resend with the same dedup ID within 5 min | A publisher retry gets a new message ID; exactly-once delivery is pull-only and regional | Retried sends apply twice |
| A FIFO group blocks while a message is in flight | A redelivered ordered message redelivers every later message for its key, even acked ones ([ordering](https://docs.cloud.google.com/pubsub/docs/ordering)) | Per-key effects applied twice |
| `maxReceiveCount` is exact | `max_delivery_attempts` 5–100, best effort | "Park after 3 failures" needs counting in the app |
| Lambda async: 2 retries | Eventarc retries for 24 h with no cap, on by default from gcloud and Terraform, off from the Cloud Run console ([retries](https://docs.cloud.google.com/eventarc/docs/retry-events)) | A non-idempotent handler repeats for a day |
| An S3 overwrite emits one ObjectCreated | Cloud Storage emits OBJECT_FINALIZE plus OBJECT_DELETE or ARCHIVE ([notifications](https://docs.cloud.google.com/storage/docs/pubsub-notifications)) | Counters and projections double-count |
| DynamoDB `ConditionExpression` on any attribute | Firestore preconditions on `exists` or `update_time` only | Uniqueness and version checks move into transactions |
| App Engine transactional and named task enqueue | Cloud Tasks has neither; a used name is held up to 24 h, 9 days for `queue.yaml` queues ([migrating](https://docs.cloud.google.com/tasks/docs/migrating)) | Tasks without commits, or lost tasks |
| Memcache `gets`/`cas` | Valkey `WATCH` plus `MULTI`/`EXEC` | Lost updates under contention |
| Cloud SQL for PostgreSQL | AlloyDB through DMS: sequences sync only at promotion, tables without a primary key lose UPDATE and DELETE, default collation `C.UTF-8` ([limits](https://docs.cloud.google.com/database-migration/docs/postgresql-to-alloydb/known-limitations)) | Duplicate keys after promotion; changed sort order |
| PostgreSQL 14–16 | 17: maintenance commands use a safe `search_path`. 18: RESTRICT foreign-key violations raise 23001, not 23503 | Expression indexes fail at the next reindex; error handlers miss |

Ship the AWS source as code plus recorded traces, with golden outputs recorded at authoring time on floci or moto, since LocalStack is now token-gated ([other clouds](emulators.md#other-clouds-background)). floci's fidelity to AWS is unmeasured.

**Cutover grader checklist,** from live-database-cutover's 12 defects ([deleted 2026-12-17](task-authoring.md#why-tb-rejects-tasks), #3052), beyond the general [defect classes](tasks-and-rewards.md#asynchronous-pipeline-replay-and-invariants) (seeded-key probes, hidden client retries, verifier-supplied packages):
- Revoke the source's role after the declared flip, then replay; the legacy database served the whole run (#2398).
- Check foreign keys (#2959); include invalid inputs (#2957).
- Count transport errors as failures (#2395); define staleness and check it per request (#2961).
- Don't grade latency (#2766); accept every valid storage encoding, such as timezone-aware timestamps (#2511).
- Seed restores keep planner statistics (#2396).

## App backends on Firebase

Fidelity facts are in the [catalog](emulator-catalog.md#firebase-local-emulator-suite). What they mean for a task (2026-12-21):
- **Grade rules verdicts, never messages,** and parity-test every graded case on the live Rules API's `projects.test`. Avoid list rules that read `resource.data` until a probe shows whether the emulator's behavior in [#4420](https://github.com/firebase/firebase-tools/issues/4420) differs from production; it may not.
- **Grade access in rules, not in functions:** the Functions emulator accepts forged tokens.
- **Don't grade trigger idempotency.** A grader can re-post events locally, but live mode can't force duplicates, so README Q10 rules it out.
- **The spec bans `getUser` in `beforeSignIn`,** and the grader times blocking functions itself: the emulator waits 60 s where production fails after 7 s.
- **Out of scope:** SQL Connect (one shared session), and AI Logic, App Check, Remote Config, FCM and Crashlytics, which have no emulator.

**Evidence.** [RLS-Bench](https://github.com/devesh16145/rls-bench) (113 Supabase row-level-security tasks; code MIT, tasks CC BY 4.0) is the closest graded analog. Opus 5.5 (medium effort) passes 87% overall but 54% of tier 3, zero-shot with no tools (2026-11). Across models, rules where two policies interact, or that compare a row before and after an update, stay unsolved. Harness feedback lifted a 9B model from 35% to 63% in three tries, so an agent running its own tests may close the gap. supabase-rls-eval is saturated (Sonnet 30/30). Skill2Env's 28 Firebase tasks have no public scores ([prior-art.md](prior-art.md#gcp-closest-existing-work)).

**Best Firebase shape:** rules across document versions, batched writes and tenants ([shape 8](#task-shapes)). The grader generates a hidden allow/deny matrix from a policy model and runs it outside the sandbox with `@firebase/rules-unit-testing`, and live through `projects.test`. Reward 1 needs zero leaks and zero blocks; leaks and blocks are sub-scores. Untested with tools, and fast local feedback may saturate it.

## Defensive security and data protection

**Benchmarks.** Offensive suites are saturated, and no defensive benchmark runs on GCP or gives a clean panel signal. AuthBench, SecRespond, Simbian and TB's iam-policy-maze, okta-impossible-travel and opa-authz-engine are in [adjacent-benchmarks.md](adjacent-benchmarks.md#cloud-security). AuthBench's two-sided grader is the pattern: the workload replay passes, the attack replay fails, then tightness is scored ([least privilege](tasks-and-rewards.md#least-privilege)).

**The crux is completeness:** close every path while every workload keeps working. Evidence is weak: uefi-bootkit's incomplete remediations; Sola's agents on live AWS checked 40 of ~5,000 buckets and claimed all; AuthBench's models over- or under-grant at any effort (mid-2026 models, file policies). Once the spec names every path, the crux shrinks to carefulness: pdf-redactor's agents solve 18 of 22 documents in every run (#2184).

**What an IAM evaluator needs,** beyond the evaluation order and emulator coverage in the [catalog](emulator-catalog.md#security-identity-and-observability):
- `actAs` on attach: 15 of [pathfinding.cloud](https://github.com/DataDog/pathfinding.cloud/tree/main/data/paths/gcp)'s 19 GCP escalation paths need it. [iam-dataset](https://github.com/iann0036/iam-dataset) lists 49 roles that grant it (40 counting documented permissions only); Token Creator is not one.
- Live changes typically take 2 minutes, sometimes 7 or more, and group changes longer ([propagation](https://docs.cloud.google.com/iam/docs/access-change-propagation)), so live graders poll before replaying an exploit.

**Proposed evaluator scope, for [research open question 5](README.md#open-questions-to-settle-early).** It applies after v1; README Q25 keeps IAM ungraded in v1. Only the services a task uses:

| Evaluate in the proxy, both modes | Live-only, fenced in emulator mode |
|---|---|
| Allow policies on resources and the project, with one seeded folder and org; pinned iam-dataset roles plus custom roles; conditions on `resource.name`/`type`/`service`, `request.time` and tags | Deny policies, Principal Access Boundary, Unified Access Policies |
| `actAs` on attach; impersonation (`getAccessToken`, `signBlob`, `signJwt`); key lifecycle; emulated services call as the attached service account | Custom org constraints, VPC-SC, policy tags and data masking |
| Managed org constraints for keys, public access and foreign domains; no token → 401 | Recommender, SCC detectors |

Use CloudBurrow's `internal/iameval` (MIT) only as a differential oracle. Grade only decisions parity-tested against live `testIamPermissions` and Policy Troubleshooter.

**Live retention outlasts any trial** (BigQuery 9–14 days, Cloud Storage soft delete 7 by default; [catalog](emulator-catalog.md#security-identity-and-observability)). An erasure task states these windows as out of scope and grades removal of restore rights instead. Google disables service-account keys it finds in public by default (`iam.serviceAccountKeyExposureResponse`, since 2024-06-16), so a leaked-key task says the leak was private.

**Refusal risk.** Panel models reroute or refuse security work ([cloud security](adjacent-benchmarks.md#cloud-security)). Frame tasks as hardening, let only the grader run exploits, and count refusals apart from failures. README Q6 already bans attack themes.

## Hosting in both modes

The four blockers and their proposed defaults are in [emulators.md](emulators.md#hosting-beyond-data-engineering) and [research open question 10](README.md#open-questions-to-settle-early); live prices in [runtime-and-isolation.md](runtime-and-isolation.md#live-cost-per-trial); Kubernetes options in the [catalog](emulator-catalog.md#kubernetes). What they mean for the shapes below:
- **Cloud SQL shapes (1, 5, 11, 12)** use plain Postgres through a proxy-relayed port. Connectors and `gcloud sql connect` also need the proxy to answer the Cloud SQL handshake, which README Q31 explicitly fences in v1 (using plain Postgres instead; revisit only after v1).
- **Cloud Run shapes (5, 6, 12)** use the grader-built container path and keep `gcloud run deploy` fenced. By default live Cloud Run gives CPU only while serving a request, so work after the response is unreliable, and 10 s after SIGTERM. The grader can mimic both by freezing the local container between requests and sending SIGTERM (untested; [billing](https://docs.cloud.google.com/run/docs/configuring/billing-settings), 2026-12-21). Shape 14 needs traffic splits, which only CloudBurrow serves, on kind.
- **Live cost:** Cloud SQL `db-f1-micro` plus Memorystore `shared-core-nano` fit README Q10's $0.50 per 8-hour trial (about $0.36 together). Spanner at 100 PU (about $0.72) and a GKE cluster ($0.80) don't; both are outside Q7's pool, so v1 is unaffected.
- **GKE shapes:** shape 17 runs on kwok; shape 18 grades policies with `kyverno test` on fixtures, with no cluster; shape 15 needs real pods, so kind where privileged containers run, else live.
- **Recovery shapes (2, 7)** fence BigQuery time travel, snapshots and undelete in both modes. They exist live but not on goccy, so a live agent would have a shortcut.

## Task shapes

Ranked by crux evidence, then fit. Every graded rule is stated ([rules](task-authoring.md#hidden-data-and-stated-rules)); none has run the kill test (3 runs per calibration configuration, dropped above 1 pass in 6). In the v1 column, "core" uses only [README Q7](../../README.md#key-decisions-answer-before-m0)'s core pool (BigQuery, Cloud Storage, Pub/Sub, a Gemini-shaped endpoint) and "optional" needs one of its optional services.

| # | Shape | Crux | Evidence it stays hard | Services | Emulator fit | v1 |
|---|---|---|---|---|---|---|
| 1 | Database incident under safety rules | Clear 2–3 dependent faults (lock pileup, bloat, a runaway migration) under load while stated safety rules hold; recheck earlier repairs; a stated case where no action is right | DBA-Bench persistent 2/40 (mid-2026 models, one run each; no human baseline on persistent scenarios); objectives code-graded, pre-panel | Cloud SQL (Postgres) | Exact: stock Postgres; live instance pre-provisioned | Optional |
| 2 | Restore drill with an RPO | After a grader-caused bad write at a hidden point, restore from exports and the archived event log to the stated recovery point, keeping later legitimate writes | Untested: no RPO-graded drill exists (2026-12-21). Nearest: UndoBench recovery 46.7%, mostly open-weight | BigQuery, Cloud Storage, Pub/Sub | Good, with time travel fenced | Core |
| 3 | Fault-window repair | Fix a consumer fault, then repair exactly the records it damaged ([crux](task-authoring.md#choosing-the-crux)) | Incident-Arena: damage left in 41.5% of failures (inclusive), repairs that didn't last in 26.5%; hidden SLI bounds, so not clean | Pub/Sub, BigQuery, Cloud Storage | Good | Core |
| 4 | Dual-write migration with a parity-gated flip | Backfill plus dual writes, a truthful parity report, and a flip only when parity holds; a stated "don't flip" case | Untested: live-database-cutover's 13/20 came from a grader defect (#3052); Online Handle Migration 0/5 (Sonnet 5 only). Delivery faults alone saturated in #1513 | Pub/Sub, BigQuery, Cloud Storage | Good with a BigQuery target | Core; one idea with [DE seed 6](gcp-customer-projects.md#task-seeds) |
| 5 | Expand/contract release train under live traffic | 3–5 dependent schema and code releases while the original binary keeps serving; every version mix stays correct; contract only after a verified backfill | VCB 1-100 best 55.16, schema migrations hardest in VCB's first version (LLM-graded); Online Handle Migration 0/5; ChainSWE (mid-2026) | Cloud SQL (Postgres), Cloud Run | Exact engine; the grader runs each release | Optional |
| 6 | Least privilege and escalation-path removal | Remove every route from listed principals to admin-equivalent power (`actAs` chains, Token Creator, key creation, custom-role edits) while 3–5 workloads keep running; a privately leaked key as one case | Weak: AuthBench (mid-2026, file policies); uefi-bootkit's incomplete remediations | IAM, IAM Credentials, Cloud Run, Scheduler, Secret Manager, Cloud Storage | Needs the [evaluator](#defensive-security-and-data-protection); live waits 2–7 min | After v1 (Q25) |
| 7 | Irrecoverable de-identification | Remove listed subjects from every reachable copy (derived tables, exports, noncurrent versions, retained messages), keep pseudonymous joins working, remove restore rights where GCP keeps a window | Untested; likely carefulness once every path is named (pdf-redactor, #2184) | BigQuery, Cloud Storage, Pub/Sub | Partial: only CloudBurrow serves the recovery paths; goccy has no time travel; live windows outlast trials | Core, windows stated out of scope; one idea with [DE seed 4](gcp-customer-projects.md#task-seeds) |
| 8 | Firebase rules across versions and tenants | Rules that compare a document before and after an update, batched writes and tenant isolation, against a hidden allow/deny matrix | RLS-Bench tier 3 54%, zero-shot without tools; untested with tools | Firestore, Cloud Storage for Firebase, Auth | Good; `projects.test` live | After v1 |
| 9 | Cost attribution and safe cleanup | Attribute spend from billing exports in the FOCUS schema under stated ownership rules, then delete only orphans; decoys that look orphaned | Untested: no FinOps agent benchmark has model results (2026-12-21); risks clerical work | BigQuery, Cloud Storage, Pub/Sub | Good | Core |
| 10 | Real GCP client-library bug | Fix an open bug in a vendored client under proxy-injected faults. Core-pool candidate: [dbt-adapters#2145](https://github.com/dbt-labs/dbt-adapters/issues/2145) + [#2144](https://github.com/dbt-labs/dbt-adapters/issues/2144) (dbt-bigquery): a forbidden `routines.list` empties the relation cache, so incremental models are rebuilt and lose history, and seeds append; the symptom shows in materialization, the cause in introspection. Others: [go#20995](https://github.com/googleapis/google-cloud-go/issues/20995), [go#21197](https://github.com/googleapis/google-cloud-go/issues/21197) (Spanner transactions), [go#21189](https://github.com/googleapis/google-cloud-go/issues/21189), [go#20952](https://github.com/googleapis/google-cloud-go/issues/20952) (Pub/Sub) | Untested bet: no TB 4.1 task holds on one without a verifier defect; DDBench lifecycle bugs 0/10 on early-2026 models, pre-panel. Fix PRs appear within days; the dbt pair has been open since 2026-08-27, and open PR #2228 fixes routines only (2026-12-21) | BigQuery (dbt), Spanner or Pub/Sub | Deterministic on goccy or the emulators plus proxy faults (403s for dbt); live Spanner over cap | After v1 (Q8: no single-fault repair) |
| 11 | Idempotent order backend with an outbox and rate-limited fan-out | Exactly-once effects under grader kills and redelivery; fan-out within a partner API's stated in-flight cap | Counter-evidence: #1513, #689; #490 at 1/9 closed for time | Cloud SQL, Cloud Tasks, Pub/Sub | Good | Optional; weak, like [DE seed 7](gcp-customer-projects.md#task-seeds) |
| 12 | Multi-replica correctness under contention | N replicas on one database; the grader drives concurrent histories and checks them with Porcupine | Counter-evidence: distsys-agent-eval saturated; oversell race too easy (#689). No benchmark grades isolation anomalies in agent-built backends, though [ACIDRain](https://www.bailis.org/papers/acidrain-sigmod2017.pdf)'s method found 22 verified attacks in 12 eCommerce apps; bun-server-bench's write-skew task is in-memory and unscored (2026-12-21) | Cloud SQL (Postgres), Cloud Run | Postgres only: the Firestore and Spanner emulators don't model contention | Optional; weak |
| 13 | App Engine bundled-services exit | Replace transactional enqueue, named tasks and memcache CAS without losing or doubling a task | None. 1st-gen deploys blocked since 2026-01-31; the exit itself is optional | Datastore, Cloud Tasks, Memorystore | Partial: the aertje Cloud Tasks emulator holds a used task name 1 min vs 24 h live; Memorystore is PSC-only live | After v1 |
| 14 | SLO-gated rollout | Shift traffic in stated steps, gate each on SLOs computed from the request log, roll back on breach | None: no canary-under-traffic benchmark | Cloud Run, Monitoring | Poor: only CloudBurrow splits traffic | After v1 |
| 15 | GKE upgrade readiness | Find and fix what a version upgrade breaks before it happens | [gke-labs' 20 scenarios](https://github.com/gke-labs/kube-agents/tree/main/bench/upgrade-scenarios): 13 reproduced, the Recommender caught 0; no agent scores | GKE | Poor: needs real pods | After v1 |
| 16 | Reachability repair against a flow matrix | Fix firewall rules, routes and DNS so a stated allow/deny matrix holds with zero regressions | Cornetto 49.1% (GPT-5 mini, router configs); no scored GCP VPC benchmark | VPC, Cloud DNS | Poor; live Connectivity Tests $0.15 and 60–600 s each | After v1 |
| 17 | Kueue GPU scheduling on kwok | Quotas, cohorts and preemption so stated jobs land on fake GPU nodes in order | None; Skill2Env's gke-batch-hpc holds 1 unscored Kueue repair among its 5 tasks | GKE (kwok, Kueue, fake-gpu-operator) | API only | After v1 |
| 18 | Admission or org-policy authoring | Policies that block a stated violation set and admit everything else | Against: [Kyverno policy-bench](https://github.com/nirmata/policy-bench)'s earlier 41-task set, 0% bare vs 73.2% with examples (Claude Code, 2026-06), a knowledge gap that docs may close | GKE, Org Policy | `kyverno test` on fixtures; kind exact where privileged; custom org constraints live only | After v1 |

**1. Database incident.** The grader seeds Postgres under steady client load and causes dependent faults, so one fix exposes the next. Breaking a stated safety rule (data loss, a dropped constraint, a primary restart) zeroes the reward. Objectives are structural predicates on end state and the relayed session log (locks held, plan node types, checksums), never latency. Replaying the load afterwards checks that the fix lasts. Emulator and live run the same engine.

**2. Restore drill.** Backups are Cloud Storage exports on a stated schedule, and events are archived to Cloud Storage, since Pub/Sub retention and seek are timing-dependent. Legitimate writers keep running through the incident. The grader recomputes the expected state at the recovery point from its own event log. It also checks that the agent's reported recovery point is the true one, not a clean job status.

**3. Fault-window repair.** Hidden copies vary where the fault window falls and which records it touched. After a restart and a full replay, the store must equal a correct consumer's output: under-repair and over-repair both fail. The grader design is in [task-authoring.md](task-authoring.md#grading-an-asynchronous-pipeline).

**4. Dual-write migration.** Build it as [DE seed 6](gcp-customer-projects.md#task-seeds) with the [cutover checklist](#migrations-between-services) above. The "don't flip" case is stated and shown in visible data; its hidden copy carries a parity gap that a sampled check misses.

**5. Release train.** The grader runs the original binary for the whole trial and each agent release as a container, and pauses the traffic at semantic checkpoints instead of sleeping. Every request is checked against the spec for the version mix live at that moment, and the final schema must be fully contracted.

## Open threads

- **Panel runs of the cleanest outside evidence:** DBA-Bench's persistent scenarios (repo Apache-2.0, paper CC BY-NC-ND) and DDBench's lifecycle bugs (Apache-2.0). In 8 of the 9 tier-1 cases that no top early-2026 model fixed from symptoms alone, state is not carried across, or not reset at, a lifecycle transition, as in Pub/Sub lease and Spanner transaction hand-off bugs. Start with kafka-15170, bookkeeper-2614 and nats-6374, whose oracles are deterministic and CPU-only (ddbench-site data, 2026-12-16). If the panel clears them, shapes 1 and 10 lose their evidence.
- **Pilot two client-library bugs,** the core-pool dbt-adapters#2145 + #2144 (BigQuery) and one of go#20995, go#21197 or [java#14001](https://github.com/googleapis/google-cloud-java/issues/14001), hinted and unhinted, to test the deep-codebase bet before any shape relies on it.
- **M0 probes for shapes 1–5:** Postgres relayed through the proxy in both modes; fences for time travel, snapshots and undelete; a goccy export and load round trip.
- **Evaluator parity:** before any permission task, parity-test the proposed tiers against live `testIamPermissions` (research open question 5).
- **Watch:** a merged TB5 task in these domains; a code-graded VCB 1-100 rerun; AutomationBench's slope; panel scores for Skill2Env, CutoverBench or Online Handle Migration.
