# Adjacent benchmark families: SRE, IaC, security, tool use

*Checked 2026-12-19.* Apart from Toolathlon's 8 GCP tasks (real GCP) and devops-bench's secret-rotation task (Secret Manager, judge-graded), none of these benchmarks runs agents against GCP managed-service APIs, on emulators or on the real cloud. They are here for designs, graders and costs. Precedents at the cloud-API level (GCP, AWS, Azure, Alibaba) are in [prior-art.md](prior-art.md). GCP task seeds found along the way (IaC corpora, privilege-escalation labs, rule sets) are in [tasks-and-rewards.md](tasks-and-rewards.md#cloud-operations-tasks).

## TL;DR

- **SRE / Kubernetes:**
  - The evaluations are mature (AIOpsLab, ITBench, SREGym), but none is an RL environment.
  - Live clusters cost about 8 vCPU and 16 GB per concurrent episode and minutes to deploy, so the few RL results mostly avoid live rollouts.
  - The field is moving to snapshot-and-replay.
  - No benchmark gives the agent Cloud Logging or Monitoring APIs as its investigation surface.
- **IaC:**
  - Many benchmarks exist, almost all on AWS or plain Kubernetes (IaC-Eval: 0 GCP tasks of 458). The few GCP items are plan-only, validate-only or multiple choice.
  - Grading is static (validate → plan → OPA/Rego over the plan), and those graders have measured bugs.
  - The only RL result, TerraFormer, is AWS-only and unreleased.
- **Security:** every LLM-agent cloud-security benchmark found is on AWS or Azure.
- **General tool use and MCP:**
  - These benchmarks contain almost no cloud-infrastructure tasks: Terminal-Bench has one (TB1's LocalStack `create-bucket`), and the only GCP ones are Toolathlon's 8, on real GCP.
  - No NL→`gcloud`/`bq` dataset exists.

## SRE, Kubernetes and AIOps

| Benchmark | Backend | Tasks | Grading | License | Take for GCP |
|---|---|---|---|---|---|
| [AIOpsLab](https://github.com/microsoft/AIOpsLab) (Microsoft, MLSys'25) | Live K8s (kind or VMs); Chaos Mesh + custom injectors | 89 active problems: detect, localize, analyze, mitigate | Exact match on answers; system-state check for mitigation | MIT | One fault yields 4 task variants; NoOp problems penalize false alarms; typed `get_logs/metrics/traces` map onto Logging and Monitoring APIs |
| [ITBench](https://github.com/itbench-hub/ITBench) (IBM, ICML'25) + ITBench-Lite / [ITBench-AA](https://huggingface.co/datasets/ArtificialAnalysis/ITBench-AA) | Live K8s; Lite and AA are offline snapshots | 94 scenarios in the paper (SRE, CISO, FinOps), 29 in the repo; AA: 59 SRE (Harbor adapter: open PR) | Root-cause entity match; AA scores precision at full recall (0 if a cause is missed) | Apache-2.0; AA CC BY 4.0 | Declarative fault spec (signals, targets, expectation); precision-at-full-recall for "investigate" answers |
| [SREGym](https://github.com/SREGym/SREGym) | Live K8s (self-managed; kind for a subset) | 90 problems in the paper (~220 in the repo with ports); 47 fault primitives × 139 services; Harbor adapter: open PR | Checklist LLM judge for diagnosis; programmatic mitigation oracles | MIT | Fault-primitive × target matrix as a task generator; ambient noise cuts end-to-end success by up to 15 points; per-problem CI: inject → oracle fails → recover → oracle passes |
| [Cloud-OpsBench](https://github.com/LLM4Ops/Cloud-OpsBench) (LLM4Ops; *not* the AWS CloudOpsBench) | Offline: per-case state snapshot + cached tool responses, served over MCP | 754 RCA cases, 57 fault types (Online Boutique, Train-Ticket) | Joint RCA accuracy + **evidence closure** (did the agent fetch the deciding evidence?) | MIT | The replay pattern for diagnosis tasks: deterministic, no live backend |
| [RCAEval](https://github.com/phamquiluan/RCAEval), [OpenRCA](https://github.com/microsoft/OpenRCA) | Offline telemetry | 735; 335 | Top-k service / element match | MIT | RCAEval's blind view renames cases because raw folder names gave away the cause |
| [InfraBench](https://github.com/InfraBen-ch/InfraBench) (HotInfra'26) | Containers / VMs (runtime not open-sourced) | 12 tasks | Separate **functional, durability and cleanup** verifiers: pass rates 91.5% → 80.9% → 38.9% | Apache-2.0 | Add durability and cleanup checks to every repair task |
| [Incident-Arena](https://github.com/abundant-ai/incident-arena), [ORCA-bench](https://hub.harborframework.com/datasets/orca-bench/orca-bench) | K8s per Harbor task; recorded telemetry | 20; 755 public | Functional verifiers under load; LLM judge (κ 0.91 vs humans) | Apache-2.0; none stated | Cost datapoint: 8 CPU, 16 GB, 40–77 GB disk and over an hour per trial. Fine for eval, prohibitive for RL |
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

## Cloud security

- **Agent benchmarks are AWS or Azure only:**
  - an automated-pentest benchmark with 6 CloudGoat targets ([2612.28153](https://arxiv.org/abs/2612.28153));
  - Sola's 28 live-AWS investigations ([2609.30345](https://arxiv.org/abs/2609.30345)), which document "sample and generalise": 40 of ~5,000 buckets checked, then a false universal claim;
  - IAMRAGBENCH (60 AWS IAM cases);
  - Microsoft's Azure suites ([prior-art.md](prior-art.md#azure-alibaba-oci-background)).
- **No maintained GCP counterpart of CloudGoat (28 AWS scenarios), IAM Vulnerable or flaws.cloud exists.** The smaller GCP sources (Pathfinding Labs, Thunder CTF, Rhino's privilege-escalation catalog, GCPGoat) are seeds, listed in [tasks-and-rewards.md](tasks-and-rewards.md#cloud-operations-tasks).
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
