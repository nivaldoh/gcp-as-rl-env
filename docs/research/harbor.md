# Harbor: deep dive

*Read at `b5c03704` (main, the day after v0.30.0 of 2026-12-18) on 2026-12-20, together with ATIF v2.0, rewardkit 0.2.4, the cookbook and the adapters repo. Prefer code to Harbor's docs: several pages lag the code (`AGENTS.md` still lists the removed `orchestrators/`, and the RL training page uses removed APIs). Bare #N = harbor-framework/harbor issues and PRs.*

[Harbor](https://github.com/harbor-framework/harbor) is the Terminal-Bench team's framework for evaluating agents and generating rollouts (Apache-2.0).

**Scale and pace:** 41 sandbox providers, 53 agents, ~90 benchmark adapters; the trial core is ~5k lines, small enough to read whole. Releases about every two weeks, most with breaking changes; a large backlog (~470 open issues, ~730 open PRs).

## Verdict for our export

Harbor is our task export format and eval runner ([env-frameworks.md](env-frameworks.md)). Each rollout is one sandbox, so our pooled in-process emulator server stays the RL path. Rules for the exporter:
1. **Set `[verifier] environment_mode = "separate"` and `[verifier.environment].network_mode` explicitly.** The code defaults are *shared* (grading inside the agent's container) and `public`; only `harbor init` scaffolds separate mode ([docs](https://docs.harborframework.com/tasks/separate-verifier)).
2. **Set `[agent].timeout_sec` and `cpus`/`memory_mb`.** The agent timeout defaults to unbounded, and since 2026-05 resources default to whatever the provider gives.
3. **Gate the agent on emulator readiness with `[environment.healthcheck]`** (a failure is an infrastructure error, not graded). Keep one shared emulator base image and seed at start: per-task fixture files change the image hash.
4. **Hand final emulator state to the separate verifier as a snapshot artifact**, collected in the emulator sidecar, or in `main` for the single-container variant ([export layout and state hand-off](#export-layout-and-state-hand-off)).
5. **Void, don't zero, a trial whose snapshot is missing:** artifact transfer fails open, so `test.sh` must exit without writing a reward ([below](#verification-and-the-reward-contract)).
6. **Ship an `override_error_policy`** for provider and emulator exceptions ([below](#verification-and-the-reward-contract)).
7. **Bake the agents and harness tools into the image** (`--ak skip_install=true`) so the baseline network can be `no-network`, and test the compose variant under `no-network` on each target provider: local Docker breaks multi-service compose under restricted networks ([below](#network-policy-and-providers)).
8. **Grade and audit from the emulator-side API journal**, never from ATIF trajectories, which the agent can forge ([checklist item 24](design-checklist.md#interface-safety-logging-reporting)).
9. **Pin the Harbor version**, rerun the oracle/no-op admission ([checklist item 9](design-checklist.md#integrity-and-isolation)) on every bump, and set `HARBOR_TELEMETRY=off` (on by default, to PostHog) on offline runners.
10. **Neutralize harness-induced failures** ([checklist item 17](design-checklist.md#determinism-isolation-and-throughput); [evidence](de-agent-performance.md#why-agents-fail)):
    - `CLAUDE_CODE_DISABLE_REFUSAL_FALLBACK=1`, since a silent model switch after a flagged turn misattributes the score (34 trials in one TB 4.0 row);
    - `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1`, since `--print` kills background shells;
    - pass the instruction on stdin, since `pkill -f <service>` otherwise kills the agent (#2311);
    - an explicit output-token cap at max effort;
    - `pids_limit` on every service (#4532).

### Export layout and state hand-off

Layout per task (BigQuery example):

```
bq-0001/
  instruction.md
  task.toml                # top level: artifacts = [{ source = "/data/state.db", service = "bigquery" }]
                           # [verifier] environment_mode = "separate"; pin images by digest
                           # [[verifier.collect]] service = "bigquery": quiesce + copy state before the artifact pull
  environment/docker-compose.yaml   # main: agent image (python, google-cloud-bigquery, bq) + fake ADC
                                    # proxy: our proxy sidecar, the only service main reaches
                                    # bigquery: emulator sidecar on a copy of golden.db in its own
                                    # filesystem (TB forbids compose volumes), so main never sees it
  tests/Dockerfile         # verifier image: emulator binary + core graders
  tests/test.sh            # starts its own emulator on the artifact copy, runs core.grade, writes the reward
  solution/solve.sh        # oracle; CI asserts oracle = 1 and no-op = 0
```

**How the verifier sees final state:**
- Harbor's separate verifier cannot query a live sidecar and receives only declared artifacts plus `/logs/artifacts` ([sequence](#verification-and-the-reward-contract)), so the export ships a snapshot of the emulator's SQLite file and `test.sh` restarts the emulator on it. A missing snapshot voids the trial: exit without writing a reward.
- Harbor collects that artifact straight from the sidecar (`service = "bigquery"`; [artifact docs](https://docs.harborframework.com/tasks/artifacts)), so the state file never enters the agent's container. Sidecar artifacts need a compose-capable sandbox.
- goccy keeps the file in rollback-journal mode (no WAL), so a copy taken while the emulator is idle holds all committed state (checked 2026-12-19).
- Backends running in memory (floci-gcp's default storage mode) have no file to collect: use a persistent mode, or a `[[verifier.collect]]` hook in the sidecar that dumps state through the APIs into an artifact before the emulator stops.
- Postgres and Valkey sidecars: hand off with `pg_dump -Fc`, or Valkey `SAVE` plus `dump.rdb`, in a `[[verifier.collect]]` hook (cost unmeasured). Memorystore returns `NOPERM` for `SAVE`, so the live grader reads through the API. For pooled resets, clone Postgres from a template database (`CREATE DATABASE … TEMPLATE golden` fails while any session is connected to `golden`; pgtestdb claims ~20 ms), and restart Valkey from a golden RDB, since `FLUSHALL` leaves functions, cached scripts, ACL users, `CONFIG SET` changes and search indexes (2026-12-21).
- **Single-container variant:** the emulator and its state file share the agent's container, against [checklist item 7](design-checklist.md#integrity-and-isolation). Either run the agent as its own user (`[agent] user`) with the emulator's files unreadable to it and the emulator accepting only the proxy, or run the agent loop outside the container ([options](runtime-and-isolation.md#env-rl-on-agent-substrate)). Collect the state file as a `main` artifact. v1 ships compose only ([README Q18](../../README.md#defaults-to-confirm-before-building-m2)).
- **Untested:** the whole hand-off, in both variants, especially on DinD providers.
- **Fallback (development only):** shared verification, with `test.sh` querying the sidecar over the network. `harbor lint` warns about it, and Terminal-Bench 2's shared grading was defeated on every task ([terminal-bench.md](terminal-bench.md#reward-hacking-incidents-and-fixes)).

## Architecture and lifecycle

| Piece | How it works | Notes |
|---|---|---|
| Job → trial | `Job` → `TrialQueue` (an asyncio semaphore of `n_concurrent_trials`, default 4) → `Trial`. Trial order: `_prepare` (environment start under the build timeout, healthcheck, skills, `agent.setup`), agent run, collect logs and artifacts, stop `main` if the verifier is separate, verify, finalize | All trial coroutines share one `TaskGroup`, so an error raised while *constructing* a trial (for example a bad network mode) aborts the whole job |
| Concurrency | Two levels: whole trials, plus an agent sub-limit (`n_concurrent`, optionally per `concurrency_group`) held only during `agent.run()` | Environment start and verification overlap under a fixed LLM rate cap |
| Timeouts | Effective = min(base, `max_timeout_sec`) × the phase multiplier, else the global one. Defaults: agent none, verifier 600 s, build 600 s, agent setup 360 s. Agent and verifier phases use a boot-time clock, so host sleep counts | At high concurrency, provider queueing eats the build timeout (#2701: 929 of 979 trials timed out at 600 s) |
| Retries | `max_retries` 0 by default. A trial is retried only if every recorded exception is retryable, and the whole trial reruns. The CLI deletes failed attempts' directories; `harbor serve` keeps every attempt | Leave retries to the trainer in RL |
| Providers | `BaseEnvironment`: `start`/`stop`, `exec`, `upload_*`/`download_*`, plus optional per-service operations, network policy and healthcheck. Capabilities are computed per provider at run time from the task's mode. **There is no matrix file.** A custom provider plugs in with `--env module:Class` | Our pooled-emulator runner could be a provider |
| Images | Environment ID = a content hash of `environment/`. Builds are deduplicated within a process (Docker build lock, E2B template locks, GKE skips existing tags) | Per-task fixture files change the hash (rule 3) |
| Agents | Installed agents (Claude Code, Codex, Gemini CLI, …) are installed into the sandbox at trial time, at `latest` unless `--ak version` is passed. `--ak skip_install=true` uses an agent baked into the image. Terminus-2 runs on the host and drives tmux inside the sandbox ([terminal-bench.md](terminal-bench.md#terminus-2-the-reference-harness)) | Bake them in (rule 7) |
| Usage | `AgentContext` records input, cache and output tokens, cost and per-model usage. Trajectories are ATIF v1 `trajectory.json`, plus ATIF v2 `.atif.jsonl` since v0.30.0. ATIF v2 is due to become the default on 2027-04-01; agents without a v2 adapter then need `--atif-version 1` | |
| Services | `harbor serve` (v0.26+): a single-process rollout server on SQLite with REST, Python SDK and MCP interfaces, pause/resume/cancel/retry, and a SQL view of results. Harbor Hub (GA 2026-12-15): hosted jobs, a registry, trajectory-backed leaderboards, and experimental hosted-only checkpoints (rewind, replay) | The OSS `smol` provider forks each trial copy-on-write from a warm golden VM; it is the only OSS fork primitive (container reuse, #571, is open) |
| Debugging | `--stream` (live ATIF plus SSH file browsing); `--record` (per-step workspace history, replayable in `harbor view`); `harbor trial handoff` (copies a finished Claude Code session to the local CLI) | Stream's file browsing and `--record` need single-container SSH-capable providers, so not compose tasks |

## Task spec: fields our exporter writes

`task.toml` schema 1.4 (unchanged from v0.21 to v0.30; the TaskConfig model behind it still changes):

| Section | Fields that matter for us |
|---|---|
| top level | `artifacts = [{source, destination, exclude, service}]`; `[[steps]]` and `multi_step_reward_strategy` for multi-step tasks |
| `[task]` | `name` (`org/name`) and `version` (semver; drives reuse and regrading, [below](#versioning-and-regrading)) |
| `[agent]` | `timeout_sec` (default unbounded), `user` (non-root opt-in), `network_mode`, `allowed_hosts` |
| `[environment]` | `docker_image` or `environment/` (Dockerfile, or `docker-compose.yaml` whose `main` service Harbor wires itself), `build_timeout_sec` 600, `cpus`/`memory_mb`/`storage_mb`, `env` (visible to the agent), `network_mode` (default `public`) |
| `[environment.healthcheck]` | Docker HEALTHCHECK semantics (interval 5 s, timeout 30 s, retries 3). It runs in `main` before agent setup, and a failure is an infrastructure error (retried, not graded). Use it to gate the agent on emulator readiness |
| `[[environment.mcp_servers]]` | `name`, `transport` (`sse` default; `http` becomes streamable-http; `stdio`), `url`, `headers` (credentials only as `${VAR}`). Typical wiring: a compose sidecar addressed by service name. 37 agents accept MCP servers (Terminus-2 only lists them in its prompt), and only 5 forward headers |
| `[verifier]` | `environment_mode`, `timeout_sec` 600, `env` (exists only during `verify()`), `user`, network fields, `[[verifier.collect]]` hooks (`service`, `command`, `timeout_sec` 60) |
| `[verifier.environment]` | The separate verifier's own environment. Omit the section and the verifier copies `[environment]`; include it and its **`network_mode` defaults to `public`**, whatever `[environment]` says. Without its own `docker_image`, the image comes from `tests/Dockerfile` (tests baked in) or from `environment/` (tests uploaded) |

- **Multi-step tasks:** `steps/<name>/{instruction.md, tests, solution, workdir}` share one environment, with per-step `min_reward` gates. Both reward strategies overpay early failure. `mean` averages only executed steps: missing step A's gate with 0.9 scores 0.9, while passing A (1.0) and failing B (0) scores 0.5. `final` returns the last executed step's reward. Use a custom gate for staged GCP tasks. Each step's `setup.sh` lives in the agent's working directory, where the agent can read it.
- **Simulated users:**
  - `--user-agent/--user-model --bridge acp` lets any Harbor agent prompt an ACP target (Claude Code, Codex, Gemini CLI, OpenCode, Copilot CLI) that never sees `instruction.md`.
  - The user agent shares the container, and its "read-only" role is a prompt instruction only.
  - The cookbook's reactive `ask_user` MCP sidecar is the more isolated alternative.
- **Admission helpers:**
  - built-in `oracle` and `nop` agents;
  - several reference solutions selected with `--ae SOLUTION=n` (a convention);
  - `.harborignore`, which keeps grader unit tests and generators in `tests/` or `solution/` out of sandboxes and Hub;
  - `harbor init --include-canary-strings`.

## Verification and the reward contract

**Separate-verifier sequence** (single step):
1. The agent finishes; Harbor uploads its logs.
2. `main` collect hooks run, then `main` artifacts are downloaded.
3. **`main` is stopped.**
4. Sidecar collect hooks run, then sidecar artifacts are downloaded.
5. The agent's compose project stops.
6. A fresh verifier environment starts, bounded by `[environment].build_timeout_sec` (not a `[verifier.environment]` value).
7. Artifacts are uploaded **into its `main` container only**, at their original absolute paths.
8. Reward files are deleted, `test.sh` runs, and the reward is parsed.

The two environments never coexist, so a separate verifier cannot query a live sidecar ([our hand-off](#export-layout-and-state-hand-off)). In shared mode, and on intermediate steps, collect hooks run while agent processes may still be alive.

**Artifacts:**
- **Sanitized** on every provider: symlinks leaving the artifact are dropped, FIFOs, sockets and devices skipped, setuid/setgid bits cleared, and `..` paths rejected.
- **Content is never validated.**
- **Uploading wipes the target:** a directory artifact empties its target and leaves it world-writable, so an artifact path overlapping files baked into the verifier image destroys them.
- **Transfer fails open:** a failed download is only a `failed` entry in the host-side manifest, and `test.sh` sees a missing file. Exit without a reward (void) rather than write 0.
- **Undeclared extra:** the `/logs/artifacts` convention directory is always transferred too.

**Reward:**
- `/logs/verifier/reward.json` (an object of finite numbers) takes precedence over `reward.txt` (one float). The `reward` key is the headline score, and the `mean`/`sum`/`min`/`max` metrics aggregate per key, with a missing key counting as 0.
- Non-finite or non-numeric rewards are rejected; the `test.sh` exit code is ignored.
- Write every key every time, and put components (gates, collateral damage) beside `reward`.

**Error policy:** five exception groups set three flags (retry, grade, valid reward). Invalid rewards leave both the mean and pass@k. Only agent-phase exceptions reach the verifier; `_prepare` failures (environment start, healthcheck, agent setup) are never graded. Void only failures we cause, never ones the agent's state can trigger ([checklist item 17](design-checklist.md#determinism-isolation-and-throughput)).

| Case | Default (v0.26–v0.30) | Our setting |
|---|---|---|
| Unknown exception in the agent phase, e.g. a lost sandbox (env-rl's `SandboxUnavailableError`, [notes](https://github.com/gke-labs/env-rl/blob/main/integrations/harbor/README.md#trial-grading-on-harbor-025-and-026)) | **Retry + grade + valid** | `override_error_policy` with `should_grade: false`, `has_valid_reward: false` |
| Agent timeout, context-window overflow | Valid: graded on the state left, counted in the mean | RL: override to invalid (mask) |
| Agent hangs the tests, or plants a `reward.txt` directory so cleanup fails (shared mode; [#4930](https://github.com/harbor-framework/harbor/issues/4930), open) | Trial dropped instead of scored 0 | Separate verifier |

### Versioning and regrading

- `harbor run --diff <old-job>` applies task semver:
  - **patch:** reuse old trials;
  - **minor:** regrade them;
  - **major, pre-release or build change:** rerun.
- `harbor job|trial regrade` rebuilds only the new verifier and re-verifies stored artifacts, with no agent credentials. It needs `result.json`, `artifacts/manifest.json` and a separate verifier.
- Bump our task's minor version for every grader fix, and store a snapshot for every eval trial. Terminal-Bench regraded 11,550 trials this way at no inference cost ([terminal-bench.md](terminal-bench.md#leaderboard-statistics-and-cost)).

## Network policy and providers

**Policy model:**
- **Modes:** `public`, `no-network` and `allowlist`. Allowlist entries are hostnames, `*.` wildcards, IPs or CIDRs, with no ports.
- **Phases:**
  - `[environment]` is the baseline and also covers `agent.setup()` and builds;
  - `[agent]` covers `agent.run()` only;
  - `[verifier]` covers `verify()`;
  - `[verifier.environment]` is the separate verifier's baseline.
- **Static providers:** without `dynamic_network_policy`, a setup or shared-verifier policy broader than the agent's is rejected (e.g. public `[environment]` + no-network `[agent]`), which aborts the job; otherwise the whole sandbox runs under the broadest policy, with the union of all allowlists.
- **Automatic allowances:** for installed agents, Harbor adds the inference host to a restricted agent phase (every phase on static providers), so `no-network` becomes an allowlist; `--allow-agent-host` replaces this; the Gemini default is `generativelanguage.googleapis.com`. Built-in web search is turned off. Our egress test must still assert that no other `*.googleapis.com` host resolves.

**Provider caveats** (code at HEAD):

| Provider | Compose (sidecars) | Network caveat |
|---|---|---|
| Docker / Podman (local) | Yes | Restricted policies insert an egress-control sidecar that puts every service without its own `networks` into one namespace. Services with `expose`/`ports` then fail, service names stop resolving, and a sidecar's loopback port becomes reachable from `main` (#3992; fix PR #4427 open). Allowlisted service names get no reply over raw TCP (#4738); h2c bypasses hostname checks and policy changes skip open connections (#3503), so gRPC emulators (Pub/Sub, Spanner, Bigtable) are affected. No default `pids_limit` |
| Modal | Yes | Compose defaults to the CPU-only VM runtime, which keeps bridge networking and phase policies. GPU compose on gVisor puts every service on host networking, public only. The startup policy also governs image pulls. The `dockerd` wait is ~60 s nominal and up to ~6 min before an unclassified error |
| Daytona (v0 and v2), Novita, Blaxel, Vercel | Yes | Allowlists are dropped in compose mode; Daytona v0 also loses dynamic policy there |
| GKE (Harbor's provider) | Yes, as one privileged DinD pod (GKE Standard only) | Internet can be disabled only in compose mode; no allowlist at all. Pods mount no Kubernetes service-account token (v0.21+) |
| E2B, Prime, Sail, Superserve | Yes | Tightening a policy does not close already-open connections, so don't start emulator clients during setup |
| Runloop, ACA (Azure Container Apps), Mosaic, SkyPilot, OpenShift, HF Sandbox, Snowflake, … | No | — |

About 25 providers support compose in code; Harbor's docs table lags the code.

## Anti-reward-hacking toolkit

Harbor's [Oct 2026 hardening](https://docs.harborframework.com/news/reward-hacking) splits hacks into tampering, cheating and loopholes, with defenses before, during and after the run:

| Measure | Covers | Gaps |
|---|---|---|
| Separate verifier | Tampering with tests, reward files and the interpreter; leftover processes | Not the code default; cannot check live state; trusts artifact content |
| Reward files deleted before `verify()`; no automatic host mounts (since #3741) | Planted `reward.txt`/`reward.json` | — |
| Artifact sanitization | Symlink to the solution, hanging FIFOs, setuid plants | Content (crafted SQLite or Parquet files, pickles) |
| `harbor lint` (18 rules; exit 1 on findings) | Tests or solution copied into the agent image, shared verifier, privileged compose, `cap_add`, writable or external bind mounts, verifier-time downloads, runtime pytest installs, overlapping artifacts | `root-agent` and `unpinned-image` are **off by default**. Gold files with other names (`golden.db`) are not detected; host namespaces, `devices`, `env_file` and `seccomp:unconfined` are not detected either (PR #4940 open). Add a dataset rule for our gold and fixture names |
| `harbor check` | An agent reviews the task source against an 11-criterion rubric (instruction-test alignment, anti-cheating, hard-coded solutions, …) | Advisory; contradicts lint on where test dependencies go |
| rewardkit `Worker` | Grading code the agent wrote: a fresh random UID, `no_new_privs`, an empty environment, `/tests` and `/logs/verifier` at 0700, and a sweep that kills every leftover process | Needs a separate verifier, a root grader and Linux Docker. No network, CPU or memory isolation |
| `[agent] user = "agent"` | File-permission protections | Opt-in; root agents defeat chmod-based guards |
| Network allowlist, web search off | Looking up solutions | The inference host stays reachable |
| Neutral names | Eval awareness | Harbor itself expects capable models to notice |
| `harbor analyze` | An LLM (default Claude Haiku) labels each trial `reward_hacking` and `task_specification` | Advisory, never changes rewards. **Trajectories are agent-forgeable**: ATIF is rebuilt from session logs the agent can rewrite (#3477; `--validate-trajectory` proposal #3537 open), hence rule 8 |
| Hub uploads and trajectory-backed leaderboards | More eyes on hacks | — |

**rewardkit** (`harbor-rewardkit`; optional grader library):
- **Structure:** each `tests/` subdirectory is a reward dimension, and each `@criterion` file or judge `.toml` file is a score.
- **Aggregation:** `weighted-mean`, `weighted-sum`, `all-pass`, `any-pass`, `threshold` or `required-pass`.
- **Judges** (an LLM, or an agent such as Claude Code or Codex):
  - repeated samples with a median;
  - a `guard` against prompt injection in graded files;
  - `on-error = fail` writes no reward, i.e. voids the trial.
- **Limits:**
  - judges have no temperature or seed setting ([checklist item 6](design-checklist.md#reward-design) can't be met through it), and `--judge`/`REWARDKIT_JUDGE` can override a pinned judge at run time;
  - `sqlite_query_equals` compares only the first column of the first row;
  - trajectory criteria read ATIF v1 only and score 0 when it is absent.
- Fine for gates and visible components; keep BigQuery result comparison in our own graders.

## RL integration

| Path | How | Limits |
|---|---|---|
| Black-box CLI agents | `harbor serve --relay-url …` injects a shared base URL and a per-rollout token into the agent. Calls go through a relay to a trainer-side connector and capture proxy, which records token IDs and logprobs; the trainer joins rewards by rollout ID. Reference: tinker-cookbook's `harbor_rl` (2026-12-17) | Harbor itself stores no tokens (#1922) |
| White-box (Terminus-2) | `collect_rollout_details=true` sends `logprobs` and `return_token_ids` (vLLM), producing `RolloutDetail` records (prompt and completion token IDs, logprobs). SkyRL's `HarborGenerator` calls `Trial` directly, bypassing the queue and retries | Needs one segment, so set `enable_summarize=false`. SkyRL applies its own failure policy (agent timeouts masked) |
| OpenEnv `harbor_env` | One `run_rollout` MCP tool over any Harbor dataset on 23 Harbor providers, with a capture proxy returning per-turn token IDs and logprobs. TRL's `HarnessAsyncGRPOTrainer` drives it; a reward function may return `None` to drop a rollout | Bridges our Harbor export to TRL without our `MCPEnvironment` |
| ATIF v2 | NDJSON events plus a consolidated file; `executor` and canonical action types; token IDs and logprobs per step; no reward field (use `extensions`) | Only Harbor-native LLM agents (and the OpenHands SDK runner) fill token IDs, and they write v1 natively (v2 only by conversion) |

**Open gaps:**
- wall-clock agent timeouts conflate capability with inference latency (RFC #3508);
- no library-style queue for trainers (#479);
- no snapshot or fork in OSS outside the `smol` provider;
- the Agent Sandbox Protocol draft (PR #3023), which would run the agent loop outside the sandbox with only tools inside, matches our [topology rule](runtime-and-isolation.md#episode-topology).

## Adapters and parity

- [harbor-framework/adapters](https://github.com/harbor-framework/adapters): 90 benchmark ports, most with a `parity_experiment.json`. Parity passes when run-score ranges overlap (≥2 runs per side, mean ± SEM): lenient, and some merged adapters still fail it. Use a stronger test for our emulator-vs-real-GCP parity.
- Legacy shared-verifier adapters persist (`bird_bench` grades a SQLite file a root agent can rewrite). Most data-engineering ports still grade in shared mode with public network: `adebench`, `spider2-dbt`, `dabstep`, `dacode`, `kramabench`, and the Hub's `data-eng-bench`. Only harbor-index, the BIRD team's `bird-mini-dev` and `dii-v1-muscle`, and reactive-labs' two ops-adjacent datasets use separate, no-network verifiers ([DE datasets](de-agent-performance.md#harbor-registry-de-datasets)).
