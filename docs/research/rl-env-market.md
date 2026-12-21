# RL environments in 2026: buyers, open supply, generators, training results

*Researched 2026-12-21. Extends [env-frameworks.md](env-frameworks.md) (interfaces), [prior-art.md](prior-art.md) (GCP and other-cloud precedents) and [task-authoring.md](task-authoring.md#cost-and-effort) (task prices, QC value) with what labs buy, what open hubs hold, which generators and training runs worked, and what that means for GCP tasks after v1. Hub counts were pulled 2026-12-21 from the Prime Intellect Hub API, the Harbor Hub's public Supabase tables, `gh api` (NeMo Gym, OpenEnv) and the Hugging Face Spaces API. Keyword counts depend on the regex, so read them as approximate. Every claim was re-checked against its source, and corrections are applied. Counts and scores drift; each carries its date.*

## Verdict

- **Coding leads demand.** SemiAnalysis calls coding environments "the highest in demand"; Epoch calls coding "a major source of demand", with enterprise workflows growing (both 2026-01). No public vendor catalog lists cloud, DevOps, SRE or data-engineering environments, though labs buy some privately ("AWS terminals"). Vendors sell by the gain they give on named benchmarks.
- **Open SWE and terminal supply is huge. Cloud and ML-ops supply with real fidelity is scarce** (2026-12). Infra is about 0.45% of Harbor Hub tasks and at most 1.7% of Prime Hub environments. The ML-engineering sets (about 225 Harbor tasks) are eval-sized, and all date from 2026-06 on. Hackathon Spaces add about 260 toy SRE simulators.
- **GCP supply is thin and its fidelity is unmeasured** (2026-12). There is none on the Prime Hub or in Hugging Face Space names. Elsewhere there are Skill2Env's offline doubles (no public scores), Toolathlon's 8 tasks on real GCP, and TermiGen's file simulations with GCP names.
- **Verifier quality and task diversity beat environment count.** River kept under 30% of TMax (13.5k terminal tasks), dropping low-quality ones, and its RL gains rose 106% on TB-Lite. OT-Agent's task source alone swings TB 2.0 from 10.9% to 0.4%. Two generator steps have published gains: breaking a working environment (CLI-Gym) and targeting each seed's pass rate (Envs-FORGE).
- **Training transfers, with a gap.** Surge's 1,700 strictly verified tasks took Kimi K2.7 from 0.0 to 7.6 on TB4. Endless Terminals' generated tasks lifted its own dev set far more than TB 2.0. ML-engineering RL costs GPU-days per task unless the data shrinks.
- **No paper found trains RL on emulated cloud APIs.** The only published cloud-operations RL ran on real Alibaba Cloud accounts. A hobby GRPO run on AWS emulators gained nothing.
- **For us: the scarce gap is high-fidelity, cheaply reset GCP operations around data and ML platforms.** No public source measures demand for it. Task volume is cheap to generate. Measured fidelity, graders outside the sandbox and solvable difficulty are not ([For us](#for-us)).

## Buyers, prices and vendors

Task prices and QC value are in [task-authoring.md](task-authoring.md#cost-and-effort). Epoch's learnable pass-rate band is [checklist item 18](design-checklist.md#difficulty-data-and-splits).

| Source (date) | What it says | For us |
|---|---|---|
| [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs) (2026-01-12), interviews | Coding is "a major source of demand", code and math are most plentiful, and enterprise workflows are growing. A coding environment usually holds 1 task, a computer-use one hundreds. Its AI-research example is nanoGPT speedrunning. Cloud, DevOps, ML and data engineering are not categories | Demand for our domain is unreported, not shown absent |
| [SemiAnalysis](https://newsletter.semianalysis.com/p/rl-environments-and-rl-for-science) (2026-01-06), paywalled after the multi-agent section | Coding is highest in demand, and defunct startups are bought for their private repos. "AWS terminals" is among the platforms environments simulate. Google wants "coding and computer use, particularly ML related environments and tasks", bought by individual DeepMind teams. Anthropic uses "more than a dozen" vendors (SemiAnalysis's estimate) | Cloud terminals and ML environments are bought privately |
| Catalogs: [rl-list](https://www.rl-list.com/) (2026-10-05), [Surge](https://surgehq.ai/ots), [Turing](https://turing.com/advance/rl-gyms) (read 2026-12-21) | rl-list: 42 vendors, tagged Code 23, Enterprise 20, Computer Use 17, Long Horizon 14. Its "Infrastructure" segment is sandbox hosting (Modal, Daytona, E2B, …). Surge: 8 featured sets, each sold with a benchmark lift (GLM-5.3 on TB 4.0, 38.9 → 45.5); the full catalog is private. Turing: SWE, enterprise work, STEM. None lists cloud, DevOps, SRE or DE | No vendor sells our category publicly |
| [A.Team on Surge](https://www.a.team/talent/guides/rl-environment-companies-landscape) (2026-10-08) | Surge "lets labs train on a dataset first and pay if it moves the metrics they care about" | Value is lift on a named benchmark, so a training family needs an eval it moves |
| [OpenAI's research org](https://openai.com/index/research-acceleration-view-inside-openai/) (2026-09-06) | 3.1 agent-workdays per human workday by mid-August. Agents "excel at troubleshooting internal research infrastructure". Over six months, more than half of successful 4–8 h tasks needed a human intervention | Labs want gains in ML-infra operations and long horizons |

## Open supply by domain

Pulled 2026-12-21. "Infra" means SRE, DevOps, cloud, IaC and security operations, matched by keyword.

| Hub | Size | SWE and terminal | Infra | ML and AI engineering | GCP |
|---|---|---|---|---|---|
| [Prime Intellect Hub](https://api.primeintellect.ai/api/v1/environmentshub/) | 2,159 environments; 82–208 added a month in 2026 | `swe-rebench-v2-1` (21,272 tasks); 169 synthetic variants of SWE-bench Pro tasks | About 36 (at most 1.7%), mostly simulators (`oncall-env`, `sregym-env`, `iam-least-privilege`) | About 11 (2 MLE-bench ports, `nanogpt-speedrun`, `paperbench-env`, `frontierml`); 29 GPU-kernel | 0 by name, description or tags |
| [Harbor Hub](https://hub.harborframework.com) | 544 datasets; their latest versions link 688,194 tasks, counting a task once per dataset | Largest: TaskTrove instruction-following 46,391, `gdb` 33,786, `swe-rebench-v2.1-rl` 21,272, TMax about 13.5k | About 3,100 tasks (about 0.45%): orca-bench 755, devopsgym 728, sai-incident-index 534, enterpriseops-gym 296 | About 225 tasks in 13 datasets, all from 2026-06 to 2026-12, eval-sized (kitaru-bench 37, autoresearch-exam 29, frontier-ml 21) | Skill2Env (below). TermiGen's `gcp_*` and `bigquery_*` tasks use plain files, no emulator |
| [NeMo Gym](https://github.com/NVIDIA-NeMo/Gym/tree/main/resources_servers) | 233 resources servers | 22 SWE, 4 terminal | `enterpriseops_gym` | 0 (no MLE-bench) | `toolathlon_verified`: 8 tasks on real GCP |
| [OpenEnv `envs/`](https://github.com/openenv/OpenEnv/tree/main/envs) | 48 | — | 0 | [`posttrain_env`](https://github.com/openenv/OpenEnv/tree/main/envs/posttrain_env), brokered training jobs | 0 |
| [HF Spaces tagged `openenv`](https://huggingface.co/api/spaces?filter=openenv) | 4,723 | About 237 by name | About 260 SRE or incident, 71 cloud, 49 k8s, DevOps or IaC. Sampled names look like hackathon simulators | 8 | 0 GCP or BigQuery |

Two Harbor Hub sets already cover parts of our shapes. Neither has public scores (2026-12-21):

| Set | What it holds | Caveats |
|---|---|---|
| [Skill2Env](https://github.com/NVlabs/Skill2Env) (2026-09-18; 7,496 tasks) | 156 tasks by GCP name prefix (its repo says 154): GKE 78, Firebase 28, Agent Platform 22, Gemini API 10, BigQuery 8, Cloud Run 6, AlloyDB 4. The GKE tasks include batch/HPC 5 (1 Kueue), networking 6 (1 Private Service Connect) and DR restore 1. Also Model Armor 5, MCP-server building 21, judge audits 4 and CI 6 | Offline doubles and graders in the agent's container ([prior-art.md](prior-art.md#gcp-closest-existing-work)). The `lite` and `mid` subsets are picked by mean-reward bands for Qwen 9B and 27B models. GCP is about 2% of its RL mix, with no GCP-specific result |
| kitaru-bench (ZenML, on its [Kitaru](https://github.com/zenml-io/kitaru) framework; 37 tasks, 2026-11-22) | Budgeted backfill, idempotent nightly re-import, replay without side effects, judge calibration against 40 human reviews | Graded on stored workspace state |

## Generators that scale

| Generator (date) | Method | Scale | Lesson |
|---|---|---|---|
| [SWE-smith](https://arxiv.org/abs/2504.21798) (2025-04) | Inject bugs into working repos | 50k tasks, 128 repos | Best SWE source for SFT (OT-Agent), but high solve-none rates in RL ([DeepSWE](https://www.together.ai/blog/deepswe)) |
| R2E-Gym (2025-04) | Back-translate real commits | 8.1k | [DeepSWE](https://www.together.ai/blog/deepswe)'s best RL source: solvable beats plentiful |
| [SWE-rebench V2](https://arxiv.org/abs/2602.23866) (2026-02) | Mine issues, prebuild images | 32,079 issue tasks plus 120k+ PR tasks, 20 languages | SWE volume is solved. A 21,272-task RL cut is on both hubs |
| [CLI-Gym](https://arxiv.org/abs/2602.10999) (2026-02) | An agent breaks a healthy environment, guided by tests that pass | 1,655 tasks from 29 repos | SFT on 291 trajectories: 46.1% on TB 1.0, 31.0% on TB 2.0 (235B). Closest template for breaking a working GCP setup |
| [Endless Terminals](https://arxiv.org/abs/2601.16443) (2026-01) | An LLM writes task, container and test; solvability filter | 3,255 | Own dev set 10.7% → 53.3%, TB 2.0 1.1% → 6.7% (different base models): a synthetic-to-real gap |
| [OT-Agent](https://arxiv.org/abs/2606.24855) (2026-06) | 100+ ablations over 95 task sources | — | Source alone moves TB 2.0 from 10.9% to 0.4%. Mix the top 4–8 sources; 16 hurts. Diverse task descriptions are the bottleneck. SFT and RL rank sources differently |
| [River](https://arxiv.org/abs/2608.22631) (2026-08) | Drop low-quality environments; regularize the process | Less than 30% of TMax | RL gains +106% on TB-Lite and +30% on TB 2.1, 2B–27B: verifier quality beats count |
| [Envs-FORGE](https://arxiv.org/abs/2608.14312) (2026-08) | Estimate each seed's pass rate; rewrite instruction, fixtures, oracle and tests toward a target | 100 environments per comparison | +2.1 to +2.4 over the best fixed recipe. Difficulty targeting is automatable |
| Tool worlds: [AWM](https://arxiv.org/abs/2602.10090), [Agent-World](https://arxiv.org/abs/2604.18292), [DeepSeek-V3.2](https://arxiv.org/abs/2512.02556), [MiniMax M2.5](https://github.com/MiniMax-AI/MiniMax-M2.5) | Synthetic code- and database-backed tool environments | 1,000; 1,978 (19k+ tools); 1,827; 200,000+ | Agent-World: 0 → 2,000 environments took its 4-benchmark average from 18.4% to 38.5%. None claims cloud-API fidelity |
| [SERA](https://arxiv.org/abs/2601.20789) (2026-01) | Soft verification (partial line match) | — | 54.2% on SWE-bench Verified for about $2,000. Cheap checks suffice for SFT data, not for RL rewards |

## Training results and transfer

| Run (date) | Setup | Result | Lesson |
|---|---|---|---|
| [Surge, Kimi K2.7 Code](https://arxiv.org/abs/2610.00890) (2026-10) | 1,700 tasks: 1,000 repo tasks graded by hidden fail-to-pass and pass-to-pass tests, 700 terminal tasks with expert verifiers. One epoch of GSPO on a rank-32 LoRA | TB 2.1 67.4 → 82.0, TB4 0.0 → 7.6, SWE-Marathon 5 → 25, SWE-Bench Pro 60.1 → 64.8. Significant on 3 sets released after data collection (p = 0.004) | A small, strictly verified set lifts hard benchmarks. The reward also checked that existing behavior still worked |
| [DeepSWE](https://www.together.ai/blog/deepswe) (2025-07) | R2E-Gym; 64 H100s for 6 days; 512 containers per step | 42.2% pass@1 on SWE-bench Verified (59% with test-time scaling). The Docker daemon crashed, so it moved to Kubernetes, past 1,000 cores. RL on a Claude-distilled SFT model stayed flat for 100 iterations | Reset and concurrency are first-order costs |
| [SWE-RL](https://arxiv.org/abs/2502.18449) (Meta, NeurIPS 2025) | Similarity reward on public PR history | 41.0% on SWE-bench Verified; gains in 5 out-of-domain areas where SFT degraded | RL generalizes past its domain |
| [thinkingbox-training](https://github.com/microsoft/thinkingbox-training) (Microsoft, 2026-12-08) | VeRL on mocked business backends behind MCP, with database-state rewards | Qwen3.8-27B 51.70% → 60.78% pass@1. Tasks passing all 20 runs: 38 → 107 of 507 | Consistency is trainable on state-checked mocks |
| [AliyunConsoleAgent](https://arxiv.org/abs/2606.09447) (2026-06) | Real Alibaba Cloud accounts, rewarded by audit-log rules | SFT +13.61 pp, then GRPO +6.63 pp, to 63.52% pass@1 | The only published cloud-operations RL ([prior-art.md](prior-art.md#azure-alibaba-oci-background)) |
| [aws-rl-env](https://huggingface.co/spaces/Sizzing/aws_rl_env) (hobby, 2026-04) | SFT, then 35 GRPO steps on Qwen2.5-Coder-3B over vendored MiniStack emulators | 86.8% → 86.2%: no gain | The only emulator-backed cloud RL run found |
| ML engineering: [Yang et al.](https://arxiv.org/abs/2509.01684) (ICLR 2026), [SandMLE](https://arxiv.org/abs/2604.04872) (2026-04) | Per-task RL on 12 MLE-bench tasks, 1–3 days each on 8 A100s. SandMLE shrinks each task to 50–200 rows | Qwen2.5-3B beat Claude-3.5-Sonnet + AIDE by 22% on average, winning 8 of 12, but trained and tested on the same tasks. SandMLE: MLE-bench-lite medal rate +20.3–66.9% relative to SFT | ML-engineering RL is affordable only on shrunk tasks |

Small SRE RL runs are in [adjacent-benchmarks.md](adjacent-benchmarks.md#sre-kubernetes-and-aiops). [CloudEnv](https://github.com/Vishvam10/cloudenv) (OpenEnv on a local AWS emulator, 2026-03) publishes no results.

## What makes an environment worth training on

| Property | Evidence | For our environment |
|---|---|---|
| A sound verifier | River gained more from fewer, filtered environments. QC'd tasks train better ([cost and QC](task-authoring.md#cost-and-effort)). Skill2Env's Firebase graders import files the agent can edit | Grader outside the agent's container |
| Solvable but not saturated, for the policy in training | All-fail groups give no gradient (DeepSWE's solve-none sources). Band and retirement point: [checklist item 18](design-checklist.md#difficulty-data-and-splits) | Envs-FORGE-style targeting per seed |
| Diverse task descriptions | OT-Agent: more rollouts per task plateau; the top 4–8 sources beat 1 and 16 | Vary scenarios, not only seeds ([checklist item 19](design-checklist.md#difficulty-data-and-splits)) |
| Cheap, parallel, isolated reset | DeepSWE ran 512 containers per step. Real accounts are faithful but slow, and leftover state adds noise ([prior-art.md](prior-art.md#patterns-worth-copying)). Toy simulators are cheap with no fidelity | Emulators restored per episode ([bigquery.md](bigquery.md#operating-model)) |
| Real semantics | No generator above claims cloud-API fidelity ([checklist item 14](design-checklist.md#fidelity-sim-to-real)) | Parity-tested emulators |
| Brokered spend | OpenEnv's `posttrain_env` reserves each job's worst-case cost against a per-rollout budget, keeps credentials with the broker, and scores hidden splits in grader-only jobs (RFC 014, merged 2026-10-28 as design only) | The proxy's live-mode duties ([real-cloud track](runtime-and-isolation.md#real-cloud-track)) |

Eval and training want opposite difficulty: eval wants near 0% on the panel plus contamination resistance, training at least 2–3% for the policy. One family could serve both with a dial: hard hidden versions for eval, easier varied siblings for training. The dial is our synthesis and untested.

## For us

- **v1 is unchanged.** It is one eval task, and README Q2 builds nothing purely for RL ([key decisions](../../README.md#key-decisions-answer-before-m0)). This note feeds the RL work listed [after v1](../../README.md#after-v1).
- **Build where supply is scarce and fidelity can be measured.** That is GCP data-plane operations around data and ML platforms, on emulators we parity-test. Candidate shapes are in [ml-ai-engineering.md](ml-ai-engineering.md#task-shapes) and [backend-infra.md](backend-infra.md#task-shapes). Skip generic SWE and toy SRE simulators: both are oversupplied.
- **Generate training tasks by breaking working GCP setups** (CLI-Gym), then target each seed's pass rate (Envs-FORGE). Both are untested on GCP. This extends the [synthetic task pipeline](tasks-and-rewards.md#synthetic-task-pipeline): planted faults are training curriculum, not eval cruxes.
- **An eval crux must still pass the kill test** ([choosing the crux](task-authoring.md#choosing-the-crux)). Stated-rule, policy-bound work has the most evidence, none on GCP, and it is decaying ([what has held](task-authoring.md#what-has-held)).
- **Position on measured fidelity, not task count.** Skill2Env already reaches Agent Platform, Gemini, Model Armor, Kueue and Private Service Connect on offline doubles. We have no emulator for most of these either. Our planned edge is parity tests, graders outside the sandbox and live mode ([README Q37](../../README.md#defaults-to-confirm-before-release-m4)).
