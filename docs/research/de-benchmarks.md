# Data-engineering benchmarks: landscape

*Swept 2026-12-20. Nine family sweeps, three gap hunts (venues and arXiv, registries and repos, GCP services and vendors) and a citation check against surveys and curated lists found 545 candidate entries (benchmarks, evaluations and RL environments). Each was checked against primary sources: 17 were dropped and 528 entries kept (209 confirmed, 314 corrected, 5 unverified). Entries are per family, and about 30 benchmarks have an entry in two or three families. The notable entries, family by family, are in [de-benchmarks-catalog.md](de-benchmarks-catalog.md); all 528 entries, one row each, are in [reference/de-benchmarks.csv](reference/de-benchmarks.csv). Scores, versions and statuses drift.*

**Scope.** Benchmarks and published evaluations of LLMs and agents doing data-engineering (DE) work, plus the adjacent families that test the same skills: text-to-SQL, data analysis, data quality and integration. Classic workloads are covered as task substrate. Elsewhere:
- Terminal-Bench's 28 DE tasks and the Harbor DE ports, trial by trial: [de-agent-performance.md](de-agent-performance.md).
- Cloud-operations benchmarks: [prior-art.md](prior-art.md) and [adjacent-benchmarks.md](adjacent-benchmarks.md).
- Task sources we plan to port: [tasks-and-rewards.md](tasks-and-rewards.md).

## Verdict

- **Most of what has been benchmarked is question answering over data.**
  - Text-to-SQL runs from 2017 (WikiSQL, Spider, BIRD) and agentic data analysis from 2024.
  - Building, repairing and operating pipelines is new: the pipelines family has 57 entries, 40 of them from 2026. These are dbt and ELT suites, Airflow tickets, pipeline repair, and streaming correctness under replay.
- **How it is graded:**
  - SQL benchmarks mostly use execution match on one database.
  - DE suites grade the end state: dbt tests, warehouse values recomputed from source, table diffs. A growing number replay the deliverable: an idempotent rerun, a hidden next batch, late or duplicate delivery, a pristine copy of the database.
  - LLM judges grade investigations and most vendor product evals.
