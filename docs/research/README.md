# Research: cloud platforms as RL environments, on local emulators

*Investigated 2026-12-19; the EvalBench, Harbor, Terminal-Bench and env-rl deep dives, the study of agents on data-engineering (DE) tasks, the DE benchmark landscape and the GCP emulator survey on 2026-12-20; task authoring, 2026 GCP customer projects, and the widening beyond DE (ML engineering, applied ML, AI engineering, backend, infrastructure, security, app backends, the RL-environment market) on 2026-12-21. Facts are as of those dates; star counts, versions and statuses drift. Key claims were re-checked independently.*

**Scope.** Multi-service GCP environments on local emulators. BigQuery, the first slice, is kept as a service deep dive ([bigquery.md](bigquery.md)). Other clouds (AWS, Azure, OCI, Alibaba) are not targets for now. They and adjacent benchmark families (SRE, IaC, security, tool use) are tracked as background. v1 now leads with AI, agent and ML-serving work on GCP that existing emulators support, with core DE as the fallback ([README Q8](../../README.md#key-decisions-answer-before-m0)); the notes beyond DE are listed [below](#beyond-data-engineering).

## Verdict: does an open-source GCP-as-an-RL-env exist?

**No.** No dedicated, reusable open-source RL environment for GCP or BigQuery exists on shared, fidelity-tested emulators. The major RL registries (Prime Intellect Hub, Hugging Face Spaces, Harbor Hub, OpenEnv, NeMo Gym, SkyRL, …) hold no GCP environment on emulators: their GCP entries need a real project, run on per-task mocks (Skill2Env on Harbor Hub) or are GCP in name only. The closest work:
- [vfs-bench](https://github.com/agentvfs/vfs-bench): 8 Toolathlon GCP tasks on goccy's BigQuery emulator. [DTAP](https://github.com/AI-secure/DecodingTrust-Agent-Platform): 3 red-team tasks on a seeded emulator with BigQuery MCP tools. [NovaMart Bench](https://github.com/susnato/novamart-bench): one data estate on bqemulator or real BigQuery, with a parity harness.
- [Skill2Env](https://github.com/NVlabs/Skill2Env) (NVIDIA): 154 LLM-generated Harbor tasks from Google's Cloud and Firebase skills, almost all on their own LLM-written mocks (5 Firebase tasks run Google's Firestore emulator). It includes offline doubles for Agent Platform, the Gemini API, Model Armor, Kueue and Private Service Connect, and has no public scores ([prior-art.md](prior-art.md)). The largest GCP task set, with unmeasured fidelity: the main positioning risk.
- Everything else is eval-only on a real GCP project (Toolathlon, Spider 2.0-Lite and other BigQuery text-to-SQL sets, EvalBench, gcloud-harbor-task-skill), on simple shared mocks (LOCA-bench, infrafactory), Kubernetes-level on GKE, or GCP in name only.

The only published RL on a real cloud's operations is Alibaba's [AliyunConsoleAgent](https://arxiv.org/abs/2606.09447): GRPO on the real Alibaba Cloud console, rewarded from audit logs. Google's published BigQuery-agent RL recipe (Gemma 4) trains on SQLite stand-ins.

Cloud, infrastructure and ML-ops environments with real fidelity are scarce: infra is about 0.45% of Harbor Hub tasks, most of the rest are toy simulators, and no public vendor catalog lists DevOps, SRE or DE (2026-12). High-fidelity GCP operations are a gap in supply; no public source measures labs' demand for them ([rl-env-market.md](rl-env-market.md#verdict)).

AWS has no mature RL environment either: [aws-bench](https://github.com/aws-bench/aws-bench), Amazon's benchmark, is eval-only on real accounts, and [aws-rl-env](https://github.com/UdayKiranPadhy/aws-rl-env) is hobby scale with no license.

Details are in [prior-art.md](prior-art.md). What we plan to build from this, in what order, and the questions still open: the [top-level README](../../README.md#plan-draft).

## Recommended stack

| Layer | Choice | Why / where |
|---|---|---|
| Backends | [floci-gcp](https://github.com/floci-io/floci-gcp) for multi-service tasks, goccy for BigQuery SQL, Google's emulators for single-service tasks and as fidelity references, and specialists that execute what floci-gcp doesn't (Functions Framework, the Cloud Tasks emulator, Beam runners) | Google's `gcloud` emulators cover only five services, plus the Firebase suite; few emulators authenticate callers and none evaluates IAM faithfully. → [emulators.md](emulators.md), [catalog](emulator-catalog.md). floci-gcp is not yet tested hands-on (open question 1) |
| Episode reset | Fresh emulator state per episode: a reset endpoint or restart (floci-gcp, Google's emulators), or a golden-file copy (goccy, ~0.13 s) | Long-lived goccy processes leaked memory and slowed down, and leftover state adds reward noise; only goccy's reset is measured so far. On a Substrate cluster, env-rl's golden snapshots and forks do the same at fleet scale. → [checklist item 16](design-checklist.md#determinism-isolation-and-throughput), [emulators.md](emulators.md#backend-specifics-for-rl-use), [env-rl](runtime-and-isolation.md#env-rl-on-agent-substrate) |
| Fidelity | Admit only tasks whose operations pass our differential parity suite against real GCP, modeled on the AWS Emulator's fidelity tests. A fidelity proxy remaps errors and fences unsupported features | → [checklist items 11–12](design-checklist.md#fidelity-sim-to-real), [emulators.md](emulators.md#backend-specifics-for-rl-use), [BigQuery proxy](bigquery.md#fidelity-proxy) |
| Isolation | The agent sees only the tools; emulators, state files and graders sit outside its sandbox. Every client is wired fail-closed, with an egress test | Several clients silently fall back to the real cloud. → [runtime-and-isolation.md](runtime-and-isolation.md) |
| Agent tools | Mirror Google's official tools: `gcloud`, `bq` and client libraries, wired to our proxy in both modes. Google's MCP tool schemas come after v1 as a separately labeled tool profile ([README](../../README.md#after-v1)). The interface itself is a task variable | Google's hosted MCP servers always call real Google Cloud, and the interface alone moves success. → [agent-interface.md](agent-interface.md#action-spaces-for-the-whole-api) |
| Env interface | Harbor task directories in Terminal-Bench format are the task format (settled 2026-12-20). RL training reads them through Harbor's RL paths or a pooled OpenEnv `MCPEnvironment` server (open, after v1: [README](../../README.md#after-v1)). Prime Intellect's `verifiers` reads them through its `HarborTaskset` | Reaches TRL, SkyRL, NeMo Gym, rLLM, prime-rl, Harbor and the managed venues (GKE, Gemini platform, Foundry). → [env-frameworks.md](env-frameworks.md), [export layout](harbor.md#export-layout-and-state-hand-off) |
| Tasks | v1 is one new multi-service task, not a port, on AI, agent or ML-serving work over existing emulators, with core DE as the fallback ([README Q8](../../README.md#key-decisions-answer-before-m0)). Public tasks may be in pretraining data, and Opus 5.5 already passes 7 of vfs-bench's 8 GCP tasks. After v1: GCP operations tasks (build, wire, repair, clean up, deploy, IaC, security response, Firebase rules), with data/SQL (BigQuery) as one family. Port the Toolathlon/vfs-bench GCP tasks first, adapt aws-bench and harbor-cloudops designs, seed from `google/skills`, GCP Terraform corpora, privilege-escalation labs and misconfiguration rule catalogs, then synthesize more by breaking working setups. Shapes beyond DE: [ML and AI](ml-ai-engineering.md#task-shapes), [backend and infra](backend-infra.md#task-shapes) | Adjacent SRE, IaC and security benchmarks have almost no GCP tasks. In every domain studied, a complete spec plus fast feedback usually predicts saturation, so the same kill test applies. → [tasks-and-rewards.md](tasks-and-rewards.md), [port order](tasks-and-rewards.md#port-order-bigquery-data-tasks), [adjacent-benchmarks.md](adjacent-benchmarks.md) |
| Rewards | Terminal, correctness-gated graders outside the sandbox that check end state through the emulator's APIs, plus pipeline probes, collateral checks and audit-log rules over the proxy's journal. Terraform gets a lifecycle ladder; permission tasks run only where IAM is enforced faithfully (our proxy or the backend) | → [tasks-and-rewards.md](tasks-and-rewards.md#reward-recipes), [design-checklist.md](design-checklist.md) |
| Task QA | Admit each task only after oracle = 1, no-op = 0, frontier runs for difficulty, a cheat trial with an open-weights red-team model and LLM triage of failures (underspecified vs hard). Version tasks under Harbor's semver rule (`harbor run --diff`, used by Terminal-Bench) and store emulator snapshots, so grader fixes regrade old trials without rerunning the agent | Admission follows Terminal-Bench's process. Its failures are the warning: shared-container grading was defeated on all 89 TB2 tasks, and audits found defects in 45% of TB 4.0 tasks after review. Most near-zero scores on its DE tasks come from unstated semantics, not difficulty. → [terminal-bench.md](terminal-bench.md#lessons-for-gcp-tasks), [harbor.md](harbor.md#verdict-for-our-export), [DE study](de-agent-performance.md), [checklist item 21](design-checklist.md#difficulty-data-and-splits) |
| Ground truth | Live mode, settled 2026-12-20 as a first-class mode: tasks also run on real GCP, for parity tests and live results, published only after a legal review of GCP's terms ([README Q11](../../README.md#key-decisions-answer-before-m0)). GCP budgets only alert, so spend is capped by our own controls ([README Q29](../../README.md#defaults-to-confirm-before-building-m2)) | → [runtime-and-isolation.md](runtime-and-isolation.md#real-cloud-track) |

## Index

### Landscape

| Note | Contents |
|---|---|
| [prior-art.md](prior-art.md) | Closest GCP work, Google's own pieces, other clouds; registries checked; positioning; research lines and patterns to copy |
| [adjacent-benchmarks.md](adjacent-benchmarks.md) | SRE/Kubernetes, IaC, cloud-security and tool-use benchmarks: designs, graders, costs, lessons for GCP tasks |
| [de-benchmarks.md](de-benchmarks.md) | DE benchmarks 2017–2026: what was benchmarked and how, GCP coverage by service, patterns, lessons, unbenchmarked work |
| [de-benchmarks-catalog.md](de-benchmarks-catalog.md) | Notable DE benchmarks by family: scope, grading, results, defects |

### Building the environment

| Note | Contents |
|---|---|
| [emulators.md](emulators.md) | GCP emulators overview: coverage by service and maker, backends compared (floci-gcp, Google's emulators, the Firebase suite, goccy), specialists, how they connect, shared risks, other clouds, mocks; new-emulator checklist; backend specifics for RL use |
| [emulator-catalog.md](emulator-catalog.md) | Every GCP emulator, local runtime and mock found, by family: maker, license, platform, gaps, bugs, reset, risks; services with no local option |
| [bigquery.md](bigquery.md) | BigQuery: emulator options, hands-on results for goccy v0.8.1, operating model, fidelity proxy, sim-to-real strategy |
| [runtime-and-isolation.md](runtime-and-isolation.md) | Episode topology, where training and eval run (managed venues, env-rl), fail-closed client wiring, real-GCP safety controls |
| [agent-interface.md](agent-interface.md) | Official tool surfaces per cloud, action spaces for the whole API, the BigQuery MCP server in detail, facade duties, docs to mirror |
| [env-frameworks.md](env-frameworks.md) | OpenEnv, Harbor, verifiers, NeMo Gym, SkyRL and TRL compared; reference envs to copy; OpenEnv skeleton |
| [tasks-and-rewards.md](tasks-and-rewards.md) | Task sources and taxonomies (cloud operations, data/SQL), BigQuery port order, reward recipes (including replay grading of an asynchronous pipeline), synthetic task pipeline, licensing |
| [design-checklist.md](design-checklist.md) | 25 RL-environment best practices applied to GCP emulators, with sources; must-read shortlist |

### Deep dives

| Note | Contents |
|---|---|
| [harbor.md](harbor.md) | Harbor: trial lifecycle, task spec, verifier and reward contract, network policy, anti-hacking toolkit, RL paths; our export rules, layout and state hand-off |
| [terminal-bench.md](terminal-bench.md) | Terminal-Bench: lineage, task design, admission, the TB 5.0 toolchain read from source (harness prerequisites, a local admission rehearsal), reward-hacking incidents, leaderboard statistics and cost, Terminus-2; lessons for GCP tasks |
| [evalbench.md](evalbench.md) | Google's EvalBench: architecture, agentic scenarios and isolation, scorers and trial statistics, NL2SQL database handling, reusable data and tools |
| [de-agent-performance.md](de-agent-performance.md) | Agents on Terminal-Bench's 28 DE tasks: scores, why agents fail and labs split, audits; Harbor-registry DE datasets (data-eng-bench, Spider 2.0-DBT, BIRD); EvalBench DE suites; lessons |

### Choosing and authoring the v1 task

| Note | Contents |
|---|---|
| [task-authoring.md](task-authoring.md) | How to author one high-quality, unsaturated task: what quality means, Terminal-Bench 5.0's rules and bar as of 2026-12-21, why TB rejects tasks, what keeps a task hard and how fast it decays, candidate cruxes ranked by evidence, spec, grader and validation practice, cost, a checklist, and conflicts with README defaults (all folded in) |
| [gcp-customer-projects.md](gcp-customer-projects.md) | Real 2026 GCP and multi-cloud customer projects in DE, ML engineering and applied ML (484 verified and rated): what Google showcased, what its agents claim to automate, 15 project archetypes with scope, timeline, value and v1 fit, 2026 shifts, multi-cloud patterns, strongest reference projects, and 8 task seeds ranked by crux evidence; plus projects and agent claims beyond DE |

### Beyond data engineering

| Note | Contents |
|---|---|
| [ml-ai-engineering.md](ml-ai-engineering.md) | ML engineering, applied ML and AI engineering: the work, benchmarks in late 2026, what saturated and what holds, how a task gets a model (stand-ins), hosting, task shapes |
| [backend-infra.md](backend-infra.md) | Backend, infrastructure and security engineering: the work, benchmarks, what saturated and what holds, migrations between services, Firebase app backends, defensive security, hosting, task shapes |
| [rl-env-market.md](rl-env-market.md) | RL environments in 2026: buyers, prices, open supply by domain, generators, training results, what makes an environment worth training on |

### Data and code

| Path | Contents |
|---|---|
| [reference/](reference/) | BigQuery MCP server tool schemas (`tools/list`, query output schema); [de-benchmarks.csv](reference/de-benchmarks.csv), all 528 checked DE benchmark entries; [gcp-emulators.csv](reference/gcp-emulators.csv), the GCP emulator inventory; [gcp-customer-projects.csv](reference/gcp-customer-projects.csv), the verified and rated 2026 customer projects; [benchmarks-beyond-de.csv](reference/benchmarks-beyond-de.csv) and [gcp-projects-beyond-de.csv](reference/gcp-projects-beyond-de.csv), the same for ML, AI, backend, infra and security work |
| [../../spikes/bigquery-emulator/](../../spikes/bigquery-emulator/) | Probe and reset-benchmark scripts behind the goccy results |
| [../../spikes/tb-hub-scores/](../../spikes/tb-hub-scores/) | Pulls per-task leaderboard scores and trial archives from the public Harbor Hub |

## Open questions to settle early

1. **floci-gcp hands-on spike:**
   - One pipeline task end to end (Cloud Storage → Pub/Sub → push to an HTTP handler): build it, trigger it, reset, grade.
   - Measure startup time, memory, reset cost and error shapes, and compare its Pub/Sub and Firestore behavior with Google's emulators.
   - Unblocked 2026-12-20: Docker Engine and Java 25 now run on the dev machine ([setup](../../README.md#development-environment)). Google's emulators still need gcloud's emulator packages installed.
2. **GCP fidelity suite:** floci-gcp has no measured fidelity. Start offline by replaying Config Connector's (KCC) golden HTTP logs (mostly recorded from real GCP) against it. Then build a differential suite against a cost-capped real GCP project, in the AWS Emulator's style ([design](emulators.md#other-clouds-background)).
3. **Throughput:**
   - Measure instances per node, warm-pool size and reset latency under real rollout concurrency.
   - TRL opens `generation_batch_size` sessions at once.
   - Compare our in-process pool with env-rl's fork and golden-snapshot restore (needs a Substrate cluster: GKE, or Kind locally, which needs cgroup v2 on the dev machine; see [env-rl](runtime-and-isolation.md#env-rl-on-agent-substrate)).
4. **Grader state hand-off:** the planned snapshot hand-off to a separate verifier ([harbor.md](harbor.md#export-layout-and-state-hand-off)) is untested. Validate it on at least one Docker-in-Docker (DinD) provider, and on local Docker under `no-network`, where multi-service compose currently breaks ([harbor#3992](https://github.com/harbor-framework/harbor/issues/3992)).
5. **IAM scope:** floci-gcp enforces IAM for a subset of services in an opt-in mode, and skips requests that carry no Floci-issued token; Google's emulators and goccy have none. floci-gcp also skips the `actAs` check, which 15 of the 18 GCP privilege-escalation labs in Datadog's [Pathfinding Labs](tasks-and-rewards.md#sources) need. Decide which permission tasks we host after v1 (README Q25 keeps IAM ungraded in v1), and what the proxy must evaluate (`actAs` first). Proposed scope (2026-12-21): allow policies with inheritance, `actAs`, impersonation, keys and managed org constraints. CloudBurrow's opt-in evaluator covers most of it but was checked only against Google's docs, not live GCP; floci-gcp 0.16.0 still lacks `actAs` ([defensive security](backend-infra.md#defensive-security-and-data-protection)).
6. **BigQuery engine lineage:**
   - Run the probe against the [Flip-to fork](https://github.com/Flip-to/bigquery-emulator/tree/flipto/main), CloudBurrow's patched build and zigquery.
   - Decide: pinned upstream goccy, one of those alternatives, or our own fork. Our own fork would at least carry the frozen-clock and UTC-default-zone patches.
7. **Skill2Env baseline:** run its 154 Google Cloud and Firebase tasks against our emulators. Which survive, and where do its per-task mocks disagree with them? Start with its 5 tasks on Google's Firestore emulator. Its tasks on services we can't emulate either (Agent Platform 22, Gemini API 10, Model Armor 5) are outside the supported surface.
8. **Sim-to-real budget and data licensing:**
   - A cost-capped real GCP project for parity tests ([caps](runtime-and-isolation.md#real-cloud-track)). DML parity needs billing: BigQuery's sandbox tier has no DML.
   - Confirm terms for any public datasets we redistribute; prefer regenerated theLook data.
9. **Emulator licenses:** the Pub/Sub, Firestore and Datastore emulator JARs (and Firebase's) ship with no license file, and GCP's terms set conditions on publishing benchmark results measured on real GCP. Confirm we may redistribute the JARs in images and publish fidelity scores ([risks](emulators.md#risks-across-emulators)).
10. **Hosting beyond BigQuery, Cloud Storage and Pub/Sub:** no other service has a client path proven to work the same in both modes yet, including README Q7's optional additions. The blockers are the Cloud SQL and AlloyDB connector handshakes, `gcloud run deploy`, Memorystore's PSC-only live access, and live cost (Spanner's 1-hour minimum). Proposed defaults: pre-provision instances, fence instance admin, let the grader build and run containers, and intercept `*.googleapis.com` in the proxy with a task CA ([emulators.md](emulators.md#hosting-beyond-data-engineering)).
