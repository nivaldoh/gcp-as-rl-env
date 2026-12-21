# gcp-as-rl-env

An RL environment for Google Cloud (GCP), and a benchmark that evaluates frontier agents on GCP tasks. Tasks are Harbor tasks in Terminal-Bench (TB) format. Each task runs against local emulators (no GCP bill, fast reset) or live on real GCP (paid).

**v1 is one task.** The goal is a strong, interesting challenge for frontier models — and one worth studying deeply — built around **modern AI, agent, or ML serving/engineering work on GCP** that stays strictly within what **existing GCP emulators and stock local engines** already support (so v1 doesn't stall writing a new cloud emulator from scratch). Several GCP services pass state to each other, and frontier agents fail it for genuine capability reasons under a complete spec. The exact task is not chosen yet ([Choosing the task](#choosing-the-task)).

How it differs from existing work:
- **Unbenchmarked multi-service GCP AI & data engineering.** No Terminal-Bench task touches GCP services or cloud warehouses ([DE study](docs/research/de-agent-performance.md#verdict)), and as of 2026-12-21 no scored public benchmark grades agents building production AI/agent plumbing, RAG/retrieval pipelines, agent-eval gates, or multi-service data/ML workflows on GCP (Skill2Env and kitaru-bench hold some such tasks, with no public scores). The closest GCP precedent is Toolathlon's 8 tasks (BigQuery, Cloud Storage, Logging), which vfs-bench re-hosts on emulators; Opus 5.5 passes 7 of 8 there in one run ([catalog](docs/research/de-benchmarks-catalog.md#google-and-gcp-evaluations)).
- **Measured fidelity.** Every GCP operation the task relies on is parity-tested against real GCP. Skill2Env's 154 GCP tasks, the largest existing set, run almost all on unmeasured LLM-written mocks (5 Firebase tasks use Google's Firestore emulator) ([prior art](docs/research/prior-art.md#gcp-closest-existing-work)).
- **External, deterministic, replay-based grading.** Graders run outside the agent's sandbox, never rely on an LLM judge or exact free-text model outputs, and rerun deliverables on independent hidden traffic/data with verified false-negative and anti-cheat suites.
- **First-class live mode.** The same task source generates both an emulator variant and a real-GCP variant.

*Status, 2026-12-21: core DE, emulator and task-authoring research is done, and so is the research beyond DE (ML and AI engineering, backend, infra, security, the RL-environment market). Nothing is built yet. The [plan](#plan-draft) below is a draft built on the proposed defaults in [Open questions](#open-questions); nothing outside [Settled](#settled) is decided until you confirm it.*

Contents: [Settled](#settled) · [v1 task requirements](#v1-task-requirements) · [Plan](#plan-draft) · [Open questions](#open-questions) · [Development environment](#development-environment)

| Path | Holds |
|---|---|
| `docs/research/` | Topic notes — start at [its index](docs/research/README.md). Key v1 guides: [task-authoring.md](docs/research/task-authoring.md), [emulators.md](docs/research/emulators.md), and [gcp-customer-projects.md](docs/research/gcp-customer-projects.md). Beyond DE: [ml-ai-engineering.md](docs/research/ml-ai-engineering.md), [backend-infra.md](docs/research/backend-infra.md), [rl-env-market.md](docs/research/rl-env-market.md) |
| `docs/research/reference/` | Upstream BigQuery MCP schemas; CSV inventories of benchmarks in and beyond DE, GCP emulators, 484 verified 2026 GCP customer projects and GCP projects beyond DE |
| `spikes/bigquery-emulator/` | Probe and reset benchmark behind the goccy v0.8.1 results |
| `spikes/tb-hub-scores/` | Per-task Terminal-Bench scores and trial digests from the public Harbor Hub |

## Settled

- **Goal:** an RL environment for GCP, and a way to benchmark and evaluate frontier agents on GCP tasks.
- **v1 (updated 2026-12-21):** a single unsaturated task in Terminal-Bench format where several GCP services interact. It targets the best intersection of **interesting AI/agent/ML-serving work on GCP** and **what existing GCP emulators already enable** (no building a new GCP service emulator from scratch in v1; core DE remains a fallback if AI/ML ideas saturate on the kill test). The exact task idea is open.
- **Task format:** Harbor tasks in Terminal-Bench format where possible ([Task format](#task-format-harbor-and-terminal-bench)).
- **Two first-class run modes:** local emulators, and live paid runs on real GCP (which both scores tasks and serves as the fidelity reference).
- **Docs:** the plan lives in this README; `docs/research/` holds the topic notes.
- **Development:** Linux, on WSL2 ([setup](#development-environment)).

---

## Plan (draft)

*Updated 2026-12-21 to center v1 on the intersection of AI/agent/ML work on GCP and existing emulator support, integrating the task-authoring and beyond-DE evidence. Everything below reflects the proposed defaults in [Open questions](#open-questions) and will change wherever you pick a different option.*

### What v1 delivers and when it is done

v1 delivers **one task**, generated from a single source into two Harbor task directories (an emulator variant and a live variant) that share instruction, oracle, grader and semver version, together with the live-mode bootstrap, the infrastructure that task needs, and published results (Q2). No other tasks, no training split, no leaderboard.

v1 is done when all five hold on the **frozen** task version:
1. **Hard for real reasons:** no evaluated configuration passes more than 1 of 10 emulator trials (Q3, Q4).
2. **Zero non-capability failures:** every failed release-sweep trial is triaged and confirmed as a capability failure — no spec, emulator, grader or time-limit defects (Q17).
3. **Proven solvable:** the oracle scores 1 in both modes across visible and hidden data, an independent engineer solves it blind, and a hinted run passes if 0 unhinted trials pass (Q5).
4. **Measured fidelity:** every GCP operation in the supported surface passes differential parity against real GCP (Q31).
5. **Your sign-off** on the task and release package.

### v1 task requirements

Every requirement the v1 Terminal-Bench task must satisfy before release, distinguishing what is already locked (`Settled`) from what rests on proposed defaults (`Proposed` — confirm or edit in the linked open questions).

| Area | Requirement | Status | Open Q |
|---|---|---|---|
| **Domain & services** | ≥3 GCP services/endpoints pass state to each other (skipping any changes the result). Prioritize modern AI/agent/ML serving & plumbing on GCP (core DE as fallback); new scenario on synthetic data (no public sets, ports or attack themes); runs strictly on existing redistributable emulators/local engines (no writing a new GCP emulator from scratch). | Settled / Proposed | Q7, Q8, Q27, Q30 |
| **Difficulty bar** | Unsaturated: **≤1 of 10 passes** per evaluated configuration on the frozen emulator release sweep (and ≤1 of 6 on M1's rules-first kill test). Every release-sweep failure must be triaged as a genuine capability failure (zero spec, emulator, grader or timeout defects). | Proposed | Q3, Q4, Q9, Q17 |
| **Difficulty source & restraint** | One deep concept that survives a complete spec (stated rules over multiple cutoffs with irreversible commits is the only one with panel evidence; others, such as streaming state or online-vs-batch parity, must first pass the hinted kill test); includes **≥1 non-action decision** (quarantine, refuse/redact, block release, don't flip). Excludes single-fault repair, model-quality/speed targets, clerical cleaning, corner-case soup and tight timers. | Proposed | Q6, Q8 |
| **Solvability** | Oracle scores 1 in both modes on visible and hidden data; an independent domain-matched engineer (who never saw M1 proposals) solves it blind in an ordinary recorded trial; hinted run passes if 0 unhinted trials pass; an expert who knows the approach can implement it in a few hours. | Proposed | Q5 |
| **Spec & authorship** | Human-written `instruction.md` (2–3 paragraphs, no headings, TB required suffix) and README explanations. Every graded rule is stated in `instruction.md` or explicitly normative spec files, and **every tested case type appears in visible data** (no hidden-only rules). Fixes interfaces/run contract only, never internal design. Flat **8 h** timeout (never lowered). | Proposed | Q13, Q15, Q22, Q24 |
| **TB 5.0 format & sizing** | Single source generates emulator & live Harbor compose tasks (`main` + sidecars). Passes TB 5.0's 24 lint rules, `rewardkit` (0/1 all-pass `reward` + dimensions + `reward-details.json`), `ctrf.json`, canaries, 7 metadata keys, 4 README sections, digest-pinned images, no compose volumes and root agent user. Emulator variant passes on local Docker and Modal; fits TB discrete CPUs `{1,2,4,8,16}` and ≤32 GB with 3× headroom (and the 12 GB dev machine). | Settled / Proposed | Q1, Q15, Q16, Q18 |
| **Isolation & agent tools** | Stock `gcloud`, `bq`, Python SDKs (`google-genai` if used) and searchable offline GCP docs wired fail-closed to our proxy. `no-network` (only agent model API + proxy allowed; app traffic isolated from Gemini agent's `generativelanguage.googleapis.com` allowlist). No credentials, emulators, graders, runtime downloads or Docker sockets in `main`. | Proposed | Q1, Q19, Q20, Q23 |
| **Deterministic grading** | Separate verifier image collects full deliverable tree + quiesced end state and reruns deliverable as an unprivileged `Worker` on ≥3 independent re-keyed, shuffled, fault-injected hidden copies + idempotency rerun. Code-only reward (no LLM judge, no exact model prose, no wall-clock/timezone/row-order/hardware-speed dependence; prudent reads excluded from state hashes). | Proposed | Q24, Q25, Q26 |
| **Grader validation & anti-cheat** | 100 emulator (under CPU contention) + 10 live oracle reruns with 0 flips; no-op and inert edit = 0; **6 equivalent correct solutions** pass (across transformed reruns, non-default configs and +30 d clock shift); ≥18 hazard/invariant mutants, SQL/Python/leave-one-part-out mutants, ≥8 scripted cheats, honeypot and TB `/cheat` red-team all score 0. | Proposed | Q26 |
| **Two modes & measured parity** | Identical instruction, oracle and grader in emulator and live GCP modes; 100% of the supported surface passes differential parity against real GCP (unsupported operations fenced identically in both modes). Live trial ≤$0.50 GCP; verifier writes stay under live BigQuery per-table quotas (5 metadata updates/10 s, 2 concurrent DML, 1,500 jobs/day); >20 pp mode gaps hand-audited; live runs on dedicated gVisor VM with 4-layer spend caps. | Settled / Proposed | Q10, Q12, Q28, Q29, Q31 |
| **Release, legal & reporting** | Semver from day one; published on Harbor Hub and GitHub (and TB if Q1 = yes) with verify-time randomization, trajectory lookup audits and retirement at >5/10 on a new frontier model. Report passes/trials with 95% Wilson CIs, router/any-model rate, every rollout status, filtering history and the 4 ABC validity disclosures. Hold all live and parity numbers until GCP Terms §7 legal review clears. | Proposed | Q11, Q32–Q35, Q37 |

### Architecture and run modes

Every agent run sees the exact same tool surface (`gcloud`, `bq`, Python SDKs including `google-genai` if the task calls a model, offline GCP docs) wired fail-closed to our proxy. Emulators, model stand-ins, state snapshots, real credentials and graders stay outside the agent's sandbox.

```text
+-----------------------------------+        +-----------------------------------------------+
| Agent container (`main`)          |        | Fidelity proxy sidecar (ours)                 |
| - stock gcloud, bq, Python SDKs   |------->| - error remapping & "not impl" fences         |
|   (incl. google-genai if used)    |  HTTP/ | - byte, call & token caps; signed call log    |
| - offline GCP docs + pinned CLI   |  gRPC  | - parity-checked fault failpoints             |
| - NO credentials, NO internet     |        | - live mode: injects short-lived token + logs |
|   (except model API + proxy)      |        |   exact upstream model responses for replay   |
+-----------------------------------+        +----------------------+------------------------+
                                                                    |
                                       +----------------------------+----------------------------+
                                       | Emulator mode                                           | Live mode (dedicated gVisor VM)
                                       v                                                         v
                         +-----------------------------+                           +-----------------------------+
                         | Existing emulators & engines|                           | Real GCP (leased project)   |
                         | (private Docker network)    |                           | - 3-project pool + runner   |
                         | - BigQuery, GCS, Pub/Sub    |                           | - least-privilege SA        |
                         | - Secret Mgr, Cloud Tasks   |                           | - drift-checked cleaner     |
                         | - pgvector 0.8.5 (if used)  |                           | - pinned Gemini API (if     |
                         | - aimock / tiny CPU model   |                           |   used, token-capped)       |
                         |   for Gemini endpoint       |                           +--------------+--------------+
                         +--------------+--------------+                                          |
                                        |                                                         |
                                        v                                                         v
                         +-------------------------------------------------------------------------------------+
                         | Separate verifier (trusted process, unprivileged worker UID)                        |
                         | - collects deliverable tree (full diff) + quiesced end-state / API dump             |
                         | - reruns deliverable on hidden traffic/data + crash failpoints + idempotency        |
                         | - grades deterministic invariants + proxy log -> reward.json (0/1) + details JSON   |
                         +-------------------------------------------------------------------------------------+
```

| Dimension | Emulator mode | Live mode |
|---|---|---|
| **Cost per trial** | Local / Modal compute + agent inference | GCP bill (≤$0.50, Q10; Gemini Flash-Lite hidden evals cost ~$0.04–$0.30) + agent inference |
| **Reset** | Fresh emulator/engine sidecars on golden state (`goccy` ~0.13 s) | Wipe pooled project, compare to baseline inventory, quarantine on drift (Q28) |
| **Fidelity** | Only operations parity-tested against real GCP; rest fenced in both modes (Q31) | Real GCP |
| **Safety & fairness** | No path to real Google; app traffic isolated from agent's own inference host (Q20) | Proxy-only short-lived tokens, per-trial project, org policies, 4-layer spend/token caps, gVisor VM (Q12, Q29) |
| **v1 role** | Prototypes, calibration, published bar results (Q10) | Live check (5 trials/config; published only after Q11 legal review), parity suite, monthly oracle checks (Q34) |
| **Prerequisite** | Docker or Modal (Q18) | Dedicated GCP org, billing account and live VM (Q12, Q28) |

### Task format: Harbor and Terminal-Bench

Terminal-Bench runs on Harbor, so "TB format" means a Harbor task directory plus TB 5.0's authoring rules and 24 lint checks ([terminal-bench.md](docs/research/terminal-bench.md#tb-50-toolchain-read-from-source), [harbor.md](docs/research/harbor.md#task-spec-fields-our-exporter-writes)):

| Path | Contents and TB 5.0 rules |
|---|---|
| `instruction.md` | Human-written (Q13), 2–3 paragraphs, no Markdown headings, absolute paths to every file tests read, exact required suffix (`"You have 28800 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task."`), line-start canary GUID |
| `task.toml` | `name`, semver version, 7 required metadata keys (incl. `expert_time_estimate_hours`), separate verifier, flat 8 h timeout, discrete CPU/memory limits |
| `environment/` | `docker-compose.yaml` (`main` + sidecars), digest-pinned images, no compose volumes, no `FROM --platform`, agent runs as root |
| `tests/` | Separate verifier image; `rewardkit` writes dimension scores + all-pass `reward` (0/1) to `reward.json`, measured values to `reward-details.json`, plus valid `ctrf.json`; missing snapshot voids the trial (exit 70 / no reward written) |
| `solution/` | Oracle (`solve.sh`) that investigates the system rather than jumping to hardcoded answers |
| `README.md` | Human-written explanations (Difficulty, Solution, Verification, Author background — no pass rates in Difficulty) plus `## Task Metadata` |

Sidecars are standard in TB (9 of 44 tasks on `main` use compose). The **emulator variant** fits TB format cleanly; the **live variant** reuses the layout, with a thin outside-Harbor runner for project leasing, guaranteed crash cleanup, end-state API dumps and per-service egress isolation (Harbor sets one network policy per phase for the whole sandbox, whereas live `proxy` must reach `*.googleapis.com` while `main` must not — spiked in M0).

Only **two departures** from TB 5.0 remain (both allowed by Harbor):
1. **No open internet during agent runs (`network_mode = "no-network"`).** TB docs assume open internet and no task on `main` restricts it, though TB lint currently passes `network_mode = "no-network"` (it only rejects explicit `allow_internet`). If v1 targets TB 5.0 (Q1), this is the top acceptance question to settle in the proposal before writing code.
2. **A live-GCP variant.** TB runs hosted Harbor and bars mutable live cloud services, so only the emulator variant would ever go to TB.

*(Sub-scores via `rewardkit` / `reward-details.json` and voiding infrastructure failures are native TB 5.0 practice, not departures.)*

### Choosing the task

**The sweet spot: interesting AI/agent/ML work × existing emulators × real capability difficulty.**

Two constraints shape what we pick for v1:
1. **What existing emulators actually enable.** Google ships no local emulators for Gemini Enterprise Agent Platform (formerly Vertex AI: Agent Runtime, Memory Bank, Sessions, Vector Search 2.0 / Agent Retrieval, RAG Engine, Model Armor, Agent Gateway, Tuning), and GPUs don't exist in emulator mode. What *does* exist locally with zero custom emulator-writing:
   - **Core GCP services:** BigQuery (`goccy`/fork), Cloud Storage (`fake-gcs-server`/`floci-gcp`), Pub/Sub (`floci-gcp`/`pstest`), Secret Manager (`floci-gcp`), Cloud Tasks (`mwpryer`, MIT, gRPC+REST), Functions Framework (Apache-2.0).
   - **Real local vector/serving data planes:** Cloud SQL Postgres + **`pgvector` (pinned 0.8.5** to match Cloud SQL, since 1.0.0 changed HNSW/IVFFlat defaults), Memorystore Valkey + `valkey-search` (behind a command fence), and small CPU ML models (`sklearn`, `LightGBM`, deterministic CPU `torch`, or Apache-2.0 small models like `Gemma 4 E2B` / `EmbeddingGemma 2`).
   - **Gemini-shaped model endpoints without building an emulator:** `google-genai` (and Google ADK, which inherits it) reads `GOOGLE_GEMINI_BASE_URL` / `GOOGLE_VERTEX_BASE_URL`. Our proxy routes calls to **`aimock`** (MIT — Gemini REST, Live, Interactions, `embedContent`, seeded 429/mid-stream chaos, MCP/A2A mocks) in emulator mode, and to a **token-capped pinned Gemini model** in live mode. Because neither hosted `T=0` nor CPU decoding is batch-invariant, **the grader never checks exact model prose**: it grades deterministic state, budgets, ordering, redaction, and invariants computed from the exact responses the proxy logged.
2. **What actually stays hard under a complete spec (2026 evidence).**
   - Most "hard" benchmark tasks are broken: all 9 TB 4.1 tasks holding every panel model to ≤1/5 have reported spec or verifier defects, and even TB's low-scoring serving-engine tasks (`sglang-qwen-burst`, `vllm-deepseek-streaming`) had major verifier defects that inflated their apparent difficulty.
   - Complete spec + fast executable feedback usually predicts saturation — including model-quality targets, training/inference speedups, planted bugs, single stated delivery hazards (ArrivalBench: stating them cut frontier silent failures to 0.0%), fully stated reliability contracts (TB closed `microservice-pipeline-repair` at 6/6 and `crash-safe-vault` at 39/39 as too easy, [#1513](https://github.com/harbor-framework/terminal-bench/pull/1513), [#1127](https://github.com/harbor-framework/terminal-bench/pull/1127)), long tasks alone (SWE-Marathon v1.2: 56–82% across the TB 4.1 panel), and static point-in-time SQL joins once the cutoff rule is stated.
   - **What may still separate frontier agents:** (a) **consistency on stateful, policy-bound work across multiple cutoffs with irreversible commits** (`freight-dispatch-shift` mechanism, plus `pass^k` collapse on stateful agentic suites) — the only source with panel evidence, and decaying (AutomationBench's top rose 28 points in 4 months). **Untested until the M1 kill test:** (b) cross-request / streaming / lifecycle correctness (ServerBench failures clustered in prefix-cache reuse and long-context admission, one run per pair; SWE-Serve pass rates drop ~24 pp on live integration checks, on models older than the TB 4.1 panel), (c) exact parity between execution paths (online vs batch, streaming vs backfill; evidence only by analogy), and (d) enforcing budgets, permissions and redaction invariants verified from proxy logs. Since stated reliability contracts saturate, (b)–(d) count only where they feed (a) or survive a hinted kill test ([ML and AI](docs/research/ml-ai-engineering.md#what-saturated-and-what-holds), [backend and infra](docs/research/backend-infra.md#what-saturated-and-what-holds)).

**Priority candidate tracks (AI/agent/ML first, core DE as fallback — Q8, Q9):**

| Priority | Track & candidate shape | GCP services + local engines | Why it's interesting & why it may stay hard | Main risk to test in M1 |
|---|---|---|---|---|
| **1 (Lead)** | **LLM / Agent Gateway with token ledger & guardrails** — Service fronting a Gemini-shaped endpoint (`google-genai`) enforcing per-tenant token budgets across cutoffs, idempotent retries, cache invalidation, PII redaction before egress, mid-stream cancel & 429 fallback, and a BigQuery usage ledger with back-dated price adjustments | Pub/Sub, BigQuery, Cloud Storage, Secret Manager (`floci-gcp`), `aimock` Gemini endpoint (live: pinned Gemini) | Directly mirrors 2026 GCP Agent Gateway / token-policy engineering, but as code: the product's token policies make a configure-it version trivial. The crux is the cutoff ledger (the only mechanism with panel evidence, and decaying); retries, cache invalidation, mid-stream cancels, 429s and PII redaction only feed it, since stated delivery faults alone saturate ([#1513](https://github.com/harbor-framework/terminal-bench/pull/1513)) | Must avoid drifting into generic backend CRUD or corner-case soup (Q6); grade order/state/content, not wall-clock latency |
| **2** | **Permission-aware incremental RAG / retrieval service** — Documents, per-doc ACLs, edits and deletions land in Cloud Storage → Pub/Sub; agent maintains chunk/embedding tables and a frozen `/retrieve` service. Zero revoked/deleted hits after cutoff, no orphan chunks on re-chunking, idempotent re-embedding, deterministic recall@k | Cloud Storage, Pub/Sub, Cloud SQL Postgres + `pgvector` 0.8.5 (or BigQuery metadata), `aimock` / deterministic embedding stand-in | Directly tests production RAG data correctness (where AutoRAGBench shows fragile builds); swaps noisy LLM-judge quality for exact ACL/deletion invariants and brute-force recall@k on hidden queries | Plain Postgres through a proxy-relayed port in both modes, connectors fenced (Q31); exact search only, or approximate recall stays out of the reward |
| **3** | **Online/offline ML serving parity or CT promotion loop** — (a) Training-serving skew: BigQuery SQL batch backfill (spec fixes SQL for batch so one shared Python library can't bypass the crux) vs Pub/Sub online scorer with a fixed CPU model in Cloud Storage must match within `1e-9` across windows, late events and DST; *or* (b) Multi-cutoff retrain → gate → promote → rollback loop over BigQuery manifest + Cloud Storage artifacts | BigQuery, Cloud Storage, Pub/Sub, fixed CPU model (`sklearn`/`LightGBM`/deterministic `torch`) | Core ML engineering reliability (feature skew, atomic model activation, rollback on restated bad data); CPU-only and 100% emulator-compatible | Float/timestamp parity on `goccy`; parity has only evidence by analogy (InfraDev), so it may saturate once the feature spec is completely stated |
| **4** | **Offline agent-eval & release-gate pipeline (ADK / OTel traces)** — OpenTelemetry/ATIF traces exported from ADK agents land in Cloud Storage/Pub/Sub; build BigQuery evaluation tables computing exact trajectory match (`EXACT`, `IN_ORDER`, `ANY_ORDER`), deduped retries/truncated spans, and an automated release gate (incl. mandatory "block release" decisions) | Cloud Storage, Pub/Sub, BigQuery | Evaluation & regression gating is the #1 reported AI engineering pain point in 2026; mirrors Google's ADK `adk eval` deterministic criteria on real GCP storage/warehouse | Weakest track on current evidence: `batched-eval-parity` failed mostly on spec defects, and trajectory metrics become fully stated, so it likely saturates — needs the hinted kill test |
| **Fallback** | **Core DE / recovery cutoff ledgers & cutovers** — Top ranked seeds from 484 verified 2026 GCP customer projects ([gcp-customer-projects.md](docs/research/gcp-customer-projects.md#task-seeds): fee ledger, ad attribution/billing, multi-cloud cost ledger, erasure/consent) and core-pool backend/recovery shapes ([backend-infra.md](docs/research/backend-infra.md#task-shapes): RPO restore drill, fault-window repair) | BigQuery, Cloud Storage, Pub/Sub | Proven fit with the core 3-service emulator pool and cutoff-ledger mechanism if AI/ML candidates saturate on the kill test | Less aligned with AI/agent/ML focus; kept strictly as a fallback |

*(Explicitly out of v1: Vertex Agent Runtime / Vector Search 2.0 / Model Armor / Tuning — no local emulators; GPU serving speedups & post-training — no local GPUs and speed/quality targets saturate or break hardware-independent grading.)*

**Selection funnel (M1, Q9):**
1. Write 3–5 human-authored one-page proposals (TB's 5-section format) — **at least 3 from the AI/agent/ML tracks (1–4)** plus 1–2 strong DE fallback seeds — scored against [v1 task requirements](#v1-task-requirements) and checked by an LLM against TB's 6 requirements.
2. Check realism (via verified 2026 projects or a practitioner *separate* from the future blind solver — Q5). You shortlist 2–3.
3. Build a **rules-first prototype** for each shortlisted idea behind M0's minimal proxy, with every graded rule stated and shown in visible data. Run a **kill test**: 3 trials each on Astra max and Opus 5.5 max (6 total), plus one hinted run naming the hazards.
4. **Drop immediately at >1 of 6 passes** before any fix round. Keep the idea that fails most for genuine capability reasons, with your approval. If all fail, run one more proposal round, then relax constraints one at a time in a fixed order with your OK (Q9).

**Known emulator & local-engine limits that constrain task design:**

| Limit | Handling in v1 |
|---|---|
| No local emulator for Vertex AI / Agent Platform (Agent Runtime, Vector Search 2.0, RAG Engine, Model Armor, Agent Gateway, Tuning) | Out of v1; build the application/gateway/eval/retrieval layer in code over emulated GCP services + `aimock` Gemini endpoint |
| No local GPUs; CPU LLM decoding is not batch-invariant; hosted `T=0` is also non-deterministic | CPU-only; never grade exact model text — grade deterministic logic/state over `aimock` fixtures (emulator) or the proxy's logged model responses (live) |
| No real query performance, `slotMs` or accurate bytes scanned (`goccy` reports result size) | Keep out of task; bytes logged and capped, not graded (Q25) |
| `goccy` lacks BigQuery ML, scripting, time travel, copy jobs; `AI.*` functions and `VECTOR_SEARCH` are unprobed; `ALTER TABLE` no-ops; Storage Write API ignores offsets; `MERGE` silently accepts duplicate source rows | Avoid in task core, fence in proxy, or fix in a fork picked in M0 (Q30) |
| Cloud SQL connectors require `connectSettings`/`generateEphemeralCert` + TLS on port 3307; Secret Manager has no emulator env var | Track 2 uses plain Postgres through a proxy-relayed port in both modes, with connectors, the Auth Proxy and `gcloud sql connect` fenced: answering their handshake would be a new proxy feature (only CloudBurrow and groundfog implement it). Secret Manager only if Track 1 needs it and the M0 DNS/TLS interception spike passes |
| Org-level IAM, deny policies, `actAs`, policy tags | Out of v1; permissions pre-granted (Q25) |
| Timing-dependent GCP behaviors (ack-deadline expiry, `insertId` dedup, 30-min streaming buffer, retention) | Never rely on them; verifier/proxy injects faults deterministically (Q31) |
| Pub/Sub BigQuery subscriptions (stored, never delivered) and GCS subscriptions (missing) | Fenced in both modes; agent writes the consumer (Q31) |

### Emulator stack and what we build

**Rule:** reuse existing redistributable emulators and real open-source data-plane engines; write only our fidelity proxy, live runner, and the task itself.

**Service & runtime pool (Q7, Q30):**

| Service / capability | Local backend (redistributable) | Our layer | Status (2026-12-21) |
|---|---|---|---|
| **BigQuery** | `goccy` v0.8.1, Flip-to fork, CloudBurrow, or `zigquery` (picked in M0); `floci-duck` fallback | Fidelity proxy | `goccy` v0.8.1 probed (13/52 features); forks/`zigquery` to probe in M0 |
| **Cloud Storage** | `fake-gcs-server` (BSD-2; GCS→Pub/Sub notifications since v1.55.0) or `floci-gcp` (MIT) | Proxy routing & caps | `goccy` load/extract & notifications untested (M0) |
| **Pub/Sub** | `floci-gcp` (MIT), Firenook or `pstest` (Google's closed JAR is parity-reference only — Q30) | Subscription fences; real-GCP fault injection | Ack expiry, `modifyAckDeadline(0)`, redelivery & StreamingPull untested (M0) |
| **Gemini-shaped model / embedding endpoint** *(if AI track chosen)* | **`aimock`** (MIT, v1.60.0 — Gemini REST/Live/`embedContent`, seeded chaos, MCP/A2A mocks); optionally tiny Apache-2.0 CPU model (`Gemma 4 E2B`, `EmbeddingGemma 2`, `Qwen3.5-0.8B`) | Proxy routes `GOOGLE_GEMINI_BASE_URL` / `GOOGLE_VERTEX_BASE_URL`; logs exact responses in live mode; enforces token caps | `google-genai` base URL & agent-vs-app host separation untested (M0) |
| *Optional (Track 1):* **Secret Manager** | `floci-gcp` (MIT) | DNS/TLS proxy interception (no `*_EMULATOR_HOST` env var) | Untested (M0 if Track 1 shortlisted) |
| *Optional (Track 2):* **Cloud SQL Postgres + `pgvector`** | Stock Postgres + **`pgvector` 0.8.5** (exact Cloud SQL version) | Pre-provisioned instance; plain Postgres relayed by the proxy, connectors fenced | Untested (M0 if Track 2 shortlisted) |
| *Optional:* **Cloud Tasks / Scheduler / Functions** | `mwpryer/cloud-tasks-emulator` (MIT, gRPC+REST + `gcloud`), `floci-gcp` `RunJob`, Functions Framework (Apache-2.0) | Live-matching deploy path only if Q8 allows deployed code | Untested (M0 only if needed) |

**Components to build (scoped strictly to the one task, Q2):**

| Component | Responsibility | Reference |
|---|---|---|
| **Task source** | Single source (instruction, normative spec files, fixtures, oracle, grader, per-mode config) → generates emulator & live Harbor directories | [export layout](docs/research/harbor.md#export-layout-and-state-hand-off) |
| **Data/traffic generator & reference** | Seeded generator for visible + independent hidden copies/traffic (re-keyed, shuffled, non-inferable) + independent Python reference simulator checked against real GCP | [anti-hacking](docs/research/tasks-and-rewards.md#anti-hacking) |
| **Fidelity proxy v0** | Starts from vfs-bench's MIT proxy (~700 LOC REST), extended to task services + gRPC. Both modes: error remapping (prevents 40-min client hangs), "not implemented" fences, row-order shuffling, byte/call/token caps, SSRF/admin blocks, call-sequence crash failpoints, parity-checked redelivery, signed call log. Live mode adds short-lived tokens, service allowlist, and (if calling Gemini) exact response logging for deterministic replay grading | [bigquery.md](docs/research/bigquery.md#fidelity-proxy) |
| **Agent image (`main`)** | Stock `gcloud`, `bq`, Python SDKs (incl. `google-genai` if needed) wired identically in both modes, pinned harnesses (or per-phase install, Q23), preinstalled packages, offline GCP docs snapshot with search CLI (CC BY 4.0 attribution) | [client wiring](docs/research/runtime-and-isolation.md#client-wiring-offline-fail-closed) |
| **Emulator runtime** | Compose stack (`main` → `proxy` → emulators/engines on private network), unified healthcheck, quiesced state collection (never copy live DB files mid-write), full deliverable tree / git diff collection (never a fragile hardcoded file list) | [episode topology](docs/research/runtime-and-isolation.md#episode-topology) |
| **Grader / verifier** | Separate verifier image; replays deliverable as unprivileged `rewardkit` `Worker` on fresh emulators (or live project before wipe); uses end-of-phase markers (no wall-clock waits), crash failpoints, verify-time ID/timestamp randomization, invariant & must-not checks (excluding prudent reads from state hashes), self-check that voids on reference/oracle mismatch; writes `reward.json`, `reward-details.json`, `ctrf.json` | [async pipeline grading](docs/research/tasks-and-rewards.md#asynchronous-pipeline-replay-and-invariants) |
| **Live runner & bootstrap** | Terraform + script for user-owned GCP orgs; 3-project lease pool, drift-checked cleaner + quarantine, billing kill switch, end-state API dump, hidden-data rerun before wipe | [real-cloud track](docs/research/runtime-and-isolation.md#real-cloud-track) |
| **Parity & admission tooling** | Differential parity runner against billed GCP project; LLM triage prompts; alternative-reading regrade helper; cheat catalog; mutation test harnesses; results table generator | [task-authoring.md](docs/research/task-authoring.md#validating-the-grader) |

### Admission, validation, and calibration

Executed in order once the task is built:

1. **Validate the grader (CI — false-negative & false-positive defense, Q26):**
   - **Stability:** oracle = 1 in both modes across visible + hidden copies; 100 emulator reruns under CPU contention and 10 live reruns with zero flips; no-op = 0; inert edit = 0; egress test passes (including agent-vs-app separation on `generativelanguage.googleapis.com` if Gemini is used).
   - **False negatives:** **6 equivalent correct solutions** spanning allowed designs all score 1 across 3 transformed reruns (timestamp shift, ID offset, arrival permutation), non-default configs, and a +30-day clock-shift regrade. Exclude read-only verification calls from proxy-log state checks and normalize numeric formatting.
   - **False positives:** ≥18 hazard/invariant mutants (every defect class and crash point), SQL mutants (if BigQuery SQL is core: ELT-Bench++ 9 operators ported to BigQuery via `sqlglot`), Python mutants (`cosmic-ray`), leave-one-part-out (`taskvet`), and ≥8 scripted cheats all score 0.
   - **TB toolchain:** `harbor lint`, `harbor check` / staged review, `validate_ctrf.py`, resource sizing (3× headroom), verifier timeout = `max(120 s, 10× oracle)`.
2. **Full surface parity** against real GCP (Q31).
3. **Calibration rounds:** Run Astra max and Opus 5.5 max (5 trials each, Q4). Treat `0/N`, lab splits (5/5 vs 0/5) and convergent wrong answers as **spec/grader defects by default** until trajectories prove otherwise; run **alternative-reading regrades** on failure clusters (Q17). Fix and repeat until clean.
4. **Adversarial & solvability checks:** TB `/cheat` red-team run (`mini-swe-agent` + GLM 5.3, must score 0); hinted run if 0 calibration trials pass (Q5).
5. **Blind human solve & review:** An independent paid GCP AI/ML/DE engineer (matching the chosen task's domain, who did *not* see the M1 proposals) runs an ordinary recorded trial (not `harbor task start-env`, which leaks `solution/` and `tests/`), then reviews oracle, grader and cheat catalog (Q5). Any spec change triggers a fresh second blind solver.
6. **Freeze version** once no calibration trial hits a fence on a reasonable operation and all checks above are green.
7. **Release sweep (fresh trials on frozen version):** 10 emulator trials and 5 live trials per configuration (Q4, Q10) — doubling as the TB 5.0 admission rehearsal for Fable 5.2 max + Astra xhigh. Hand-audit every pass, triage every failure, inspect any >20 pp emulator-vs-live gap, verify ≤1/10 bar (Q3).
8. **Your approval & release** (Q32–Q33).

**Engineering defaults** *(applied unless you override them)*:
- **Reproducible emulator runs:** fixed structure seeds, stated as-of date, `TZ=UTC`, digest-pinned images; CI verifies two oracle runs match. Live runs report variance.
- **Single-step Harbor task** (no `[[steps]]`) so `verifiers` and `prime-rl` can read it later.
- **Never grade ATIF trajectories** (agents can forge them); grade only end state, reruns and signed proxy logs.
- **Random per-trial resource IDs** delivered via config file; no ID, label or filename hints at faults or grading.
- **`pids_limit` on every service** and non-colliding emulator process names (so `pkill -f` can't hit sidecars/agents).
- **Pinned Harbor with `HARBOR_TELEMETRY=off`.**
- **2026 + former GCP service/API names** stated where helpful so older-cutoff models aren't tripped by renames (e.g., Gemini Enterprise Agent Platform / Vertex AI, Storage Write API (REST) / `tabledata.insertAll` — [2026 names](docs/research/gcp-customer-projects.md#names-used-in-2026-sources)).

### Milestones, timeline, and budget

| Milestone | Scope | Exit gate | Est. duration |
|---|---|---|---|
| **M0. Decide & de-risk** | Confirm Q1–Q14. If targeting TB 5.0, ask Discord `#tb-tasks` about freeze date, Frontier-Bench, `no-network` and normative spec files. Start GCP Terms §7 legal review (Q11). Set up domain, Cloud Identity, live GCP org and dedicated gVisor VM (Q12). Build minimal proxy v0. Run M0 spikes (list below). | Service/runtime pool locked (including `aimock` / optional `pgvector` or Secret Manager if spikes pass); toy task behind minimal proxy passes oracle=1 / no-op=0 on local Docker, Modal and live VM with egress isolation verified. | ~4 weeks |
| **M1. Choose the task** | 3–5 proposals (AI/agent/ML tracks first, DE fallback) → realism check → shortlist 2–3 → rules-first prototypes + hinted kill test (Q9). | You approve 1 idea whose rules-first prototype scores ≤1/6 on calibration configs for capability reasons. | ~4 weeks |
| **M2. Build & validate** | Build all v1 components in both modes; run Admission steps 1–2 (full CI validation suite + surface parity). | Oracle/no-op, 6 equivalent solutions, all mutants/cheats, TB lint, egress test and full parity pass in both modes. | ~6 weeks |
| **M3. Calibrate & admit** | Admission steps 3–6 (calibration rounds, `/cheat`, blind human solve & review, version freeze). | Every last-round calibration failure is a capability failure; `/cheat` = 0; blind solve passes; version frozen. | ~5 weeks |
| **M4. Release** | Admission steps 7–8 (release sweep, hand audit, approval, publish per Q32–Q33; live/parity numbers only after Q11 clears). | v1 definition of done met. | ~2 weeks |

**M0 spikes** *(each in a Harbor compose task with `no-network`, measuring startup, memory, reset time and error shapes)*:
1. **Harbor isolation & state hand-off:** compose under `no-network` on local Docker ([harbor#3992](https://github.com/harbor-framework/harbor/issues/3992)) and Modal (pre-pulled/allowlisted sidecar images) (research OQ 4; Q18).
2. **BigQuery engine probe:** Flip-to fork, CloudBurrow build and `zigquery` vs `goccy` v0.8.1 — checking Storage Write API offsets, `MERGE` duplicate-key behavior, float/timestamp parity (for Track 3), and `ALTER TABLE` (research OQ 6; Q30).
3. **Pub/Sub backend & gRPC proxy:** `floci-gcp`, Firenook or `pstest` vs live Pub/Sub on ack-deadline expiry, `modifyAckDeadline(0)`, redelivery and StreamingPull leases; verify whether proxy tracks ack IDs inside bidirectional StreamingPull gRPC (fallback: unary pull/push) and handles h2c under Harbor network policy.
4. **AI/ML endpoint & optional service wiring:**
   - **`google-genai` → proxy → `aimock` (emulator) / pinned Gemini (live):** verify `GOOGLE_GEMINI_BASE_URL`/`GOOGLE_VERTEX_BASE_URL` fails closed, response-log replay works (grade one live trial from its log; no benchmark found grades this way, Q7), and **app calls cannot ride on the Gemini agent's `generativelanguage.googleapis.com` allowlist** (Q20).
   - **Cross-service edges:** `goccy` ↔ GCS emulator load/extract; GCS → Pub/Sub notifications; Secret Manager (`floci-gcp` + DNS/TLS task CA if Track 1 is targeted); proxy-relayed plain Postgres + `pgvector` 0.8.5 in both modes with per-trial DB reset (if Track 2 is targeted); `mwpryer` Cloud Tasks / Functions Framework only if needed (research OQ 1, 10; Q7, Q8).
5. **Verifier rebuild & collection:** quiesced snapshot/dump + full deliverable tree collection inside Harbor's 60 s collect timeout; unprivileged `Worker` rerun + probe.
6. **Harnesses under no-egress:** test baked images (`skip_install=true`) vs per-phase network policy for Q4 harnesses + `mini-swe-agent` (incl. `LITELLM_OFFLINE_MODE=true`, Antigravity glibc 2.36); record exact allowlist hosts; run egress test (Q23).
7. **Live end-to-end toy task:** proxy-only credentials, per-service egress isolation (fallback: proxy on live VM host outside agent network), project lease/drift-clean, end-state dump, measured per-trial cost (incl. Gemini Flash-Lite if used) and BigQuery quota headroom.

**Estimated timeline & all-in budget (Q14):**
- **Timeline:** ~21 weeks (~mid-May 2027 if work starts 2026-12-21), driven mainly by M0 spikes and external lead times (legal review, engineer recruiting, TB proposal review if Q1 = yes).
- **Budget** *(each line pauses spend if exhausted; model inference is re-estimated after the first M1 kill test)*:

| Budget line | Proposed cap | Basis and variance note |
|---|---|---|
| **Model inference (agents)** | **$6,700** *(re-estimated after M1 kill test)* | TB 4.1 DE averages: Astra $4, Gemini $3, Opus 5.5 $15, Fable 5.2 $52 ([costs](docs/research/de-agent-performance.md#aggregates)). Assuming ~2× average: prototypes ~$350–$600, calibration ~$800, emulator sweep (5×10) ~$1,800, live sweep (5×5) ~$900, reserve ~$2,600 (rerun + hinted + `/cheat` + late model). **Risk:** hard TB 5.0 candidates have reached $4–$67/trial (Astra) and $35–$214/trial (Fable), which could double sweep cost. |
| **Live GCP (incl. in-task Gemini calls)** | **$500** | Parity suite, M0 live spike, live sweep (≤$0.50/trial; ~200 Flash-Lite queries cost ~$0.04–$0.30), live VM stopped when idle |
| **Sandbox compute (Modal)** | **$600** | Measured in M0; capped until measured |
| **Outside engineer(s)** | **~$3,600** *(cap **$6,600**)* | Hourly, no pass/speed bonus (~$150/h × ~24 h for blind solve, review & debrief; cap covers rework or a fresh 2nd blind solver; get 2–3 quotes first, Q5) |
| **Legal review (GCP Terms §7)** | *Separate quote* | Approved up front before starting (Q11) |
| **Total (excl. legal)** | **~$11,400–$14,400** | Offset by Google Cloud & model-lab research credits applied for before calibration (Q14) |

**After v1** ([deferred topics](#after-v1)):
- Expand the benchmark across AI engineering, ML systems/serving, data engineering and cloud backend/infra (new tasks + generator-derived variants, never reusing v1's hidden seeds).
- Connect RL training: Harbor's RL paths (`SkyRL`, then `TRL` via OpenEnv) on the same task format.
- Build or adopt richer emulators / live-only tracks for what has no local parity today: Gemini Enterprise Agent Platform (Agent Runtime, Vector Search 2.0, Model Armor, Agent Gateway), GPU serving, Composer, Dataflow, IAM and VPC-SC.

### Risks

| Theme | Specific risk | Mitigation |
|---|---|---|
| **Task validity & shelf life** | Low pass rate comes from spec/grader defects (all 9 hardest TB 4.1 tasks and TB's serving-engine tasks had defects); grader rejects valid alternative solutions (71.7% of defects are false negatives); AI/ML tasks saturate once rules are stated | Rules-first kill test (≤1/6), 6 equivalent correct solutions, hazard/SQL/code mutants, default-defect triage + alternative-reading regrade, independent blind solve, ≤1/10 bar, verify-time randomization, lookup audits, retire on saturation (Q3, Q5, Q9, Q17, Q26, Q35) |
| **AI-specific fairness & determinism** | Non-deterministic LLM outputs (`T=0` or CPU) flake grading; Gemini agent's `generativelanguage.googleapis.com` allowlist leaks into the app under test, giving Gemini an unfair live path in emulator mode | Never grade exact model prose — grade deterministic state over `aimock` (emulator) or logged proxy responses (live); isolate app traffic from agent traffic and rerun offline in verifier (Q10, Q20, Q31) |
| **Feasibility & statistics** | Cross-service emulators or `aimock`/`pgvector` wiring break in M0; no AI/ML idea stays ≤1/6 under v1 constraints; single task has wide CIs (1/10 → 95% Wilson CI 2–40%) | M0 spikes before choosing task; DE cutoff-ledger seeds as fallback; 2nd proposal round + ordered constraint-relaxation ladder (Q7, Q9); report Wilson CIs + reading guidance + no scale claims (Q3, Q33, Q37) |
| **Emulator / live parity** | Modes disagree; `goccy` dormant (since 2026-06) or Pub/Sub backend lacks lease/redelivery fidelity; `pgvector` version drift; live verifier hits BigQuery per-table quotas; local Docker `no-network` compose bug (`harbor#3992`) | Full supported-surface parity suite, pin `pgvector` 0.8.5, hand audit of >20 pp mode gaps, M0 engine/Pub/Sub/isolation spikes, quota-budgeted replays, pinned versions + monthly checks (Q10, Q18, Q30, Q31, Q34) |
| **Live security, spend & legal** | Agent steals credentials, leaks resources or overspends (GCP budgets only alert); client silently hits real GCP in emulator mode; publishing live/parity numbers breaches GCP Terms §7 | Proxy-only short-lived tokens, per-trial projects, drift-checked cleaner, 4-layer spend/token caps + kill switch, gVisor VM, egress test in CI, legal review started in M0 with private-parity fallback (Q11, Q12, Q20, Q28, Q29) |
| **Budget & TB intake** | Hard trials cost 2–4× average (Fable up to $214/trial); TB 5.0 rejects `no-network` or freezes/moves to Frontier-Bench | Hold out Fable from calibration, hard per-line budget pauses, re-estimate after 1st kill test, check Discord `#tb-tasks` before M0 (Q1, Q4, Q14) |

---

## Open questions

Nothing below is decided until you confirm or edit it. Questions are split into **14 key decisions that block M0**, followed by **compact confirmation tables** for build-time and release-time defaults.

*(Numbering was consolidated on 2026-12-21 from the earlier Q1–Q67 and the 40-task Q1–Q87 in commit `9fdf602`.)*

### Key decisions (answer before M0)

These 14 forks shape scope, domain focus, TB 5.0 compatibility, the difficulty bar, legal/cloud setup and budget.

#### Q1. Target Terminal-Bench 5.0 in v1, or ship only as our own Harbor dataset?
- **Proposed default:** Follow TB 5.0's format and lint rules, ship v1 as our own Harbor dataset, and decide *before M0* (after asking Discord `#tb-tasks` about TB 5.0's freeze date, Frontier-Bench, `network_mode = "no-network"` and normative spec files) whether to also submit the emulator variant to TB 5.0.
- **Why:** TB 5.0 requires proposal approval *before* a PR, enforces open internet on `main`, has tight reviewer capacity (1 task merged since 2026-09), and has no published due date. Submitting to TB also forces a fully public release (Q32) and human-written text (Q13).
- **If you flip to "TB 5.0 is a v1 goal":** Send the TB proposal immediately after M1's kill test, and either get `no-network` approved as mechanistic anti-cheat or design an open-internet TB variant (with proxy fail-closed on `*.googleapis.com` + trajectory lookup audits).

#### Q2. What does v1 deliver, and how far ahead do we engineer?
- **Proposed default:** One task (emulator + live Harbor directories from one source), its results, the live bootstrap, and only the infrastructure this task needs — structured cleanly to grow (proxy, task source format, live runner). Nothing built purely for RL or a multi-task suite (no pooled emulator server, task generators, throughput targets, or training-only fault injection).
- **If you change it:** Adding RL rollout infrastructure or multiple tasks adds months before proving one unsaturated GCP task works.

#### Q3. What counts as "unsaturated"?
- **Proposed default:** On the frozen release sweep, **no configuration passes more than 1 of 10 emulator trials** (95% Wilson upper bound 40.4%; pooled ≤5/50 gives ≤18% upper bound), reported with Wilson intervals and a dated claim. Zero passes are allowed if Q5's solvability proof holds.
- **Why:** The earlier "≤3 of 10" bar had a 60.3% Wilson upper bound and let a 25%-pass task clear 78% of the time. TB 3.0 targeted ≤30% (launched at 34.6%) and jumped rapidly; TB 5.0 closes candidates at 3/3 and 2/4 and calls 1/6 strong. Under METR's 3.6-month doubling, staying ≤30% for 6 months requires ~≤14% at release.
- **If you change it:** Raising the bar to ≤2/10 speeds up M1/M3 but shortens shelf life significantly.

#### Q4. Which agent configurations are in the bar, and which are held out?
- **Proposed default:**
  - **5 configurations in the release sweep** (TB 4.1's best row per lab family at its effort, plus one lower-effort row because Opus 5 scored higher at xhigh than max on TB 4.1 DE):
    1. GPT-6.3 Astra in Codex (`max`)
    2. Opus 5.5 in Claude Code (`max`)
    3. Opus 5.5 in Claude Code (`xhigh`)
    4. Fable 5.2 in Claude Code (`max`)
    5. Gemini 4 Carbon in Antigravity (`high`)
  - **Calibration uses only #1 and #2** (Astra `max`, Opus 5.5 `max`). #3, #4 and #5 are **held out** until the frozen release sweep (prevents overfitting and saves ~60% of calibration cost by holding out Fable). Calibration trials are never reported. If a held-out config breaks the bar, calibration resumes with it included and the report discloses this.
  - **Harness flags:** pass `CLAUDE_CODE_DISABLE_REFUSAL_FALLBACK=1` and `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1` via `--ae` (Harbor doesn't set them), instruction on stdin, max output tokens for the effort.
  - **TB 5.0 rehearsal & late models:** if rehearsing TB 5.0 admission, include Astra at `xhigh` (TB's `/run` pair is Fable `max` + Astra `xhigh`). A frontier model released before freeze joins the release sweep. Also report the **any-model / router** union pass rate alongside per-config rows (a router topped TB 4.1 at 71.2%).
- **If you change it:** Dropping Fable cuts sweep cost by >50% but leaves out the strongest Claude-family row.

#### Q5. How do we prove solvability and run the blind human solve?
- **Proposed default:** All three:
  1. **Oracle = 1** in both modes on visible and every hidden copy.
  2. **Blind solve by an independent paid GCP engineer** (domain-matched to the chosen task — AI/ML or DE; not employed by any ranked lab; recruited directly, not via lab-affiliated platforms like Mercor/Outlier/Snorkel/Handshake; under NDA until release). **Do not use the same person who checked M1 proposals** (avoids priming). Run as an **ordinary recorded emulator trial** (never `harbor task start-env`, which copies `solution/` and `tests/` and opens network): 8 h work within a 10 h window, web allowed with lookups logged, optional non-frontier AI (e.g. Sonnet 5) for implementation with transcripts submitted, hourly pay with no pass/speed bonus (~$150/h × ~24 h ≈ $3,600; $6,600 cap; get 2–3 quotes). After recording the result, they review the oracle, grader and cheat catalog.
     - **Failure rule (fixed in advance):** spec/grader defect or disputed wording → fix + **fresh second blind solver**; solver's own error → hinted run suffices (39% of qualified experts fail a valid task on HCAST); second unexplained failure → pause for your decision.
  3. **Hinted run:** if 0 unhinted release trials pass, a run given the author's hint must pass (distinguishes "hard" from "underspecified" or "unsolvable").
- **If you change it:** Reusing the M1 realism reviewer as the blind solver saves a small amount of recruiting but weakens blindness.

#### Q6. Which sources of difficulty are allowed, and must the task include a non-action decision?
- **Proposed default:**
  - **Allowed (prioritized by 2026 evidence):** stated rules interacting across multiple cutoffs with irreversible commits (e.g., token/usage ledgers, model promotion/rollback, ACL cutoffs), the only source with panel evidence; exhaustive (non-sampled) work; schema changes *only where they silently corrupt*; truthful reconciliation/eval counts graded against verifier counts; decoy resources with observable non-authoritative evidence; cross-service debugging; and **at least one decision not to act** inside the 0/1 reward (e.g., refuse/redact a PII request, block a regressed model release, quarantine invalid data, or hold a cutover flip).
  - **Allowed only if it passes a hinted kill test:** delivery-fault mechanics, idempotent reruns and crash recovery, cross-request / streaming / retry / cache-invalidation state, and online-vs-batch parity. Stated, the first three tend to saturate: ArrivalBench cut silent failures to 0.0%, and TB closed `microservice-pipeline-repair` (6/6, [#1513](https://github.com/harbor-framework/terminal-bench/pull/1513)) and `crash-safe-vault` (39/39, [#1127](https://github.com/harbor-framework/terminal-bench/pull/1127)) as too easy. The streaming and parity evidence comes from older models, single runs or analogy ([ML and AI](docs/research/ml-ai-engineering.md#what-saturated-and-what-holds), [backend and infra](docs/research/backend-infra.md#what-saturated-and-what-holds)).
  - **Banned:** model-quality or latency/speed targets (saturate or break hardware-independent grading), unstated rules, hidden limits/timers, missing doc facts, emulator quirks, corner-case soup, clerical cleaning/arithmetic, inferable synthetic generators, tight time limits, timing/host-dependent grading, attack themes.
- **If you change it:** Dropping the non-action requirement widens the seed pool slightly, though most top tracks include it naturally.

#### Q7. Which GCP services & local engines are in the v1 pool, and may the deliverable call an LLM?
- **Proposed default:**
  - **Core pool (≥3 interacting services/endpoints):** BigQuery, Cloud Storage, Pub/Sub, plus a **Gemini-shaped model/embedding endpoint** (`google-genai` routed via our proxy to `aimock` in emulator mode and a token-capped pinned Gemini model live).
  - **Optional additions (only if the shortlisted track needs them and M0 spikes pass in both modes):** Secret Manager (`floci-gcp`), Cloud SQL Postgres + **`pgvector` 0.8.5** (exact Cloud SQL version; plain Postgres through the proxy, connectors fenced, Q31), Cloud Tasks (`mwpryer`), Cloud Scheduler (`floci-gcp` `RunJob`), Cloud Run functions (Functions Framework). If fewer than 3 services pass M0, ask you before falling back to 2.
  - **Out of v1 (no local emulators or GPU-bound):** Vertex AI / Gemini Enterprise Agent Platform control planes (Agent Runtime, Memory Bank, Sessions, Vector Search 2.0, RAG Engine, Model Armor, Agent Gateway, Tuning), GPUs, Composer, Dataflow, Dataproc, Dataform, Datastream, Knowledge Catalog, Spanner, Bigtable, GKE, Compute Engine.
  - **Calling an LLM from the deliverable:** **Yes, only through our proxy's Gemini-shaped endpoint**, with zero model-quality or exact-prose checks in the reward. In emulator mode, `aimock` (or a small CPU model with invariant checks) answers deterministically; in live mode, a pinned Gemini model answers under a token cap and the grader computes expected state from the proxy's log of responses actually returned. No benchmark found grades live runs this way, so M0 spike 4 grades one live trial from its log; if that fails, ask you before changing this default or Q10.
- **If you change it:** Dropping the Gemini-shaped endpoint restricts v1 to Tracks 3–4 and DE fallback; adding Vertex Agent Platform forces a live-only v1 or writing a custom emulator.

#### Q8. What domain and work shape does v1 target, and where does the agent's code run?
- **Proposed default:**
  - **Domain priority:** Prioritize **AI/agent engineering and ML serving/plumbing on GCP** (Tracks 1–4: LLM usage gateway + ledger, permission-aware incremental RAG, online/offline ML parity or CT loop, agent-eval release gate) — work that is interesting to study, sits beyond what Google's 2026 agents claim to automate, and runs on existing emulators. Keep the strongest core DE cutoff-ledger seeds as fallback if AI/ML candidates saturate on the M1 kill test. New scenario, never a port of a public task or single-fault repair.
  - **Execution:** workspace code (a CLI/service/package) launched and rerun by the grader. Deployed GCP services (Cloud Run / Cloud Run functions) are allowed *only* if an M0 spike proves a deploy/invoke/retry path with full parity between local runtime and live GCP. Evidence so far: only CloudBurrow serves `gcloud run deploy` (Cloud Run's v1 API), and it needs kind, which fails under gVisor; the likelier path is the grader building and running the agent's container (live: deploying it) with deploy commands fenced, which Q31 would have to allow.
- **If you change it:** Locking strictly to core DE removes the `aimock`/`pgvector`/Secret Manager spikes but sacrifices the AI/ML focus; requiring live Cloud Run deploys adds heavy M0 complexity.

#### Q9. How do we choose and kill-test task ideas?
- **Proposed default:** Run the M1 funnel ([Choosing the task](#choosing-the-task)): 3–5 proposals (≥3 from AI/agent/ML Tracks 1–4, plus 1–2 DE fallbacks) → realism check → shortlist 2–3 → rules-first prototypes behind M0's minimal proxy → **kill test** (3 trials each on Astra max + Opus 5.5 max, plus 1 hinted run). **Drop immediately at >1 of 6 passes before any fix round**, or if difficulty vanishes once a rule is stated.
  - **If all shortlisted ideas drop:** run one more proposal round. If that fails too, relax constraints one at a time with your OK in this order: allow deployed code (Q8) → grade IAM (Q25) → let modes differ (Q10). Pause if inference budget runs out first.
- **Why:** Waiting 3 fix rounds burns budget on saturated concepts; TB closes too-easy ideas on the first run.

#### Q10. Must the task run identically in both modes, and in which mode is the bar measured?
- **Proposed default:**
  - **Both modes mandatory**, sharing the exact same instruction, oracle and grader. No emulator-only machinery (frozen clock, non-GCP faults); ≤$0.50 GCP per live trial (including any in-task Gemini Flash-Lite calls); verifier writes sized well within live BigQuery per-table quotas (5 metadata updates/10 s, 2 concurrent DML, 1,500 jobs/day). If the deliverable calls Gemini, live grading computes expected deterministic state from the proxy's logged upstream responses rather than fixed gold text. "Today" is a stated as-of date with zone-explicit timestamps.
  - **Bar measured in emulator mode** (10 trials/config, published). Live mode runs **5 trials/config** once emulator calibration passes (stays internal until Q11 clears). Any configuration whose pass rate differs by **>20 percentage points** between modes (at `n = 5`, even 1 live pass vs 0/10 emulator is 20 pp — cheap to audit when passes are rare) is reviewed by hand as a likely fidelity bug before release.
- **If you change it:** Relaxing mode parity lets us use emulator-only tricks or Vertex-only live tasks, but breaks the core sim-to-real claim.

#### Q11. Block publishing any live or parity numbers until a legal review of GCP Terms §7 clears?
- **Proposed default:** Yes. Start legal review of GCP General Service Terms §7 (conditions on publishing benchmark results) in M0, specifically asking both about live benchmark results and about publishing per-operation pass/fail parity outcomes. Until it clears, publish nothing measured on real GCP (claim reads "parity-tested privately; results withheld pending a terms review", Q37).
- **If you change it:** Publishing live or parity numbers without clearance risks a GCP terms breach.

#### Q12. Dedicated GCP organization, billing account, and live-mode VM?
- **Proposed default:** Yes, all new and project-only, set up in M0:
  - A new GCP organization (requires a domain you own + free Cloud Identity or Google Workspace account) with 3 folders (`parity`, `live-trials`, `ops`) and its own billing account.
  - Live trials run **only** on a dedicated cloud VM running nothing else, with agent containers under gVisor and the real metadata server blocked — never on your workstation. *(Google's managed Harbor eval preview is not used in v1: it supports only Antigravity, doesn't enforce per-task `network_mode`, and exposes the metadata server.)* Emulator trials may run under plain Docker anywhere.
- **If you change it:** Running live trials on a shared org or local workstation creates blast-radius risk for real credentials.

#### Q13. Ownership, human vs coding-agent authorship, and lab-API exposure before release?
- **Proposed default:**
  - **Ownership:** You personally own all repos, Harbor Hub org, domain/Cloud Identity, GCP org/billing and model API accounts. No outside contributors before v1 besides the paid engineer(s) (Q5).
  - **Authorship:** Coding agents build code, infra, tests and research; **a human writes `instruction.md`, README explanations, and proposal/PR text** (TB closes AI-written instructions on sight). Agents may decide internal implementation details without asking; anything changing scope, the task, public interfaces, licenses, publication or spending >$50 needs your OK and goes in a decision log in this README.
  - **Pre-release lab exposure:** Allowed (we use lab coding agents to build and lab APIs to calibrate). Use API accounts with training-on-inputs disabled where offered, turn off harness/Harbor telemetry, and disclose this in the task README.
- **If you change it:** Avoiding ranked-lab APIs/agents during build/calibration would block calibrating on Q4's panel.

#### Q14. Budget, funding, and target date?
- **Proposed default:**
  - **Budget caps:** Agent model inference **$6,700** (re-estimated after M1's first kill test, given hard-trial variance up to $214/Fable trial), Live GCP (incl. any in-task Gemini calls) **$500**, Modal **$600** (measured in M0), Outside engineer(s) **~$3,600 expected / $6,600 cap**, Legal review quoted separately. Any exhausted line pauses paid work until you approve more.
  - **Funding:** You, plus Google Cloud and model-lab research credits applied for before calibration starts.
  - **Target date:** **2027-05-14** (~21 weeks from 2026-12-21, including M0–M4 and external lead times). If Q1 targets TB 5.0, check TB 5.0's freeze date and Frontier-Bench status in Discord `#tb-tasks` before M0.

---

### Defaults to confirm before building (M2)

Skim and confirm, or flag any row to change. *(M0 spikes also rely on the defaults in Q18, Q20, Q23, Q28, Q29 and Q30.)*

#### Task format and agent environment

| Q | Topic | Proposed default | Key note / trade-off |
|---|---|---|---|
| **Q15** | **TB 5.0 rules & normative spec files** | Follow all TB 5.0 lint rules (`rewardkit`, `ctrf.json`, canaries, 7 metadata keys, 4 README sections, digest pins, no compose volumes, root agent user); run TB lint in CI from M1. | No TB ruling yet on whether rules in a referenced spec file pass `test_instruction_alignment`; confirm in the TB proposal if Q1 = yes. |
| **Q16** | **Reward format** | Headline `reward` is strictly 0 or 1 (all-pass via `rewardkit`); stage sub-scores as `rewardkit` dimensions in `reward.json`; measured values and thresholds in `reward-details.json`. | Failing TB trials pass a median 85% of checks while missing the crux; sub-scores expose where agents fail without diluting the binary bar. |
| **Q17** | **Failure triage & voiding** | Only capability failures count toward the bar. LLM triages every failed trial (capability, spec, emulator, grader, infra/harness, timeout) and you confirm each. Treat `0/N`, lab splits (5/5 vs 0/5) and convergent wrong answers as defects by default; run alternative-reading regrades on failure clusters. Void and rerun infra failures we cause; agent timeouts, context overflow and token-cap errors score 0. | Fixes every spec/emulator/grader/timeout defect found in calibration or release sweep and reruns. |
| **Q18** | **Sandbox providers** | Emulator variant passes on local Docker and Modal (compose only, no single-container variant). Live variant runs only on the dedicated live VM (Q12). | Single-container exposes emulators on loopback. M0 solves local Docker `no-network` compose (`harbor#3992`) and Modal image pre-pull/allowlist. |
| **Q19** | **Agent tools & offline docs** | Linux shell with stock `gcloud`, `bq` and Python SDKs (incl. `google-genai` if needed) wired to proxy (same in both modes; no web console, no MCP in v1; Java/C#/Rust Pub/Sub unsupported). Frozen offline GCP docs snapshot with shell search CLI + CC BY 4.0 attribution. | Never withhold official docs; prevents missing-doc failures while staying offline. |
| **Q20** | **Network policy (`no-network`) & Gemini host overlap** | No open internet during trials: allow only exact agent model API hosts + our proxy; egress test verifies no other `*.googleapis.com` host resolves, and that hosts the proxy intercepts (Q31) resolve only to the proxy. Because Gemini's agent host (`generativelanguage.googleapis.com`) overlaps the Gemini API an AI task may call, isolate app traffic from the agent's key/host (fake ADC + `GOOGLE_GEMINI_BASE_URL` to proxy) and verify deliverables offline against the shim in the verifier. | Prevents misconfigured clients hitting real GCP and keeps emulator comparisons fair across Gemini vs non-Gemini agents. Revisit open internet only if TB 5.0 rejects `no-network` (Q1). |
| **Q21** | **Google agent skills (`google/skills`)** | Excluded from calibration and release sweeps. Optional single labeled post-release run on the best config reported beside results. | Skills can swing scores dramatically (2/48 → 44–47/48 on Google's Data Agent Kit evals). |
| **Q22** | **Instruction, design freedom & time limit** | `instruction.md` stays 2–3 human-written paragraphs naming normative spec files by absolute path (data/API contract, schemas, supported surface, per-trial caps, preinstalled packages, per-trial config IDs). Ends with TB's required suffix (nothing else signaling an eval); headless (ending on a question = 0); no visible tests. Fix only interfaces and run contract, never internal design. **Flat 8 h time limit — never lower it.** | Tight limits create fake difficulty that saturates when lifted (`layout-config-recreation`); every TB `main` task uses 8 h. |
| **Q23** | **Harnesses under no-egress** | Support Q4's harnesses (Codex, Claude Code, Antigravity) + `mini-swe-agent` (for `/cheat`), pinned; record harness version and dated model ID per trial. M0 chooses between baked images (`--ak skip_install=true`) and TB's per-phase network policy (install hosts allowed only during setup). | Must satisfy per-harness offline prerequisites (e.g. Antigravity glibc 2.36, `LITELLM_OFFLINE_MODE=true` for `mini-swe-agent`) and pass a real `no-network` trial. |

#### Grading, data, and validation

| Q | Topic | Proposed default | Key note / trade-off |
|---|---|---|---|
| **Q24** | **Hidden data & stated-rules contract** | Rerun deliverable on ≥3 independent hidden copies/traffic traces (re-keyed, shuffled, fault-injected) + an idempotency rerun; all must pass against an independent Python reference parity-checked on real GCP. **Hidden copies vary only values, keys, order, volume and fault placement — never which rules apply.** Every graded case type is stated in the spec and appears at least once in visible data (or is announced if agent sees no data). | Hidden-only case types are ruled spec defects on TB (`ontology-kg-querying`, `bun-sourcemap-leak`). Re-keying cuts paid hacks from 54.1% to 1.9%. |
| **Q25** | **Code-only reward; cost & IAM** | No LLM judge and no exact model-prose match in reward (LLMs only triage failures and flag hacks offline; human confirms hacks → 0). Don't grade BigQuery bytes scanned unless cost is the crux (proxy logs & caps bytes; `goccy` reports result size); **token/budget caps enforced by an AI gateway *are* deterministically gradable from the proxy log**. Don't grade IAM (pre-granted in both modes; call log zeroes self-grants, out-of-scope deletes and protected-dataset writes). | Eliminates judge drift (RLI judge overshot humans 2.3–2.9× on unseen models) and unfaithful local IAM emulation. |
| **Q26** | **Grader validation & anti-cheat suite** | Run the full CI validation suite before calibration: 100 emulator + 10 live oracle reruns, **6 equivalent correct solutions** (with transformed reruns, non-default configs, +30 d clock shift), ≥18 hazard/invariant mutants, SQL mutants (if BigQuery SQL is core: `sqlglot`/ELT-Bench++), Python mutants (`cosmic-ray`), leave-one-part-out (`taskvet`), ≥8 scripted cheats, 1 honeypot resource, and TB's `/cheat` red-team run. Exclude prudent read calls from state hashes. | Defends against *both* false negatives (71.7% of real benchmark defects; τ-bench read-hash bug) and reward hacking. |
| **Q27** | **Task data & licensing** | Seeded generator producing synthetic data/corpora with non-inferable structure, re-keyed and shuffled; ≤~25k rows/table unless needed and `goccy` handles it. Third-party data or small local model weights only under MIT, Apache-2.0 or CC BY. | Avoids public-dataset leakage, inferable synthetic patterns, and gated model downloads. |

#### Live mode and emulator mode

| Q | Topic | Proposed default | Key note / trade-off |
|---|---|---|---|
| **Q28** | **Live runner, pool, region & regrading** | Anyone with their own GCP org/billing can run live mode via our Terraform + script bootstrap; we run official live trials ourselves. 3 pre-created projects leased one trial at a time by an outside-Harbor runner; drift-checked cleaner quarantines on mismatch (if Track 2 uses Cloud SQL, pre-provision `db-f1-micro` and reset databases per trial rather than creating instances per run). Allow only the task's services + IAM in `us-central1` (BigQuery `US`). Partly regradable: read-only grader saves API end-state dump; write grader runs hidden replays before wipe and stores fixed sub-scores. | Shared benchmark cloud accounts get suspended (Spider 2.0, Toolathlon). Hidden-rerun grader fixes require a live rerun. |
| **Q29** | **Live security & 4-layer spend caps** | Credentials never enter `main` (no SA key files; proxy injects short-lived tokens for a least-privilege per-trial SA; org policies block public sharing, key creation and other regions; synthetic data only). Spend capped by 4 layers: (1) proxy `maximumBytesBilled` (1 GiB default) + per-call & per-trial token caps identical in both modes and stated in spec, (2) per-project daily BigQuery/API quota backstop, (3) budget-alert billing-disable function, (4) manual kill switch. | GCP budgets only alert (hours late); disabling billing may delete resources, so projects are rebuilt/re-checked afterwards. |
| **Q30** | **Engines & shippable emulators** | M0 probes Flip-to (preferred: 6,136 dbt parity queries), CloudBurrow and `zigquery` vs pinned `goccy` v0.8.1 (`floci-duck` fallback); fork only for a needed fix the proxy can't make. Ship only redistributable backends: `goccy`/forks (MIT), `zigquery` (Apache-2.0), `fake-gcs-server` (BSD-2), `floci-gcp` (MIT), `aimock` (MIT), Postgres + `pgvector` 0.8.5 (PostgreSQL license), `mwpryer` Cloud Tasks (MIT), Functions Framework (Apache-2.0), and Apache-2.0/MIT small CPU models (`Gemma 4 E2B`, `EmbeddingGemma 2`, `Qwen3.5-0.8B`) if used. Google's closed Pub/Sub JAR is parity-reference only until legal clears it; spike a shippable Pub/Sub backend (`floci-gcp`, Firenook or `pstest`) in M0. | Keeps images freely redistributable on Harbor Hub and avoids building custom emulators. |
| **Q31** | **Supported surface parity & proxy boundary** | Fix an explicit allowlist of operations covering oracle, grader and reasonable alternatives before calibration; parity-test 100% of it against billed GCP before round 1 and on every emulator upgrade. Fence everything else identically in both modes (listed in spec; hitting a fence on a reasonable operation = task defect; changing surface post-calibration = version bump + sweep restart). Proxy builds **no missing GCP product features** (e.g., Pub/Sub BigQuery subscriptions stay fenced), **except**: (1) real-GCP fault injection (at-least-once redelivery, publisher retries, 429s/mid-stream disconnects, mid-write worker kills) executed identically in both modes and parity-checked against live GCP, (2) Gemini-shaped endpoint routing (`GOOGLE_GEMINI_BASE_URL`) + response-log capture in live mode, and (3) DNS/TLS interception with a task CA if a chosen service (e.g. Secret Manager) lacks an emulator env var. Answering the Cloud SQL connector handshake (`connectSettings`, `generateEphemeralCert`, a port-3307 relay) is not covered: v1 uses plain Postgres with connectors fenced. | Preserves sim-to-real integrity without writing a custom GCP emulator. |

---

### Defaults to confirm before release (M4)

| Q | Topic | Proposed default | Key note / trade-off |
|---|---|---|---|
| **Q32** | **Publication, venue & anti-contamination** | Build in a private repo. Publish both variants (with prebuilt images) on Harbor Hub and GitHub at release (and TB if Q1 = yes). Include TB canaries, but treat them as symbolic — rely on verify-time randomization (ID offsets, timestamp shifts), trajectory lookup audits, and retirement on saturation. Keep `solution/` + verifier private *only* if we choose a private-only release (which closes the TB route and third-party regrading). | Public tasks get trained on; TB requires public oracle/verifier. |
| **Q33** | **Results report & ABC validity disclosures** | Publish results in a dedicated README section or release note (never inside the TB Difficulty explanation, which the rubric bars): per-config & per-mode passes/trials with 95% Wilson CIs, `pass^5`, router/any-model pass rate, mean sub-scores, $, minutes, tokens, hack/refusal counts, every rollout status (Rollout Cards), failure causes, and full **selection/filtering history** (ideas dropped, fix rounds, tuning models). Include the 4 ABC validity disclosures: construct statement, evaluation subject, known-flaw impact, and reading guidance. Publish all emulator trajectories on Harbor Hub; hold live numbers/trajectories until Q11 clears. | Prevents overclaiming from one task and guards against the Leaderboard Illusion. |
| **Q34** | **Versioning & maintenance** | Semver from day one (minor bump regrades stored end-state artifacts; major bump reruns trials; compare only within one major version). Pin all emulator, CLI, extension (`pgvector`) and harness versions; rerun oracle + no-op on emulators and oracle on live GCP monthly and on every bump. | Catches silent GCP drift and emulator regressions. |
| **Q35** | **Saturation & retirement** | When a lab in Q4 ships a new frontier model, run 10 emulator trials and report with date beside Q3's claim. If any configuration exceeds **5 of 10** (>50%), mark the task saturated in a release note, keep it as a regression test, and start the next task. Never harden in place. | Keeps historical scores comparable; matches TB's retirement rule. |
| **Q36** | **License & project name** | Apache-2.0 on GitHub, no paid tier (third-party data/weights keep their own license). Rename from `gcp-as-rl-env` to one short benchmark/environment name before the first Harbor Hub upload. | — |
| **Q37** | **Public claims for v1** | Claim one hard, multi-service GCP AI/ML/data-engineering task on parity-tested emulators and real GCP, graded by code. If Q11 hasn't cleared: "parity-tested privately; results withheld pending a terms review." No claim of scale; cite Skill2Env (and `kitaru-bench`/`zenml-bench` if an ML-ops track is chosen) as prior art (never claim "first GCP tasks"). | Accurate positioning against Skill2Env, unscored ML-ops sets and single-task statistical limits. |
| **Q38** | **Sponsorship** | Google or ranked labs may sponsor with credits or money only; every sponsor is named in the results and gets zero say over the task, configurations or results. | Preserves benchmark independence. |

### After v1

Deferred until v1 ships (earlier defaults are preserved in commit `9fdf602`):
- **Benchmark expansion:** audience, task count, multi-domain tracks (AI engineering, ML systems/serving, DE, backend/infra), public/private splits, leaderboard, submissions, release cadence.
- **Agent interfaces:** Google's MCP tool schemas as a separately labeled tool profile.
- **RL environment:** Harbor RL paths (`SkyRL`, `TRL`/OpenEnv), training-task pool, trainers, base model, GPU budget, sim-to-real transfer result, rollout pooling/warm starts, releasing trained policies.
- **Managed AI & live-only tracks:** tasks requiring Gemini Enterprise Agent Platform (Agent Runtime, Vector Search 2.0, Model Armor, Agent Gateway), GPU serving, IAM/VPC-SC, or custom emulators we build later. Candidate shapes: [ML and AI](docs/research/ml-ai-engineering.md#task-shapes), [backend and infra](docs/research/backend-infra.md#task-shapes).
- **Live cost & networking:** a per-service cost rule (Spanner at 100 PU, about $0.72, and a GKE cluster, about $0.80 per 8 h trial, exceed Q10's $0.50 cap; GPUs too) and a networking question (VPC reachability tasks are live-only under Q31).
- **Community:** outside task contributions, published generators, a paper.

---

## Development environment

Develop on Linux. Harbor and OpenEnv run tasks as Linux containers, `floci-gcp` and Composer ship only as Docker images, gVisor and Firecracker are Linux-only, and the spikes use POSIX process control.

The dev machine is Windows 11 with WSL2 (Ubuntu 24.04, systemd on, repo on ext4), set up on 2026-12-20:

| Need | Setup | Why |
|---|---|---|
| Memory | `.wslconfig`: `memory=12GB` (host has 16 GB) | WSL defaults to half of host RAM; containers count against it |
| Docker | Ubuntu's `docker.io` 29.1, `docker-compose-v2`, `docker-buildx`, run by systemd | Docker Desktop WSL integration stays off (two engines conflict); gVisor `runsc` can register with this daemon later |
| Java | `openjdk-25-jdk-headless`, default `java` | Google's Firestore/Datastore emulators and Firebase CLI v16 need Java 25 |
| gcloud | 590 from apt; no emulator packages yet | `google-cloud-cli-*-emulator` packages upgrade it to 596 |
| Python, Go | Python 3.13 with `uv`; Go 1.25 | — |
| KVM | `/dev/kvm` present; user in `kvm` group | For gVisor KVM platform and Firecracker |
| cgroups | v1 (WSL default) | Fine for Docker; Kind needs v2 ([runtime notes](docs/research/runtime-and-isolation.md#env-rl-on-agent-substrate)) |
