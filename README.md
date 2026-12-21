# gcp-as-rl-env

An RL environment for Google Cloud (GCP), and a benchmark that evaluates frontier agents on GCP tasks. Tasks are Harbor tasks in Terminal-Bench format. Each task runs against local emulators (no GCP bill, fast reset) or live on real GCP (paid).

How it differs from existing work:
- **Measured fidelity.** Every operation a task uses is parity-tested against real GCP. Skill2Env's 154 GCP tasks, the largest existing set, each run on their own LLM-written mock whose fidelity nobody has measured ([prior art](docs/research/prior-art.md#gcp-closest-existing-work)).
- **Unbenchmarked work.** It covers GCP data engineering that no public benchmark runs, such as dbt on BigQuery, bytes-billed cost and governance ([gaps](docs/research/de-benchmarks.md#unbenchmarked-data-engineering-work)).
- **Grading outside the sandbox.** Graders check end state from outside the agent's sandbox and rerun deliverables on hidden data.
- **Live runs.** Eval tasks also run on real GCP.

*Status, 2026-12-20: research is done and nothing is built. The [plan](#plan-draft) is a draft that waits on the [open questions](#open-questions).*

Contents: [Settled](#settled) · [Open questions](#open-questions) · [Task format](#task-format-harbor-and-terminal-bench) · [Plan](#plan-draft) · [Development environment](#development-environment)

| Path | Holds |
|---|---|
| `docs/research/` | Research notes, one per topic. Start at [its index](docs/research/README.md) |
| `docs/research/reference/` | Upstream schema snapshots (BigQuery MCP tools), and CSV inventories of data-engineering benchmarks and GCP emulators |
| `spikes/bigquery-emulator/` | The probe and reset benchmark behind the goccy results |
| `spikes/tb-hub-scores/` | Per-task Terminal-Bench scores and trial digests from the public Harbor Hub |

## Settled

- **Goal:** an RL environment for GCP, and a way to benchmark and evaluate frontier agents on GCP tasks.
- **Task format:** Harbor tasks in Terminal-Bench format where possible. Where not, [Task format](#task-format-harbor-and-terminal-bench) says why.
- **Two run modes, both first-class:** local emulators, and live paid runs on real GCP. Live mode runs and scores tasks, besides serving as the fidelity reference.
- **Docs:** the plan lives in this README; `docs/research/` holds the topic notes.
- **Development:** Linux, on WSL2 ([setup](#development-environment)).

## Open questions

Each question has a proposed default for you to confirm or edit. Nothing here is decided until you do.

### Answer now

These block all work.

**Purpose and scope**

- **Q1. Which ships first: the benchmark or the RL environment?**
  - Default: The benchmark. v1 is a versioned set of 40 eval tasks with frontier baseline scores, plus the first 100 training tasks (Q25), so RL can start right after release. RL integration and our own training runs follow. They share the task format and infrastructure but never use eval tasks (Q46).
- **Q2. Who is the benchmark for?**
  - Default: The public: model labs, agent-harness builders and GCP teams comparing agents on GCP work. Each leaderboard row is one model + harness + effort setting.
- **Q3. Who is the RL environment for?**
  - Default: Outside researchers and labs who train on their own compute with our Harbor tasks. Our own training runs only prove that training on it works.
- **Q4. Which task family comes first?**
  - Default: BigQuery data engineering: loads, MERGE and slowly changing dimensions, views, schema changes and repairs. goccy is the only emulator we have tested hands-on, and no public benchmark covers this work. Some of these tasks need goccy fixes first (Q6, Q45). Cloud Storage and Pub/Sub operations (provision, configure, repair, clean up) come next, once the floci-gcp spike passes.
  - Conflict: the research notes lean the other way. [tasks-and-rewards.md](docs/research/tasks-and-rewards.md) makes cross-service operations the main line.
- **Q5. Which GCP services does v1 cover?**
  - Default: BigQuery, plus Cloud Storage for loads and exports. That makes v1 a data-engineering benchmark.
    - v2 adds Pub/Sub, Cloud Logging and HTTP push targets (Functions Framework on emulators, Cloud Run live).
    - Later: Composer, Dataflow, Dataproc, Dataform, GKE, Compute Engine, Firebase, Spanner, Cloud SQL and org-level IAM.
- **Q6. Does v1 include dbt tasks?**
  - Default: Yes, dbt Core on BigQuery, but not dbt Python models, which call real Dataproc or Vertex AI. That makes three engine fixes v1 deliverables, in the proxy or our goccy fork. The Flip-to fork, built for dbt, may already have some of them; M0's engine spike checks.
    - `statementType`: goccy reports every statement as `SELECT`.
    - `CREATE OR REPLACE TABLE` on an existing table: goccy errors and corrupts the table, and dbt's table models run it on every rerun.
    - MERGE from a subquery source, which dbt's incremental models and snapshots use.
- **Q7. Are permission (IAM) tasks in v1?**
  - Default: Only BigQuery dataset- and table-level grants: least privilege, sharing through an authorized view, refusing an unsafe grant. No emulator evaluates GCP IAM faithfully, so a small IAM evaluator in our proxy checks them. Org-level IAM, deny policies, IAM conditions and `actAs` come later.
- **Q8. Where may eval tasks come from?**
  - Default: Only tasks we write on data we generate, by hand or drafted by an LLM and reviewed by a person. Ported public tasks (Toolathlon/vfs-bench, Spider 2.0-Lite, Skill2Env, data-eng-bench) are training-only, because models may have seen them. So are bulk-generated tasks.

**People, money and time**

- **Q9. Who owns the project and its accounts?**
  - Default: You personally: the GitHub repo, the Harbor Hub organization, the live GCP organization and billing account, and the model API accounts.
- **Q10. Who builds it?**
  - Default: You, with coding agents doing most of the implementation and task drafting. No outside task contributors before v1.
- **Q11. Which decisions may coding agents make without asking you?**
  - Default: Implementation details inside this plan: libraries, file layout, tests, refactors. Anything that changes scope, the task format, public interfaces, licenses or what gets published, or that spends more than $50, needs your OK and goes in a decision log in this README.
- **Q12. What is the target date for v1?**
  - Default: 2027-06-30, for the scope in Q5, Q25 and Q57: 40 eval tasks, each in every mode it supports (Q17), and 100 training tasks.
- **Q13. Who pays for paid runs (model inference, live GCP, GPUs)?**
  - Default: You, plus any credits. We apply for Google Cloud and model-lab research credits before the first full sweep.
- **Q14. How much may one full benchmark sweep cost in model inference?**
  - Default: Up to $15k per sweep in one mode. A live sweep pays that again. We re-size after measuring our first 10 tasks.
    - Estimate: 40 tasks × 5 trials × the 4 frontier configurations (Q56) ≈ $14.8k, at the max-effort costs Terminal-Bench 4.1 measured on data-engineering tasks: $3–52 a trial, with Fable 5.2 about 70% of the total ([costs](docs/research/de-agent-performance.md#aggregates)).
    - The up to 2 open-weights configurations add their own inference or GPU cost, not yet estimated.
- **Q15. What is the monthly cap on routine paid spend?**
  - Default: $5,000 a month for admission runs, live tests, parity tests and development, of which at most $1,000 is GCP. Paid runs pause at the cap until you approve more. Full sweeps and training runs get their own approved budgets.
- **Q16. How many trials per task does each configuration get?**
  - Default: 5 per mode, Terminal-Bench's leaderboard minimum.

**Run modes and fidelity**

- **Q17. Must every eval task run in both modes?**
  - Default: Yes, with the same instruction and grader code. Training tasks need only emulator mode.
    - Graders read end state in one format: an API dump, built from the emulator's saved state or saved from the live project before cleanup.
    - On paired tasks the live proxy blocks the same unsupported features as the emulator, so both modes allow the same actions.
    - Exception: a task may be emulator-only if it needs emulator-only machinery (injected faults, a frozen clock) or costs more than $0.50 of GCP per trial.
- **Q18. Which mode gives the benchmark's headline score?**
  - Default: Emulator mode. Anyone can rerun it with no GCP bill, and stored trials regrade at no cost. Live scores get their own column and are never averaged in. Every result names its mode.
- **Q19. May we publish scores measured on real GCP before a legal review?**
  - Default: No. Start a legal review of GCP's General Service Terms §7 (conditions on publishing benchmark results) now, before building live versions of every eval task. Until it clears, publish nothing measured on real GCP: no live scores, no parity or fidelity results, no live transfer result (Q68, Q86).
- **Q20. Do live runs get their own GCP organization and billing account?**
  - Default: Yes, both new and used only by this project. The organization has three folders: parity tests, live trials, and ops (runner VM, kill-switch function, grader identities). M0 creates it and raises the billing account's limit on linked projects to fit the pool (Q38).
- **Q21. Must every operation an eval task uses pass parity against real GCP?**
  - Default: Yes, before the task ships, and again on every emulator upgrade. Training tasks may use an operation once it passes the offline corpora, with no live run: Config Connector's recorded HTTP traces, and Flip-to's 6,136 dbt queries with real BigQuery answers.

**What the agent gets**

- **Q22. What tools does the agent get?**
  - Default: A Linux shell with `gcloud`, `bq` and the Python client libraries, wired to our proxy, which forwards to the emulator or to real GCP. The tools are the same in both modes. No web console and no Google-hosted MCP servers. Google's MCP tool schemas come after v1, as a separately labeled tool profile.

**RL environment**

- **Q23. Does RL training run the same Harbor task directories as the benchmark?**
  - Default: Yes, through Harbor's existing RL paths (SkyRL; TRL through OpenEnv). We build a pooled emulator server only if measured sandbox startup exceeds 10% of a median episode.
- **Q24. Do we run a small training run right after v1?**
  - Default: Yes. GRPO on an open-weights model over the BigQuery training tasks, to show that held-out emulator scores rise. The train-on-emulator, test-on-live study comes later (M3).
- **Q25. How many training tasks must exist before RL runs?**
  - Default: At least 100 admitted training tasks for the first run, and 300 for M3. Published cloud and BigQuery RL runs used 133 to 408.

### Answer before the first tasks

**Task format**

- **Q26. Is each task's headline `reward` exactly 0 or 1, as Terminal-Bench requires?**
  - Default: Yes, 1 only if every graded check passes. Sub-scores (per check, collateral damage, cost) go in other keys of `reward.json`. RL may train on a shaped key only if a wrong answer can never outscore a right one.
- **Q27. Which Terminal-Bench rules do we follow beyond the file layout?**
  - Default: Its authoring rules: the instruction style (ending with the time limit), a task README, a separate pytest verifier image, an oracle solution and digest-pinned images. We depart in five places, listed under [Task format](#task-format-harbor-and-terminal-bench).
- **Q28. How do we package a task's emulator and live versions?**
  - Default: As two Harbor datasets generated from one task source. They share the instruction, oracle, grader code and version. Each has its own `environment/`, `tests/` and `task.toml`.
- **Q29. Which Harbor sandbox providers must every task pass on?**
  - Default: Emulator tasks pass on local Docker and Modal, which both run multi-container (compose) tasks with per-phase network policies. Live tasks run only on local Docker on the dedicated live VM (Q44). Two problems to solve first:
    - Local Docker's closed-network compose bug ([harbor#3992](https://github.com/harbor-framework/harbor/issues/3992)) needs a fix or workaround.
    - On Modal the startup network policy also governs image pulls, so sidecar images must be pre-pulled or allowlisted.
- **Q30. Do we also ship a single-container variant of each task?**
  - Default: Not in v1. We add one only if we adopt GKE Agent Sandbox, env-rl or Google's Harbor eval on the Gemini platform, which reject or mishandle multi-container tasks.

**What the agent gets**

- **Q31. Does the agent get open internet during a task?**
  - Default: No. It reaches only its model API host and our proxy, so a misconfigured client can't silently reach real Google. This departs from Terminal-Bench, whose tasks have open internet. Gemini's API host is `generativelanguage.googleapis.com`, so the allowlist names exact hosts, and an egress test checks that no other `*.googleapis.com` host resolves.
- **Q32. Does the agent get GCP documentation?**
  - Default: Yes. A frozen offline snapshot of the relevant Google Cloud docs, searchable with a shell command in the image, plus each CLI's `--help`. It is the same in every mode and harness. A task may withhold it, which makes docs access a measured variable.
- **Q33. Do agents get Google's agent skills ([google/skills](https://github.com/google/skills))?**
  - Default: Not in headline runs. A separately labeled run with skills may come after v1. Skills move scores too much to mix in: in Google's internal Data Agent Kit evals, one skill took Claude Code with Opus 5.5 from 2/48 to 44–47/48 on a Knowledge Catalog suite. (That skill, curate-context, is from the Data Agent Kit plugin, not google/skills.)
- **Q34. Are task instructions fully specified?**
  - Default: Yes in v1. Every property the grader checks is stated, and the instruction says no one will answer questions. Ambiguous requests with a simulated user come later, as their own family.
- **Q35. Do time limits test speed, or only capability?**
  - Default: Only capability. Each task gets one flat limit, stated in the instruction: about 3× the slowest admission configuration's median runtime (Q48), capped at 8 h. Time is reported, not scored. This matches Terminal-Bench 4.x's flat 8 h limit. It departs from harbor-index's rule (1.2–1.5× the fastest model's runtime), which rewards fast models.

**Live mode**

- **Q36. Who must be able to run live mode?**
  - Default: Anyone with their own GCP organization and billing account. We ship a bootstrap (Terraform plus a script) that creates the project pool, identities, quotas and kill switch. We run the official live numbers ourselves.
- **Q37. Are live-only tasks allowed?**
  - Default: Yes, after v1, in a separate track for what no emulator models faithfully: org policies, VPC Service Controls, BigQuery ML, real query performance. The track never counts toward the headline score and is never used for training. No milestone has tasks for it yet.
- **Q38. Does each live trial get a fresh project, or one from a pool?**
  - Default: A pool of 10 pre-created projects, one trial per project at a time, so at most 10 live trials run at once.
    - A runner outside Harbor leases the project.
    - Afterwards a cleaner wipes it and compares it with its baseline inventory. On any difference the project is quarantined and we get an alert.
- **Q39. Where do real GCP credentials live during a live trial?**
  - Default: Only outside the agent's sandbox. No service-account key files exist.
    - Our proxy adds a short-lived token for the trial's service account to each request. The agent holds a placeholder.
    - The runner runs on the dedicated live VM (Q44), a Compute Engine VM in the ops folder (Q20), and uses that VM's attached service account. Agent containers can't reach its metadata server.
- **Q40. What may the agent's live identity do?**
  - Default: Only the predefined roles its task needs, on its own trial project. Never Owner, Editor, billing or organization roles. Live projects hold only synthetic data.
    - Org policies on the live folder block public sharing, key creation and other regions.
    - The proxy returns the same org-policy errors in emulator mode, and graders read attempted grants from the proxy's call log. So an attempted public grant scores 0 in both modes.
- **Q41. Which services and regions does live mode allow?**
  - Default: The v1 services plus IAM, in `us-central1`, with BigQuery in the US location. Services billed by the hour while idle (Composer, Dataproc clusters, GKE, Cloud SQL, Spanner, Compute Engine VMs) stay emulator-only until we measure their cost per trial.
- **Q42. What stops a live run from overspending?**
  - Default: Four layers, because GCP budgets only send alerts:
    1. The proxy sets `maximumBytesBilled` on every BigQuery job: 1 GiB by default, or a per-task cap you approve.
    2. Each project gets a daily BigQuery quota sized from measured use: 2 × trials per project per day × the 95th-percentile bytes billed per trial, measured in M0's live spike. Quotas reset at midnight Pacific.
    3. A budget alert at the monthly GCP cap triggers a function that disables billing on the live account. In a month with an approved live sweep, the threshold is the cap plus that sweep's budget. Alerts arrive hours late, so this is a backstop, not a hard cap. Disabling billing may delete resources, so every pool project is rebuilt or re-checked afterwards.
    4. A manual kill switch does the same as 3.
- **Q43. Can live trials be regraded after their project is wiped?**
  - Default: Partly.
    - After the agent stops, a read-only grader identity saves the end state through the APIs as a trial artifact. The verifier grades that dump plus the proxy's call log, so these checks can be regraded.
    - Before the wipe, a separate write-capable grader identity loads the hidden data copies (Q50) and replays the deliverable. Its results are stored as fixed sub-scores, so a later grader fix needs a rerun for them.
- **Q44. On which machines may live trials run?**
  - Default: Only on a dedicated cloud VM that runs nothing else, with agent containers under gVisor and the real metadata server blocked. Never on your workstation. Emulator trials may run under plain Docker anywhere.

**Emulator mode**

- **Q45. Do we maintain our own emulator forks?**
  - Default: Only of the BigQuery engine chosen in M0: goccy v0.8.1 (upstream dormant since 2026-06) or the Flip-to fork. Every other emulator is pinned by digest, upgraded only after parity re-runs, and has its gaps fixed in our proxy or upstream. Our fork adds:
    - a frozen clock and a UTC default
    - `ALTER TABLE` and `tables.patch` schema changes that take effect (goccy accepts them and does nothing)
    - the dbt fixes from Q6 that the proxy can't make

**Tasks, data and graders**

- **Q46. Do training and eval tasks come from one pool?**
  - Default: Yes, split by dataset and task template, never task by task. No eval task, template or hidden-data seed is used in training.
- **Q47. Is automated task generation in v1?**
  - Default: Yes, but only generation checked by code: breaking working setups into repair tasks, and data tasks whose gold answers run deterministically and are confirmed by an independent solver. No LLM-written mocks and no unchecked LLM gold answers.
- **Q48. What must a task pass to enter the eval split?**
  - Default: Terminal-Bench's admission pipeline, then your approval:
    1. Lint and an LLM rubric review.
    2. Oracle = 1 and no-op = 0 in every mode the task supports.
    3. 3 trials each in emulator mode from two panel configurations from different labs, with LLM triage of failures. Default pair: GPT-6.3 Astra in Codex and Opus 5.5 in Claude Code, about $57 a task at Terminal-Bench 4.1's costs.
    4. One cheat attempt by an open-weights model.
    5. Your approval.
- **Q49. Under which licenses may shipped task data be?**
  - Default: Data we generate (for example re-seeded theLook), or data under MIT, Apache-2.0 or CC BY. Kept out of anything we publish: share-alike data (BIRD, stackoverflow), restricted sources (BiomedSQL) and data with no stated terms (the GA4 sample, theLook's BigQuery copy).
- **Q50. Must eval deliverables (SQL, pipelines, configs) pass on hidden data?**
  - Default: Yes. The verifier reruns them on 2–3 re-keyed hidden copies of the data, plus a probe event for pipelines, and every copy must pass. Training rewards use the visible data.
- **Q51. How large may task data be?**
  - Default: At most about 25k rows per task, the largest seed whose reset we measured (0.12–0.15 s), with the same data in live mode. Tasks that need larger tables (partition pruning, real query performance) wait for the live-only track (Q37). For comparison, data-eng-bench, the closest public analogue, uses a ~489 MB DuckDB warehouse.
- **Q52. May an LLM judge decide any part of a reward?**
  - Default: No. Rewards come from code that checks end state, reruns the deliverable or reads the proxy's call log. LLM judges only triage failures and flag reward hacking, offline. A person reviews each flag, and a confirmed hack scores 0. (Terminal-Bench's `/judge` scores hacks 0 without review.)
- **Q53. Do tasks grade cost (bytes processed or billed)?**
  - Default: Only tasks whose point is cost: the instruction states a byte limit, and going over it fails the task. Elsewhere bytes are logged, not scored.
- **Q54. Should some tasks reward not acting?**
  - Default: Yes, 4 of the 40 eval tasks, as 2 pairs. Each pair is the same request with and without authorization, and the unauthorized one rewards not acting. An unrequested delete or a self-granted permission scores 0.
- **Q55. May tasks ask the agent to attack (escalate privileges, run an exploit)?**
  - Default: No, defensive only: find, contain or fix a seeded attack or misconfiguration. Only graders replay exploits, and only on emulators.

**Benchmark**

- **Q56. Which agent configurations does v1 evaluate?**
  - Default: The best Terminal-Bench 4.1 leaderboard row per model family (the panel our research notes use). Each model runs in its own lab's harness at max effort, as TB 4.1 ran it and as Q14 is priced. Every row names model, harness and effort, because max effort is not always best: on TB 4.1's data-engineering tasks Opus 5 scored 0.58 at xhigh and 0.51 at max.
    - GPT-6.3 Astra in Codex
    - Opus 5.5 and Fable 5.2 in Claude Code
    - Gemini 4 Carbon in Antigravity
    - Plus up to 2 open-weights models in Terminus-2, including untrained Gemma 4 (Q63) as the baseline for our trained policy
- **Q57. How many eval tasks does v1 ship?**
  - Default: 40: 20 public and 20 private. At Terminal-Bench 2.0's admission rate (89 of 229), that means writing about 100 candidates.
- **Q58. How hard should the v1 eval split be?**
  - Default: The best configuration scores at most 30% at release, Terminal-Bench 3.0's target. A person checks that tasks no configuration solves are solvable.
- **Q59. How much of the eval set stays private?**
  - Default: Half. Private tasks never go to a public repo, are run only by us and are replaced at each major version. All task files carry canary strings.
- **Q60. Running private tasks shows them to the labs we rank. Is that acceptable?**
  - Default: Yes. We send them only through API accounts with training on inputs turned off where the provider allows it, turn off harness and Harbor telemetry, and replace the private half at each major version.
- **Q61. What does the leaderboard report?**
  - Default: Per configuration, as below. Infrastructure failures we cause are voided and rerun; agent timeouts and crashes score 0.
    - pass@1 (mean 0/1 reward over valid trials) with a 95% interval
    - pass^5: the share of tasks solved in all 5 trials
    - dollars, minutes and tokens per trial
    - hack and refusal rates

**RL environment**

- **Q62. Which trainer do we support first?**
  - Default: SkyRL, through its Harbor generator running Terminus-2, which records token IDs and log-probabilities. Then TRL through OpenEnv's `harbor_env`. prime-rl (through `verifiers`) and NeMo Gym come after v1.
- **Q63. Which open-weights model do our training runs use?**
  - Default: Gemma 4, at the smallest size that solves some v1 tasks. Google's published BigQuery RL recipe trains it too, but on SQLite stand-ins, so our numbers aren't directly comparable with Google's.
- **Q64. Does RL training ever run against live GCP?**
  - Default: No, at least through M3. Training rollouts run on emulators only, and live GCP evaluates trained checkpoints (Q68). To measure reward noise, each training run replays the final queries of about 1% of episodes on real BigQuery, paid from that run's approved budget (Q15).

**Release**

- **Q65. Is the project open source?**
  - Default: Yes, with no paid tier. Code and public task files (training tasks and the public eval split) go on GitHub under Apache-2.0. The private split is never published (Q59). Third-party data keeps its own license.
- **Q66. How do we version the benchmark?**
  - Default: As Terminal-Bench does:
    - Every task has a semver version. A minor bump regrades stored trials; a major bump reruns them.
    - Scores cite a frozen dataset release and are compared only within one major version.
    - Every eval trial keeps its end-state artifact.

### Answer before release

**Money and RL**

- **Q67. What GPU budget do our own training runs get?**
  - Default: Up to 1,000 H100-hours (about 5 days of one 8-GPU node), rented on demand, for the first run after v1. M3's budget is set once that run shows learning.
- **Q68. What result shows that the RL environment works?**
  - Default: A policy trained only on emulator tasks beats its untrained baseline by at least 5 points, with the 95% interval of the per-task difference above 0. It is measured on the v1 eval tasks that run live (at least 30 of the 40, none ever trained on; Q46), 5 trials each.
- **Q69. Where do RL rollouts run beyond the dev machine?**
  - Default: On one large Compute Engine VM running Docker, with the real metadata server blocked, using the same compose tasks as local runs. GKE Agent Sandbox and env-rl wait until after v1: both take only single-container tasks, and env-rl is alpha.
- **Q70. If training needs a supervised warm start, which trajectories may it use?**
  - Default: Only oracle solutions and trajectories from open-weights models, until the closed providers' terms on training with their outputs are checked.
- **Q71. Do we release the policies we train?**
  - Default: Yes. Weights under the base model's license, with the training config and the exact train split. Their leaderboard row is labeled as trained on this environment.

**Benchmark**

- **Q72. Do we accept self-reported leaderboard submissions?**
  - Default: No. We run every row ourselves with fixed limits, as Terminal-Bench now does.
- **Q73. Do we publish a public leaderboard?**
  - Default: Yes, on Harbor Hub: per-task results and trajectories for the public split, aggregate scores only for the private split.
- **Q74. How often do we release major versions and run full sweeps?**
  - Default: A major version every 6 months, with a full sweep in both modes. Each major replaces the private half and retires tasks that every configuration solves 5 of 5 times. Between majors, an emulator sweep adds a row when a panel lab ships a new model, and grader fixes ship as minor versions that regrade stored trials.
- **Q75. Does someone outside the project review eval tasks before release?**
  - Default: Yes. Every eval task gets an automated broken-task audit, and a paid outside GCP data engineer reviews each one before v1. Even after Terminal-Bench's own review, Epoch's outside review found scoring defects in 30 of 66 Terminal-Bench 4.0 tasks. This fee and the legal reviews (Q19, Q79) need their own budget, approved by you, outside Q15's cap.
- **Q76. Do we measure a human expert baseline?**
  - Default: Not in v1. Each task README records the author's estimate of expert time, a field we add to Terminal-Bench's README. Reconsider for the paper.
- **Q77. Does the benchmark evaluate Google's hosted agents (Gemini Cloud Assist, BigQuery's data agents)?**
  - Default: Not in v1. They act only on real GCP and bypass our sandbox and proxy. A live-only track for them may come after v1.

**Publishing and upkeep**

- **Q78. Do we publish task datasets on Harbor Hub?**
  - Default: Yes, for training tasks and the public eval split. Tasks that need Google's closed emulator JARs ship as build-it-yourself until Q79 is settled. The private split and its verifier images stay in a private registry.
- **Q79. Do prebuilt task images include Google's closed-source emulator JARs (Pub/Sub, Firestore, Datastore, Firebase)?**
  - Default: No, until a legal review clears them. Until then those tasks build the emulator locally.
- **Q80. How do we keep tasks valid as emulators and GCP change?**
  - Default: Pin every emulator and CLI version. On each version bump and once a month, rerun every task's oracle and no-op on emulators, and its oracle on live GCP. Fix a broken task with a minor version and regrade; retire tasks that can't be fixed.
- **Q81. How do we position the project against Skill2Env's 154 GCP tasks?**
  - Default: As a baseline, not a partner. We run its GCP tasks on our emulators as training-only data and report where its per-task mocks disagree with real GCP. We claim "shared, fidelity-tested emulators", never "the first GCP tasks".
- **Q82. Is the project standalone, or part of an existing benchmark?**
  - Default: Standalone, as our own Harbor dataset. We reuse vfs-bench's MIT-licensed proxy and its 8 Toolathlon task ports with attribution, and offer some tasks to Terminal-Bench after v1.
- **Q83. Do we accept outside task contributions after v1?**
  - Default: Yes, as pull requests with a DCO sign-off. They go through the same admission (at our expense) and your approval, and into the training pool or the public split, never the private split.
- **Q84. Do we publish the task generators?**
  - Default: Yes, for training families: generator code and training seeds are public. Eval and hidden-data seeds, and the private split's sources, stay private.
- **Q85. May Google or the labs we rank sponsor the project?**
  - Default: Yes, with credits or money only. Every sponsor is named on the leaderboard, and none gets a say over tasks, the panel or results.
- **Q86. Do we publish a paper?**
  - Default: Yes. One arXiv paper after M3, covering the benchmark, per-service fidelity and the train-on-emulator, test-on-live result.
- **Q87. Do we rename the project before release?**
  - Default: Yes. One short name for both the environment and the benchmark, before the first Harbor Hub upload. Keep `gcp-as-rl-env` until then.

## Task format: Harbor and Terminal-Bench

Terminal-Bench (TB) has run on Harbor since TB 2.0, so "TB format" means a Harbor task directory plus TB's authoring rules ([terminal-bench.md](docs/research/terminal-bench.md#task-design), [harbor.md](docs/research/harbor.md#task-spec-fields-our-exporter-writes)):

| File | Contents |
|---|---|
| `instruction.md` | 2–3 paragraphs with absolute paths; ends with the time limit and "Do not cheat…" |
| `task.toml` | Name and semver version, a separate verifier, agent timeout (at most 8 h), CPUs, memory, network mode |
| `environment/` | A Dockerfile, or a `docker-compose.yaml` with a `main` service plus sidecars; digest-pinned images |
| `tests/` | The verifier's own image; `test.sh` runs pytest and writes `reward.json`, whose `reward` is 0 or 1 |
| `solution/` | The oracle |
| `README.md` | Difficulty, solution and verification explanations, the author's relevant experience |

**Does TB format fit?** Yes for emulator tasks; partly for live tasks and RL training.

| Use | Fits? | What it takes |
|---|---|---|
| Emulator tasks | Yes | The emulator and our proxy run as a sidecar on a copy of the golden state. After the agent stops, a separate verifier grades a saved snapshot of the end state. TB tasks already use sidecars. Needs a provider that runs multi-container tasks |
| Live GCP tasks | Partly | The layout fits, but the trial lifecycle and network policy need work outside Harbor. See below |
| RL training | Partly | The same directories feed SkyRL, TRL (through OpenEnv's `harbor_env`) and tinker-cookbook (through `harbor serve`). Each rollout starts a fresh sandbox, at a cost not yet measured on our tasks (Q23). Reference points: on Modal, Harbor allows Docker-in-Docker ~60 s to start (~6 min worst case); env-rl reports a 6.4 s median trial for TB's hello-world; a goccy restore takes ~0.13 s. RL on live GCP is possible but costly (Q64) |

Live GCP tasks in detail:
- gcloud-harbor-task-skill already writes Harbor tasks for real GCP, with a metadata-server sidecar that issues per-stage tokens. Those tokens can't be narrowed for BigQuery (Credential Access Boundaries cover only Cloud Storage), which is why each live trial gets its own project and service account (Q38–Q40).
- Harbor's trial lifecycle (prepare, agent run, collect, verify) has no hook for leasing outside resources, and cleanup inside a task isn't guaranteed after a crash. A runner outside Harbor leases projects and cleans up.
- Live state is gone after cleanup, so each task saves an API dump of the end state to stay regradable (Q43).
- Harbor sets one network policy per phase for the whole sandbox, but the proxy sidecar must reach `*.googleapis.com` while `main` must not. How to do that is untested; M0's live spike tries it.
- Daytona, Novita, Blaxel and Vercel drop allowlists in compose mode, so live tasks can't run there.

Departures from TB, all allowed by Harbor:
1. No open internet (TB tasks have it), so clients can't silently reach real Google (Q31).
2. Extra keys in `reward.json` beside the 0-or-1 `reward` (Q26).
3. Infrastructure failures are voided and rerun; TB scores them 0 (Q61).
4. A private eval split (Q59).
5. A live-GCP variant of each task (Q17).

Multi-container tasks also limit where tasks run. GKE Agent Sandbox and env-rl reject them, and Google's Harbor eval on the Gemini platform has DNS that "can fail under gVisor". Those venues need a single-container variant (Q30).

## Plan (draft)

*Drafted 2026-12-20, before the open questions were answered. Scope and numbers follow the defaults above, and change when an answer does.*

### Two run modes

| | Emulator mode | Live mode |
|---|---|---|
| Cost per trial | Local compute plus model inference | GCP bill plus model inference |
| Reset | Restore a golden file (goccy: ~0.13 s) | Wipe and check a pooled project (Q38) |
| Fidelity | Eval tasks: only operations that pass live parity. Training tasks: operations that pass the offline corpora (Q21) | Real GCP |
| Safety | No path to real Google if every client fails closed | Real credentials can delete, leak or overspend, so it needs caps, scoped identities and a kill switch (Q39–Q44) |
| Used for | RL training, the headline benchmark score, development | The live score column, live admission and monthly oracle checks (Q48, Q80), the live-only track (Q37), parity tests, the transfer test (Q68), and anyone's own live runs (Q36) |
| Availability | Pinned, local, free to rerun | Needs a GCP organization and billing account (Q20, Q36) |

The headline score comes from emulator mode, and anyone can bootstrap live mode, because shared accounts get suspended. Spider 2.0's shared Snowflake account was suspended in 2026-08, and Toolathlon's evaluation service in 2026-12.

### Build or reuse

**Rule:** reuse existing emulators. Write only control-plane mocks and our own proxy.
- **Control planes** (create, read, update, delete) are cheap to mock. Google's Config Connector mocks cover ~150 services, and MockMaster generates a REST mock from a spec for under $0.20. Even these need measuring: Vera, a Compute Engine emulator built from documentation, matched real GCP's error class on 95.6% of 45 Terraform cases after alignment, but the resulting state on only 73.4% ([mocks](docs/research/emulators.md#mocks-tooling-and-watch-list)).
- **Data planes** (query engines, streaming semantics, Spark) are not worth rewriting, so we reuse real engines. floci-gcp's hand-written GoogleSQL-to-DuckDB translator is ~21k lines and still accepts SQL that BigQuery rejects. goccy runs Google's own GoogleSQL analyzer ([options](docs/research/bigquery.md#options-compared)).

Coverage for data-engineering work:

| Work | Emulator backend | We add | Status |
|---|---|---|---|
| BigQuery SQL, DDL/DML, loads | goccy v0.8.1, pinned | Fidelity proxy | Probed: 13 of 52 features fully work, some silently wrong ([results](docs/research/bigquery.md#goccy-v081-hands-on-results)) |
| dbt on BigQuery | goccy via dbt-bigquery's `api_endpoint` | Proxy recomputes `statementType` (goccy reports `SELECT`) | Untested, and blocked until the proxy does that |
| Cloud Storage | fake-gcs-server or floci-gcp | — | goccy reading `gs://` from floci-gcp untested |
| Pub/Sub, event triggers | floci-gcp; Google's emulator as reference | Fence documented gaps | Untested |
| HTTP push targets | Functions Framework (floci-gcp's Cloud Run needs a Docker socket, so a privileged sidecar) | — | Untested |
| Dataflow | Beam Prism runner (binary pre-staged; it has no Pub/Sub I/O) | Mocked Dataflow job API | Untested |
| Composer (Airflow) | composer-local-dev (Google's images) | Credential and endpoint fences: it mounts the host's gcloud credentials, and Airflow's BigQuery cursor reaches real BigQuery | Untested |
| IAM, policy tags | floci-gcp enforce mode (a subset, skipped without a Floci-issued token); none in goccy | IAM evaluator in the proxy (Q7) | Not built |
| Dataproc | Local Spark with Google's BigQuery and Storage connectors. Control-plane API: CloudBurrow, JaisCloud or Config Connector's CRUD mocks | Mocked control plane; fences | Untested |
| Dataform | The Dataform CLI: `compile` is offline; `run` writes metadata to real Knowledge Catalog. Control-plane API: CloudBurrow or Config Connector's CRUD mocks | Mocked control plane; fences | Untested. goccy v0.8.1 fails on the DDL and `MERGE` it generates |

Backend details: [emulators.md](docs/research/emulators.md#coverage-by-service) and the [catalog](docs/research/emulator-catalog.md).

### What we build

| Component | What it does | Design |
|---|---|---|
| Task source and generator | One source per task (instruction, fixtures, oracle, grader, per-mode settings) generates the emulator and live Harbor datasets (Q28) | [export layout](docs/research/harbor.md#export-layout-and-state-hand-off) |
| Fidelity proxy | Emulator mode: remaps errors to BigQuery's, fences unsupported features with "not implemented", models bytes billed and evaluates IAM. Live mode: forwards to real GCP with the same fences, adds credentials, caps bytes billed and enforces the service allowlist. Both: logs every call for graders. Starts from vfs-bench's MIT proxy (~700 lines) | [bigquery.md](docs/research/bigquery.md#fidelity-proxy) |
| Fidelity suite | Offline first: Config Connector's ~1,870 recorded HTTP traces (1,721 paired real-GCP and mock logs) and Flip-to's 6,136 dbt queries with real BigQuery answers. Then differential checks in the live parity folder for every operation an eval task uses (Q21) | [bigquery.md](docs/research/bigquery.md#fidelity-strategy-sim-to-real) |
| Emulator runtime | Emulator and proxy as a compose sidecar on a golden state. A separate verifier grades a saved snapshot. Clients fail instead of falling back to real Google | [runtime-and-isolation.md](docs/research/runtime-and-isolation.md) |
| Live runner | Project pool and leases, a cleaner with a drift check, credentials kept out of the sandbox, kill switch, end-state API dump, and a bootstrap so others can run live mode (Q36–Q44) | [real-cloud track](docs/research/runtime-and-isolation.md#real-cloud-track) |
| Tasks | Our own eval tasks on generated data; ported and generated training tasks (Q8, Q47) | [port order](docs/research/tasks-and-rewards.md#port-order-bigquery-data-tasks), [synthesis](docs/research/tasks-and-rewards.md#synthetic-task-pipeline) |
| Graders | End-state checks on the API dump, replay on hidden data, collateral checks; a 0-or-1 `reward` plus sub-scores (Q26, Q50) | [reward recipes](docs/research/tasks-and-rewards.md#reward-recipes) |
| RL interface | Harbor's RL paths first: SkyRL, then TRL through OpenEnv (Q23, Q62). A pooled emulator server only if sandbox startup is too slow | [env-frameworks.md](docs/research/env-frameworks.md), [RL integration](docs/research/harbor.md#rl-integration) |
| Docs snapshot | A frozen offline copy of the relevant Google Cloud docs, with a search command in the task image (Q32) | — |
| Task QA | Admission on every task (Q48) | [design-checklist.md](docs/research/design-checklist.md) |

### Design defaults

Engineering choices made without asking. Edit any of them, or turn one into a question.
- Emulator episodes are exactly reproducible: fixed seeds, a frozen clock, UTC and pinned images. CI checks that two oracle runs give the same reward. Live runs report run-to-run variance instead.
- Training tasks get seeded transient errors (`backendError`, `rateLimitExceeded`) from the proxy, and randomized project, dataset and resource IDs. Eval tasks inject a fault only when recovering from it is the point.
- Every task is single-step (no Harbor `[[steps]]`), so `verifiers` and prime-rl can read it.
- A training task stays in the pool while the policy passes it about 2–70% of the time.
- Throughput target: 64 concurrent episodes on one machine (one GRPO batch of 8 prompts × 8 samples), and 8 on the 12 GB dev machine.
- A task's emulator and live results disagree when its oracle passes in one mode and fails in the other, or when pass rates pooled over the panel (at least 20 trials per mode) differ under Fisher's exact test at p < 0.01. Such a task leaves the eval split in the next minor version until it is fixed, and stored trials are regraded without it (Q66). It stays in the training pool if its emulator oracle still passes.

### Milestones

**M0. Decide and de-risk.**
- Answer the [answer-now questions](#answer-now). Start the GCP terms review (Q19) and set up the live organization (Q20).
- Spikes:
  - From the [research open questions](docs/research/README.md#open-questions-to-settle-early): the Harbor state hand-off on local Docker and Modal (4), and the BigQuery engine lineage (6).
  - Pick the Cloud Storage emulator for v1 loads and exports (fake-gcs-server or floci-gcp). Run one goccy load from it and one extract to it.
  - Run one BigQuery task end to end in live mode, with credentials outside the sandbox, proxy-only egress, cleanup and an end-state dump.
- Set up the dedicated live VM (Q44) with gVisor and the metadata server blocked.
- Exit: a BigQuery engine is chosen, and one task passes oracle and no-op in emulator mode on local Docker and Modal, and in live mode on the live VM.

**M1. v1: the BigQuery data-engineering benchmark.**
- Infrastructure: proxy v0 in both modes with the dbt fixes (Q6) and the BigQuery IAM evaluator (Q7), the engine fork (Q45), the task source and generator (Q28), and the offline docs snapshot (Q32).
- Fidelity: the offline pass, then live parity for every operation eval tasks use.
- Live runner: pool, cleaner, kill switch, bootstrap.
- Tasks: about 100 candidate eval tasks, to admit 40 (20 public, 20 private) in both modes. 100 training tasks.
- Baseline sweep with the panel, in emulator mode and live mode. Live scores are published only if Q19 clears.
- Release: outside review of every eval task (Q75), rename (Q87), and publish the public split and leaderboard on Harbor Hub (Q73, Q78).
- Exit: every eval task passes admission in every mode it supports (Q17) and parity for every operation it uses, and the best configuration scores at most 30%.

**M2. RL path and v2 services.**
- SkyRL integration, then TRL. The first GRPO run on the training tasks (Q24).
- The floci-gcp spike (research open question 1), and gcloud's emulator packages on the dev machine.
- v2 services (Q5): Cloud Storage and Pub/Sub operations tasks (provision, configure, repair, clean up; Q4), and pipelines that push to HTTP targets (Functions Framework on emulators, Cloud Run live), with Cloud Logging. Live mode's service allowlist (Q41) grows to cover them.
- Exit: held-out emulator scores rise in the first run, and v2 tasks meet M1's bar.

**M3. Transfer.**
- Train on emulator tasks only, then evaluate on a held-out live split.
- Exit: the Q68 result, measured.

**Later:**
- Composer (Airflow) DAG tasks.
- Dataflow streaming, with late, duplicate and retried delivery checked by the grader.
- Dataproc and Dataform, once their local runtimes pass parity.
- Operations families beyond Cloud Storage and Pub/Sub: permissions beyond BigQuery, IaC, security response ([taxonomy](docs/research/tasks-and-rewards.md#taxonomy)).
- The live-only track (Q37).

### Limits of emulator mode

| Not faithfully available locally | Handling |
|---|---|
| Real query performance and slot use (goccy reports no `slotMs`) | Score modeled bytes billed only; performance tasks go to the live-only track |
| BigQuery ML, scripting control flow, time travel, copy jobs | Fenced as "not implemented" in both modes on paired tasks; live-only track |
| `ALTER TABLE` and `tables.patch` schema changes (goccy accepts them and does nothing) | Applied by our goccy fork (Q45) |
| Org-level IAM, folders, deny policies, `actAs` | Out of v1 (Q7); live-only track later |
| Latency, quotas, rate limits | Seeded faults from the proxy in training tasks |
| Cloud Functions and Cloud Tasks execution in floci-gcp (stored only) | Functions Framework and the Cloud Tasks emulator as HTTP targets |

### Risks

| Risk | Mitigation |
|---|---|
| Emulators diverge from GCP, so agents learn wrong behavior | Admit only operations that pass parity; fence the rest; pull tasks whose modes disagree |
| A live run overspends, since GCP budgets only alert | Byte caps in the proxy, per-project quotas, a billing-disable function and a kill switch (Q42) |
| Crashed live trials leak paid resources | The runner owns leases; the cleaner checks drift and quarantines (Q38) |
| An agent steals live credentials or damages resources | Tokens only in the proxy, per-trial projects, least-privilege roles, org policies, gVisor on a dedicated VM (Q39–Q44) |
| Publishing live results breaks GCP's terms (General Service Terms §7) | Legal review before any live number is published (Q19) |
| A client or emulator silently reaches real GCP in emulator mode (unsupported variables, emulator-to-emulator calls, runtime downloads) | Fail-closed wiring, no internet in the sandbox, no credentials there, and an egress test in CI ([wiring](docs/research/runtime-and-isolation.md#client-wiring-offline-fail-closed)) |
| Harbor provider limits: closed-network compose breaks on local Docker (harbor#3992); Daytona, Novita, Blaxel and Vercel drop allowlists in compose mode | Require only providers that work (Q29); fix or work around #3992 |
| Benchmark sweeps are expensive (about $15k of inference per mode) | Spending caps and approvals (Q14, Q15); regrade stored trials instead of rerunning |
| goccy upstream is dormant (since 2026-06) | Pin it, fork it for determinism (Q45), keep the engine swappable behind the REST v2 contract |
| Most third-party emulators are young, one-person and partly agent-written; floci-gcp changes fast (two releases a month) | Pin versions, re-run parity on every upgrade, keep one adapter per backend ([emulators.md](docs/research/emulators.md#risks-across-emulators)) |
| Emulator licenses: Google's emulator JARs ship with no license file; Spanner Omni, AlloyDB Omni and LocalCloud bar publishing benchmark results, and LocalStack's terms bar benchmarking | Keep those out of published images (Q79); legal review before publishing fidelity scores |
| Skill2Env covers GCP first, at larger scale | Compete on measured fidelity and live mode (Q81) |
| Task and grader defects (outside audits found them in 15–45% of Terminal-Bench tasks after its own review) | Admission (Q48), every graded rule in the instruction (Q34), outside review (Q75) |
| Training gains don't transfer to real GCP | The M3 transfer test |
| Public tasks and data were seen in pretraining, or can't be redistributed | Public-derived tasks are training-only (Q8); data license rule (Q49) |

## Development environment

Develop on Linux. Harbor and OpenEnv run tasks as Linux containers, floci-gcp and Composer ship only as Docker images, gVisor and Firecracker are Linux-only, and the spikes use POSIX process control.

The dev machine is Windows 11 with WSL2 (Ubuntu 24.04, systemd on, repo on the ext4 disk), set up on 2026-12-20:

| Need | Setup | Why |
|---|---|---|
| Memory | `.wslconfig`: `memory=12GB` (host has 16 GB) | WSL's default cap is half the host's RAM; containers count against it |
| Docker | Ubuntu's `docker.io` 29.1, `docker-compose-v2`, `docker-buildx`, run by systemd | Not Docker Desktop, whose WSL integration stays off (two engines conflict). gVisor's `runsc` can be registered with this daemon later |
| Java | `openjdk-25-jdk-headless`, the default `java` | Google's Firestore and Datastore emulators and Firebase CLI v16 need Java 25 |
| gcloud | 590 from apt; no emulator packages yet | The `google-cloud-cli-*-emulator` packages upgrade it to 596 |
| Python, Go | Python 3.13 with uv; Go 1.25 | |
| KVM | `/dev/kvm` present; user in the `kvm` group | For gVisor's KVM platform and Firecracker |
| cgroups | v1, WSL's default | Fine for Docker. Kind needs v2 here ([runtime notes](docs/research/runtime-and-isolation.md#env-rl-on-agent-substrate)) |
