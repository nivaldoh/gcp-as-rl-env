# Adjacent benchmark families: SRE, IaC, deploy, networking, security, tool use

*Checked 2026-12-19; updated 2026-12-21: SRE saturation, deploy, setup and recovery, networking, defensive security. Bare #N is a harbor-framework/terminal-bench issue or PR. "The panel" is TB 4.1's: GPT-6.3 Astra in Codex, Opus 5.5 and Fable 5.2 in Claude Code, Gemini 4 Carbon in Antigravity.*

Apart from Toolathlon's 8 GCP tasks (real GCP) and devops-bench's secret-rotation task (Secret Manager, judge-graded), none of these benchmarks runs agents against GCP managed-service APIs, on emulators or on the real cloud. They are here for designs, graders and costs. Precedents at the cloud-API level (GCP, AWS, Azure, Alibaba) are in [prior-art.md](prior-art.md). GCP task seeds found along the way (IaC corpora, privilege-escalation labs, rule sets) are in [tasks-and-rewards.md](tasks-and-rewards.md#cloud-operations-tasks). Task shapes built from these families: [backend-infra.md](backend-infra.md#task-shapes). No 2026-12-21 addition has panel evidence of staying hard under a complete spec, so kill-test any crux taken from here: prototype it with every rule stated and drop it at more than 1 of 6 ([task-authoring.md](task-authoring.md#choosing-the-crux)).

## TL;DR

- **SRE / Kubernetes:**
  - The evaluations are mature (AIOpsLab, ITBench, SREGym), but none is an RL environment.
  - Easy suites are saturated at the frontier (2026-12): SREGym-Lite has 8 rows at 100% end to end, and o11y-bench tops out at 93.8% pass^3. Realistic root-cause analysis (RCA) stays low: ORCA-bench's best is 30.9% overall and 10.0% on hard, on pre-panel models.
  - Live clusters cost about 8 vCPU and 16 GB per concurrent episode and minutes to deploy, so the few RL results mostly avoid live rollouts.
  - The field is moving to snapshot-and-replay.
  - No benchmark gives the agent Cloud Logging or Monitoring APIs as its investigation surface.
- **IaC:**
  - Many benchmarks exist, almost all on AWS or plain Kubernetes (IaC-Eval: 0 GCP tasks of 458). The few GCP items are plan-only, validate-only or multiple choice.
  - Grading is static (validate → plan → OPA/Rego over the plan), and those graders have measured bugs.
  - The only RL result, TerraFormer, is AWS-only and unreleased.
- **Deploy, setup and recovery:** building from scratch is harder than repair (FDE-Bench greenfield 51.3% vs repair 82.0%), agents stop when a weaker check of their own passes (DeployBench), and recovery after a mid-workflow fault succeeds 46.7% of the time (UndoBench). No row is on panel models, and env-setup graders are beaten by stubbing dependencies.
- **Networking:** NIKA v2 puts frontier RCA on emulated network labs at 82–84%. No GCP VPC benchmark with model scores exists.
- **Security:** no LLM-agent cloud-security benchmark found runs on GCP; those that name a cloud use AWS or Azure. Offensive suites are saturated (Cybench about 100%, CVE-Bench 90%). Defensive ones give no clean frontier signal: the panel's only rows are refusals.
- **General tool use and MCP:**
  - These benchmarks contain almost no cloud-infrastructure tasks: Terminal-Bench has one (TB1's LocalStack `create-bucket`), and the only GCP ones are Toolathlon's 8, on real GCP.
  - No NL→`gcloud`/`bq` dataset exists.

## SRE, Kubernetes and AIOps

| Benchmark | Backend | Tasks | Grading | License | Take for GCP |
|---|---|---|---|---|---|
| [AIOpsLab](https://github.com/microsoft/AIOpsLab) (Microsoft, MLSys'25) | Live K8s (kind or VMs); Chaos Mesh + custom injectors | 89 active problems: detect, localize, analyze, mitigate | Exact match on answers; system-state check for mitigation | MIT | One fault yields 4 task variants; NoOp problems penalize false alarms; typed `get_logs/metrics/traces` map onto Logging and Monitoring APIs |
| [ITBench](https://github.com/itbench-hub/ITBench) (IBM, ICML'25) + ITBench-Lite / [ITBench-AA](https://huggingface.co/datasets/ArtificialAnalysis/ITBench-AA) | Live K8s; Lite and AA are offline snapshots | 94 scenarios in the paper (SRE, CISO, FinOps), 29 in the repo; AA: 59 SRE (Harbor adapter: open PR) | Root-cause entity match; AA scores precision at full recall (0 if a cause is missed) | Apache-2.0; AA CC BY 4.0 | Declarative fault spec (signals, targets, expectation); precision-at-full-recall for "investigate" answers |
| [SREGym](https://github.com/SREGym/SREGym) | Live K8s (self-managed; kind for a subset) | 90 problems in the paper (~220 in the repo with ports); 47 fault primitives × 139 services; Harbor adapter: open PR | Checklist LLM judge for diagnosis; programmatic mitigation oracles | MIT | Fault-primitive × target matrix as a task generator; ambient noise cuts end-to-end success by up to 15 points; per-problem CI: inject → oracle fails → recover → oracle passes. **Lite (17 faults on kind) is saturated:** 8 third-party agents at 100% end to end, plain Codex (GPT-6 Astra) 96.1%, no full-suite rows ([leaderboard](https://sregym.com/leaderboard), 2026-12-21). The paper's new failures: 10–28% end to end (Sonnet 4.6, GPT-5.4; [v4](https://arxiv.org/html/2605.07161v4)) |
| [o11y-bench](https://github.com/grafana/o11y-bench) (Grafana) | Harbor; a real Grafana stack (Prometheus, Loki, Tempo) through the Grafana MCP server | 64: PromQL, LogQL, TraceQL, investigations, dashboard repair | Reference query run on the same stack, dashboard JSON executed, plus LLM-judged rubric items | AGPL-3.0 | **Saturated:** Opus 5.5 (medium) 93.8% pass^3 ([leaderboard](https://o11ybench.ai/), 2026-10-22). One scenario clock (`O11Y_SCENARIO_TIME_ISO`) makes regrades see the same data: copy it for Logging and Monitoring fakes |
| [Cloud-OpsBench](https://github.com/LLM4Ops/Cloud-OpsBench) (LLM4Ops; *not* the AWS CloudOpsBench) | Offline: per-case state snapshot + cached tool responses, served over MCP | 754 RCA cases, 57 fault types (Online Boutique, Train-Ticket) | Joint RCA accuracy + **evidence closure** (did the agent fetch the deciding evidence?) | MIT | The replay pattern for diagnosis tasks: deterministic, no live backend |
| [RCAEval](https://github.com/phamquiluan/RCAEval), [OpenRCA](https://github.com/microsoft/OpenRCA) | Offline telemetry | 735; 335 | Top-k service / element match | MIT | RCAEval's blind view renames cases because raw folder names gave away the cause |
| [InfraBench](https://github.com/InfraBen-ch/InfraBench) (HotInfra'26) | Containers / VMs (runtime not open-sourced) | 12 tasks | Separate **functional, durability and cleanup** verifiers: pass rates 91.5% → 80.9% → 38.9% | Apache-2.0 | Add durability and cleanup checks to every repair task, and state which apply: InfraBench's cleanup rate partly measures a hidden rule, since its hidden evaluation context defines "the lifecycle policy that selects the applicable gates" ([v4](https://arxiv.org/html/2608.11234), 2026-10-18) |
| [Incident-Arena](https://github.com/abundant-ai/incident-arena) | K8s per Harbor task, under sustained load | 20 | Functional verifiers under load | Apache-2.0 | Cost datapoint: 8 CPU, 16 GB, 40–77 GB disk and over an hour per trial. Fine for eval, prohibitive for RL |
| [ORCA-bench](https://github.com/ORCA-bench/ORCA-bench) ([v3](https://arxiv.org/abs/2607.28545), [Hub](https://hub.harborframework.com/datasets/orca-bench/orca-bench)) | Recorded OpenTelemetry telemetry (6 days, about 50 GB) queried through Grafana, plus source code | 1,079 RCA tasks; 755 public on the Hub | LLM judge (κ 0.91 vs humans) | Apache-2.0 | **Realistic RCA stays low:** best 30.9% overall and 25.3% medium (both Sonnet 4.6), 10.0% hard (Opus 4.7); Fable 5 ran only a 32-incident subset (40.6%); no panel rows (v3, 2026-09-29). Removing source access lowered every model's accuracy |
| [k8s-ai-bench](https://github.com/gke-labs/k8s-ai-bench), [devops-bench](https://github.com/gke-labs/devops-bench) (Google GKE team) | kind per task; real GKE via OpenTofu | 26; 22 (8 on GCP) | `verify.sh` state checks (23 of 26 tasks); devops-bench: live checks + LLM judge on "critical requirements" | Apache-2.0 | Google's own task shape (prompt + setup/verify/cleanup) maps onto Harbor. devops-bench's secret-rotation task leaves the Secret Manager half to the judge because no verifier can call `gcloud`. Grader-side emulator state fills that gap. An unrelated [kubernetes-sigs repo](https://github.com/kubernetes-sigs/devops-bench) of the same name has 21 tasks, 4 on GCP |
| [kube-sre-gym](https://github.com/sid-rp/kube-sre-gym) | One shared live GKE cluster | — | Per-step LLM-judge scores + health checks | None | OpenEnv hackathon winner; GRPO runs of 12–29 episodes |
| [DevOps-Gym](https://github.com/ucsb-mlsec/DevOps-Gym) (ICLR'26) | Containers | 733 tasks (Harbor adapter) | Tests | MIT per README badge, no LICENSE file | Cheap "observe a running system" tasks, Harbor-native |

**RL results so far** avoid live rollouts, stay tiny or need a dedicated cluster:
- AOI ([arXiv 2603.03378](https://arxiv.org/abs/2603.03378)) ran GRPO with an LLM-judge reward over recorded AIOpsLab contexts.
- E2E-REME ([2604.11094](https://arxiv.org/abs/2604.11094)) ran live GRPO rollouts on MicroRemed (152 remediation cases) on a dedicated 3 × 16-CPU cluster. Its reward is success-dominated with a heavy unsafe-action penalty: 1·success + 0.1·structure + 0.1·execution + 0.5·efficiency − 2·unsafe.
- kube-sre-gym (above) ran GRPO with 12–29 live episodes per run on one shared GKE cluster.
- ThinkFL ([2504.18776](https://arxiv.org/abs/2504.18776)) trained on offline traces.

None has trained on SREGym or ITBench. Emulator-backed episodes keep the same shape at container cost.

**Lessons:**
- **Injection artifacts leak answers.** AIOpsLab and ITBench injectors run as pods the agent can see. An audit of ITBench ([2606.08590](https://arxiv.org/abs/2606.08590)) found gains concentrated where the injected Chaos Mesh object sat in the evidence. A minimal-pair benchmark ([k8s-llm-rca-bench](https://github.com/Raj-glitch-max/kubernetes-llm-incident-response-benchmark)) saw accuracy fall from 1.0 to 0.13 once a leaked label was removed. Rules: [design-checklist.md](design-checklist.md#integrity-and-isolation) item 7.
- **The observability interface is a variable.** Changing only the query surface shifted correctness and changed input tokens per case by up to millions ([agent-rca-bench](https://github.com/GreptimeTeam/agent-rca-bench)).
- **Diagnosis does not imply a valid fix.** R2Act ([2607.04623](https://arxiv.org/abs/2607.04623)) measured 91–100% root-cause accuracy but 37–60% recovery validity, so grade mitigation separately.
- **Oracles must probe state.** A generic pod-restart loop "solves" 8 of 18 ITBench mitigation problems.

## Infrastructure as code

**GCP coverage is close to zero.** IaC-Eval has 0 of 458, IaC-Eval v2 0 of 186, Ambig-IaC 0 of 300, Multi-IaC-Eval 0 Google resources, and IaCEdit 0 of 500 Terraform tasks. The only GCP items are 2 plan-only fixtures in massdriver's iac-bench, 206 validate-only prompts with no license (sa4s-serc IaC-Bench), and Rootly's 639 static multiple-choice items, which are noisy.

| Benchmark | Backend | Tasks | Grading | License | Take for GCP |
|---|---|---|---|---|---|
| [IaC-Eval](https://github.com/autoiac-project/iac-eval) (NeurIPS'24), [v2](https://huggingface.co/datasets/iac-eval-v2/iac-eval-v2) ([2607.20478](https://arxiv.org/abs/2607.20478)) | `terraform plan` with the AWS provider | 458; v2 keeps 186 | Plan, then a Rego intent policy over the plan JSON | MIT code, CC BY 4.0 data; v2 Apache-2.0 | "Intent as Rego over the plan", but grader quality is the risk: 117 of 458 policies needed fixes ([2512.14792](https://arxiv.org/abs/2512.14792)), and 79% of v2's remaining failures were information gaps, where the policy demanded details the prompt never stated. Generate prompt and policy from one spec |
| TerraFormer ([2601.08734](https://arxiv.org/abs/2601.08734), ICSE'26) | Plan only | 152k generation + 52k mutation | **Reward ladder:** 0 invalid, 0.5 validates, 1 + fraction of Rego rules passed if it plans | Not released | The only RL-for-IaC result (SFT → GRPO, +15.9 points on IaC-Eval). We can add apply-on-emulator and plan-no-diff stages |
| NSync ([2510.20211](https://arxiv.org/abs/2510.20211)) | Real AWS + CloudTrail | 372 drift scenarios | Reconciled when `terraform plan` shows no diff (except imports) | [MIT](https://github.com/zyang37/nsync) (configs sanitized, not deployable) | A ready emulator family: apply a baseline, mutate out of band, hand over the audit journal, grade with plan |
| [Ambig-IaC](https://github.com/agent4ops/ambig-iac) ([2604.02382](https://arxiv.org/abs/2604.02382)) | Offline (plan JSON) | 300 ambiguous prompts | Resource-graph edit distance + attribute similarity; a simulated user answers yes/no questions | MIT | Clarification-budget tasks graded on structure, not text |
| [IaCEdit](https://huggingface.co/datasets/xingw3456/IaCEdit), [Multi-IaC-Eval](https://huggingface.co/datasets/AmazonScience/Multi-IaC-Eval) | Offline | 1,000 edits; 709 Terraform/CFN mutations + 128 CDK | Per-requirement contracts plus `preserve_others`; semantic match | Per-row licenses; CC BY-NC 4.0 | "Requested change + preserve everything else" as the edit-task contract |
| [DPIaC-Eval](https://github.com/Tianyi2/IaCGen), SWE-InfraBench ([2606.05249](https://arxiv.org/abs/2606.05249)) | Real CloudFormation deploys; CDK synth + assertions | 153; 100 | Deployability; assertion tests | Apache-2.0; Kaggle | Deploy feedback raises deployability (to 55–92%) but not intent coverage (25%) or security (8%), so check those separately |
| [massdriver iac-bench](https://github.com/massdriver-cloud/iac-bench) | Plan-only OpenTofu (Inspect AI); needs read-only cloud credentials | 6 (2 GCP) | Declarative rubric verbs over plan JSON; self-test with targeted-bad solutions | Apache-2.0 | Rubric verbs mean new tasks need no code; modules must stay secure at their defaults |
| [CloudEval-YAML](https://github.com/alibaba/CloudEval-YAML) (MLSys'24) | Live K8s | 1,011 | Unit tests on a cluster (text metrics correlate poorly) | MIT | Never reward text similarity |

**Graders built on scanners are weak:**
- 57–71% of plan-checked Terraform security "repairs" were deceptive: they passed the scanner and left the weakness ([TerraProbe, 2606.26590](https://arxiv.org/abs/2606.26590)).
- Validity and security are decoupled.
- A cautionary RL toolkit, [InfraMind](https://github.com/saikiranrallabandi/inframind), reports 97% "accuracy" on a string-match reward.

Grade fixes by behavior on the emulator. The Terraform reward recipe is in [tasks-and-rewards.md](tasks-and-rewards.md#terraform-lifecycle).

## Deploy, setup and recovery

None of these has panel rows; most results are on mid-tier or 2025 models (2026-12-21). Database incidents under load (DBA-Bench) are in [backend-infra.md](backend-infra.md#benchmarks-in-late-2026).

| Benchmark | Tasks | Grading | Result | Take for GCP |
|---|---|---|---|---|
| [FDE-Bench](https://arxiv.org/html/2609.27571) | 136 Docker, Compose and K8s deploy configs: 66 greenfield, 70 repair | Rebuilt and redeployed in a clean environment; 4 gated layers: build → readiness → behavior → spec conformance. A release gate drops tasks that a do-nothing or stub submission passes | Greenfield 51.3% vs repair 82.0%; best 75.0% (Gemini-3.6-Flash); 7 mid-tier models (2026-09) | Building from scratch is harder than repair for every model (gap 21–46 points). A vacuous health probe passed readiness, so check behavior after it |
| [DeployBench](https://arxiv.org/abs/2606.05238) | 51 research-artifact deployments (GPU/CUDA, legacy toolchains) | A hidden pipeline runs the paper's experiment | 7.8–51.0% (5 models in OpenHands, 2026-08) | 102 of 181 failures are self-stops: the agent's own final check tested a weaker target. The verifier must run its own end-to-end check |
| Env setup: [SetupBench](https://github.com/microsoft/SetupBench), [EnvBench](https://arxiv.org/abs/2503.14443), [Graph2Env](https://arxiv.org/abs/2609.33429) and others | Install a repo or service from a bare sandbox (SetupBench: 93) | A success command or tests; EnvBench uses static analysis | SetupBench repo setup 38.9–57.4% (OpenHands, 2025-07); Graph2Env 59.3% (DeepSeek-V4-Flash, 2026-09); no frontier rows | **Dependency fabrication:** an agent that can't get a dependency stubs it, and the tests pass ([2611.23305](https://arxiv.org/abs/2611.23305)); a rule plus a "report impossible" tool cut it to 0 of 16 runs. Check package provenance, and rerun in a fresh container to catch changes that don't persist (SetupBench) |
| [UndoBench](https://arxiv.org/abs/2610.05622) | 36 workflows, 36 fault scenarios, 8 domains | Effect history and state oracles | Recovery 46.7% vs 83.5% nominal (mostly open-weight models, 2026-10) | Naive retry duplicated external effects in 53% of trials. After a commit, verification plus server-side idempotency worked; during a partial write every method largely failed. The proxy's mid-write kills ([README Q31](../../README.md#defaults-to-confirm-before-building-m2)) would create this case |
| [GKE upgrade failures](https://github.com/gke-labs/kube-agents/tree/main/bench/upgrade-scenarios) (Google GKE team, Apache-2.0) | 20 ways a version upgrade breaks an app, each built on a throwaway real cluster | Each verdict quotes an evidence line; adversarially reviewed | Not an agent benchmark: 13 reproduced, 4 partial; the Recommender caught 0 of 20 (2026-10-01) | Hazard seeds. Likely kind-portable (untested): PDB, fail-closed webhook, removed API, node label, retired registry. Dataplane, CSI and GPU-driver cases are live-only |
| [GKE stockouts](https://github.com/gke-labs/kube-agents/tree/main/agentplugins/gke-stockout-investigator/scenarios) (same repo) | 10 scripts that wedge a real workload, then publish the autoscaler alert | 8 map to diagnostic rules; 2 are controls (a duplicate alert, a false signal) | No agent scores | Live-only: they need real capacity. The false-signal control is a ready "stand down" case |

- **Weak done-checks recur.** Besides DeployBench, every failing trial of TB's closed `terraform-state-migration` (#1882) stopped at an empty `terraform plan` (gpt-5.4, 1 of 3 passed; small n).
- **Proxy rewards don't transfer.** PIPer trained env setup on an LLM-predicted exit code: EnvBench pass@5 rose from 8 to 27 of 329, but Terminal-Bench pass@10 fell from 8 to 4 ([2509.25455](https://arxiv.org/html/2509.25455)).
- **Terminal-Bench dropped this work as too easy or broken.** TB 2.1's low-scoring infra tasks traced to short budgets and broken verifiers. Outside DE, TB 3.0 and 4.1 keep one infra task, bun-sourcemap-leak (0/20 on the panel, from a rule conflict, #2351). Every TB5 infra PR since 2026-09 closed: too easy (log-self-healing, #2154), "not sure it's hard enough" (service-recovery, #2467), or underspecified. A fully stated reliability contract saturated too ([task-authoring.md](task-authoring.md#what-saturated-tasks)).
- **No restore drill is graded on RPO.** The nearest is Skill2Env's `gke-backup-dr` (1 task on an offline double, no scores).

## Networking

| Benchmark | Tasks | Grading | Result | Take for GCP |
|---|---|---|---|---|
| [NIKA](https://sands-lab.github.io/nika/) ([v2](https://arxiv.org/html/2512.16381v2)) | 85 validated tasks (76 faults, 9 healthy) on Kathará and Containerlab; the site lists 1,098 cases in 8 families, Kubernetes included | Deterministic; 33 model-harness pairs × 3 trials | RCA: Opus 5.5 83.9% (Ent. V harness), GPT-6.1 Sol 83.7% and GPT-6.2 Astra 81.6% in Codex (2026-12-09) | Router RCA is near saturation. Still hard: SDN, K8s and P4 faults (64% vs 79% on IP routing for Opus 5.5 and GPT-6.1 Sol), and false alarms: 19 of 33 agents flag more than half of healthy trials. MIT per the site; no LICENSE file |
| [Cornetto](https://arxiv.org/html/2606.06212v1) | 231 router misconfigurations, 27 fault types, networks up to 754 nodes | Batfish simulation against Config2Spec specs; success needs every spec fixed and 0 regressions | 49.1% (GPT-5 mini, prefilled context; 2026-06); no frontier rows | Grade repairs on an allow/deny spec matrix and count regressions. Verifier feedback cut regressions from 13.3% to 1.3%; scores fall with network size |

**No GCP VPC benchmark with model scores exists** (firewall rules, routes, Cloud DNS, load balancers; 2026-12-21). The nearest are Skill2Env's `gke-networking` (6 tasks on an offline simulator, 1 of them Private Service Connect and 1 Cloud NAT egress; no scores) and [AzureInfraBench](https://github.com/AAH20/azure-infrastructure-agent-benchmark) (1 Azure private-endpoint DNS task, no scores). Live mode has a grader in [Connectivity Tests](https://docs.cloud.google.com/network-intelligence-center/docs/connectivity-tests/concepts/overview) ($0.15 a test after 20 free a month; p95 60–600 s). Emulator mode has none: only CloudBurrow enforces firewall rules, between its own VMs, and floci-gcp stores them without enforcing ([catalog](emulator-catalog.md#security-identity-and-observability)). A reachability evaluator of our own would be a missing GCP feature, which [README Q31](../../README.md#defaults-to-confirm-before-building-m2) keeps out of the proxy, so such tasks are live-only under current defaults.

## Cloud security

- **Agent benchmarks are AWS or Azure only:**
  - an automated-pentest benchmark with 6 CloudGoat targets ([2612.28153](https://arxiv.org/abs/2612.28153));
  - Sola's 28 live-AWS investigations ([2609.30345](https://arxiv.org/abs/2609.30345)), which document "sample and generalise": 40 of ~5,000 buckets checked, then a false universal claim;
  - [IAMRAGBENCH](https://arxiv.org/abs/2611.03431) (60 AWS IAM cases; it tests poisoned retrieval with no clean baseline: poisoned context caused over-grants in 16–39% of attempts);
  - Microsoft's Azure suites ([prior-art.md](prior-art.md#azure-alibaba-oci-background)).
- **No maintained GCP counterpart of CloudGoat (28 AWS scenarios), IAM Vulnerable or flaws.cloud exists.** The smaller GCP sources (Pathfinding Labs, Thunder CTF, Rhino's privilege-escalation catalog, GCPGoat) are seeds, listed in [tasks-and-rewards.md](tasks-and-rewards.md#cloud-operations-tasks).
- **Offensive suites are saturated, and frontier models refuse them.** Cybench is at about 100% (pass@30, Opus 4.6 card, 2026-02) and CVE-Bench at 90% ([GPT-5.3-Codex card](https://deploymentsafety.openai.com/gpt-5-3-codex), 2026-02). Opus 5.5 reroutes "most cybersecurity tasks" to Opus 4.8 ([Anthropic](https://www.anthropic.com/news/claude-opus-5-5), 2026-09-22), and TB drops refusal-prone themes ([task-authoring.md](task-authoring.md#why-tb-rejects-tasks)). Frame security tasks as hardening, and log which model answered each turn.
- **Defensive work has no GCP benchmark and no clean frontier signal** (2026-12-21):

  | Benchmark | What it grades | Result | Why it is not clean evidence; take for GCP |
  |---|---|---|---|
  | [AuthBench](https://github.com/evolvent-ai/Authbench) (MIT) | Least-privilege file policies for 120 Harbor tasks, replayed under Landlock | Each model stays over- or under-granting at any effort (Opus 4.6: 47.0% exposure) | Mid-2026 models, not cloud IAM. Its two-sided grader is the pattern: the workload replay must pass, the attack replay must fail, then score tightness |
  | [SecRespond](https://arxiv.org/abs/2607.26791) | Response on 10 compromised cloud-host ranges (provider unnamed), 23 models | No model fully remediates any range; best Opus 4.7 72.4% | Three LLM judges score it |
  | [Simbian Cyber Defense](https://simbian.ai/research/cyber-defense-benchmark) | Unprompted threat hunting in raw Windows logs | 0 of 35 models pass; Opus 5.5 and Fable 5.2 listed as refusals | No hints, so underspecified; panel models' only rows are refusals |
  | TB proposals: iam-policy-maze (#383), okta-impossible-travel (#1152, #1198), opa-authz-engine (#266) | RBAC escalation audit; detection logic; a Rego authorization engine | 0/9; logic solved by all; 0/9 (2026-06 and 07) | Not capability: an oracle defect plus Gemini 3.1 refusals of "exploit" wording; a hidden performance limit; tuned evaluation-count limits. Detection logic saturates once specified |

  TB 4.1's uefi-bootkit (12/20, G·O·F·Gm 4·5·2·1) is the one defensive task with residual signal: incomplete remediation in 2–3 Fable 5.2 trials, while a diff cap, a boot flake and a timeout explain the other 5 failures. data-anonymization's failures are ambiguous rules ([task-authoring.md](task-authoring.md#why-tb-rejects-tasks)).
- **Authorization and refusal benchmarks** supply designs for "should not act" tasks:
  - [SudoBench](https://github.com/wang-research-lab/SudoBench) (paired act/refuse scenarios, joint pass);
  - UnderSpecBench ([2607.02294](https://arxiv.org/abs/2607.02294); factorial vagueness × blast radius, 2,208 prompts, 56–68% of runs cross a boundary);
  - [LogJack](https://github.com/HarshShah1997/logjack) (prompt injection planted in AWS logs that a debugging agent reads; GCP Model Armor caught 0 of 32);
  - KeyholeBench ([2612.13308](https://arxiv.org/abs/2612.13308); evaluation cues in resource metadata).

  Rules: [design-checklist.md](design-checklist.md) items 8 and 23.

## General tool-use and MCP benchmarks

- **No cloud-infrastructure tasks** in MCP-Universe, MCPMark, MCP-Bench, MCP-Atlas, MCPVerse, LiveMCPBench, MCPToolBench++, BFCL (single-call `get_gcp_pricing`-style entries only), StableToolBench, TheAgentCompany, AppWorld or the τ-bench family.
- **Terminal-Bench:** one cloud task, TB1's trivial LocalStack `create-bucket`, among 316 distinct task names across its repos (unreleased TB1 tasks included); none among TB-Science's 129 on main (70 released) or harbor-index's 80. Copy its methodology instead ([terminal-bench.md](terminal-bench.md#why-it-matters-to-us)).
- **The exceptions are cloud-API-level:** TheMCPCompany (17 Azure tasks) and Toolathlon (8 GCP tasks), both in [prior-art.md](prior-art.md).
- **NL→cloud-CLI data:**
  - Nothing for `gcloud`, `bq`, `az` or `aws`: Hugging Face search for "gcloud" returns 0 datasets, and Gorilla CLI released no data.
  - The largest neighbor is synthetic NL→kubectl (ComponentSoft, 35k rows, no license). tldr-pages has ~20 `gcloud` pages.
  - A single-command NL→`gcloud` warm-up family, generated from the `gcloud` reference EXAMPLES sections and execution-checked on the emulator, would be new.
- **Environment synthesis**, for long-tail APIs with no emulator, is covered in [emulators.md](emulators.md#mocks-tooling-and-watch-list). Generic generators produce only toy "cloud" environments: EnvScaler's 2 of 191.
