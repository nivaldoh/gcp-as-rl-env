# EvalBench (Google): deep dive

*Read at commit `cc0b8b9` (v1.24.0 of 2026-12-15 plus 54 unreleased commits) on 2026-12-20. Its docs lag the code in places (concurrency, rate-limit defaults, CLI pinning); the code wins. Bare #N = EvalBench issues and PRs.*

[EvalBench](https://github.com/GoogleCloudPlatform/evalbench) is Google's eval harness for NL2SQL and for agents (Apache-2.0). It drives real agent CLIs (Gemini CLI, Claude Code, Codex, Antigravity (`agy`)), Google's data agents, or any agent behind its gRPC proxy through multi-turn scenarios, with an LLM simulated user, LLM judges and trial statistics. Its main product use is the [QueryData](https://cloud.google.com/blog/products/databases/introducing-querydata-for-near-100-percent-accurate-data-agents) loop: run evals, let an assistant edit the database context, rerun. No paper or leaderboard reports numbers produced with it. A few appear only in PR text; its data-engineering suites and the agent misbehavior its runs surfaced are in [de-agent-performance.md](de-agent-performance.md#evalbench-de-scenarios-and-agent-behavior).

## Verdict

- **An eval driver and scorer catalog, not an RL substrate.** It is a batch job with no step API, and it has no Harbor, OpenEnv or RL code.
- **Its scores must not be RL rewards:**
  - the default goal judge accepts the agent's own report that it acted;
  - in the default in-process mode the agent can read the answer keys;
  - scenarios and trials share state;
  - real cloud resources are never reset;
  - Claude Code, Codex and agy install at latest, and judge model IDs carry no version.
- **Worth copying:** the [scenario format and the two-stage simulated user](#agentic-evaluation); the [trial statistics and the `python_scorer` contract](#scorers) (plus a timeout and a void outcome); [`dataset_quality` and the cloud-sql-cujs (critical user journey, CUJ) taxonomy](#reusable-data-and-tools) for auditing and seeding our task sets.
- **Project health:** one Google team, little outside adoption (113 stars). Releases every few days to a month, with behavior changes never flagged as breaking (e.g. #766, #748); v1.22–1.24 added trials, run stats and containers alongside security hardening, with fixes still open (#750, #807, #813–#815). Pin a version and vendor individual scorers; don't import the package: it appends itself to `sys.path` with generic module names (`util`, `dataset`, …) and has 52 hard dependencies.

## Architecture

| Area | How it works | Consequence for us |
|---|---|---|
| Run flow | `evalbench.py:eval()`: the config and the dataset loader pick an orchestrator (`oneshot`, `interact`, `dataagent`, `agent`, `dea`, `mcp_readability`). It then evaluates, analyzes and computes `runstats`, writes the reporters (CSV, BigQuery streaming, GCS zips), and runs the teardown script in `finally` | Batch only; an unknown orchestrator name runs 0 evals and exits 0 |
| Concurrency | Threads only (`mp/` is a `ThreadPoolExecutor`). NL2SQL: 4 eval runners × 4 stage pools of 10 (promptgen, sqlgen, sqlexec, scoring). Agents: a run loads one evalset as one work item, so in-process `agent_runners` (10) adds no parallelism: **scenarios and trials all run in sequence** | Fine for I/O-bound grading, not a rollout engine |
| Rate limiting | A semaphore permit held through `sleep(60/N)`: it caps concurrency, not the rate. Every simulated user and judge has its own limiter. The bundled `execs_per_minute: 5` adds 12 s to every LLM call | Put our own token bucket in front of judges |
| Timeouts | In-process agent runs have **no timeout by default** (`proc.wait(None)`); the NL2SQL `orchestrator_timeout_seconds` has no effect. Containerized cases get a K8s deadline of `eval_case_timeout` + 10 min (70 min default) | Enforce our own step and episode deadlines |
| LLM backends | Vertex Gemini (always needs a GCP project) or Vertex Claude; no OpenAI-compatible or local endpoint. Escape hatch: a duck-typed `generator_class` | Our judges or user simulator need a custom generator |
| Server mode | gRPC with ALTS (or localhost, no auth); a singleton Deployment (`replicas: 1`, 30 CPU, 112 Gi). The caller check defaults to log-only | Not for training-time use |
| Integration seam | `AgentInteract` bidirectional stream: `TurnRequest{prompt, env, working_dir, timeout_seconds, resume}` → `TurnResponse{response_text, tool_calls[{tool_name, parameters_json, output, status, duration_ms}], token_stats}`. Scorers marked `delegated: true` run in the client's sandbox | Our env could act as the remote runner and return an emulator-state reward as a delegated scorer, while EvalBench supplies the simulated user and reports (untested) |
| Containerized mode | Claude Code only: one Kubernetes Job per scenario and trial (defaults: CPU request 1, limit 4; memory 4 Gi; disk request 8 Gi, limit 20 Gi), a pool cap of 8, the image pinned to the server's digest, LLM judges run on the server | An ops template close to ours; see the leaks below |
| Tests | Concentrated on agent CLIs and containers; interact, dataagent and the DB connectors are barely tested; CI skips cloud tests | The NL2SQL and interact paths are the least trustworthy |

## Agentic evaluation

**Scenario format** (`agent-format` JSON):

| Field | Role |
|---|---|
| `starting_prompt` | The first user message |
| `conversation_plan` | Instructions for the LLM simulated user, who answers the agent's questions and stops with `TERMINATE` (a substring check) or at `max_turns`. `max_turns` defaults to 1 in code, i.e. no simulated user |
| `expected_trajectory` | Tool names as `<server>__<tool>`; each harness's calls are normalized to that form |
| `success_criteria` | Optional; graded by the judge and hidden from the simulated user. Only 3 bundled scenarios set it |
| Others | `binary_rubric`, `expected_skills`, `env`, `env_files` and `work_dir` are optional. An unresolved `${VAR}` placeholder fails the run |

**Lifecycle of a scenario:**
1. `env_files` are copied into the fake home.
2. Each turn is one complete non-interactive CLI run, resumed by session ID: Claude `--resume <id> --fork-session`, Gemini `--resume`, Codex `exec resume`.
3. Stdout is parsed into `{session_id, response, stats, tool_calls}`.
4. The simulated user replies.
5. Scoring runs inline after the last turn.

EvalBench sees only CLI stdout: no per-step control, no token IDs, no hook between tool calls.

**Isolation in practice:**

| Mode | What the agent can reach |
|---|---|
| In-process (default) | Every guard is off: Claude `--dangerously-skip-permissions`, Gemini `--yolo`, Codex `--dangerously-bypass-approvals-and-sandbox`. The working directory is the fake home inside the EvalBench checkout, so the evalset files (`success_criteria`, `expected_trajectory`, rubrics) are two directories up. The environment is a copy of the developer's (`EVAL_CONFIG` points at the run config). The real ADC is copied in (Claude on Vertex also gets a copy of the gcloud config; the other CLIs point `CLOUDSDK_CONFIG` at the developer's real `~/.config/gcloud`), and the MCP config holds a live bearer token. **Observed in real runs:** agents listed `..`, read rubrics and validators, and tailored their answers, which "artificially inflated benchmark scores". The fix (#661) closed unmerged |
| Fake HOME | One per CLI per checkout, kept across jobs. Scenarios run in sequence and carry state into each other; an agent was seen reading and acting on other scenarios' files (#462). Since #709, home and work_dir are restored from a snapshot between trials only (when `num_trials > 1`), skipping `.npm`, `.cache` and `.local`. No process-group kill: background processes outlive the turn into scoring and later trials |
| Containerized | Strips most answer keys but keeps `conversation_plan` whenever `max_turns > 1`, and bundled plans embed the success definition. The agent runs as root (`IS_SANDBOX=1`; fix #750 open). The server trusts the trajectory, tool list and errors the pod reports. Trials run in parallel against the same cloud project |
| Cloud resources | Never reset, except in DEA mode, which creates and tears down a temporary Dataform repository and workspace per run. The docs say to run one trial for any scenario that creates named resources. That is the gap an emulator fills |

**Simulated user:**
- It sees only the plan, the history and the agent's last reply, but is never told to keep the plan secret: an agent that asks can extract the grading criteria.
- Agent text enters its prompt unfenced, so the agent can steer it. With Gemini (every bundled config) it runs at default temperature.
- The data-agent and BIRD-Interact modes use a stricter **two-stage user** worth copying:
  - ENCODE sees the labeled ambiguities and the gold SQL cut into clauses, and must choose exactly one action: `labeled(term)`, `unlabeled(segment)` or `unanswerable()`.
  - DECODE then answers within that action and may not reveal solution steps.

**Trajectory capture:**
- Only unique tool names per turn are kept: repeats collapse, and failed calls count as executed.
- "Success" means transport-level `isError`, not semantic success.
- EvalBench's bundled fake MCP server returns one static reply per tool and never sets `isError`.
- Token, cost and latency accounting differs per CLI. Gemini's cached tokens are double-counted in `effective_billed_tokens`, so cross-harness cost metrics don't compare.

**Reproducibility:**
- Bundled configs pin Gemini CLI but install Claude Code and Codex as `@latest`, and record '@latest' rather than the version that ran.
- `agy` is never pinned: it installs the latest release from Google's install script (or updates an existing binary once per process), but records the version that ran.
- Judge model IDs carry no version (`gemini-4-neon`, `gemini-3.1-pro-preview`).
- Every bundled config uses Gemini judges, so Gemini agents are graded by their own family.

## Scorers

| Scorer | Mechanism | Verdict |
|---|---|---|
| `goal_completion` | An LLM judge. **By default (`include_tool_calls: false`) its prompt says to "take the agent reporting an action as done as evidence"**; no bundled config turns that off. Without `success_criteria`, a single-trial run derives sub-goals after seeing the conversation. Multi-trial runs (v1.24+) derive them once from the plan and share them within the job. Pass means score ≥ `pass_threshold` (default 100) | Never an RL reward. In evals, set `include_tool_calls` and `success_criteria` |
| `trajectory_matcher` | Jaccard over unique tool-name sets, or Levenshtein with `enforce_order` | Diagnostic only: it scores the path ([checklist item 1](design-checklist.md#reward-design)) |
| `behavioral_metrics` | 100 − 50 per hallucination − 20 per unnecessary clarification; an unparseable or empty judge reply scores **100** | Fails open; too noisy for rewards |
| `binary_rubric_scorer` | One instance per rubric item; no rubric means PASS | Eval signal only |
| `parameter_analysis` | Returns 100 unless the judge errors | Ignore. The viewer's "General Score" gives it 20% weight, and an LLM does that arithmetic |
| `python_scorer` | `uv run --isolated script.py`, context JSON on stdin (including every answer key and the fake-home path), `{score, reason}` on stdout. No timeout; failures score 0 as scored | Copy the contract; add a timeout and a void outcome; read emulator state, not agent files |
| NL2SQL | `exact_match` (eval_query results or ordered rows). `set_match` (BIRD EX): deduplicates rows, sensitive to column order, no float tolerance, and ignores eval_query, so any DML/DDL that runs scores 100. DQL executes only the first statement; DDL compares whole-schema metadata. On the same 8 prompts `llmrater` gave 75% and `set_match` 25% (#611); no one has checked which is right | Our [answer match](tasks-and-rewards.md#analytics-answer-match) and [end-state diff](tasks-and-rewards.md#end-state-diff-τ-bench-style) avoid these traps |
| Token, latency, `effective_billed_tokens` | Per-CLI accounting (above) | Recompute with one definition |

**Judges:**
- Each scorer makes a single judge call: no ensemble, no injection guard.
- The transcript is pasted raw into the prompt.
- Only `goal_completion` uses Gemini JSON mode at temperature 0.
- The only judge tool, `fetch_url`, works with Gemini judges only.
- Neither the simulated user nor the judges have a default model: each must be configured. Vertex Claude can fill either role.
- Parsing bugs have made judges pass everything. `goal_completion` split its reply on `'\\n'` (a literal backslash-n, not a newline), so any reasoning containing "pass" scored 100 (#626). `behavioral_metrics` never matched digits (#447). `llmrater` passed when both results were empty (#326).
- Grading definition alone moved goal completion from 58% (sub-goals derived from the plan) to 83% (explicit `success_criteria`) on the same runs (#675).

**What counts as unscored ("void"):**
- Unscored: model-API faults that the Claude, Gemini or Codex classifiers recognize (not agy's or the gRPC proxy's), simulated-user errors or empty replies, and `goal_completion` judge exceptions. This applies to agent orchestrators only.
- Scored as failures: harness timeouts (exit 124), CLI crashes and other judges' errors.
- NL2SQL has no unscored state: quota exhaustion yields "" and scores 0, and a failing golden query scores 0, charging the model for a dataset bug.
- Interact and data-agent items that hit `max_turn` are dropped from the denominator, which inflates accuracy.

**Trial statistics** (`num_trials`; checked against `runstats.py`):
- **Formulas:**
  - Each scenario gets a pass rate, `flakiness` = 4p(1−p) and a 95% Wilson interval.
  - `confidence` is the probability that the true pass rate exceeds 90% under a uniform prior: 3 of 3 gives 0.34, 2 of 3 gives 0.05.
- **Status and aggregation:**
  - Status is PASS, FAIL or ERROR (any unscored trial).
  - Rubric items aggregate by minimum, so every item must pass.
  - The suite interval pools all trials as independent.
- **Not computed:** pass@k and pass^k ([checklist item 25](design-checklist.md#interface-safety-logging-reporting)).
- **Their guidance:** 3 trials to triage, 5 or more to compare setups, 11 to confirm that a scenario is flaky.
- **NL2SQL:** `num_trials` repeats only DQL items, and its consistency scorers measure self-agreement.

## NL2SQL database handling

**Reset model and holes.** Never reuse its connectors as a reward sandbox; our per-episode emulator reset is the stronger design.
- Only with `setup_directory` set is the database reset, once per (db_config, database), with least-privilege temp users; otherwise nothing is reset and queries run as the configured user.
- Per-item `setup_sql`/`cleanup_sql` **commit on the shared database**, concurrent items see them, and setup failures go undetected.
- DQL and DML rely on rollback, which the Redis cache path drops (fix PR #783 open) and SQLite DDL-as-DQL escapes (#187).
- BigQuery gets no temp users, so DQL runs with full ADC; interact mode hands the admin connection to work items.

**Spanner:** `use_managed_emulator: true` starts `gcloud emulators spanner` itself, restarted per database, because the emulator "does not free storage on DELETE/DROP". Spanner emulator v1.5.59 (2026-10-14) fixed that ([#387](https://github.com/GoogleCloudPlatform/cloud-spanner-emulator/issues/387)), so a fresh database per episode in one process now works; still recycle processes periodically, since long-lived ones slow down as sessions leak ([catalog](emulator-catalog.md#spanner)).

**Running it on goccy:**
- The BigQuery connector calls `bigquery.Client(project=…)` with no endpoint option. `BIGQUERY_EMULATOR_HOST` plus fake ADC should reach goccy ([client wiring](runtime-and-isolation.md#bigquery-goccy)), or a `connector_class` can replace the connector.
- Rollback executions (DQL and DML) run inside a BigQuery session (`create_session`, `BEGIN`/`ROLLBACK TRANSACTION`, `BQ.ABORT_SESSION`). Seeding, setup/cleanup SQL and DDL do not.
- goccy has [no sessions](bigquery.md#unusable-use-a-workaround), so a custom connector should drop the rollback and reset the emulator instead (untested).
- Since #748, `authProviderType: google_credentials` MCP auth is refused for any URL outside `https://*.googleapis.com`, so emulator-backed MCP servers need static headers.

## Reusable data and tools

| Item | What it is | Use for us |
|---|---|---|
| `dataset_quality` | Grades a scenario set rather than an agent. Seven weighted sub-scorers: trajectory coverage and naming distribution (static, against the live `tools/list`); parameter coverage, vague examples, error recovery (invalid request, permission denied, incomplete result), composition and CUJ diversity (LLM judges). The five CUJ paths: happy, ambiguity and clarification, iterative refinement, error recovery, out-of-domain. Letter grades A–F | Audit our task suites for unhappy-path coverage before training |
| `cloud-sql-cujs` | 36 Cloud SQL scenarios (12 each at easy, medium and hard; max_turns 2–12). The `category` is a family (instance admin, databases and users, backups and operations, diagnostics) plus a kind (read-only, mutation, destructive guardrail, constraint guardrail, false premise, error recovery, fleet audit, security negotiation, …). Success is written into the plan, and the scenarios mutate a real project | Seed taxonomy for our operations tasks; the content needs emulator-backed state |
| `bat`/`db_blog` | 23 items with BigQuery gold SQL (16 DQL, 4 DDL, 3 DML); also a hybrid BIRD mode (queries on BigQuery, ground truth from SQLite) | Port to goccy |
| `bat-interact` | 405 BIRD-Interact-format tasks on db_blog (258 query, 147 management), with ambiguity labels and follow-ups, run through QueryData on AlloyDB. The management tasks' Python test cases are never executed | Ambiguity and clarification patterns; grade management tasks by state ourselves |
| `dbt_*`, `dataform_*` scorers | Pass when the first `dbt_project.yml` found compiles or runs (exit 0), or when a Dataform invocation reaches SUCCEEDED; no data-correctness check | Don't reuse as rewards; grade the resulting tables |
| `dea-tools`, `db-engine-convertor` | 3 Data Engineering Agent scenarios verified by running Dataform in the cloud; Gemini-driven schema, data and query conversion (PostgreSQL ↔ BigQuery among others) | Candidate for our transpile step; check its output |
| `mcp_readability` | Counts a tool list's tokens against a budget (200,000) and has an LLM review it against a style guide; passes with no P0 issue. The baseline carry-forward is unwired at HEAD | Lint our tool profiles ([agent-interface.md](agent-interface.md#action-spaces-for-the-whole-api)) |
