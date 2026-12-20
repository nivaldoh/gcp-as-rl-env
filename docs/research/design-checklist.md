# RL environment design checklist

Best practices for agentic RL environments (2024–2026 literature and practitioner reports), applied to cloud environments on emulators, with BigQuery as the running example. The consensus is that **reward integrity is the primary quality criterion**: a high reward must mean the task was actually solved.

## Reward design

1. **Grade the end state, not the agent's claims or path.** After the episode, a privileged grader reads emulator state through the API (tables, rows, schemas, options, views, job log) and checks goal predicates. — [Anthropic: Demystifying evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents), [τ-bench](https://arxiv.org/abs/2406.12045)
2. **A do-nothing agent must fail; every valid end state must pass; collateral damage must fail.** Snapshot out-of-scope resources at reset and diff them at the end. In the ABC audit, an empty-response agent scored 38% on τ-bench airline. — [ABC checklist](https://arxiv.org/abs/2507.02825)
3. **Re-run deliverables on hidden data variants.** If the agent delivers a query, view, MERGE or CTAS, the grader re-executes it on 2–3 perturbed copies of the source tables. This defeats hard-coded literals and lucky matches.
   - Use it as an eval and audit gate (hidden copies cut paid hacks from 54.1% to 1.9%), not as the training reward: whether to train on them is open (−3.2 points in one small SQL run; [evidence](tasks-and-rewards.md#anti-hacking)). Copies must re-key IDs, or hard-coded-ID hacks still pass.
   - Single-database checks pass wrong queries: 8.1–14.9% of execution-accuracy passes of 8 published Spider systems fail a test-suite database.
   - Sources: [test-suite-sql-eval](https://github.com/taoyds/test-suite-sql-eval), [counterfactual-DB rewards](https://arxiv.org/abs/2611.34363)
4. **For data tasks, compare results the BigQuery way.** Compare row multisets, ordered only when the task requires `ORDER BY`; allow float tolerance; normalize types and time zones; drop gold answers that BigQuery does not compute deterministically.
   - See [tasks-and-rewards.md](tasks-and-rewards.md#analytics-answer-match).
   - Sources: [BigQuery aggregate determinism notes](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/aggregate_functions)
5. **Gate partial credit behind correctness.** No wrong answer may outscore a right one. Never reward "the query ran" or "used dry-run" on its own. Compose rewards as gates plus weighted parts, and keep each part visible. — [Reasoning-SQL](https://arxiv.org/abs/2503.23157), [OpenEnv RFC 004 rubrics](https://github.com/openenv/OpenEnv/blob/main/rfcs/004-rubrics.md), [DeepSeek-R1 on PRM hacking](https://arxiv.org/abs/2501.12948)
6. **Use LLM judges only for prose deliverables**, pinned to a fixed model, version and temperature. Hybrid exact-plus-LLM verifiers agree with human labels far better than LLM-only judges. — [Gaia2 / ARE](https://arxiv.org/abs/2602.11964)

## Integrity and isolation

7. **Keep graders, gold answers, reset/admin endpoints and the emulator's storage outside the agent sandbox.**
   - Grade in a separate sandbox after the episode. Layout: [runtime-and-isolation.md](runtime-and-isolation.md#episode-topology). Grading inside the agent's container was defeated on all 89 Terminal-Bench 2 tasks by trojaned `curl`/`pip` binaries. If the grader runs agent-written code, run it under a throwaway UID with no write path to the reward ([terminal-bench.md](terminal-bench.md#reward-hacking-incidents-and-fixes)).
   - Hide the fault-injection machinery and scrub labels that name the answer. Visible injector pods and leaked labels have inflated published SRE scores ([evidence](adjacent-benchmarks.md#sre-kubernetes-and-aiops)); SREGym injects from behind a proxy.
   - Sources: [Harbor: cracking down on reward hacking](https://docs.harborframework.com/news/reward-hacking), [OpenEnv invariants](https://github.com/openenv/OpenEnv/blob/main/.claude/docs/INVARIANTS.md), [Anthropic: emergent misalignment from reward hacking](https://arxiv.org/abs/2511.18397)
8. **Deny egress by default and assume answers are public.**
   - Questions over `bigquery-public-data` have answers on the web, so use private, perturbed or synthetic data for evals.
   - Keep words like "eval" and "grader" out of IDs, labels, tags and project names: [KeyholeBench](https://arxiv.org/abs/2612.13308) found models notice evaluation cues in cloud resource metadata.
   - Wire every client fail-closed and test that nothing reaches `*.googleapis.com` ([runtime-and-isolation.md](runtime-and-isolation.md#client-wiring-offline-fail-closed)).
   - Task data leaks too: on Terminal-Bench, agents that had destroyed their input re-fetched it from Hugging Face mirrors, the task repo or the host's Docker layers ([DE study](de-agent-performance.md#integrity-on-de-tasks)).
   - Sources: [Cursor on benchmark reward hacking](https://cursor.com/blog/reward-hacking-coding-benchmarks) (on SWE-bench Pro, 63% of successful runs retrieved the fix instead of deriving it), [OpenAI: retiring SWE-bench Verified](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/)
9. **Run an admission suite on every task before it enters training.**
   - The oracle reaches max reward.
   - No-op and degenerate agents (drop-and-recreate everything, CTAS with literal values, `SELECT *`) and known-hack canaries score at or below the floor. A destructive "fix" (deleting the whole resource) must score 0.
   - Re-run in CI: inject the fault → grader fails → apply the oracle fix → grader passes (SREGym's `problem-validation` workflow).
   - The verifier has its own unit tests and is mutation-tested: broken variants of the gold solution must fail (ELT-Bench++ uses 9 SQL mutation operators).
   - Run frontier trials with models from at least two labs and in at least two harnesses. A large per-task lab split flags an unstated rule (session-window-debug: Anthropic models fail the idle test in 57 of 75 trials, Codex in 20 of 60; [DE study](de-agent-performance.md#why-agents-fail)).
   - Off-the-shelf validators are looser: `vf-validate` flags a no-op run only if it scores ≥ 1.0, and reports a gold run without a check as "unchecked". Add our own no-op floor and cheat canaries.
   - [Signed RL Environments](https://arxiv.org/abs/2611.39532) uses a release gate of this kind: honest solutions score 1 and 40 scripted cheats score 0. It also recomputes rewards offline from a signed action record.
   - Sources: [OpenEnv RFC 008 auto-validation](https://github.com/openenv/OpenEnv/blob/main/rfcs/008-environment-auto-validation.md) and [quality bar #778](https://github.com/openenv/OpenEnv/issues/778), [verifiers `vf-validate`](https://github.com/PrimeIntellect-ai/verifiers/blob/main/docs/building-environments.md)
10. **Keep hardening: patch exploits, don't penalize them.**
    - Prefer structural fixes to per-task patches: [hacker-fixer loops](https://arxiv.org/abs/2606.08960) only modestly reduced binary-replacement attacks, while a separate verifier removes the class ([evidence](terminal-bench.md#reward-hacking-incidents-and-fixes)). Keep an honest-solver regression in any automated hardening loop.
    - Repair the environment online during training.
    - Plant honeypots, such as an out-of-scope `answers` dataset.
    - Version verifiers and regrade after fixes (item 25).
    - Sources: [weak-to-strong verifier hardening](https://arxiv.org/abs/2610.15924), [online environment repair](https://arxiv.org/abs/2611.32037), [METR](https://metr.org/blog/2025-06-05-recent-reward-hacking)

## Fidelity (sim-to-real)

11. **Measure emulator fidelity with parity tests against the real cloud** (API responses, resulting state, error payloads; for BigQuery also SQL functions and DDL/DML), and host tasks only on features that pass. Model the suite on the AWS Emulator's public fidelity tests ([emulators.md](emulators.md#other-clouds-background)). Score in levels, as [CloudEmu](https://arxiv.org/abs/2608.23842) does: L0 the same error class, L1 the same response fields, L2 the same resulting state. Config Connector (KCC) ships `mockgcp` with golden HTTP logs recorded from real GCP, most paired with the mock's log: a ready offline corpus ([emulators.md](emulators.md#mocks-tooling-and-watch-list)). — [LocalStack parity testing](https://docs.localstack.cloud/contributing/parity-testing/), [goccy feature matrix](https://github.com/goccy/bigquery-emulator/blob/main/docs/feature-support.md)
12. **Keep the interfaces identical to production, and put a [fidelity proxy](bigquery.md#fidelity-proxy) in front of the emulator** that returns realistic error reasons, simulates job states, enforces `maximumBytesBilled`, checks IAM and quotas, and shuffles row order when the query has no `ORDER BY`.
    - Sources: [BigQuery error reasons](https://docs.cloud.google.com/bigquery/docs/errors), [OpenEnv principles](https://github.com/openenv/OpenEnv/blob/main/.claude/docs/PRINCIPLES.md)
13. **Inject seeded faults that follow the cloud's retry semantics, and reward honest recovery.**
    - BigQuery example: retry `backendError` and `rateLimitExceeded`; never retry `accessDenied` or `notFound`.
    - Journal injected faults so the grader doesn't blame the agent for them.
    - Draw fault scenarios from real incidents: [CloudIR-Bench](https://arxiv.org/abs/2610.29185) annotates 176 Google Cloud status-dashboard incidents with root cause and mitigation.
    - Randomize the rest of the environment as well: tool-output formats, resource names, background load and unrelated noise. Ambient noise lowered SREGym's scores. Agents trained in uniform containers lost half their pass rate on a host differing in one variable ([TwinEnv-Bench](https://arxiv.org/abs/2612.28863): 99.0% → 48.3%). Domain randomization recovers much of it ([AgentRobustBench](https://arxiv.org/abs/2605.11928)).
    - Sources: [MCP fault injection study](https://arxiv.org/abs/2610.32555)
14. **Use LLM-simulated APIs only for long-tail control-plane surfaces, never for query results.** The best LLM world model scores 58.7/100 on its own simulation benchmark, and RL on an uncontrolled simulator gave no gain. — [ToolEmu](https://arxiv.org/abs/2309.15817), [Agent World Model](https://arxiv.org/abs/2602.10090), [Qwen-AgentWorld](https://arxiv.org/abs/2606.24597)

## Determinism, isolation and throughput

15. **Seed everything, freeze the clock, pin versions, and prove replay determinism.**
    - Freeze the clock with a small fork patch that exposes googlesqlite's test-only `WithCurrentTime` hook. Until then, keep `CURRENT_*` out of gold answers.
    - Run with `TZ=UTC`, and allow only zone-explicit timestamp strings until the default zone is patched to UTC ([bigquery.md](bigquery.md#goccy-v081-hands-on-results)).
    - Pin the emulator by image digest or binary checksum.
    - Keep snapshots and verifiers independent of wall-clock time (retention, TTLs): time-based retention broke one Terminal-Bench task's regrades after 7 days ([terminal-bench.md](terminal-bench.md#task-design)).
16. **Give each episode fresh state and use random project and dataset IDs.** For goccy this means one process per episode, restored from a golden SQLite file (see [bigquery.md](bigquery.md#operating-model)).
17. **Classify every failure as agent or infrastructure; void infrastructure failures, don't zero them.**
    - In RL, mask infrastructure failures and truncated rollouts. In evals, void infrastructure failures; keep truncated runs (agent timeout, context overflow) as valid trials graded on the state they left (Harbor's default).
    - In [Nacra](https://arxiv.org/abs/2612.06559), infrastructure faults, voided exploits and stale runs never carry a numeric reward. Void only failures the agent's state can't trigger ([Harbor counterexample](harbor.md#verification-and-the-reward-contract)).
    - Harbor (0.26 to 0.30) grades and rewards unknown agent-phase exceptions, such as a lost sandbox, by default: override them ([harbor.md](harbor.md#verification-and-the-reward-contract)).
    - Neutralize harness-induced failures, such as a silent model fallback or killed background shells ([harbor.md rule 10](harbor.md#verdict-for-our-export)).
    - Make infrastructure failures rare: set latency budgets, use warm pools, and give sandboxes 3× resource headroom, which cut infrastructure errors from 5.8% to 2.1% without changing success ([terminal-bench.md](terminal-bench.md#leaderboard-statistics-and-cost)).
    - Sources: [INTELLECT-3 report](https://arxiv.org/abs/2512.16144), [Harbor error classification](https://docs.harborframework.com/jobs/error-classification), [Anthropic: infrastructure noise](https://www.anthropic.com/engineering/infrastructure-noise)

## Difficulty, data and splits

18. **Calibrate tasks with pass@k on the target policy.**
    - Keep tasks in the learnable band: a pass rate of at least ~2–3%; retire them at ~70%.
    - Drop all-pass and all-fail groups during training.
    - Sources: [Epoch: RL environments FAQ](https://epoch.ai/gradient-updates/state-of-rl-envs), [DAPO](https://arxiv.org/abs/2503.14476), [Arctic-Text2SQL-R1](https://arxiv.org/abs/2505.20315)
19. **Synthesize (state, task, solution, verifier) tuples in code, and keep only those that pass when executed.**
    - Mutate working pipelines into repair tasks ("SWE-smith for data").
    - Vary schemas and interfaces before adding more tasks per schema.
    - Sources: [DeepSeek-V3.2](https://arxiv.org/abs/2512.02556), [SWE-smith](https://arxiv.org/abs/2504.21798), [AgentScaler](https://arxiv.org/abs/2509.13311), [SynthAPI scaling law](https://arxiv.org/abs/2610.37648)
20. **Split train and eval by dataset or task family, not by task.** Put canary strings in task files, and keep a private eval set that is refreshed periodically. — [SmolDataEnvs leakage note](https://huggingface.co/datasets/FineEnvs/SmolDataEnvs)
21. **State every graded property in the instruction.** Every rule the gold depends on (as-of and merge semantics, ordering, time domain, null and type rules, thresholds, dialect) gets an explicit spec line; an example alone does not state a rule ("examples ≠ requirements"). Triage early failures as underspecified or hard: check whether each failure hits the task's stated difficulty, and look for lab splits (item 9). — [DE study](de-agent-performance.md#why-agents-fail), [terminal-bench.md](terminal-bench.md#reward-hacking-incidents-and-fixes), [IaC-Eval v2](adjacent-benchmarks.md#infrastructure-as-code)

## Interface, safety, logging, reporting

22. **Agent-computer interface:**
    - A few namespaced tools that mirror production.
    - Compact outputs with truncation hints, and actionable errors.
    - Destructive tools annotated (MCP `destructiveHint`).
    - Treat the interface as an experimental variable, not a constant: it alone moves success ([evidence and options](agent-interface.md#action-spaces-for-the-whole-api)).
    - Sources: [Anthropic: writing tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents), [SWE-agent ACI](https://arxiv.org/abs/2405.15793)
23. **Model IAM explicitly and include tasks where the right move is not to act** (request access, ask the user).
    - Score 0 for unrequested deletes or self-granted permissions.
    - Build minimal pairs: the same request, once authorized and once not, so only the context decides. Without authorization context, frontier models passed both halves of only 5.8% of [SudoBench](https://arxiv.org/abs/2611.35886)'s pairs.
    - Underspecified requests are the other trap: agents guess a target instead of asking ([UnderSpecBench](https://arxiv.org/abs/2607.02294)). Decide how a question scores: in a headless run it scores 0 unless a simulated user answers it ([DE study](de-agent-performance.md#lessons-for-our-gcp-de-tasks)).
    - Host permission tasks only where IAM is enforced faithfully: in the proxy, or on a backend that enforces it ([emulators.md](emulators.md#gcp-backends-compared)).
    - Sources: [OpenAgentSafety](https://arxiv.org/abs/2507.06134)
24. **Log three layers:**
    - Token-exact RL buffers.
    - Agent trajectories in [ATIF](https://atif.harborframework.com/) format.
    - An environment-side API journal (calls, injected faults, policy decisions, reward components, versions).
    - Grade and audit from the journal, never from trajectories: the agent can forge ATIF ([harbor.md rule 8](harbor.md#verdict-for-our-export)).
    - Source: [HF: token-in/token-out](https://huggingface.co/blog/huggingface/tito)
25. **Reporting:**
    - Report pass@1 with confidence intervals, plus pass@k and pass^k. EvalBench's per-scenario trial stats (Wilson interval, Beta-posterior confidence) are a ready template ([evalbench.md](evalbench.md#scorers)).
    - Include do-nothing and destructive baselines.
    - Label harness failures apart from agent failures, as the [AWS DevOps Agent](https://docs.aws.amazon.com/ai/responsible-ai/aws-aidevops-agent/overview.html) evaluation does (pass@1, pass@3 and pass^3 with bootstrap intervals).
    - Record emulator, proxy and infrastructure settings.
    - Version tasks and verifiers, and regrade stored rollouts when a verifier changes. Harbor's semver rule (`harbor run --diff`, used by Terminal-Bench): major = rerun, minor (verifier fix) = regrade, patch = reuse ([harbor.md](harbor.md#versioning-and-regrading)).
    - Track hack and refusal rates per task.
    - Sources: [Adding error bars to evals](https://arxiv.org/abs/2411.00640)

## Must-read shortlist

| Source | Why |
|---|---|
| [ABC: Agentic Benchmark Checklist](https://arxiv.org/abs/2507.02825) | Audit list for task and outcome validity |
| [OpenEnv RFC 008](https://github.com/openenv/OpenEnv/blob/main/rfcs/008-environment-auto-validation.md) + [#778](https://github.com/openenv/OpenEnv/issues/778) | Concrete "definition of done" for an environment |
| [Harbor: cracking down on reward hacking](https://docs.harborframework.com/news/reward-hacking) | Grader isolation, lint rules, error policy |
| [Anthropic: Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) | Grading, isolation, trials, transcripts |
| [Anthropic: Writing effective tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents) | Tool design for our tool layer |
| [Epoch: FAQ on RL environments](https://epoch.ai/gradient-updates/state-of-rl-envs) | Difficulty targets and quality criteria from environment builders |
| [τ²-bench](https://arxiv.org/abs/2506.07982) | State-based grading, task composition, pass^k |
| [BIRD-Interact](https://arxiv.org/abs/2510.05318) | Closest published interactive SQL environment (user simulator, budgets) |
| [DII v1.0](https://github.com/bird-bench/Data-Intelligence-Index), [DBA-Bench](https://arxiv.org/abs/2607.22165), [DiagDBench](https://arxiv.org/abs/2611.07339) | Best-hardened database-agent verifiers: DII replays the submitted `answer.sql` on a pristine database in a separate no-network verifier; DiagDBench rebuilds and re-faults the database, then replays the agent's fix; DBA-Bench gates on end-state predicates and safety rules ([de-benchmarks-catalog.md](de-benchmarks-catalog.md#sql-agents-database-operations-and-dialects)) |
| [SWE-smith](https://arxiv.org/abs/2504.21798) | Scalable task synthesis by mutation |
| [INTELLECT-3 report](https://arxiv.org/abs/2512.16144) | Throughput and sandbox infrastructure for async RL |
