# Prior art: cloud-platform agent benchmarks and RL environments

*Checked 2026-12-19; Skill2Env, TermiGen and kitaru-bench updated 2026-12-21.* This note covers work at the cloud-API level. Adjacent families (SRE/Kubernetes, IaC, security, general tool use) are in [adjacent-benchmarks.md](adjacent-benchmarks.md).

**Verdict: no.** There is no dedicated, reusable open-source RL environment for GCP or BigQuery. What exists falls into six groups:
- small GCP slices inside general benchmarks (3–8 tasks each);
- GCP tasks on offline doubles: Skill2Env's 154, mostly on per-task LLM-written mocks (5 on Google's Firestore emulator); a few on shared mocks (LOCA-bench's SQLite-backed MCP mock, infrafactory's fakegcp);
- one BigQuery benchmark that runs on an emulator or real BigQuery (NovaMart Bench);
- eval-only harnesses and task kits that need a real GCP project;
- Kubernetes-level environments that merely run on GKE;
- toys that are GCP in name only.

| Registry (checked 2026-12-19) | Size | GCP/BigQuery environments |
|---|---|---|
| Prime Intellect Environments Hub | 2,147 environments (2,159 on 2026-12-20) | 0 by name, description or tags. 0 of ~2,129 dependency manifests import `google-cloud-*`, `bigquery`, `gcsfs`, … (7 import `boto3`). About 40 are data/SQL/dbt environments, none on GCP ([de-benchmarks-catalog.md](de-benchmarks-catalog.md#rl-environments-on-data-and-sql)) |
| Hugging Face Spaces | 4,723 tagged `openenv`; 7,552 RL-tagged | 0 |
| Harbor | GitHub `registry.json`: 80 entries (75 datasets). The self-service [Harbor Hub](https://hub.harborframework.com): 539 dataset packages (544 on 2026-12-21) | Skill2Env's GCP/Firebase-skill tasks (below). In `termigen-environments` (3,566 tasks), a few have GCP names (`gcp_*`, `bigquery_*`, `google_pubsub_subscriber`); all are file-based, with no GCP API or emulator (2026-12-21) |
| OpenEnv `envs/`, NeMo Gym, SkyRL-gym, rLLM, AgentGym, HUD | OpenEnv 48; NeMo Gym 233 resources servers | 0, apart from two NeMo Gym servers: `toolathlon_verified` (real GCP) and `spider2_lite`, which uses only Spider 2.0-Lite's SQLite tasks. NeMo Gym has 4 SQL servers in all; `bird_sql` grades Spark SQL and PostgreSQL answers against SQLite gold |
| Commercial vendor directories (rl-list, AlignList, others) | rl-list and AlignList 42 vendors each; others smaller | No public cloud, DevOps or SRE environments. Catalogs are private, and labs do buy cloud environments privately: [SemiAnalysis](https://newsletter.semianalysis.com/p/rl-environments-and-rl-for-science) lists "AWS terminals" among them |

**Positioning we can defend:**
- **Claim:** the "first dedicated, reusable GCP RL environment on shared, fidelity-tested emulators, with a task suite and standard RL interfaces".
- **Don't claim:** the first GCP tasks without a real cloud. Skill2Env runs 154 offline, reaching Agent Platform and the Gemini API as well as GKE, Firebase and BigQuery; vfs-bench and DTAP run a handful on goccy's emulator, and NovaMart Bench runs one data estate on bqemulator. Nor the first MCP-server-building or judge-calibration tasks (Skill2Env, kitaru-bench; unscored, 2026-12-21).

## GCP: closest existing work

| Project | What it is | Backend | Reward | License | Take from it |
|---|---|---|---|---|---|
| [agentvfs/vfs-bench](https://github.com/agentvfs/vfs-bench) | Benchmark comparing agent interfaces; re-hosts Toolathlon's 8 GCP tasks locally (8 of VFS-Bench 1.0's 200 tasks; 1,820 tasks repo-wide) | **goccy/bigquery-emulator 0.8.1** (pinned by digest) + fake-gcs-server + a Logging fake, behind a [BigQuery fidelity proxy](https://github.com/agentvfs/vfs-bench/blob/main/vfs-bench-1/server/bq/proxy.py) ([compose](https://github.com/agentvfs/vfs-bench/blob/main/vfs-bench-1/docker/compose.yml)) | Original verifier on frozen emulator state; `reward = float(exit == 0)`, zeroed if protected files changed | MIT | **Closest precedent, and reusable**: proxy, token stub, fixtures, verifier ports, Harbor export. Its newer package runs one network-less container per trial |
| [NVlabs/Skill2Env](https://github.com/NVlabs/Skill2Env) (NVIDIA paper "Skill2Env: Reinforcing Agents with Collective Skills"; arXiv 2609.33772 is an unrelated paper of the same name) | Turns agent skills into Harbor tasks. 154 of its 7,496 Hub tasks come from Google Cloud and Firebase skills (GKE 78, Firebase 28, Agent Platform 22, Gemini API 10, BigQuery 8, …), plus Model Armor, MCP-server and judge-audit tasks ([coverage](rl-env-market.md#open-supply-by-domain)). No public scores (2026-12-21). Reported Terminal-Bench 2.1 gains from RL on its tasks are unverified | Per-task offline mocks ("local `bq`/`gcloud` emulators") written by an LLM during synthesis; 5 of the 28 Firebase tasks run Google's Firestore emulator inside the agent's container; no network | Code-only `test.sh` sub-scores in every Firebase task (`rubric.md` is a side file). Graders run in the agent's container, and some import files the agent can edit. A task is kept if the oracle passes and a no-op run fails | Apache-2.0 (code) | **Largest GCP task set, and a positioning risk.** The mocks' semantics and error shapes are unverified. Copy the skill → blueprint → task pipeline, but grade outside the container. Run its GCP tasks on our emulators as a baseline; training-only (public, LLM-generated) |
| [AI-secure/DecodingTrust-Agent-Platform](https://github.com/AI-secure/DecodingTrust-Agent-Platform) (DTAP), [`dt_arena/envs/bigquery`](https://github.com/AI-secure/DecodingTrust-Agent-Platform/tree/main/dt_arena/envs/bigquery) | Agent red-teaming platform with a BigQuery environment | goccy emulator seeded per task (`sandbox_init.py`) + an 8-tool FastMCP BigQuery server | Judge that checks state | Apache-2.0 | Architecturally closest to our plan, but only 3 BigQuery tasks (all red-team) and no RL API |
| [vladkol/gcloud-harbor-task-skill](https://github.com/vladkol/gcloud-harbor-task-skill) | Agent skill that writes Harbor tasks for **real** GCP; 9 example tasks (4 BigQuery/data) | Live project; a metadata-server sidecar hands out per-stage tokens ([architecture](https://github.com/vladkol/gcloud-harbor-task-skill/blob/main/skills/create-google-cloud-task/references/architecture.md)) | gcloud/bq state checks + LLM judge | Apache-2.0 | Blueprint for our production-mode eval track. An eval kit, not a suite; every trial needs a paid project |
| [hkust-nlp/Toolathlon](https://github.com/hkust-nlp/Toolathlon) (+ [NeMo Gym `toolathlon_verified`](https://github.com/NVIDIA-NeMo/Gym/tree/main/resources_servers/toolathlon_verified)) | General tool-use benchmark (ICLR 2026); 8 of 108 tasks use BigQuery, GCS and Logging. Its public evaluation service was suspended on 2026-12-09 | **Real GCP** (paid credentials) | Per-task pass/fail scripts | MIT / Apache-2.0 | Task designs and checkers to port. NeMo's RL wrapper is experimental and warns its reward is tamperable (grading runs in the agent's container) |
| [susnato/novamart-bench](https://github.com/susnato/novamart-bench) (NeurIPS 2026 workshop) | One executed e-commerce estate (32 BigQuery tables, app repo, logs, dashboards); the agent writes up undocumented business facts, scored against 51 audited claims | **[bqemulator](https://github.com/jjviscomi/bqemulator)** (DuckDB + SQLGlot) or real BigQuery, with a parity harness; leaderboard rows tagged by mode | LLM judge checks each claim's recomputable evidence (κ 0.66 vs humans); recall and pass^3 | Apache-2.0 code, CC BY 4.0 data | The only public agent benchmark found that runs the same BigQuery tasks on an emulator and on real BigQuery. Top: OpenCode + Fable 5.1, recall 77.1 |
| [hkust-nlp/LOCA-bench](https://github.com/hkust-nlp/LOCA-bench) (+ Harbor port in [vercel/eve eve-bench](https://github.com/vercel/eve/tree/main/apps/eve-bench/datasets/loca-compaction)) | Long-context benchmark; 4 GEM envs use a mock "Google Cloud" MCP server | SQLite with regex-translated BigQuery SQL | 1.0 / 0.0 | MIT | The MCP-mock route and its fidelity limits |
| [OhhMoo/Dataline](https://github.com/OhhMoo/Dataline) | Data-engineering task factory; no task uses its BigQuery profile | goccy 0.8.1 behind an audited REST proxy | Final-state grading with bands | **None** (read only) | Refuses BigQuery at Harbor export: goccy answers on loopback with no auth, a containment risk |
| [GoogleCloudPlatform/evalbench](https://github.com/GoogleCloudPlatform/evalbench) | Google's NL2SQL and agent-CLI eval framework with a simulated user | Real GCP (Spanner can use its emulator) | Execution match, LLM judges, cloud verifiers | Apache-2.0 | Scenario format, scorers, trial stats ([deep dive](evalbench.md)). Its evalsets ship in MCP Toolbox (below) |
| [xlang-ai/Spider2](https://github.com/xlang-ai/Spider2) (Spider 2.0-Lite) | Text-to-SQL benchmark: 205 BigQuery tasks of 547 ([details](tasks-and-rewards.md#datasql-task-sources-bigquery)) | Real BigQuery | Execution match (lenient; [details](tasks-and-rewards.md#analytics-answer-match)) | MIT | Richest BigQuery task source; RL users only take its SQLite subset. All gold results are public, and its BigQuery split was never audited ([de-benchmarks-catalog.md](de-benchmarks-catalog.md#text-to-sql)) |

### Google's own work

Google publishes no GCP-operations task suite, but its teams publish the pieces around one:
- **[Gemma 4 RL fine-tuning for BigQuery analytics](https://developers.googleblog.com/thinking-less-answering-faster-rl-fine-tuning-gemma-4-for-bigquery-conversational-analytics-with-tunix-on-tpus/)** (2026-12-18):
  - multi-turn GRPO on 408 tasks over 135 **SQLite** databases: Google's published BigQuery-agent RL recipe trains on stand-ins, and Google calls the Gemma run an open proxy for its own stack;
  - the only BigQuery measurement is a 462-example held-out BigQuery Analytics set (+4.11 points EX; BIRD-dev 55.53 → 58.01; thinking tokens −44.4%);
  - the reward recipe is in [tasks-and-rewards.md](tasks-and-rewards.md#shaping); code is promised "soon" (unreleased on 2026-12-20).
- **[Data-agent "wind tunnel"](https://cloud.google.com/blog/products/data-analytics/a-data-simulator-to-test-agents)** (2026-11-20): an internal generator of synthetic data estates with a log of injected messiness, gold SQL, decoy queries and abstention sentinels. Not released; the pattern is in [tasks-and-rewards.md](tasks-and-rewards.md#synthetic-task-pipeline).
- **[google/skills](https://github.com/google/skills)** (Apache-2.0): 217 official Cloud agent skills (GKE, BigQuery, Logging/Monitoring, IAM, Cloud Run, Security Command Center, gcloud). It is Skill2Env's GCP source and our best seed corpus.
- **[MCP Toolbox evalsets](https://github.com/googleapis/mcp-toolbox/tree/main/evals):** 50 EvalBench scenarios in 11 evalsets over AlloyDB, BigQuery (7), Cloud SQL and Spanner, run with a simulated user through Gemini CLI or Claude CLI ([porting note](tasks-and-rewards.md#datasql-task-sources-bigquery)).
- **Data-agent evals and benchmark standing** (details in [de-benchmarks-catalog.md](de-benchmarks-catalog.md#google-and-gcp-evaluations)):
  - Google publishes eval tooling ([Prism](https://github.com/GoogleCloudPlatform/conversational-analytics-prism), the [db-context-enrichment](https://github.com/GoogleCloudPlatform/db-context-enrichment/tree/main/evals) suites on live AlloyDB, Spanner and Bigtable), not data benchmarks. The Data Agent Kit's Spark, orchestration and Knowledge Catalog suites stay internal.
  - [SynthCorp](https://arxiv.org/abs/2611.14765) (2026-11) is the published sibling of the wind tunnel: 7 simulated estates and 256 tasks with gold programs derived from the simulation log, on SQLite. Not released yet.
  - Google co-curates BIRD-Critic, LiveSQLBench and BIRD-Interact. Its public numbers are on SQLite and file benchmarks: Gemini-SQL2 leads BIRD's single-model track (80.04, 2026-06), and DS-STAR led DABstep (2025-09). It has no Spider 2.0 entry.
- **GKE team:** the devops-bench and k8s-ai-bench benchmarks ([adjacent-benchmarks.md](adjacent-benchmarks.md#sre-kubernetes-and-aiops)) and RL sandbox runtimes ([runtime-and-isolation.md](runtime-and-isolation.md#where-it-runs)).
- **Harbor is Google's format too:**
  - managed Harbor eval on the Gemini platform;
  - Kaggle Benchmarks hosts Harbor-format benchmarks;
  - Google's TPU agent package ([tpu-agent-suite](https://github.com/google-pytorch/tpu-agent-suite)) is scored with its own Harbor datasets.
- **[Gemini Cloud Assist](https://cloud.google.com/blog/products/application-development/gemini-cloud-assist-at-next26)** publishes no evaluation. Its announced skills (Terraform design, alert-triggered investigation, FinOps anomaly root cause) make a ready task taxonomy.

### Also seen

- **GKE-level environments** (kube-sre-gym, devops-bench, k8s-ai-bench): Kubernetes APIs only, except devops-bench's secret-rotation task (Secret Manager, judge-graded). See [adjacent-benchmarks.md](adjacent-benchmarks.md#sre-kubernetes-and-aiops).
- [Spider2-V](https://github.com/xlang-ai/Spider2-V) (NeurIPS 2024, untouched since 2024-08): 494 GUI and CLI data-workflow tasks across 20 apps on OSWorld VMs. 40 are BigQuery console tasks on real GCP (2 use BigQuery ML), and its 38 Airflow tasks run locally, not on Composer. [GUIOpsBench](https://arxiv.org/abs/2611.38462) (21,680 console samples across AWS, Google Cloud, Alibaba and Volcengine) has no code, and no data release was found on GitHub or Hugging Face (2026-12-20).
- [infrafactory](https://github.com/redscaresu/infrafactory) + fakegcp: LLM-written Terraform for 12 GCP scenarios against a GCP mock with `/mock/snapshot` and `/mock/restore` (Apache-2.0). Its snapshot/restore reset pattern is worth copying; no BigQuery, no RL API.
- A third-party Harbor task, [configure-cli-emulators-profiles](https://github.com/perice-pope/expert-contributor-ai/tree/main/snorkel-ai/configure-cli-emulators-profiles), runs Google's Pub/Sub emulator, Azurite and moto as background processes in one container: the single-container pattern GKE venues need.
- [palladius/sre-testing-suite](https://github.com/palladius/sre-testing-suite): the scenarios behind Google's SRE plugin codelab. Three break/fix/check scenarios on real GKE, with a spoiler-free working directory for the agent (no license).
- **Toys:**
  - [Hard12-j/cloud-admin-openenv](https://github.com/Hard12-j/cloud-admin-openenv) (GCP only in the README);
  - [jhammant/Cloud-Gym](https://github.com/jhammant/Cloud-Gym) (static IaC data);
  - [llm-devops-benchmark](https://github.com/miguelcallejasp/llm-devops-benchmark) (fake `bq` shims);
  - [JaySingh79 gcloud spec](https://github.com/JaySingh79/GCP-Specialist-Coding-Agent) (253 task specs, no grader; useful schema template);
  - TermiGen's GCP-named tasks.
- [eigent-ai/toolathlon_gym](https://github.com/eigent-ai/toolathlon_gym) re-hosts Toolathlon locally but *dropped* the Google Cloud tasks: BigQuery is the hard piece to localize.
- kitaru-bench (ZenML, 37 Harbor Hub tasks, 2026-11-22) is not GCP, but already holds unscored AI-ops versions of our shapes: budgeted backfill, idempotent re-import, judge calibration ([details](rl-env-market.md#open-supply-by-domain)).
- GCP-tool training data is scarce. EMGENA sells BigQuery MCP and GCP-security trajectory packs on Hugging Face (small CC BY-NC teasers): data, not environments.

## AWS

Other clouds (AWS, Azure, OCI, Alibaba) are not targets for now; they are background here. AWS has an official open-source agent benchmark (aws-bench, covered by the trade press and pitched at model providers), an official emulator (its launch drew 996 points on Hacker News) and only small RL environments (aws-rl-env; Amazon's llmrl-aws-simulations demo). No AWS RL environment is widely adopted either.

| Project | What it is | Backend | License | Notes |
|---|---|---|---|---|
| [aws-bench/aws-bench](https://github.com/aws-bench/aws-bench) | **Amazon's agent benchmark** ([announced](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-bench/) 2026-07-24 as a research preview; v1.1.0 2026-12-11). 134 Harbor tasks: 99 introspection tasks graded by an LLM judge (an OpenAI model via Bedrock) and 35 mutation tasks graded by `check.py` state checks | Disposable **real** AWS accounts (Organizations + CDK; snapshot/drift reset) | Apache-2.0 | Eval, but Harbor tasks are reusable for RL. Take the Harbor packaging and the judge vs state-check split |
| [UdayKiranPadhy/aws-rl-env](https://github.com/UdayKiranPadhy/aws-rl-env) ([HF Space](https://huggingface.co/spaces/Sizzing/aws_rl_env)) | OpenEnv; the action is one `aws` CLI command. 133 tiered YAML tasks (README: "120+"); shaped reward with 8 anti-hacking layers; chaos and drift injection; SFT → GRPO on a 3B model | Pool of vendored [MiniStack](https://github.com/ministackorg/ministack) emulators with a grader-only state endpoint | **None** (read only) | Best blueprint for our env's *shape*. Negligible adoption (0 stars or likes), but it tops web searches for "AWS RL environment" |
| [CloudOpsBench](https://github.com/CloudOpsBench/CloudOpsBench) | 45 ops tasks that run unchanged on an emulator ([Vera](https://github.com/project-vera/vera)) or real AWS. Not the Kubernetes Cloud-OpsBench in [adjacent-benchmarks.md](adjacent-benchmarks.md) | Emulator *or* real | Apache-2.0 | **Dual-backend pattern** (emulator for training, real for validation) |
| [Lmh-java/CloudGym](https://github.com/Lmh-java/CloudGym) | 102 live-AWS cases converted from IaC-Eval, with simulated co-workers changing state ([paper](https://arxiv.org/abs/2612.19067)) | Real AWS | MIT | Rego (OPA) oracles on before/after snapshots |
| CloudFS + InfraCTF ([arXiv 2612.23711](https://arxiv.org/abs/2612.23711)) | A filesystem view of cloud resources as the agent interface. InfraCTF: 96 generated estates (three size classes, averaging 73, 211 and 613 resources) with hidden flags | Evaluated on InfraCTF (official AWS Emulator), and on CloudGym and CloudOpsBench run on live AWS | No code | The AWS Emulator already backs an agent benchmark. Generated "investigate" tasks; the interface alone moved success 1.27–1.38× |
| [snehil21/OutageGym](https://github.com/snehil21/OutageGym) | 4 incident labs (diagnose, mitigate, repair) for human learners | floci (AWS) + Grafana/Loki/Prometheus, Docker Compose | Apache-2.0 | Closest emulator-backed incident precedent, on floci-gcp's sibling. Deterministic grader includes restart durability; isolation only by instruction |
| [awslabs/llmrl-aws-simulations](https://github.com/awslabs/llmrl-aws-simulations) | Small Amazon RL demo (counting questions) | One moto server per account | Apache-2.0 | Toy |
| [jayyala/harbor-cloudops-tasks](https://github.com/jayyala/harbor-cloudops-tasks) | 5 high-quality Harbor repair tasks | LocalStack sidecar | **None** (read only) | Sidecar; seed script deleted after setup; hidden post-episode checks |

AWS backends (the AWS Emulator, LocalStack, floci, MiniStack, moto) are summarized as background in [emulators.md](emulators.md#other-clouds-background). Amazon also ships [agentcore-rl-toolkit](https://github.com/awslabs/agentcore-rl-toolkit), training tooling with no AWS-ops environment, and publishes its [DevOps Agent eval methodology](https://docs.aws.amazon.com/ai/responsible-ai/aws-aidevops-agent/overview.html): faults injected into real infrastructure, pass@1/pass@3/pass^3 with confidence intervals, harness failures labeled apart from agent failures.

## Azure, Alibaba, OCI (background)

| Project | What it is | Backend | Reward | License | Take from it |
|---|---|---|---|---|---|
| [AliyunConsoleAgent](https://github.com/AlibabaResearch/aliyun-console-agent) ([arXiv 2606.09447](https://arxiv.org/abs/2606.09447)) | Alibaba trains a 32B console agent with SFT → GRPO on the real Alibaba Cloud console. 278 tasks over 12 products, released with a Python `reward_check` per task | Pool of real accounts, one per rollout; Terraform pre-provisioning plus LLM provisioning on demand | Rules over ActionTrail **audit-log events** in the task window; a two-judge LLM fallback where no event exists (disagreements dropped) | No top-level license (read only) | **The only published RL on a real cloud's operations.** Reached 63.5%, vs 65.3% for the best frontier model. Fresh empty accounts raised one product's success from 33.8% to 84.4%: environment noise masks signal. Recipe in [tasks-and-rewards.md](tasks-and-rewards.md#audit-log-rules) |
| [TheMCPCompany](https://github.com/Reza-esfandiarpoor/the-mcp-company) ([arXiv 2510.19286](https://arxiv.org/abs/2510.19286)) | 17 Azure ops tasks (10 primitive, 7 composite) with ~17k Azure REST tools generated from OpenAPI specs | Real Azure; Terraform per task | `evaluate.py` state checks; ground-truth tool lists; oracle scripts | None (read only) | One tool per REST method from machine-readable specs. Frontier models solve 9/10 primitive but 1/7 composite tasks. Its disk-cleanup grader checks only the target, so deleting the VM also passes: add collateral checks |
| [Microsoft ACESEvals](https://github.com/microsoft/ACESEvals) (SABER-Sim, CTI-REALM, ExCyTIn) | 240 security tasks on 40 simulated Azure ranges; detection-rule and investigation benchmarks over recorded tenant telemetry | LLM-written mocks of ARM, Entra ID and IMDS behind DNS-mapped real hostnames, plus Azurite and the Kusto emulator; recorded logs replayed into Kusto or MySQL | Submission tokens and LLM rubrics; per-mock audit buffers score attack impact | MIT | DNS-map real hostnames so unmodified clients work. Give each episode an audit buffer only the grader reads. Record telemetry once and replay it into the vendor's engine |
| Operation-Resolver study ([arXiv 2612.15536](https://arxiv.org/abs/2612.15536), Oracle) | A cloud agent over ~8k SDK operations; 175 internal tasks | Live cloud | LLM judge (80% agreement with humans) | Proprietary | A `find` / `describe` / `invoke` tool trio beats wide tool catalogs ([agent-interface.md](agent-interface.md#action-spaces-for-the-whole-api)) |

Azure emulators (floci-az, LocalStack for Azure, Microsoft's single-service emulators) are in [emulators.md](emulators.md#other-clouds-background).

## Research lines to follow

- **Ang Chen's group (Michigan):** the position paper [Cloud Infrastructure Management in the Age of AI Agents](https://arxiv.org/abs/2506.12270) (SIGOPS OSR 2025), which argues for sandboxed "cloud gyms", followed by:
  - IaC-Eval, NSync and Ambig-IaC (IaC);
  - CloudEmu and its Vera emulators (including Compute Engine; [emulators.md](emulators.md#mocks-tooling-and-watch-list));
  - CloudFS / InfraCTF.
- **An HKU / Microsoft / UIUC group** (Minghao Li, Tianyin Xu, Yiming Qiu): CloudGym, and [CloudWeaver](https://arxiv.org/abs/2607.25883), a substrate that scopes concurrent agent sessions over shared cloud resources.

## Patterns worth copying

- **A fresh emulator instance (or project) per episode, from a pool** (aws-rl-env, vfs-bench, CloudOpsBench). This gives cheap resets and parallel rollouts, and removes leftover-state noise (AliyunConsoleAgent's 33.8% → 84.4%).
- **Grader-only state access** (vfs-bench freezes emulator state for its verifier), hidden post-episode checks, and graders CI-tested against oracle, no-op and wrong-fix runs ([design-checklist.md](design-checklist.md#integrity-and-isolation) items 7–9).
- **An audit-log channel next to end-state checks** (AliyunConsoleAgent, ACES): did the right API call succeed, on the right resource?
- **The same tasks on emulator and real cloud**, to measure sim-to-real.
- **Harbor task folders** plus OpenEnv's `harbor_env` adapter, so one task set serves eval and RL. Google's and Microsoft's managed venues ([runtime-and-isolation.md](runtime-and-isolation.md#where-it-runs)) and AI-SRE vendors (ORCA-bench) all consume or publish Harbor.
- **Pitfalls they hit:**
  - real-cloud cost, quotas and leftover state (false passes and false failures);
  - unenforced IAM in emulators;
  - string-matching graders;
  - graders that check only the target, not collateral damage;
  - agents reading setup files;
  - grading inside the agent's container;
  - noisy LLM judges.

## Watch list

- **Google's own moves:**
  - EvalBench and the MCP Toolbox evalsets;
  - the BigQuery MCP server (GA);
  - Harbor on the Gemini platform;
  - the Gemma BigQuery RL code release;
  - Agent Sandbox / env-rl;
  - `google/skills`;
  - any Gemini Cloud Assist evaluation.
- **Skill2Env and kitaru-bench:** the GCP task count, whether Skill2Env's mocks improve, and any public scores.
- **Emulator releases:** floci-gcp's coverage and fidelity, Vera's Compute Engine emulator, new GCP emulators, LocalStack for GCP (a waitlist for a private preview opening early 2027; [details](emulators.md#mocks-tooling-and-watch-list)), young challengers such as spanbolt and Firenook ([catalog](emulator-catalog.md)), and the AWS Emulator's fidelity method ([emulators.md](emulators.md)).
- **Code releases** from the two research lines above (CloudEmu, CloudFS/InfraCTF), and the managed-cloud tasks planned for [InfraBench](adjacent-benchmarks.md#sre-kubernetes-and-aiops).