- **Where it runs:** on local engines, or on one vendor's real cloud. Backends named across the 528 CSV entries: SQLite 155, Postgres 62, DuckDB 46, Snowflake 36. Real-cloud DE means Snowflake, Databricks or Redshift.
- **GCP coverage is thin, and almost all real-cloud:**
  - 91 entries touch GCP or are Google-authored. Most are BigQuery text-to-SQL sets that need a paid project (Spider 2.0-Lite's 205 tasks, PolySQL, defog, MultiSpider 2.0, BiomedSQL), or Google's own eval tooling.
  - Only vfs-bench, DTAP and NovaMart Bench run BigQuery tasks on an emulator.
  - No public benchmark executes Dataflow, Pub/Sub, Dataproc or Composer work, and none runs dbt on BigQuery. BigQuery ML appears in 5 scenarios, Dataform in 3 trivial EvalBench scenarios, and Looker only in single-author studies.
  - Google's DE suites (Spark, orchestration, Knowledge Catalog) stay internal.
- **Gold and graders are the binding constraint.**
  - An audit found wrong labels in 52.8% of pre-2026 BIRD Mini-Dev (263 of 498) and 62.8% of the 121 audited Spider 2.0-Snow tasks.
  - [ELT-Bench-Verified](https://arxiv.org/abs/2603.29399) traced 67 of 81 failed tasks to benchmark errors.
  - Public gold saturates boards: Spider 2.0-Snow tops at 96.70 despite those label errors.
- **Our opening:** a GCP DE family on emulators would be first in BigQuery-native transformation (dbt or Dataform, loads, MERGE), streaming with Dataflow semantics, Composer operations, cost against bytes processed, and governance (IAM, policy tags, lineage). See [Unbenchmarked work](#unbenchmarked-data-engineering-work).

## Timeline

| Years | What was benchmarked | How | Landmarks |
|---|---|---|---|
| 2017–2022 | Single-shot text-to-SQL on small SQLite databases; matching, cleaning and discovery as classification over static tables | Exact or execution match on one database | WikiSQL, Spider, KaggleDBQA, Raha/Baran, Valentine, Auto-Pipeline |
| 2023 | Large dirty databases; the first interactive database tasks; semantic layers | Hidden test sets run by organizers; interactive SQL environments | BIRD, AgentBench DBBench, InterCode-SQL, data.world's knowledge-graph study |
| 2024 | Enterprise schemas on real clouds; data-science agents; GUI data workflows | Agent settings on real BigQuery and Snowflake; file-based analysis tasks | Spider 2.0 (Lite, Snow, DBT), Spider2-V, BEAVER, DA-Code, DSBench |
| 2025 | Interactive and live SQL; ELT; multi-step analytics; RL on SQL | User simulators, rolling hidden sets, test cases for DML, execution rewards for GRPO | BIRD-Critic, BIRD-Interact, LiveSQLBench, ELT-Bench, ADE-bench, DABstep, KramaBench, DAComp, SkyRL-SQL |
| 2026 | DE proper (dbt, Airflow, pipeline repair, migration, streaming), database operations, vendor benchmarks, DE RL environments | Harbor packaging, separate verifiers, replay and perturbation, pass^k, harness × model configs | data-eng-bench, de-bench, DII, DBA-Bench, ArrivalBench, StreamSQLBench, NovaMart, LineageRL |

CSV entries by first-release year:

| Family | ≤2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|
| Pipelines | 3 | 1 | 5 | 8 | 40 |
| SQL agents and DB ops | 0 | 4 | 6 | 12 | 27 |
| Text-to-SQL | 19 | 8 | 17 | 14 | 24 |
| Data analysis | 4 | 2 | 21 | 23 | 31 |
| Data quality and integration | 27 | 12 | 9 | 14 | 23 |
| Google and GCP | 0 | 2 | 5 | 7 | 18 |
| Vendors | 0 | 4 | 8 | 7 | 26 |
| RL environments | 1 | 1 | 1 | 21 | 25 |
| Audits and metrics | 2 | 3 | 10 | 10 | 23 |

## GCP coverage by service

Task counts are given where known. *Internal* means the work is described in Google PRs or posts but not released.

| Service | Benchmarks and evals | Backend | Gap |
|---|---|---|---|
| BigQuery SQL and analytics | Spider 2.0-Lite 205; BiomedSQL 68k (templated); defog 419; PolySQL 300; Spider2-V 40 (console); EvalBench `bat` 23; NovaMart 51 claims. Internal: Data Agent Kit (DAK) 70 | Real cloud, except: emulated in vfs-bench, DTAP and NovaMart; mocked in LOCA-bench | Nearly every set needs a paid project. Spider 2.0-Lite's BigQuery split has public gold, no audit and no RL port |
| BigQuery ML and AI functions | BigQuery ML: Spider2-V 2, Toolbox 2, Gemini CLI 1. AI functions: SemBench's 55 queries (engines, not agents), reused by Google's Stochastic Shift | Real cloud | BigQuery ML: 5 scenarios in all. AI functions: no agent benchmark, and their output is nondeterministic (result match accepted only 36% of valid BigQuery translations) |
| BigQuery as a DE target (dbt, Dataform, loads, migration) | Toolathlon's 8; gcloud-harbor-task-skill's 4 data examples; wraith-benchmarks fixtures | Real cloud; emulated (vfs-bench); engine-free (wraith) | No benchmark covers dbt on BigQuery, MERGE/SCD, partitioning or load jobs. Cost appears only in wraith's plan reviews, never on execution |
| Cloud Storage and Logging as data plumbing | Toolathlon 8; vfs-bench 8; LOCA-bench 4 envs; BiomedSQL setup | Real; emulated (vfs-bench); mocked (LOCA-bench) | Every backend runs the same 8 Toolathlon tasks. No task covers external tables, GCS load jobs or log sinks |
| Dataform | EvalBench `dea-tools` 3: list a table's columns, reverse them, write a constant SQLX view | Real cloud (temporary repository per run) | No benchmark; `dataform_*` scorers check run state, not data |
| Dataflow / Beam | No agent eval. Engine suites only: Nexmark, Beam's TPC-DS | Beam runners (Direct, Spark, Flink); Beam's TPC-DS also on Dataflow, Nexmark's Dataflow status unpublished | The nearest agent work is off GCP: StreamReason-Bench, StreamSQLBench, FlinkEval ([pipelines](de-benchmarks-catalog.md#pipelines-eltetl-dbt-orchestration-streaming)) |
| Pub/Sub and Managed Kafka | None. The Gemini CLI `pubsub` and `managed-kafka` extensions ship no evals | – | Kafka data tasks exist only off GCP: Terminal-Bench payments-pipeline-fix, Entropy Engine, DEC Bench |
| Dataproc / Spark | Internal: DAK Spark troubleshooting 22 on real failed Dataproc Serverless batches; Spark ingestion 14 | Real cloud | No public Dataproc eval. Public Spark tasks run locally |
| Composer / Airflow | Spider2-V 38 (Airflow in a local VM). Internal: DAK orchestration ~25 (count unverified) | Local; real (internal) | No Composer-backed benchmark, and the `cloud-composer` extension has no evals. Port candidate: de-bench (139 Airflow and dbt tickets on DuckDB) |
| Looker / LookML and Conversational Analytics | Grounding Ladder; CA-vs-MCP 81; GDA notebook and Prism (bring your own suite). Internal: Gemma RL's 462-item set | Real cloud; Grounding Ladder also offline on DuckDB | Single-author studies only. Nothing emulates Looker or the CA API |
| Knowledge Catalog (Dataplex), lineage, DLP | Internal: DAK Knowledge Catalog suites of 48 to 225 scenarios. CA-vs-MCP uses a Dataplex glossary | Real cloud | No public catalog, lineage or policy-tag task. DataTrace runs on local DuckDB ([data quality](de-benchmarks-catalog.md#data-quality-integration-and-governance)) |
| Spanner, AlloyDB, Cloud SQL, Bigtable | Toolbox 43; Gemini CLI 13; EvalBench `cloud-sql-cujs` 36 and `bat-interact` 405; db-context-enrichment 33 | Real cloud; EvalBench can start the Spanner emulator | Mostly LLM-judged; the only published results are Spanner 3/3 and Spanner-PG 3/3 |
| BigQuery Migration Service | None; the `bigquery-migration-service` extension ships no evals. Adjacent: ai-sql-migration-agent (Hive → BigQuery), EvalBench `db-engine-convertor` | Local (sqlglot, DuckDB); never BigQuery | No translation benchmark executes on BigQuery |

## Families

One row per family; notable entries, grading and results are in the [catalog](de-benchmarks-catalog.md).

| Family | Entries | What is tested | Representative benchmarks |
|---|---|---|---|
| [Pipelines: ELT/ETL, dbt, orchestration, streaming](de-benchmarks-catalog.md#pipelines-eltetl-dbt-orchestration-streaming) | 57 | Build, repair, migrate and operate pipelines; streaming correctness under replay | de-bench, data-eng-bench, ADE-bench, Spider 2.0-DBT, ELT-Bench++, DAComp, ArrivalBench, StreamSQLBench |
| [SQL agents, database operations and dialects](de-benchmarks-catalog.md#sql-agents-database-operations-and-dialects) | 49 | Interactive SQL, DML/DDL graded by test cases, DBA diagnosis, query rewrite, dialect translation | BIRD-Critic, LiveSQLBench, BIRD-Interact, DII, DBA-Bench, DiagDBench, SQL2SQLBench |
| [Text-to-SQL](de-benchmarks-catalog.md#text-to-sql) | 82 | One question, one query, on a given schema | Spider, BIRD, Spider 2.0-Lite and -Snow, BEAVER, PolySQL |
| [Data analysis agents (adjacent)](de-benchmarks-catalog.md#data-analysis-agents-adjacent) | 81 | Multi-step analysis over files, lakes and databases | DABstep, KramaBench, DA-Code, DSBench, SpreadsheetBench |
| [Data quality, integration and governance](de-benchmarks-catalog.md#data-quality-integration-and-governance) | 85 | Cleaning, matching, discovery, metadata, lineage, PII; classic workloads (TPC, ClickBench, Nexmark) as substrate | CleanBench, DataTrace, AutoDDG, DW-Bench, TPC-DS |
| [Google and GCP evaluations](de-benchmarks-catalog.md#google-and-gcp-evaluations) | 32 | Google-authored evals and anything run on a GCP service | Toolathlon and vfs-bench, NovaMart Bench, Data Agent Kit suites, EvalBench, Gemma 4 RL |
| [Vendor and industry evaluations](de-benchmarks-catalog.md#vendor-and-industry-evaluations) | 45 | Data-platform vendors' own agent and NL2SQL benchmarks | Snowflake, Databricks, dbt Labs, Astronomer, ClickHouse, Hex |
| [RL environments on data and SQL](de-benchmarks-catalog.md#rl-environments-on-data-and-sql) | 49 | RL training environments and recipes on SQL and data work | SkyRL-SQL, BIRD-RL, NeMo Gym SQL servers, LineageRL, counterfactual rewards |
| [Audits, metrics and contamination](de-benchmarks-catalog.md#audits-metrics-and-contamination) | 48 | Gold audits, metric flaws, contamination probes, surveys | Spider 2.0 and BIRD audits, test-suite accuracy, ELT-Bench++ verifier audit |

## Patterns across the field

1. **From answering to doing.**
   - Single-shot text-to-SQL gave way to stateful agent tasks with test-case grading of DML (LiveSQLBench, DySQL-Bench), then to ticket-shaped DE work (de-bench, data-eng-bench).
   - By 2026 new suites ship as Harbor tasks (DII, LiveSQLBench-CLI, CutoverBench), and the unit being ranked is a harness × model × effort configuration.
2. **Engine monoculture, and a measured dialect gap.**
   - SQLite dominates text-to-SQL and SQL RL (even Google's Gemma 4 BigQuery recipe), DuckDB dominates DE, and Snowflake is the default real cloud.
   - SQLite skill does not transfer for free: in PolySQL the best model scores 63.1 on SQLite but 47.2 on BigQuery, and 61% of the errors are logical.
3. **Real-cloud benchmarks are fragile and costly.**
   - Outages: Spider 2.0's shared Snowflake account was suspended (2026-08-12) after an MFA change had already broken access (2025-11), and Toolathlon's evaluation service was suspended (2026-12-09).
   - Leaks and cost: data-eng-bench leaks per-trial clones when a trial dies, and a k=3 Snowflake sweep costs 6–9 warehouse-hours.
   - The answer that recurs is a dual backend: data-eng-bench and ADE-bench run the same tasks on DuckDB and on a per-trial Snowflake clone, and NovaMart does it on a BigQuery emulator with a parity harness. ELT-Bench++ spans three real warehouses but has no local mode.
4. **Gold and grader defects are the norm, and each audit finds more.**
   - Label errors: 52.8% of pre-2026 BIRD Mini-Dev, 62.8% of audited Spider 2.0-Snow.
   - DE graders: inverse scaling on Spider 2.0-DBT, ELT-Bench++'s loader and tolerance bugs, SpreadsheetBench 2's first grader accepting only 78.5% of golden files.
   - Fixes now in use: verifier mutation testing (ELT-Bench++), oracle-passes and no-op-fails gates (de-bench `prove`, SpreadsheetBench 2), and cheat catalogs shipped as patches ([stateful-agent-bench](https://github.com/chipontix/stateful-agent-bench)).
5. **Public gold saturates; hidden or rolling sets hold.**
   - Saturated: Spider 1.0 closed at 91.2 once its test set was out, Spider 2.0-Snow reached 96.70 on public gold, and DABstep's per-submission feedback rebuilds its hidden answers.
   - Holding: BIRD's organizer-run hidden test sits at 83.62 against a 92.96 human baseline. LiveSQLBench rotates hidden sets and drifts business rules, and DII holds out 300 of 500 tasks.
6. **Grading moves from snapshot to replay.**
   - In ArrivalBench, 86–100% of pipelines pass the snapshot check, yet 7–79% of those are silently wrong under late, duplicate or retried delivery.
   - Replay graders: idempotent reruns (de-bench), a hidden second extract (CutoverBench), answer replay on a pristine database (DII), rebuild and re-fault (DiagDBench), re-keyed counterfactual databases (SQL RL).
7. **Harness and context move scores as much as the model.**
   - Harness: de-bench's vendor harness adds 3.9–11 points at a fixed model, and DataSpace spreads 15 points across harnesses.
   - Context: Genie goes from 9.5% to 88.5% with descriptions, instructions and feedback (Microsoft ISE), a Knowledge Catalog skill takes Opus 5.5 from 2/48 to 44–47/48, and a 4 KB semantic document adds 17–23 points.
   - Context edits flip answers both ways, so single runs can't judge them.
8. **Vendors benchmark their own stacks, and their harness wins.**
   - Snowflake, Databricks, dbt Labs, Astronomer, ClickHouse and Hex each published a benchmark in 2025–2026, usually co-built with an academic group or a data contractor.
   - Independent cross-vendor runs are rare, product evals lean on unstable LLM judges (Hex showed one accepting 2.03% for a 2.04% gold 35% of the time), and no GCP equivalent exists.
9. **Synthetic worlds with recomputable truth replace scraped data.**
   - de-bench's timeline-generated warehouse, Hex's Shorelane, Google's SynthCorp and wind tunnel, NovaMart's executed estate and DAComp's synthetic SaaS data all plant defects whose description is never shipped to the agent.
   - Every answer can be recomputed from the generator, and data can be regenerated per release.
10. **Restraint and safety are scored on their own.**
    - Must-escalate incidents (PipeMend), no-bug tasks (LineageRL), false-alarm rates (pipeline-triage), safety-gated pass (DBA-Bench), edits to clean cells (CleanBench).
    - Agents over-act: closing every alert scores 27% on pipeline-triage, and the best cleaning agent still edits ~255 clean cells per run.
11. **DE RL is just starting.**
    - SQL RL settled on binary execution rewards over SQLite.
    - DE-proper RL appeared only in late 2026, as small community environments (LineageRL, bad-batch-gate) without trained-model results. The one reported gain is on lineage tracing (DataTrace: GRPO lifts root-cause accuracy, RC@1, from 0.292 to 0.367), and dbt post-training (rejection-sampling fine-tuning) has shown no significant gain.

## Lessons for our environment

General rules live in the [design checklist](design-checklist.md) and the recipes in [tasks-and-rewards.md](tasks-and-rewards.md); these lessons add the DE evidence:

1. **Generate estates, don't scrape them.** Use one seeded generator (regenerated theLook, SynthCorp-style event simulation) for visible and hidden data, plant defects in a file the agent never sees, and regenerate per release so gold can't leak ([checklist items 19–20](design-checklist.md#difficulty-data-and-splits)).
2. **Grade by replay, on data the agent never saw.**
   - Re-run the deliverable on a hidden next batch and on re-keyed counterfactual copies, as an eval and audit gate, not the training reward ([checklist item 3](design-checklist.md#reward-design); whether to train on them is open: −3.2 points in one small SQL run).
   - Replay its submitted script on a pristine emulator snapshot (DII) rather than trusting exploration state.
   - For pipelines, add idempotent reruns. For streaming, add late, duplicate and retried delivery, checked against a reference implementation of Dataflow-model semantics (StreamReason-Bench's approach).
3. **Admit tasks through CI that attacks the verifier** ([checklist item 9](design-checklist.md#integrity-and-isolation)), and replay shipped cheat patches as canaries (stateful-agent-bench, CutoverBench).
4. **Run a dual backend, tagged per result:** the emulator for training, real BigQuery for a validation track (NovaMart, data-eng-bench). Generate gold on the same pinned, clock-frozen emulator as the episodes ([checklist item 15](design-checklist.md#determinism-isolation-and-throughput)): a silent engine upgrade flipped a ClickHouse ground truth.
5. **Score cost with service-side counters, gated on correctness** ([recipe](tasks-and-rewards.md#cost)). Use bytes processed from our proxy, tiered like Effi-SQL's speedup tiers or scored like sqlite-query-tuning (log-scale share of the achievable page-read reduction). No benchmark grades BigQuery bytes billed or slot use on executed work, and wall-clock rewards (Effi-SQL's measured speedups, OpenEnv `sql_optim_env`) are host-dependent.
6. **Make context a task variable and fix the harness when comparing models.** Provide or withhold docs, a semantic layer and the catalog per task. Report pass^k ([checklist item 25](design-checklist.md#interface-safety-logging-reporting)): ELT-Bench++ saw 23.8% of data models flip between identical runs.
7. **Score restraint:** include must-escalate and no-bug tasks (PipeMend, LineageRL), and penalize collateral edits ([checklist items 2](design-checklist.md#reward-design) and [23](design-checklist.md#interface-safety-logging-reporting)).
8. **Keep LLM judges out of rewards** except for investigation write-ups ([checklist item 6](design-checklist.md#reward-design)), and there let a fail stand only when a second model agrees (de-bench). Keep BigQuery AI operators out of reward tasks ([why](tasks-and-rewards.md#analytics-answer-match)).
9. **Port order:** [tasks-and-rewards.md](tasks-and-rewards.md#port-order-bigquery-data-tasks).

## Unbenchmarked data-engineering work

No benchmark found (2026-12-20) covers these with executed, graded tasks. Each is a candidate task family for us:
- **dbt or Dataform on BigQuery**, BigQuery loads, `MERGE`/SCD, partitioning and clustering design, schema evolution and backfills.
- **Streaming on Pub/Sub and Dataflow.** StreamReason-Bench tests Dataflow-model semantics without an engine; StreamSQLBench and FlinkEval run Flink.
- **Operating a live Composer/Airflow deployment.** de-bench runs DAGs in a local world; Spider2-V's Airflow tasks are GUI work.
- **Dataproc/Spark job tuning and failure diagnosis.** Only Google's internal Data Agent Kit suites exist.
- **Cost:** bytes billed, slot use, `maximumBytesBilled` guardrails.
- **Governance:** IAM and policy tags, row access policies, lineage in Knowledge Catalog, DLP. RBAC text-to-SQL states policies in the prompt; no database enforces them.
- **Data-quality monitoring over time and pipeline on-call** on a cloud stack.
- **Upkeep of persistent semantic context** (LookML, Dataform, catalog entries) across sessions.
- **Agents using BigQuery AI functions.** SemBench benchmarks engines, not agents; Spider 2.0-AIFunc is Snowflake-only.
- **Migration into BigQuery.** No eval set for the BigQuery Migration Service; CutoverBench and ETL-TransBench are vendor-neutral and small.
