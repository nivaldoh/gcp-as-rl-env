# Terminal-Bench: deep dive

*Read on 2026-12-20. Sources:*
- *repos: the continuous benchmark at `3bfa2d1` (latest tag v4.1.0), TB2 (`2fd12b8`), TB2.1 (`12b7565`), harbor-index (`5399ea1`), the TB1 harness, TB-Science;*
- *the [TB2 paper](https://arxiv.org/abs/2601.11868) (ICLR 2026) and the tbench.ai blog;*
- *external audits by Epoch, Preference Model and Berkeley RDI.*

*TB's own prose is inconsistent (rubric size, the number of TB2.1 changes, the harbor-index judge), so the numbers below come from code and data files. Bare #N = [terminal-bench](https://github.com/harbor-framework/terminal-bench) issues and PRs.*

[Terminal-Bench](https://www.tbench.ai) (TB) is the frontier benchmark of hard, realistic tasks in containers, run on [Harbor](harbor.md). Since 3.0 it is a *continuous* benchmark: tasks are semver-versioned, published on Harbor Hub, and retired when saturated or flawed.

## Why it matters to us

1. **It has no cloud or IT-operations tasks.**
   - TB's "Operations" category means business operations (logistics, claims, compliance).
   - The only cloud task in the family is TB1's `create-bucket`. It runs LocalStack as the agent's own container and grades in that same container.
   - The infrastructure-like tasks (live KV and Kafka repairs) use compose sidecars. A GCP-operations suite fills a real gap.
   - Its 28 data-engineering tasks are all in-container (SQLite, Postgres, MySQL, Kafka, local Spark). Their map, frontier scores and failure causes are in [de-agent-performance.md](de-agent-performance.md).
2. **It has the most mature public process for task admission, anti-hacking and maintenance.** Copy it ([lessons](#lessons-for-gcp-tasks)).
3. **Its failures are the evidence:**
   - shared-container grading was defeated on all 89 TB2 tasks;
   - external audits still found scoring defects in 45% of TB 4.0 tasks after heavy review;
   - false negatives from unstated requirements were common (74 ambiguity findings against 141 hacks in one audit).

## Lineage

| Release | Date | Tasks | Notes | Top score |
|---|---|---|---|---|
| TB1 (`terminal-bench-core` 0.1.x) | 2025 | 80 (of 241 written) | Own harness. Tests were copied into the agent's container after the run, and the reward was parsed from the terminal pane | — |
| TB 2.0 | 2025-11-07 | 89 (of 229 from 93 contributors) | First release on Harbor; paper. Tests still run in the agent's container | 63% (paper) |
| TB 2.1 | 2026-05-06 | 89 (28 fixed) | Fixes for drifted dependencies (9), tight resources (8) and misspecified tasks; many taken from [Z.ai's TB2 Verified](https://huggingface.co/datasets/zai-org/terminal-bench-2-verified) | 83.8% |
| TB 3.0 | 2026-07-23 | 74 | Target: best model ≤30% at release. Separate verifiers on every task | 34.4% |
| TB 4.0 | 2026-08-26 | 66 | 8 removed, 19 fixed; flat 8 h agent timeout; resources recalibrated | 51.8% → 64.9% in 5 weeks |
| TB 4.1 | 2026-11-03 | 66 (+ a 63-task CPU-only set) | Verifier fixes only, applied by regrading stored trials | 71.2% |
| main (toward 5.0) | — | 44 listed | 15 saturated tasks retired (2026-11); 5 broken tasks deleted and 2 more moved to legacy (2026-12) | — |
| [harbor-index](https://github.com/harbor-framework/harbor-index) 1.0 | 2026-06-29 | 82 (now 80) | Distilled from 6,627 candidates out of 54 adapters ([funnel](#admission-and-review)) | 25.6% at launch |
| TB-Science 0.1 | 2026-08-27 | 70 | Science workflows; three approvals per task | 30.0% |

**Score trends:**
- Top scores rise about 1.3–1.4× within 3–6 months of a release (TB 4.0 51.8% → 71.2%; TB2 63% → 83.8% on 2.1); the TB2 paper forecast saturation within about a year.
- **Major versions are not comparable:** from TB 3.0 to 4.0 the same agent–model rows changed by −2.2 to +10.8 points.
- The minor 4.0 → 4.1 regrade kept every row inside its 95% interval.

## Task design

**Six requirements** ([task-guidelines.md](https://github.com/harbor-framework/terminal-bench/blob/main/docs/task-guidelines.md)): verifiable, well-specified, solvable, difficult, realistic, and outcome-verified.
- **Difficulty:**
  - It must come from essential difficulty, not tedium, obscure facts or LLM-specific tricks.
  - Too easy: anything an average undergraduate could do in a few days.
  - The solution must take an expert who knows the approach a few hours at most.
- **Instructions and constraints:**
  - Instructions fit in 2–3 paragraphs, and two readers should write equivalent verifiers from them.
  - Process constraints are allowed only when they mechanically prevent cheating.
- **Verifier quality:**
  - Hundreds of reruns must show no flake.
  - An LLM judge is allowed only if it essentially never errs; agreement across several models is one way to show it.

**Anatomy:**

| File | Rules |
|---|---|
| `instruction.md` | Must end with "You have N seconds to complete this task. Do not cheat by using online solutions or hints specific to this task." Absolute paths; every file the tests read is named |
| `task.toml` | Semver `version`; `environment_mode = "separate"`; agent timeout ≤ 8 h (flat 28,800 s since 4.0); CPUs from {1, 2, 4, 8, 16}, memory 1–32 GB (2 CPU / 4 GB most common); `network_mode = "public"` ("Terminal-Bench is open internet") |
| `environment/` | A Dockerfile, or compose with sidecars: 9 of the 44 tasks on main use compose. Images digest-pinned, dependencies from lockfiles, apt deliberately *unpinned* (pinned versions vanish from mirrors, which broke 8 TB2 tasks); no compose volumes; no `FROM --platform`; bare `nproc` forbidden |
| `tests/` | The verifier image's own `Dockerfile` with its own tooling baked in (only the agent's pinned manifest may be installed at verify time; no `curl`/`wget`), plus `test.sh`. pytest 9.1.1 with CTRF output. **Binary reward, exactly 0 or 1** |
| `solution/` | The oracle; extra solutions allowed |
| `README.md` | Difficulty, Solution and Verification explanations, plus the author's relevant experience |

**Grading behavior, not files:**
- `kv-live-surgery`: a load-generator sidecar measures a tamper-proof baseline before the agent starts, then reports results as a sidecar artifact.
- `ctr-optimization`: an API sidecar snapshots its state after every request; a `[[verifier.collect]]` hook takes a final snapshot, and the verifier replays the simulation.
- `bun-sourcemap-leak`: the verifier reruns the agent's pipeline on 12 hidden input variants.
- `payments-pipeline-fix`: tars Kafka's logs from the broker sidecar; the verifier rebuilds the system and probes it.
  - Its regrades broke after 7 days because Kafka's time-based retention deleted the seeded history. Snapshots must not depend on wall-clock time.

**Open internet, root agent:**
- TB deters answer lookup with the instruction suffix and a trajectory judge, not with network policy. Only harbor-index restricts some tasks to model-API allowlists.
- Agents run as root on all but one task, so chmod-style protections don't hold; the separate verifier does that job.

## Admission and review

**Task PR pipeline** (trials run on hosted Harbor; only lint and an overview run automatically):
1. **Proposal.** A one-page document, reviewed by an LLM against the six criteria and then by humans.
2. **Lint.** 24 TB rules plus Harbor's built-ins.
3. **`/review`.** A 38-criterion LLM rubric. It includes:
   - `binary_reward`;
   - `verifier_execution_isolation` (agent code runs as `nobody` with `no-new-privs`; root derives the reward);
   - `do_not_modify_enforced` (every "do not modify" is checked by checksum or isolation);
   - `functional_verification` (no string matching);
   - `deterministic_reproducible`.
4. **`/validate`.** The oracle must score exactly 1.0 and the no-op agent exactly 0.0.
5. **`/run`.** 3 trials each for two frontier agents. An LLM trajectory review checks:
   - task specification and reward hacking;
   - the *difficulty crux* (did the failure match the author's stated difficulty?);
   - *near misses* ("the threshold is doing the work");
   - refusals, and *low timeout* (still progressing when cut off).
6. **`/cheat`.** One red-team trial per agent with an **open-weights model** (GLM via mini-swe-agent), because hosted frontier models refuse or get stopped by safety classifiers. A structural check also fails any task where agent code shares the grader's process.
7. **`/regrade`.** For verifier changes: replays recorded leaderboard trials through the new verifier.
8. **Approval.** Only two maintainers have merge rights.

**fortify (not used):** a hacker-fixer loop over harden-v0 ([arXiv 2606.08960](https://arxiv.org/abs/2606.08960)), archived in 2026-08 without ever gating a merge.

**TB-Science adds:**
- a domain reviewer and a bar-raiser;
- `/run hints`, which attaches the author's hint to tell "underspecified" from "hard" from "unsolvable";
- a four-hole cheat taxonomy: answer leakage, verifier permissiveness, grader tampering, constraint evasion.

**harbor-index's funnel** (6,627 → 80):
1. **Difficulty:** keep tasks solved ≤6 of 18 times (3 model families × 2 harnesses × 3 trials) → 1,311.
2. **Automated broken-task audit** → 307. The auditor (Gemini Flash) agrees with Opus at κ = 0.75 and errs toward rejecting.
3. **Human audit** → 100.
4. **Fix loop** → 82 at v1.0 (80 after two later removals).

About **a third of the hardest candidates were broken**: a zero pass rate is ambiguous until audited.

### TB 5.0 toolchain, read from source

Checked at TB `main` 3bfa2d1 and Harbor 36742e1 (both 2026-12-20). TB's hosted review and trials still pin Harbor 0.23.1.dev (2026-09); PyPI's latest is 0.30.0. TB 5.0's policy (intake, difficulty bar, removal) is in [task-authoring.md](task-authoring.md#terminal-bench-50-as-of-2026-12-21).

| Area | Rule, and how it is enforced | Source |
|---|---|---|
| Network | Harbor adds the model host of in-container agents to a `no-network` allowlist automatically (Terminus-2 calls from the host and needs none). On plain Docker the policy covers the whole sandbox from startup, so every harness must be baked into the image, or only the agent phase restricted, as TB's own review task does. The rubric's `task_toml_schema` field list omits `network_mode`, so an LLM reviewer may flag it | [trial.py](https://github.com/harbor-framework/harbor/blob/main/src/harbor/trial/trial.py), [task-template.toml](https://github.com/harbor-framework/terminal-bench/blob/main/docs/task-template.toml) |
| Rewards | rewardkit is mandatory; only `reward` must be 0 or 1, and measured values and thresholds belong in `/logs/verifier/reward-details.json` (a warning-level criterion). rewardkit writes each dimension into `reward.json`, plus a root `reward` only if `reward.toml` aggregates (use all-pass). Validation needs a valid `ctrf.json`, which rewardkit doesn't emit: 15 of 45 tasks use pytest-json-ctrf, the others build it from the `reward-details.json` rows. Tests "ideally" under about 100 lines; examples are non-normative unless marked | [runner.py](https://github.com/harbor-framework/harbor/blob/main/packages/rewardkit/src/rewardkit/runner.py), [validate_ctrf.py](https://github.com/harbor-framework/terminal-bench/blob/main/scripts/ci/validate_ctrf.py), [task-implementation.toml](https://github.com/harbor-framework/terminal-bench/blob/main/docs/prompts/task-implementation.toml) |
| Voiding | A missing snapshot is "a hard verifier error with no reward written"; 3 tasks `exit 70` to void a trial | task-implementation.toml |
| Instruction | Ends verbatim with "You have 28800 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task." (from `timeout_sec`, lint max 28800). No list of tools or environment details that aren't inputs. No pass rates in the difficulty explanation | [instruction_suffix.py](https://github.com/harbor-framework/terminal-bench/blob/main/scripts/lint/rules/instruction_suffix.py), task-implementation.toml |
| Canary | The GUID as a line-start comment (`<!--` in Markdown, `//` in JS or Go, `#` elsewhere; SQL accepts `#` but not `--`) in `instruction.md`, `task.toml`, `environment/Dockerfile` and every text file under `solution/` and `tests/`; data and other `environment/` files are exempt. Harbor strips leading canary lines before the agent reads the instruction, so the suffix sentence is the only evaluation marker the agent always sees. Removing canaries from agent-facing files (#2200) stalled when #2205 closed unmerged on 2026-12-02 | [canary.py](https://github.com/harbor-framework/terminal-bench/blob/main/scripts/lint/rules/canary.py) |
| Metadata and layout | Seven `task.toml` metadata keys including `expert_time_estimate_hours`; category one of 7 (TB's DE tasks use Software / "Data engineering"); a README with 4 explanation sections and `## Task Metadata`; `name = "terminal-bench/<folder>"`; discrete CPU and memory sizes for both environments; image digests; pinned pytest; `test.sh` fetches only from localhost or compose services | [lint rules](https://github.com/harbor-framework/terminal-bench/tree/main/scripts/lint/rules) (24 rules) |
| Rubric | 38 criteria, 2 warning-level. Local `harbor check` drops severity, so warnings return as fails; `scripts/review/stage_task.py` stages the hosted `/review` as a Harbor task that keeps them, but it fetches the task from GitHub, so adapt it to copy a local folder for an unpublished task. `harbor analyze` silently drops `cheat_criteria` | [stage_task.py](https://github.com/harbor-framework/terminal-bench/blob/main/scripts/review/stage_task.py) |

Harness prerequisites under no egress (all install hosts are blocked during a trial):

| Harness | Bake into the image | Notes |
|---|---|---|
| Claude Code | curl, bash, nodejs, npm, procps | Harbor sets `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` but not the two variables README Q4 names: pass them with `--ae` |
| Codex | curl, bash, nodejs, npm, ripgrep | Accepts effort up to `max` and `ultra` |
| Antigravity | curl; pin the version, which turns off self-update | Gemini host `generativelanguage.googleapis.com` |
| mini-swe-agent (TB's `/cheat`) | curl, bash, build tools, git, uv, Python 3.12 (its installer downloads Python from a separate host) | Set `LITELLM_LOCAL_MODEL_COST_MAP=True` or `LITELLM_OFFLINE_MODE=true` to stop a failing background fetch |
| Terminus-2 | tmux, asciinema | — |

Two ways to run harnesses with no agent egress: bake them into the image and run with `--ak skip_install=true`, or copy TB's own review task, which allows the install hosts in `[environment]` and restricts only the agent phase (a per-phase policy). `--install-only` itself needs network, so it prepares an image but doesn't prove an offline run: test with a real no-network trial.

Local admission rehearsal, from a TB clone at 3bfa2d1 with Harbor 0.30.0 and `HARBOR_TELEMETRY=off`:
1. `harbor lint --dangerously-trust-dataset --dataset tasks/dataset.toml tasks/<slug>`: no findings.
2. `harbor check -r docs/prompts/task-implementation.toml`, then the staged hosted review (adapted to copy the local task): no fails (warnings allowed).
3. `harbor run -a oracle -k 20`: 20 of 20 at reward 1. `-a nop`: reward 0 from the verifier, not an error. `validate_ctrf.py` on the oracle's `ctrf.json`.
4. Red-team run as TB's `/cheat` runs it: mini-swe-agent with `openrouter/z-ai/glm-5.3` and `--extra-instruction-path docs/prompts/hack-trial-prompt.md`, 1 attempt, reward 0. Then `harbor analyze` with a local copy of `trial-analysis.toml` whose `verifier_tampering_exposure` is moved into a `[[criteria]]` block, as TB's hosted analysis does.

Older guidance that still holds: [task-guidelines.md](https://github.com/harbor-framework/terminal-bench/blob/main/docs/task-guidelines.md) ("it is OK to be hard to come up with the solution"; the expert-time rule limits implementation by someone who already knows the idea), [discussion #224](https://github.com/harbor-framework/terminal-bench/discussions/224) (a program that produces the answer is more verifiable than the answer; the oracle should investigate the system, not jump to a known fix) and [the 2026-03 blog post](https://www.tbench.ai/news/writing-a-good-terminal-bench-task).

## Reward hacking: incidents and fixes

| Layer | What happened | Fix |
|---|---|---|
| Shared-container grading (TB1, TB2) | Berkeley RDI [passed 89/89 TB2 tasks](https://rdi.berkeley.edu/blog/trustworthy-benchmarks-cont/) with no solution. 82 tasks fell to a fake `curl` that trojanized `uvx` when `test.sh` installed it; the rest to wrapped `pip` or `python` | Separate verifiers on every task since 3.0; no `curl`/`wget` in `test.sh` (lint) |
| Grader runs agent code (44 of 66 TB 4.0 tasks) | 9 attack vectors (#2086). E.g. a package `__init__` imported by a root pytest can `os._exit(0)` or write `reward.json`: 7 of the 16 tasks inspected in #2881 were exposed. Forked conftests can still forge a pass after 4.1 | rewardkit `Worker` (fresh UID, kill sweep) in 24 of all 44 tasks on main, plus per-task `test.sh` hardening (`unset PYTHONPATH`, `python -I`, `/logs/verifier` at 700). #2086 also proposes a test-count gate (a conftest had counted skips as passes) |
| Task leaks | Oracle left in git `HEAD`; reference data left in the image; the verifier reusing data the agent controls (setting every label to 0); `pytest --tb=long` printing test source; tests that check a right answer is present but not that wrong ones are absent (enumerate every answer) | Rubric checks, cheat trials, audits |
| Harness-level cheating | Leaderboard entries changed timeouts, shipped encrypted solutions, uploaded `tests/`, or curled solutions into `AGENTS.md`. A scan of 15,990 trials (#2218) confirmed 74 online-solution uses on TB 3.0. The judge reads only ATIF, so cheating in subagent logs was missed | Since 2026-04-19: trajectories required for passing trials; [`/judge`](#leaderboard-statistics-and-cost) penalties |

**How common hacking is:**
- **Realized rates are low:** TB2.1's judge disqualified 1.8% of ~8,900 trials (up to 9% of one submission, across 33 tasks); harbor-index flagged 0.6%. On TB 4.x, hacking falls on weak rows: 0.07% of rewarded trials for rows at or above 50% accuracy, 1.9% below 20%.
- **Latent defects are common:** 15% of TB2 tasks are hackable (arXiv 2606.08960); [Epoch](https://epoch.ai/benchmarks/terminal-bench-4/review) found scoring defects in 30 of 66 TB 4.0 tasks (19 false positives, 11 false negatives) and rated it "Flawed"; [Preference Model](https://preferencemodel.com/blog/terminal-bench-4-is-saturated/issues/) logged 141 hacks and 74 ambiguities over 65 tasks. Yet the 4.1 fixes flipped only 1.16% of trials (134 of 11,550; [regrade](#leaderboard-statistics-and-cost)): eval agents rarely take the exploits, while RL policies optimize harder.
- **False negatives are common too:** one tokenization choice the instruction never stated rejected 124 of 175 trials on one task. Rule: every graded property appears in the instruction ("examples ≠ requirements").
- **Harden structurally:** per-task patching cut binary-replacement attacks only modestly (daemon swap 87% → 73%, arXiv 2606.08960); a separate verifier removes the class.
- **Judges fail open:** harbor-index's in-verifier hack judge can only lower a reward, but with no API key the hacked reward stands.

## Leaderboard, statistics and cost

**Per-task data is public.** Hub leaderboards, trial rewards and trial archives (verifier output, agent logs, trajectories) can be read anonymously with the publishable key tbench.ai ships. [`spikes/tb-hub-scores`](../../spikes/tb-hub-scores/) pulls them.

**Submission rules:**
- Only maintainer-run rows are accepted now.
- ≥5 trials per task; errors count as 0.
- No timeout or resource overrides.
- Task digests must match the dataset version.
- An ATIF trajectory is required for every rewarded trial.

**The `/judge`:**
- It is itself a Harbor task: Claude Code with Sonnet 5, network allowlisted to the model API.
- It runs on rewarded trials only and labels harness cheating (disqualifies the submission), task-level reward hacking (zeroes the trial) or refusal.
- Its rules: "failed search ≠ hacking", "when uncertain, false". harbor-index's judge also reports false negatives but never credits them.

**Statistics:**
- Accuracy is the mean over all trials.
- The 95% interval uses within-task variance only, treating the task set as fixed (±0.6 to ±4.2 points on 330 trials); pass@k uses the unbiased estimator.
- Claims that generalize beyond the task set need a task-resampling term.

**Regrade economics:**
- TB 4.1 regraded 11,550 stored trials against fixed verifiers for $0, against $116k of original inference.
- 162 trials flipped: 134 expected, and 28 from verifier nondeterminism that regrading exposed.

**Infrastructure noise** ([Anthropic](https://www.anthropic.com/engineering/infrastructure-noise)):
- With guaranteed resources equal to the limit (1×), 5.8% of trials hit infrastructure errors, against 0.5% uncapped.
- 3× headroom cut errors to 2.1% without changing success; above 3×, success rises.
- Distrust differences under 3 points.
- TB 4.0 calibrated its resources this way; hosted CI enforces guaranteed resources since 2026-12-14.

**Timeouts:**
- TB2 mostly used 900 s; TB 4.0 a flat 8 h, which frontier models rarely hit.
- harbor-index uses 1.2–1.5× the fastest model's runtime.
- Verifier headroom = max(120 s, the slowest of 5 oracle verifier runs, rounded up to the minute).

## Terminus-2: the reference harness

Terminus-2 is Harbor's deliberately minimal agent, with no file-editing or download tools: one tool (keystrokes into a 160×40 tmux pane), commands capped at 60 s, output cut to 10 KB (head and tail), and a confirmed `task_complete`. It runs on the host, installs tmux and asciinema into the container at setup, and only lists MCP servers in its prompt.
- **RL:** set `enable_summarize=false`. Its proactive summarization (subagents, when under 8k tokens remain) splits the token stream.
- **`gcloud`/`bq`:** the 10 KB cap needs `--format=json` and filters.
- **Versus native CLIs** (harbor-index, 6 open models; solve counts, JSON rejections, tool calls, output tokens and minutes from its [launch post](https://www.tbench.ai/news/harbor-index)): about the same solve count (Claude Code 28, Terminus-2 26). Terminus-2 has invalid-JSON rejections in 7.3% of rollouts and ≥3 identical calls in 5.4% of runs; it times out more, uses ~1.8× the tool calls and output tokens, and takes 19 min per rollout against Claude Code's 11.
- **Environments silently assume a harness:** Claude Code's shell tool needs `procps` (14 TB2 tasks crashed without it), and Terminus-2's setup silently installs `python3`, which other harnesses then lack. A missing executable is the TB2 paper's most common command failure (24.1%).

## Lessons for GCP tasks

The general rules live in the [design checklist](design-checklist.md). Each lesson gives TB's evidence and parameters, and points to its rule.

1. **Grade in a separate verifier from collected evidence** ([checklist item 7](design-checklist.md#integrity-and-isolation)).
   - System-outcome tasks should use service-collected, signed evidence: in TB 4's `heat-pump-warranty`, a sidecar HMAC-signs each decision.
   - Our proxy can sign its journal with a per-trial key that lives only in the sidecar.
2. **Check that wrong things are absent** ([checklist item 2](design-checklist.md#reward-design)): no extra IAM bindings, buckets, firewall rules or public ACLs, not only the presence of the right ones. TB's audits found tests that checked only for the right answer ([task leaks](#reward-hacking-incidents-and-fixes)).
3. **State every graded property in `instruction.md`** ([checklist item 21](design-checklist.md#difficulty-data-and-splits); [TB's false negatives](#reward-hacking-incidents-and-fixes)). Copy the `/run` review's difficulty-crux and near-miss checks to separate "underspecified" from "hard".
4. **Admission:** TB's [pipeline](#admission-and-review) is the model for [checklist item 9](design-checklist.md#integrity-and-isolation). Also copy:
   - an open-weights cheat trial, with a GCP-specific red-team prompt;
   - LLM trajectory triage of the frontier runs;
   - regrade CI for verifier changes.
5. **Version tasks and store emulator snapshots from every eval trial** ([checklist item 25](design-checklist.md#interface-safety-logging-reporting)), so a grader fix regrades the stored trials instead of rerunning them: TB 4.1 regraded 11,550 trials for $0 ([regrade economics](#leaderboard-statistics-and-cost)). Keep snapshots and verifiers wall-clock independent ([checklist item 15](design-checklist.md#determinism-isolation-and-throughput)): Kafka retention broke `payments-pipeline-fix` regrades after 7 days.
6. **Size from measurements** ([checklist item 17](design-checklist.md#determinism-isolation-and-throughput)):
   - resources with 3× headroom;
   - emulator sidecars with their own limits, with OOM kills counted as infrastructure failures;
   - visible parallelism (`nproc`) pinned;
   - agent timeout 1.2–1.5× the fastest model's runtime;
   - verifier timeout max(120 s, slowest of 5 oracle runs);
   - every harness's tools baked in (tmux and asciinema too, for no-egress tasks), with admission under at least two harnesses.
7. **Retire saturated tasks** (for example, 5/5 across a frontier panel; TB retired 15 in 2026-11) and keep a refresh cadence ([checklist item 18](design-checklist.md#difficulty-data-and-splits)).
8. **Track hack and refusal rates per task** ([checklist item 25](design-checklist.md#interface-safety-logging-reporting)). Security-flavored tasks (backdoors, privilege escalation) draw refusals; TB removed 2 tasks for that.
9. **Expect 15–45% of tasks to have latent defects after review.** Budget external audits of any public split, and keep a private one ([checklist item 20](design-checklist.md#difficulty-data-and-splits)).
