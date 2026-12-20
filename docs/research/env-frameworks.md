# RL environment frameworks and reference environments

## Recommendation

Build a **framework-agnostic core** and expose it through **two widely consumed interfaces**:

1. **Core package** (plain Python, no framework imports). It owns:
   - the emulator lifecycle (pool, per-episode reset), behind one adapter per backend ([emulators.md](emulators.md));
   - the task schema;
   - the tool layer for each cloud;
   - the graders;
   - an admission validator (oracle = 1, no-op = 0).
2. **An [OpenEnv](https://github.com/openenv/OpenEnv) `MCPEnvironment` server** as the primary interface, and the **RL training path**.
   - It is consumed by TRL (`environment_factory`), SkyRL, ART, Unsloth, Oumi, torchforge and others, and NeMo Gym ships an adapter for it.
   - Its *simulation / production* tool modes (RFC 002) map onto the emulator (training and Harbor eval) and the real cloud (the production-mode eval track).
   - One long-lived server per worker pools emulator instances, so a reset costs a restore instead of a container start (goccy: ~0.13 s; [runtime-and-isolation.md](runtime-and-isolation.md#where-it-runs)).
3. **Export the same tasks as [Harbor](https://github.com/harbor-framework/harbor) task directories** for evaluation, with the emulator as a compose sidecar.
   - Harbor tasks are read by OpenEnv's `harbor_env`, verifiers' `HarborTaskset`, NeMo Gym, SkyRL and rLLM.
   - They suit CLI agents (`gcloud`, `bq`, client libraries).
   - Harbor is what managed venues consume: Google's Harbor eval on the Gemini platform, GKE Agent Sandbox and env-rl, and Microsoft Foundry RL Environments ([runtime-and-isolation.md](runtime-and-isolation.md#where-it-runs)). Google teams publish their own suites as Harbor datasets ([prior-art.md](prior-art.md#googles-own-work)).
   - Exporter rules and pitfalls: [harbor.md](harbor.md#verdict-for-our-export).
   - **Keep a single-container variant of every task** (emulators baked into the image): GKE Agent Sandbox's and env-rl's Harbor backends reject Compose tasks, and Compose DNS is unreliable under gVisor on the Gemini venue. How that variant is graded: [harbor.md](harbor.md#export-layout-and-state-hand-off).
4. **[verifiers](https://github.com/PrimeIntellect-ai/verifiers) only as a thin adapter** (HarborTaskset first). It is needed for prime-rl and the Prime Intellect Environments Hub.
   - Its API broke several times in 2026, so pin an exact version.
   - `HarborTaskset` reads only **single-step tasks**, with Harbor 0.24's TaskConfig (it pins `harbor==0.24.0`; Harbor is at 0.30, and `task.toml` is still schema 1.4). That covers the sidecar artifacts, `[[verifier.collect]]` hooks and separate verifier our export uses ([docs](https://github.com/PrimeIntellect-ai/verifiers/blob/main/docs/harbor.md), checked 2026-12-20). Keep the export to fields 0.24 reads.
   - Single-container tasks and `tests/Dockerfile` verifier images need prebuilt, pullable images.


## Frameworks at a glance (2026-12-19)

| Framework | Core abstraction | Role for us | License |
|---|---|---|---|
| [OpenEnv](https://github.com/openenv/OpenEnv) (moved from `meta-pytorch/OpenEnv`; v1.x, semver) | `reset()/step()/state()` over HTTP/WebSocket for orchestration; agent tools over MCP (`MCPEnvironment`); server-side rewards; Docker images / HF Spaces. One session per server unless `SUPPORTS_CONCURRENT_SESSIONS = True` | **Primary interface** | BSD-3 |
| [Harbor](https://github.com/harbor-framework/harbor) (moved from `laude-institute/harbor`) | Task dir: `instruction.md`, `task.toml`, `environment/` (Dockerfile or compose + sidecars), `tests/test.sh` → reward file, `solution/`; ATIF trajectories. Set separate-verifier mode explicitly: the code default is shared ([details](harbor.md#verdict-for-our-export)) | **Task export format** | Apache-2.0 |
| [verifiers](https://github.com/PrimeIntellect-ai/verifiers) + [prime-rl](https://github.com/PrimeIntellect-ai/prime-rl) | `import verifiers.v1 as vf`: `Taskset`/`Task` + `Toolset` (`@vf.tool`) + rewards (`@vf.reward`); `ScoringConfig(mode="isolated")`; `vf-validate` | Thin adapter (Hub + prime-rl) | MIT / Apache-2.0 |
| [NeMo Gym](https://github.com/NVIDIA-NeMo/Gym) | Resources server (tools + `/seed_session` + `/verify`), agent and model servers | Consumer via its OpenEnv/Harbor adapters | Apache-2.0 |
| [SkyRL](https://github.com/skyrl-project/SkyRL) / skyrl-gym | `BaseTextEnv.step(action) → {observations, reward, done}`; has a text-to-SQL env | Consumer; copy its SQL loop | Apache-2.0 |
| [rLLM](https://github.com/rllm-org/rllm), [verl](https://github.com/verl-project/verl), [ART](https://github.com/OpenPipe/ART) | Trainers / rollout engines | Reach via OpenEnv or Harbor | Apache-2.0 |
| [TRL OpenEnv integration](https://huggingface.co/docs/trl/openenv) | `GRPOTrainer(environment_factory=...)`; one env per generation, so the server must handle `generation_batch_size` concurrent sessions | Shapes our concurrency requirement | Apache-2.0 |
| [Scale AgentEnv Framework](https://github.com/scaleapi/agentenv-framework), [ORS](https://github.com/openrewardstandard/python-sdk) | Env bundles / reward protocol that both bridge to OpenEnv | Watch | Apache-2.0 |
| [Nacra](https://github.com/mendotaAI/nacra) ([arXiv 2612.06559](https://arxiv.org/abs/2612.06559)) | Control plane for eval and RL runs with adapters for Harbor, OpenEnv and NeMo Gym; infrastructure faults and voided exploits never carry a numeric reward; task edits invalidate only affected results | Watch (copy the void-episode rule) | Apache-2.0 |
| [EvalBench](https://github.com/GoogleCloudPlatform/evalbench) (Google) | Multi-turn scenarios run on real agent CLIs, with an LLM simulated user, LLM judges and per-scenario trial stats | Optional eval driver for MCP-tool tasks; copy its scorers and stats, not its rewards ([deep dive](evalbench.md)) | Apache-2.0 |
| Gymnasium, AgentGym, HUD SDK | Classic or platform-specific APIs | Don't target | — |

## Reference environments to copy

GCP and AWS precedents (vfs-bench, DTAP, aws-rl-env, harbor-cloudops-tasks, gcloud-harbor-task-skill, Dataline) and what to take from each are in [prior-art.md](prior-art.md). The rows below are framework-level references.

| Reference | What to copy |
|---|---|
| [OpenEnv `calendar_env`](https://github.com/openenv/OpenEnv/tree/main/envs/calendar_env) | A simulated *Google* API exposed as MCP tools, with per-session SQLite state and SQL-based verification (skip its +1-per-2xx shaping). |
| OpenEnv [`sql_optim_env` / `data_analysis_env`](https://github.com/openenv/OpenEnv/tree/main/envs) | Query sandboxing (worker process killed after 15 s); gold answers never leave the server. Copy the sandboxing, not the reward: `sql_optim_env` weights wall-clock speedup 35% and result correctness only 20%; the other 45% scores review text (issue detection 25%, approval 8%, summary 7%, severity labels 5%). |
| [MCPMark Postgres](https://github.com/eval-sys/mcpmark/blob/main/src/mcp_services/postgres/postgres_state_manager.py) | A template database cloned per task, plus per-task `verify.py` state checks for DDL/DML tasks. MCPMark Verified (2026-06) tightened the Postgres verifiers and deprecated earlier scores. |
| [τ²-bench](https://github.com/sierra-research/tau2-bench) | Grade write tasks by replaying the gold actions on a fresh copy and comparing database hashes. |
| [SkyRL SQL env](https://github.com/skyrl-project/SkyRL/blob/main/skyrl-gym/skyrl_gym/envs/sql/env.py) | Multi-turn SQL loop, timeouts, output truncation. Not its reward: the set compare ignores duplicate rows ([answer match](tasks-and-rewards.md#analytics-answer-match)). |
| [NeMo Gym `bird_sql_agentic`](https://github.com/NVIDIA-NeMo/Gym/tree/main/resources_servers) | Session-scoped seeding (`/seed_session`) plus a `/verify` grader. |

## Skeleton (untested sketch)

BigQuery as the example backend; other backends swap the tool layer and the pool adapter.

```python
# OpenEnv server over a framework-agnostic core (names follow OpenEnv's MCPEnvironment pattern)
class BigQueryEnvironment(MCPEnvironment):
    SUPPORTS_CONCURRENT_SESSIONS = True          # TRL opens generation_batch_size sessions

    def __init__(self):
        mcp = FastMCP("bigquery")
        @mcp.tool
        def execute_sql(projectId: str, query: str, dryRun: bool = False) -> dict:
            """Same name/args as Google's BigQuery MCP tool; the facade returns the MCP QueryResponse shape."""
            return self.session.execute_sql(projectId=projectId, query=query, dryRun=dryRun)
        # list_dataset_ids, get_dataset_info, list_table_ids, get_table_info,
        # execute_sql_readonly, get_query_results, get_job, cancel_job: same pattern
        super().__init__(mcp)

    def reset(self, seed=None, episode_id=None, task_id=None, **kw):
        self.task = core.load_task(task_id)
        self.session = core.EmulatorPool.lease(self.task.fixture)   # fresh process from a golden SQLite copy
        return Observation(done=False, reward=0.0, metadata={"instruction": self.task.instruction})

    # step(): delegate to super().step(); when the agent submits, return done=True with
    # reward = core.grade(self.task, self.session) computed server-side. Never expose the grader as a tool.
```

Harbor export layout and state hand-off: [harbor.md](harbor.md#export-layout-and-state-hand-off).
