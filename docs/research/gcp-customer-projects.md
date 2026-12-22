# Real GCP customer projects in 2026: data engineering, ML and AI engineering, backend, infrastructure, multi-cloud

*Researched 2026-12-20/21, as a source of ideas for v1's task (README Q9). How to make a task hard and gradable is in [task-authoring.md](task-authoring.md). Bare #N is a Terminal-Bench issue, PR or discussion. Qn is a README open question. Its default is a proposal, so "out", "fenced" and "the v1 pool" below mean "under the proposed default". A 2026-12-21 follow-up adds projects beyond data engineering ([Beyond data engineering](#beyond-data-engineering)).*

**Method.** 17 search sweeps found 620 candidate cases. Eleven covered Google's blog, customer pages, the use-case list, Next '26 sessions and slides, partners, engineering blogs and non-Google conferences. Six filled gaps: governance, FinOps, ML platforms, Japan and India, Latin America and the Middle East, and multi-cloud streaming. Agents then checked each project against its sources, corrected facts, merged duplicates and rated it. A project is marked partly verified when its talk video, page or date could not be checked. That left 484 projects from about 370 companies (431 fully verified and 53 partly; 2 more were dropped), 447 of them dated 2026. All are in [the CSV](reference/gcp-customer-projects.csv), one row per project.

The judgement columns are a model's reading of the source against a written rubric. Use them to rank projects, not as measurements:

| Column | Meaning |
|---|---|
| `value_if_automated` 1–5 | How much companies would care if an agent could do the project, or a sizable chunk of it, today. A 5 means common multi-month, multi-engineer work at many enterprises, so the score tracks effort size. 238 rows score 4–5 |
| `complexity` 1–5 | Systems, data scale, integration and cutover risk, domain constraints |
| `uniqueness` | Common across industries, common in one industry, or company-specific |
| `emulator_fit` | Good, partial or poor for the README Q7 pool on local emulators |
| `saturation_risk` | How likely frontier agents already do the chunk well, inferred from neighboring benchmarks. 380 rows are medium, so use it only as a tiebreak |
| `technical_depth`, `verified` | How much engineering detail the source gives; whether it was fully or partly verified |
| `difficulty_crux`, `benchmark_seed`, `grading_idea` | The rater's candidate crux, task sketch and grader. These are our ideas and often go beyond the source. Seeds and grading ideas are filled only for the 405 projects with good or partial fit |

Counts are rows. About 12 near-duplicates remain (TCS DynaPORT ×3, Vodafone SAP BDC ×3), and ZOZO and Palo Alto Networks supply 10 and 9 rows. Sources are success stories chosen to sell products, so failed projects are almost absent. Google customer pages carry no date. They are dated by one of three methods: first Wayback capture or sitemap lastmod (upper bounds), the Data Cloud changelog week that featured them, or page-asset dates (lower bounds). Some describe work from 2020–2023. Partner pages are often republished. Figures are self-reported and sometimes differ between a company's own sources. Most projects give no timeline or team size, so value and complexity are estimated from scope.

## Verdict

- **Google showcases gen-AI agents, but the engineering is in migrations and pipelines.** Google's "1,302 use cases" list has 1,290 entries, and a keyword match finds data or ML engineering in 19% of them. The list is about gen AI, so the low share partly reflects its framing. In the verified set, agent and RAG projects are the largest group (about 55 of 484), but they rate lowest on value (median 2–3) and carry the least detail. Warehouse migrations, lake re-platforming, CDC and streaming ingestion rate 4–5: multi-month, multi-engineer work that partners bill for ([archetypes](#project-archetypes)).
- **The remaining work is acting on proof of correctness.** In three vendor-reported cases, automated translators, some LLM-assisted, converted 80–85% of legacy SQL. Google sells pipeline authoring and SQL translation as automated, and it previews row-level migration validation. The sources still spend effort on these: deciding what to do when a parity check fails, CDC ordering across snapshot and stream, late and restated data, idempotent reruns, and silent data loss ([2026 shifts](#what-changed-in-2026)).
- **Most projects are common, not company-specific.** 301 of 484 are rated common across industries, 171 common in one industry, and 12 company-specific. The hard parts are generic: ordering, replay, parity. Industries add business rules, such as fee caps, attribution windows, consent and billing restatements. Once stated, those rules make a crux checkable.
- **A task can be only a slice of a project.** Partner warehouse migrations take 2–11 months, and large estates take years. A CDC platform took 2 engineers 3 months at Sansan, and UKG's is moving domain by domain. A streaming platform takes a quarter or more. An expert can do one consumer, loader or cutover step, with its correctness proof, in a few hours.
- **v1's pool can hold the hard part of the most valuable patterns.** CDC, streaming ingestion, incremental ELT, identity resolution and point-in-time features reduce to Pub/Sub, Cloud Storage and BigQuery, with the agent writing the consumer. Operational database migrations, ML platforms, governance, FinOps and managed agent services don't fit emulator mode.
- **Seed order is a proposal until the kill test.** Ledgers driven by stated rules (fees, ad billing, multi-cloud cost) come first. They can reuse freight-dispatch-shift's mechanism: the grader drives the program through cutoffs, and postings are final. Ledger and entity-resolution tasks without that mechanism saturated on TB. CDC and cutover seeds draw on the highest-value work, but their crux is delivery faults, and TB closed a fully stated delivery-fault contract as too easy at 6/6 (#1513; [seeds](#task-seeds)).
- **Beyond DE the same pattern holds.** Google's agents now do the authoring: Terraform from intent, EKS-to-GKE manifests, dual-write DAOs, mainframe rule extraction, alert triage. People still own parity before cutover, stateful data movement and production changes ([beyond DE](#beyond-data-engineering)).

## What Google showcased

Google's largest 2026 showcase is the ["1,302 real-world gen AI use cases"](https://cloud.google.com/transform/101-real-world-generative-ai-use-cases-from-industry-leaders) list (last updated 2026-04-22; 1,290 entries parsed on 2026-12-21). It is almost all gen-AI agents:

| Agent type | Entries | Share | Mention data or ML engineering (keyword match) |
|---|---|---|---|
| Employee | 395 | 31% | 9% |
| Data | 349 | 27% | 37% |
| Customer | 233 | 18% | 16% |
| Creative | 157 | 12% | 15% |
| Security | 86 | 7% | 12% |
| Code | 70 | 5% | 11% |
| **All** | **1,290** | | **19%** |

- Multi-service data flows are rare: 32 entries name two or more GCP data services, and 50 name three or more services including one data service.
- Pipeline services are nearly absent: Pub/Sub 1 entry, Dataflow 6, Dataproc 4, Composer 0, Datastream 0. BigQuery leads the data services with 95 entries (54 of them Data agents). Vertex AI has 255, GKE 38 and Cloud Run 25.
- Technology (299 entries), Retail (176), Financial Services (139) and Media (136) dominate. Telecommunications has 23.

Other sources, by depth:

| Source | What it holds | DE/ML depth |
|---|---|---|
| ["Cool stuff customers built"](https://cloud.google.com/blog/topics/customers/cool-stuff-google-cloud-customers-built-monthly-round-up) round-ups | 3 editions in 2026 (Feb, Apr, May); none after May. 18 entries, 7 naming a data or database service | Database migrations lead (ID.me, Manhattan Associates, URBN); UKG and Fastweb + Vodafone are the data-platform stories |
| [101 technical blueprints](https://cloud.google.com/blog/products/ai-machine-learning/real-world-gen-ai-use-cases-with-technical-blueprints) (2025-08-21, no 2026 edition) | Service-by-service flows "inspired by" customers, not named projects | 19 of 101 include Pub/Sub, Dataflow, Dataplex, Spanner or AlloyDB; 48 include BigQuery |
| Google Cloud blog, data-analytics and databases sections | The deepest Google-authored customer stories, often co-written by customer engineers | High: Moloco, Airwallex, Vodafone CZ, Copel, PayPal, Back Market |
| Next '26 sessions (2026-04-22 to 24) | Customer talks with architecture slides | High: UKG, Anthropic, Equifax, Credit Karma, Faraday, Mercado Libre |
| `cloud.google.com/customers` pages | Undated | Mostly thin; a few deep (Anthropic, Unico, Surescripts) |
| Customer engineering blogs and non-Google conferences (Beam Summit, Airflow Summit) | First-person, with failure modes | Highest: Credit Karma, Equifax, Nordnet, Angler AI, Spotify |
| Partners (SIs, Partner of the Year 2026; Google runs no customer awards) | Award releases and partner case studies | Low; Pythian, Searce, Onix and Devoteam are the deepest |

Next '26 sold BigQuery and the databases as an "Agentic Data Cloud". Sources: the [wrap-up](https://cloud.google.com/blog/topics/google-cloud-next/google-cloud-next-2026-wrap-up); the [Agentic Data Cloud](https://cloud.google.com/blog/products/data-analytics/whats-new-in-the-agentic-data-cloud), [databases](https://cloud.google.com/blog/products/databases/whats-new-for-google-cloud-databases-at-next26) and [streaming](https://cloud.google.com/blog/products/data-analytics/streaming-ai-news-from-next26) posts; session slides. The pitch covered:
- built-in data agents ([next section](#what-google-says-agents-now-automate));
- renamed catalog, lakehouse and Spark services ([names](#names-used-in-2026-sources));
- Iceberg federation with AWS Glue, Databricks Unity and Snowflake Polaris;
- stateful continuous queries, and reverse ETL to Pub/Sub, Spanner, Bigtable and AlloyDB;
- AI functions in SQL (`AI.GENERATE`, `AI.CLASSIFY`);
- AI-assisted migration: slides BRK2-055 and BRK3-016 claim "400+ PB" migrated and ">1B queries translated in 2025".

## What Google says agents now automate

Google's dated claims about its own data agents mark the work a benchmark task should go beyond. They come from Google's blog posts and release notes, most collected in its ["What's new with Google Data Cloud"](https://cloud.google.com/blog/products/data-analytics/whats-new-with-google-data-cloud) changelog.

| Date | Capability | Status |
|---|---|---|
| 2025-04-22 | Data Engineering (DE) Agent: natural language → Dataform SQLX pipelines, with ingestion, cleaning, DQ rules, Data Vault or star schemas | Experimental |
| 2025-11-03 | DE Agent troubleshooting (via Cloud Assist logs), code migration, PII encryption, docs | Preview |
| 2026-03-25, 2026-07-13 | BigQuery Migration Service MCP server: SQL translation, DDL, explanations | Preview, then GA |
| 2026-04-22 | DE Agent GA: "autonomously builds complex Dataform pipelines from scratch while enforcing governance rules and testing" ([wrap-up](https://cloud.google.com/blog/topics/google-cloud-next/google-cloud-next-2026-wrap-up)). Data Science Agent GA. Conversational Analytics GA. Data Agent Kit preview | GA |
| 2026-06-15 | Natural language → SQL or Python for BigQuery and Dataflow, "proactively identifying and fixing pipeline breaks"; schema and partitioning advice | Announced |
| 2026-09-30 | Data Agent Kit GA: any coding agent can write dbt or Dataform models, schedule Airflow pipelines, diagnose failed Airflow and Spark tasks, design Bigtable schemas, query Iceberg | GA |
| 2026-11-19 | DE Agent observability GA; migration validation (schema, aggregates, row level) | GA / Preview |
| 2026-12-10 | Data Agent Kit skills to author, optimize and troubleshoot Dataflow jobs (ADK agents can run inside Dataflow since 2026-05-18) | Announced |

Few named customers give depth. Vodafone CZ moved some of its 2–3k-line BigQuery stored procedures to Dataform pipelines with the DE Agent, reporting "a 90% reduction in migration time" ([blog](https://cloud.google.com/blog/products/data-analytics/vodafone-cuts-data-pipeline-costs-30-via-data-engineeringagent), 2026-11-20); its Next '26 talk calls the work a proof of concept. Bloomberg Media reports that its text-to-SQL agent's SQL accuracy rose 63% during an MVP, with no baseline given ([customer page](https://cloud.google.com/customers/bloomberg-media-knowledge-catalog)). The rest are mostly Conversational Analytics adopters, and they report only qualitative or self-reported gains.

So a task must go beyond single-tool authoring, such as a Dataform or dbt model from a description, or SQL translation: Google sells that as automated. Google now also previews row-level migration validation. What it doesn't claim is acting on a failed check while CDC is still catching up, CDC ordering across snapshot and stream, idempotent reruns, late and duplicate events, or silent data loss.

## Project archetypes

A clustering agent sorted the 484 projects into 15 archetypes. Counts are rows, about ±5, because many projects span two archetypes. V and C are median value and complexity. Rows run roughly from most to least promising for a v1 task, in the clustering agent's ranking.

| Archetype (examples) | Rows | Typical scope and timeline | V / C | Uniqueness | v1 fit | What a task can take |
|---|---|---|---|---|---|---|
| CDC replication, reverse ETL, serving layers (UKG, Credit Karma, Sansan, Back Market, Copel, TVer) | 20 | 10–450+ tables. Reverse ETL for 10 apps took 1 engineer 2 weeks (Fastweb + Vodafone); a CDC platform took 2 engineers 3 months (Sansan); UKG's moves domain by domain | 4–5 / 3–5 | Common | Partial to good. The source database and Datastream become a Pub/Sub change feed plus a Cloud Storage snapshot. Pub/Sub BigQuery subscriptions deliver nothing on the emulators, so the agent writes the consumer. Live BigQuery can apply CDC itself ([seed 5](#task-seeds)) | Ordering, deletes, snapshot–stream overlap, replay after a checkpoint, as-of history |
| Streaming event and IoT ingestion (Anthropic, Palo Alto Networks, Rise, Albertsons, Geotab) | 43 | 200 messages/s to 1–2M events/s. One quarter with 1 engineer to multi-year platforms | 4 / 3–5 | Common; industry for HL7, telco, OT | Good with the agent's own consumer. The Dataflow service is out (Q7) | Replayed delivery faults, poison messages, payloads parked in Cloud Storage, per-tenant isolation |
| Batch ELT and transformation builds (Discord, Asoview, Equifax, Spotify) | 46 | 20–2,800 models. 2–9 months; "MVP in three months" is common | 4 / 3 | Common | Good for BigQuery SQL and Python loaders. Dataform and Composer are out (Q7); dbt on goccy needs three fixes (Q7) | Weak alone: Opus 5.5 passes 68% of trials on data-eng-bench's dbt tasks ([DE study](de-agent-performance.md)). Strong for incremental correctness under restatements, late files and chunked backfills |
| Fraud, risk, identity resolution, graphs (Angler AI, Curve, Yahoo, Pepkor) | 11 | Millions of users to 8B profiles. Mostly undated | 3–4 / 3–5 | Industry | Partial to good. Graph databases are out; edge logs plus union-find in Python or SQL fit | Clustering that converges in any order; erasure that splits clusters |
| ML features, recommendations (Faraday, Airwallex, ZOZO, DMM, Etsy) | 24 | Up to 250M entities × 1,500 features × 10 years (Faraday). Months | 4 / 3–4 | Common | Partial. Bigtable and Vector Search are out, but point-in-time BigQuery tables fit. No BigQuery ML | Leakage-free as-of joins, versioned feature publication. Untested as a crux |
| Warehouse migration and legacy SQL conversion (PayPal, VMO2, TELUS, Sinch, Vodafone CZ) | 36 | 100s of TB to 300+ PB; 400–3,000 procedures. 2–11 months through partners; years for large estates (TELUS 2.5–3.5 years) | 5 / 4–5 | Common | Partial to good. The target is BigQuery, but goccy lacks scripting, `ALTER TABLE` and MERGE from a subquery | Parity on every row. Its traps (NULL order, collation, integer division) exist only in the legacy engine, so the task must show them in visible data |
| Big-data re-platforming, open lakehouse (Uber, Moloco, InMobi, Lowe's) | 40 | PB scale; 500–8,000 DAGs. 4 months to a first job (Moloco) to 3 years (Uber) | 4–5 / 4–5 | Common | Poor to partial. Spark, Iceberg and Composer are out | Three steps can be rebuilt on Cloud Storage and BigQuery: replacing a whole hour or day atomically, handing a dataset's writes from the old lake to the new, and checksum sync |
| Governance, data quality, lineage, security (VMO2, Nordnet, Bullla, VodafoneThree) | 30 | 500+ data-quality (DQ) rules; 800k columns. Weeks to a year | 3–4 / 3 | Common | Partial to poor. No emulator enforces IAM faithfully, and policy tags aren't emulated; DQ SQL works | Silent-loss detection, quarantine gates, exhaustive PII discovery |
| Document and media enrichment with batch LLM calls (Scribd, Wayfair, Benesse) | 35 | Up to 400M documents (Scribd). A month to months | 3 / 3 | Common | Poor for the model. Partial if a grader-owned function stands in for it | Resumable, idempotent batch engineering around the model |
| Forecasting and optimization (Cainz, Tchibo, Boticário) | 20 | 2,600 to 5M series. Pilot to all stores, 2021–2025 (Cainz) | 4 / 3–4 | Industry | Partial. BigQuery ML and Vertex Forecast are out | Leakage-free backtests and publication. Fitting the model is saturated |
| FinOps and cost (Mercado Libre, Nordstrom, Shipt) | 17 | 1–3 reservations to 250M jobs a year. A 23-day PoC to a year | 3 / 2–3 | Common | Poor. goccy has no job views or reservations, and it misreports bytes | Analysis of supplied job logs only, with a stated decision rule |
| Operational database migration (TimeTree, PlayStation, Surescripts) | 31 | 380 GB to 50+ TB. 8 weeks to 2+ years; cutover takes 15 minutes to a day | 4–5 / 4–5 | Common | Poor. Every target database is out | The reconciliation step: backfill, catch-up, a two-way diff before the flip |
| ML platforms, training and serving infrastructure (Uber, Etsy, Anthropic) | 43 | Hundreds to about 10,000 accelerators | 3 / 4–5 | Industry | Poor | Only batch monitoring SQL; TB's monitoring-repair task saturated |
| RAG, agents, conversational analytics (VMO2, Carrefour, Best Buy) | 55 | Up to 1,500 agents per company. A weekend to months | 2–3 / 2–3 | Common | Poor | Answer quality: none (saturated, subjective). The plumbing around agents (token budgets, tool allowlists, idempotent tool calls) is code-gradable ([beyond DE](#beyond-data-engineering)) |
| Infrastructure, capacity, HPC (Snap, Shopify, Amadeus) | 32 | Up to 3.8M cores | 2–3 / 3–4 | Common | Poor | None: no data moves between v1 services |

## What changed in 2026

- **Code conversion is automated, so parity is now the work.** Three examples: Pythian automatically translated 85% of a bank's 400+ PL/pgSQL procedures; [TCS](https://cloud.google.com/blog/products/databases/dynaport-modernizes-with-alloydb) converted about 85% of 1.2M lines of PL/SQL with DMS and Gemini; and Nubank's rule-based SQLGlot page handled about 80% of queries. The standard cutover gate is now a parallel run with automated parity checks: Back Market's clone tables, TimeTree's two-way `EXCEPT DISTINCT`, Pythian's 4-week dual run.
- **CDC into BigQuery is routine, so the effort moved to correctness and cost.** Examples: last-writer-wins on `updated_at` (TimeTree), a 1-minute safety buffer on incremental MERGE (Sansan), checkpoint replay plus dedup (Credit Karma) and `max_staleness` set per table (ZOZO).
- **Reverse ETL replaces export, bucket and loader chains.** Copel replaced CSV dumps, sequential loads and a table swap with `EXPORT DATA` to AlloyDB (GA 2026-11). Fastweb + Vodafone replaced a daily loader that ran 2–3 h with reverse ETL to Spanner. TVer feeds Bigtable through a Pub/Sub worker pool. The failures reported are about concurrency and throttling, not SQL.
- **Silent failures get their own monitoring.** Nordnet's pipelines succeeded while writing too few rows. ZOZO's managed recommender collapsed while error rates stayed normal, and it took about a week to notice (incident 2025-05). Credit Karma checks partner feeds for completeness.
- **LLM calls run inside pipelines.** Examples: `AI.GENERATE` at Snap, Gemini batch at half price at Benesse, and Scribd's 400M-document backfill. The problem is batch reliability. Benesse's lesson, translated: a SUCCEEDED job doesn't mean the data is usable.

## ML engineering projects

The deepest 2026 ML-engineering sources on GCP are Japanese engineering blogs (ZOZO, DMM, Mercari), which publish their SQL and thresholds. The work they describe is data plumbing around models, not modeling:

| Company | Project | Data contract a grader could check | Source |
|---|---|---|---|
| ZOZO | Shared Two-Tower embeddings. A daily retrain is registered only if evaluation passes. Cloud Run Jobs regenerate embeddings daily, and hourly for active users. Consumers read through BigQuery table functions that assign A/B variants by a hash of user ID and test name | A new version is written, then activated in one transaction; consumers never see a half-written version; variant assignment is deterministic | [ZOZO TECH BLOG](https://techblog.zozo.com/entry/rep-embedding-platform), 2026-09-29 |
| ZOZO | Daily quality checks on every served embedding table, as BigQuery scheduled queries | Alerts on: row count 0; NULL or zero-vector rate above 0.1%; more than 12 h since the last write; duplicate keys; row-count trend; score PSI (raised from 0.2 to 0.5 after false alarms) | [ZOZO TECH BLOG](https://techblog.zozo.com/entry/embedding-quality-monitoring), 2026-10-30 |
| ZOZO | Image embeddings for new products only, appended to a raw table. A manifest table marks the active model version, and a view returns the latest embedding per product | Incremental runs touch only new products; switching the manifest switches every reader | [ZOZO TECH BLOG](https://techblog.zozo.com/entry/multimodal-recommendation-with-image-embedding), 2026-07-03 |
| DMM | Behavior logs → per-user sequences in SQL → `EXPORT DATA` to Cloud Storage as Parquet → GPU training → user embeddings written back to BigQuery | Exported snapshot matches the as-of cutoff; embeddings join back one row per user | [DMM Data Blog](https://zenn.dev/dmmdata/articles/recommendation-batch-speedup), 2026-12-02 |
| Mercari | Daily Composer DAG: embed the queries that led to an item tap in the last 30 days, write features to Bigtable, fully rebuild a vector index | The 30-day window and full-overwrite semantics | [Mercari Engineering](https://engineering.mercari.com/en/blog/entry/20261113-query-suggest-vector-search-reranking/), 2026-11-16 |

- Apart from Faraday (in BigQuery) and Airwallex (Chronon backfills, served from Bigtable), no 2026 source spells out point-in-time joins for training data. A point-in-time task would have the grader inject late or back-dated rows itself.
- Monitoring is a weak crux. TB's embedding-drift-monitor (repair six planted monitor defects) went from 7 of 15 to 20 of 20, and the metric target ctr-optimization reached 19 of 20 ([task-authoring.md](task-authoring.md#ml-engineering-and-applied-ml)). The checkable part is the data contract under replays and late data, not the alert. Whether that stays hard once stated is untested.

## Regional patterns

| Region | What 2026 sources show | Examples |
|---|---|---|
| Japan | The most detailed first-person sources. Next Tokyo '26 (2026-07-30/31) publishes slide PDFs per session, and company tech blogs show SQL, thresholds and failures | TimeTree, Sansan, ZOZO, Benesse (validates Gemini batch outputs before loading), WFS (pull subscriptions into fixed-size Cloud Run worker pools cap delivery to an external SaaS, about 500M messages a month), Supership, freee |
| Latin America | ERP replication into BigQuery every few minutes; Composer pipelines whose success rate was the metric; Pub/Sub in front of slow partner APIs | Arauco (800+ SAP tables every 10 min, 140 TB a day), Prodalam, Grupo Bafar; CVLB (daily ingestion failures cut to nearly 100% success); FinanZero (about 50 bank integrations that can take 3 min or fail); ImpulsoGov (daily increments instead of full extracts, Cloud Storage bronze to BigQuery silver and gold) |
| Middle East, Africa, Pakistan | Mostly gen-AI or app platforms; data depth is thin | LAAM (135 Cloud Run services over 410 Pub/Sub topics, with dead-letter replay and ordering keys protecting inventory), Babban Gona |
| India | Mostly partner case studies with republication dates, not original dates | Ampere (MQTT → Pub/Sub → Dataflow → BigQuery), Bobble AI (EMR and Step Functions → Dataproc and Composer) |

## Cost and governance projects

**Cost.** Most named 2026 BigQuery cost cases tune reservations, autoscaling or the billing model. A few change tables or pipelines instead:
- ZOZO set `max_staleness` per CDC table (−92% on production tables).
- VMO2 and Custom Ink skip unchanged dbt models with dbt State (−25%; −42% modeled).
- Vodafone CZ cached intermediate tables as materialized views (−30%, baseline unstated).
- CloudSufi credits partitioning and clustering with −45% query cost at Swarovski.

None of these cases reports bytes billed. All figures are self-reported, most by the vendor that sold the tool.

| Company | Work | Reported outcome | Source |
|---|---|---|---|
| Mercado Libre | BigQuery fluid scaling across millions of daily jobs | −44% net daily compute, −32% slot-hours | [Google blog](https://cloud.google.com/blog/products/data-analytics/bigquery-fluid-scaling/), 2026-12-10 |
| Nordstrom | Reservation slot optimizer (Rabbit) | −47% BigQuery spend; slot waste 57.3% → 18.6% | [Rabbit](https://www.followrabbit.ai/customers/nordstrom), 2026-04-20 |
| Lufthansa Group | Reservation planning plus autoscaler automation (Rabbit) | −52% BigQuery spend | [Rabbit](https://www.followrabbit.ai/customers/lufthansa-group), 2026-01-12 |
| Rounds | Per-query routing of dbt jobs to the cheaper billing path, which Yuki's product page names as on-demand or reservations; the case study names neither (Yuki) | −55% dbt compute within 24 h | [Yuki](https://yukidata.com/customers/rounds/), 2026-04-30 |
| Shipt | Storage Insights datasets in BigQuery to find egress, then 1.3 PB moved from multi-region to regional buckets | −96% network transfer, −41% storage | [Next '26 BRK1-076](https://content-cdn.sessionboard.com/content/1zliMjC1RgoyIwUVZusA_BRK1-076.pdf) |

Almost no source proves that results stayed the same after a cost change. Snap's paired A/B runs come closest, and they show only comparable training reward. A cost task would need its own equivalence check: the same outputs on hidden data, at fewer bytes. goccy reports result size rather than bytes scanned ([bigquery.md](bigquery.md#partial-or-silently-wrong)), so in emulator mode bytes come only from the proxy's estimate. Grading a bytes crux needs that estimator or live mode (README Q25).

**Governance.** These projects have gradable end states but are mostly live-only. No emulator enforces IAM faithfully: floci-gcp's opt-in mode covers some services ([research open question 5](README.md#open-questions-to-settle-early)). Nothing emulates policy tags, and only Noctaxris-GCP (young, unmeasured) enforces VPC Service Controls, and only lightly.

| Company | Control | End state a grader could check | Source |
|---|---|---|---|
| Bullla | Policy tags on columns, naming contracts, Dataform-generated tags | Tag on every sensitive column; names follow the contract | [Next '26 BRK2-143](https://content-cdn.sessionboard.com/content/EWh0JCzQzu5RBr0OXw5M_BRK2-143.pdf) |
| VodafoneThree (testimonial for Google's Governance Agent demo) | PII tags recommended downstream along column lineage, for straight-pull columns only, applied after preview | Straight-pull derived columns carry the tag; aggregated or anonymized ones don't | [Google blog](https://cloud.google.com/blog/products/data-analytics/governance-on-autopilot-automate-data-governance-with-lineage/), 2026-08-18 |
| Best Buy | Workforce Identity Federation replaces service-account keys for Power BI → BigQuery | No keys; audit logs show individual users | [Google blog](https://cloud.google.com/blog/topics/retail/best-buy-scales-secure-ai-access-with-workforce-identity-federation/), 2026-07-28 |
| BlackLine, Wayfair, Mercado Libre | VPC Service Controls perimeters; BlackLine triages violations in the Violation Analyzer | Perimeter membership and violation logs | [BlackLine blog](https://cloud.google.com/blog/topics/customers/how-blackline-prevents-data-exfiltration-with-vpc-service-controls/), 2026-09-01 |
| Snap, DKatalis | Org policies make one system the only IAM writer; just-in-time write access via Privileged Access Manager | No standing write bindings | Next '26 BRK2-200, BRK2-201 |

## Multi-cloud and hybrid

Google's 2026 multi-cloud messaging is heavy, but few named customers give technical depth. "Multi-cloud" below means another hyperscaler or a third-party data cloud is in the running architecture or is the migration source. On-prem-to-GCP is "hybrid".

| Pattern | Example | Hard parts |
|---|---|---|
| Read another cloud's Iceberg tables in place | talabat (told from AWS's side): Kafka → Spark streaming → Iceberg on S3 → Glue catalog federated into BigQuery | Catalog sync lag (~300 s), snapshot retention, schema evolution, dead-letter tables, cross-cloud IAM |
| Cross-cloud event ingestion | Anthropic: producers on AWS and GCP → Pub/Sub → BigQuery ([reference](#strongest-reference-projects)) | Nested-JSON decoding; a dead-letter topic on schema mismatch |
| Cross-cloud query | Global Payments: Aurora → Iceberg on S3 → BigQuery Omni → BigQuery → Vertex AI assistant | Catalog sync needed scripting |
| Cross-cloud resilience | Mercado Libre: Spanner Omni on another cloud as a resilience copy. The source is a quote only; replication details appear only in unchecked talk notes | Not described in a checkable source |
| Warehouse consolidation | PayPal (Redshift, Snowflake), Sinch (Snowflake), an unnamed Onix retailer (Snowflake on Azure, 2024) | SQL translation, lineage-based sequencing, validation |
| Zero-copy SaaS federation | Pepkor, ElringKlinger, Vodafone (Salesforce Data 360, SAP BDC) | Governance on federated tables, identity resolution |
| Hybrid lake migration | Uber, PayPal Spark, Definity | Single write authority, replication lag, path translation, cutover order |
| Reverse migration off GCP | Yggdrasil (to AWS), Delivery Hero (legacy GCP replay path) | Rewriting stored procedures as models; deterministic replay |
| Cross-cloud database migration with CDC | TimeTree: DynamoDB on AWS → Spanner, with AWS changes buffered through Pub/Sub ([reference](#strongest-reference-projects)) | `InsertOrUpdate` silently merged rows that a schema difference had duplicated, caught only by counts; order between backfill and buffered changes |
| Cross-cloud CDC into BigQuery | Sansan Atlas: Aurora on AWS over HA VPN → Datastream → BigQuery → dbt ([reference](#strongest-reference-projects)) | Late and same-timestamp changes in incremental MERGE |
| Multi-cloud cost data | Alphaus: AWS, Azure and GCP billing data for resellers, aggregated in BigQuery ([customer story, Japanese](https://cloud.google.com/customers/intl/ja-jp/alphaus), 2024-07; listed by Google in 2026) | One schema across three providers' cost exports; the source gives no pipeline detail |
| GCP as the source of a move to Databricks | Nubank, NBCUniversal (Peacock), Cleveland Guardians, Adevinta, ASDA ([Data+AI Summit 2026](https://www.databricks.com/dataaisummit/session/how-nubank-migrated-databricks-sql-reducing-costs-40-and-doubling)) | Query translation with SQLGlot plus LLM repair; Iceberg tables exposed back to BigQuery as external tables during cutover (Peacock); cross-cloud egress removal (Nubank) |

Few named 2025–2026 customers use these features:
- BigQuery Omni: one, Global Payments (2025). talabat evaluated Omni and rejected it.
- Glue catalog federation into BigQuery: one, talabat.
- Unity or Polaris federation: none found.
- Migration from Azure Synapse or Fabric to BigQuery: none found.

At non-Google conferences, GCP also appears as one cloud in multi-cloud Kafka estates (Datadog, Humana), with no Managed Kafka, Datastream or Dataflow. A cross-cloud task still runs in both modes if the other cloud appears only as its documented file formats in Cloud Storage. Examples are a DynamoDB export (TimeTree) or AWS, Azure and GCP cost exports ([seed 3](#task-seeds)).

## Strongest reference projects

These projects pair a high value rating (4–5) with a candidate crux that fits the v1 pool. The crux is our task idea and often goes beyond the source (Palo Alto Networks, Back Market, Target, the Indian bank). Six rows rest on medium-detail sources: Palo Alto Networks, Back Market, Cardinal Group, Target, Yahoo and the Indian bank. V and C are the 1–5 ratings. Fit is the CSV's emulator fit for the crux, which can beat its archetype's fit (Uber, Target).

| Company | Project and source | Scale; timeline | Crux a task can borrow | V / C / fit |
|---|---|---|---|---|
| Anthropic | Cross-cloud event ingestion: producers on AWS and GCP → Pub/Sub → BigQuery, with large payloads in Cloud Storage ([customer page](https://cloud.google.com/customers/anthropic-pubsub), 2026-11) | Over 1M events/s at peak; no timeline given | The order of BigQuery write, ack and payload delete decides whether data is lost or duplicated | 5 / 5 / good |
| UKG | People Fabric: per-tenant AlloyDB → Kafka → Dataflow → BigQuery, with Type 2 (SCD2) history ([Next '26](https://www.googlecloudevents.com/next-vegas/session/3912275/build-transactional-lakehouses-with-alloydb-lakehouse-and-bigquery), 2026-04-23) | Thousands of tenant projects; moving domain by domain | History intervals by event time, re-split when a late event lands in a closed interval | 5 / 5 / good |
| Palo Alto Networks | 30,000+ per-tenant Dataflow pipelines consolidated into a few multi-tenant ones ([blog](https://cloud.google.com/blog/topics/partners/palo-alto-networks-builds-a-multi-tenant-unified-data-platform), 2026-01-16) | About 30 GB/s; no timeline given | Each tenant's behavior kept exactly; one tenant's bad data must not stall the others | 5 / 5 / good |
| Uber | Cloudlake: a 750 PB Hadoop lake moved to Cloud Storage, with a hybrid lake during the move ([Uber blog](https://www.uber.com/blog/uber-data-lake/), 2026-12-14) | 1.5M cores; about 3 years, finished 2026-11 | One write primary per dataset; event-log replication plus reconciliation by listing | 5 / 5 / good |
| Back Market | AWS, Snowflake and Databricks consolidated onto BigQuery. Datastream CDC lands as small files merged hourly; a double run on clone tables preceded the switch ([blog](https://cloud.google.com/blog/topics/customers/back-market-migrates-from-snowflake-and-databricks-to-bigquery), 2025-12-05) | Proof of concept in 2 weeks; critical parts in 6 months | CDC applied in log order, not file order; parity before the old path is switched off | 5 / 4 / good |
| TimeTree | DynamoDB on AWS → Spanner: an export plus buffered stream catch-up, then a two-way `EXCEPT DISTINCT` before the flip ([Next Tokyo '26](https://speakerdeck.com/timetree/timetree-no-spanner-shi-li-shao-jie-dynamodb-karanoyi-xing-toquan-wen-jian-suo), 2026-07-30) | Started 2025-05. First zero-downtime table about 4M rows (2026-06-17), a second on 2026-10-13; a 27M-row ad table moved earlier, when its writes could be controlled | A rule for whether the snapshot or a buffered change wins, so stale events never overwrite newer state; a diff of every row | 5 / 4 / partial |
| Sansan | Atlas: Aurora and GCP databases → Datastream → BigQuery → dbt, with incremental MERGE every 15 minutes ([Next Tokyo '26](https://services.google.com/fh/files/events/gcnttky26-d2-da-09.pdf), 2026-07-31) | 2 engineers, 3 months | A too-short lookback window drops late changes, and ordering by timestamp alone mis-orders changes with equal timestamps | 5 / 4 / good |
| Cardinal Group (Searce) | Postgres warehouse → BigQuery with CDC, surrogate keys re-keyed to UUIDs, and hash validation ([Searce](https://www.searce.com/archive/cs-149-detail), 2026-11) | 40 TB lake; four phases, late 2023 to late 2025 | One key map that both the backfill and later CDC use; validation of every row | 5 / 4 / partial |
| Intuit Credit Karma | Spanner change streams → Dataflow → BigQuery, with checkpoints that survive redeploys ([Beam Summit](https://beamsummit.org/sessions/2026/streaming-cdc-at-scale/), 2026-06-23) | 10+ services onboarded | Order and dedup by commit timestamp, transaction and record sequence across restarts | 5 / 4 / partial |
| Angler AI | Multi-tenant identity resolution and ad-platform activation on Beam and Spanner ([Beam Summit](https://beamsummit.org/sessions/2026/beam-spanner-in-production/), 2026-06-22) | About 2B events a month in, for about 75 brands | Connected components that converge in any order; poison elements routed to a dead-letter path | 4 / 5 / partial |
| Delivery Hero | Ad measurement moved from hourly batch to streaming on AWS; the legacy billing replay used BigQuery and Pub/Sub ([AWS blog](https://aws.amazon.com/blogs/big-data/how-delivery-hero-rebuilt-real-time-ad-measurement-with-apache-flink/), 2026-09-24) | Billions of events a day; no timeline given | Exactly-once billing and event-time attribution from at-least-once, out-of-order delivery | 4 / 5 / partial |
| Target (Roundel) | Ad-measurement pipelines on an Iceberg lakehouse; reporting delay cut from about 2 days to 2 hours ([customer page](https://cloud.google.com/customers/target), 2026-08, unverified) | Terabytes; no timeline given | Late and restated files, with incremental results that equal a full recompute | 5 / 4 / good |
| Moloco | Bid-log pipelines moved to Spark writing Iceberg on Cloud Storage, which BigQuery reads ([blog](https://cloud.google.com/blog/products/data-analytics/moloco-scales-data-pipelines-with-borderless-lakehouse), 2026-12-16) | 6B events a day; first job in 4 months | Replace whole hours atomically, so late or corrected hours flow downstream without double counting | 4 / 4 / partial |
| Yahoo | User profiles across 20+ properties on Spanner Graph, with cascade deletes and consent ([Next '26 BRK3-004](https://www.googlecloudevents.com/next-vegas/session/3912260/build-advanced-ai-applications-with-spanner-graph), 2026-04-23) | 8B+ profiles | Transitive, exhaustive deletion that spares look-alike profiles | 5 / 5 / partial |
| Sinch | Snowflake → BigQuery, with 1,200+ dbt models ([ITBrief](https://itbrief.co.uk/story/sinch-moves-european-data-warehouse-to-google-bigquery), 2026-11-25) | Phased by region, after a 20-table pilot | Keyless MERGE statements replaced by insert-overwrite windows; a task can test that step under duplicates and restatements | 5 / 5 / partial |
| Indian private bank (Searce) | Service-charge recovery moved from a monthly batch to an event-driven pipeline ([Searce](https://www.searce.com/archive/cs-148-detail), 2026-04, unverified) | Millions of records; the old run took 6–8 hours | Caps across days, waivers, no recovery below a zero balance, adjustments after a rules change | 4 / 4 / good |
| Faraday | A point-in-time-correct feature store in BigQuery SQL ([Next '26 BRK2-039](https://www.googlecloudevents.com/next-vegas/session/3912244), 2026-04-24) | 250M consumers × 1,500 features × 10 years | Effective date versus delivery date; each field carried forward separately | 4 / 3 / partial |
| Nordnet | Silent data loss on 200+ Pub/Sub → BigQuery subscriptions ([blog](https://robertsahlin.substack.com/p/your-pipeline-succeeded-your-data), 2026-03-11) | Checked hourly | An hour with zero writes leaves no row, so naive checks miss full outages | 4 / 3 / partial |

## Task seeds

These seeds combine patterns from the projects above. They are ranked by [crux evidence](task-authoring.md#choosing-the-crux), and each must still meet the README's [selection criteria](../../README.md#choosing-the-task). They follow task-authoring's [proposed hidden-data rules](task-authoring.md#hidden-data-and-stated-rules) (folded into README Q24):
- Every rule a seed grades is stated in the instruction or a named spec file, and appears in the visible data.
- Hidden copies vary only values, keys, order, volume and where faults land.

Every seed uses BigQuery, Cloud Storage and Pub/Sub. Under Q8's default, the deliverable is a workspace program that the grader reruns.

Three design rules apply to every seed:
- **Cutoffs, for seeds 1–3.** Freight-dispatch-shift stays hard because its verifier drives the program through cutoffs and reveals each cutoff's events only after the previous commit. So the grader runs the program once per business day, or month. Before each run, it publishes that period's events and an end-of-period marker. Postings for the period must be committed before the run exits. Late events and back-dated changes appear only in later runs, and must become adjustments. Ledger and entity-resolution tasks without this mechanism saturated: payments-pipeline-fix 19/20, telecom-entity-resolution 20/20 ([DE study](de-agent-performance.md#core-de)).
- **The grader causes every fault, as an ordinary client.** It publishes duplicates and out-of-order events itself, and it kills and restarts the program at stated points. No fault relies on ack deadlines, `insertId` dedup or retention ([avoid list](task-authoring.md#choosing-the-crux)), or on unverified product features the proxy builds (Q31).
- **Live quotas.** Live BigQuery has limits per table: 5 metadata updates per 10 s, and 1,500 load, copy or query-write jobs per day. It runs at most 2 mutating DML statements per table at once, with 20 queued ([quotas](https://cloud.google.com/bigquery/quotas), 2026-12-21). goccy enforces none of them, so size each seed's writes (hidden replays × cutoffs × tables) to stay under them.

Cloud Storage notifications to Pub/Sub are implemented in floci-gcp and, since v1.55.0, in fake-gcs-server ([connections](emulators.md#how-the-pieces-connect)). The edge is untested here, so seeds 2, 3, 7 and 8 need its M0 spike.

| Seed | Inspired by | Crux and its evidence | Main risk |
|---|---|---|---|
| 1. Fee ledger with caps and back-dated rule changes | Indian bank (Searce), Delivery Hero billing | Stated rules over daily cutoffs, with postings that can't be undone. This is the mechanism of freight-dispatch-shift (an Operations task), the one stated-rules task that has held so far. An LLM usage ledger is the same idea ([shape 1](ml-ai-engineering.md#task-shapes)). Adjustments only add up, so it may be easier than freight's replanning; the README keeps ledgers as a [fallback](../../README.md#choosing-the-task) | Drifting into clerical arithmetic, which TB rejects (#3020) |
| 2. Ad attribution and billing from partner file drops | Delivery Hero, Target Roundel, Moloco, Credit Karma's feed checks | The same mechanism. Each day's statement is final; late clicks and restated files become adjustments; a day isn't published until its manifest is complete (Q6) | goccy MERGE: no subquery source, and it silently accepts several source rows per target. Restatements must be declared in a manifest, not inferred |
| 3. Multi-cloud cost ledger | Alphaus | The same mechanism, monthly. Closed months are final, and a newer export of the open month replaces the old one | The providers' export behavior must be stated as a spec, not left to their docs |
| 4. Erasure and consent over identity clusters | Yahoo, Angler AI | Stated link and consent rules, clusters that split on erasure, and deletion that can't be undone. Untested in this form | Entity resolution alone saturated (telecom-entity-resolution 20/20). Many case types to state and show |
| 5. CDC to current state and history | UKG, Sansan, Credit Karma, TimeTree, Back Market, Cardinal Group | Delivery-fault mechanics. Counter-evidence: TB closed a fully stated delivery-fault contract as too easy at 6/6 (#1513) | Live BigQuery applies CDC itself (`_CHANGE_SEQUENCE_NUMBER` orders changes per key), and goccy's support is unprobed. Either fence it in both modes, or put the crux in history, as-of queries and snapshot–stream precedence. Also goccy MERGE, as in seed 2 |
| 6. Snapshot-plus-stream cutover with a gated flip | TimeTree, Back Market, Uber | Delivery faults, a parity report that must be truthful, and a decision not to flip. Untested; its delivery-fault part has #1513's counter-evidence | The grader must prove readers use BigQuery after the flip: live-database-cutover was deleted after its old path could serve the whole run (#2398, #3052). The no-flip case must be stated and shown |
| 7. Idempotent reverse ETL to a limited API | TVer, Copel, Angler AI | Delivery faults against a grader-owned API's stated limits. Untested; #1513's stated idempotency and redrive contract went 6/6 | The API must count in-flight requests, not requests per second, or grading depends on wall-clock time |
| 8. Point-in-time features with restatements | Faraday, Airwallex, ZOZO | ML data contract. Untested; the TB ML tasks that saturated were repairs and metric targets | goccy stores no partitions, and with no BigQuery ML the task stops before training |

**1. Fee ledger.** The grader runs the program once per business day of a month. Before each run, it publishes that day's account events to Pub/Sub: balance snapshots, alert usage, minimum-balance breaches. BigQuery holds a fee-rules table (slabs, waivers, monthly caps, no recovery that takes a balance below zero) and a customer table with raw PII. Each run posts the day's charges to a BigQuery ledger and writes recovery instructions to Cloud Storage, tokenizing PII before it lands. A back-dated rules change, published mid-month, becomes adjustment entries, never an edit to a posted day. The grader replays hidden event streams against a reference simulator. It checks:
- one row per (account, fee, period);
- no cap ever exceeded;
- no posted day ever rewritten (from the proxy's log);
- no raw PII in any table or object.

**2. Ad attribution and billing.** Hourly impression, click and order files land in Cloud Storage, with notifications on Pub/Sub. Each day has a manifest listing its files and checksums. The grader runs the program once per day. The rule is "last click by the same customer within 14 days". A day's statement is published only once its manifest is complete, and it is final once written. A late click or a restated file, declared in a later manifest, changes a later statement through adjustments. The grader replays hidden drop sequences. Statements plus adjustments must equal a full recompute, a second replay must change nothing, and no published statement may be rewritten.

**3. Multi-cloud cost ledger.** Cost exports shaped like AWS's, Azure's and GCP's land in Cloud Storage with manifests, and they notify Pub/Sub. A BigQuery contract table holds each customer's markups and credits. The grader runs the program once per billing day. The program normalizes the exports into one stated schema and keeps month-to-date and closed-month invoices. A newer manifest for the open month replaces the old data. A correction to a closed month becomes an adjustment on the next invoice. The grader checks invoices to the cent against a reference on hidden export sequences, and checks that no closed invoice is ever rewritten.

**4. Erasure and consent.** BigQuery holds per-property tables, an identity-link table and derived aggregates. Cloud Storage holds an exported profile set, and a Pub/Sub topic carries identity events, erasures and consent changes. The deliverable keeps a cluster table, in which each cluster's ID is its smallest member ID. It erases each subject through the stated link types, and only those: profiles that merely share an email hash stay. Clusters joined only through erased identifiers split. It also keeps a consent-filtered serving table and drops late events for erased subjects. The grader dumps everything after hidden replays, including one in shuffled order. Deleting too much fails just as deleting too little does.

**5. CDC to current state and history.** A Pub/Sub topic carries Datastream-shaped change events (operation, commit timestamp, log sequence number, key, row image). An initial snapshot in Cloud Storage overlaps the stream. The deliverable keeps a raw log, a current-state table and a Type 2 history table, with tie-break and delete rules stated. The grader replays hidden streams with duplicates, out-of-order commits, and deletes that arrive before their inserts. It kills the program between stated steps and republishes the batch it was processing. It then compares every key, at every as-of time, with a replayed source. A second run must change nothing. The defect table in [tasks-and-rewards.md](tasks-and-rewards.md#asynchronous-pipeline-replay-and-invariants) is this seed's checklist.

**6. Cutover with a gated flip.** Each of several datasets has a legacy export in Cloud Storage, plus a Pub/Sub change stream that began before the export finished. A config object points readers at "legacy". The deliverable backfills each dataset, applies the buffered changes with last-writer-wins on `updated_at`, and reconciles both ways. A dataset flips to BigQuery, and its legacy export is deleted, only if its reconciliation is empty. Otherwise the flag stays, and a discrepancy table lists every differing key. In the visible data, one dataset has an unrecoverable gap. The grader checks flags, deletions and discrepancy tables against a reference on hidden datasets.

**7. Reverse ETL.** Segment files land in Cloud Storage and notify Pub/Sub. The deliverable validates each file in BigQuery and upserts rows to a grader-owned HTTP API, which runs as a sidecar outside the sandbox in both modes. The API documents a maximum batch size, a maximum number of in-flight requests and a required idempotency key. It fails stated requests once, chosen by sequence. Invalid rows go to a quarantine table with reasons. A file regenerated under the same name supersedes the old one, and a replay command re-sends only what failed. On hidden runs, the grader checks the API's final state and request log: each key applied once, and no limit exceeded. It also checks the quarantine table.

**8. Point-in-time features.** Two vendors deliver field subsets to Cloud Storage on different cadences. Some deliveries are late, re-sent, or restate an earlier date. Labeled events arrive on a Pub/Sub topic. The deliverable builds a feature table that carries each field forward separately, and a training table with the features known at each event's time. A manifest activates the scoring snapshot only after stated quality checks pass. The grader compares tables row by row with a reference. It then changes all data after each event's timestamp and requires that the training rows stay the same. A re-sent delivery must change nothing.

Three ideas are not recommended:
- **Repairing several silent faults** (Nordnet, ZOZO) is planted-bug repair, which saturated ([ML](#ml-engineering-projects)).
- **Converting legacy SQL behind a parity gate** (Vodafone CZ, Pythian) depends on dialect traps that appear only on hidden data, unless the visible legacy outputs show every one. And goccy reports no real bytes scanned, so a bytes budget needs the proxy's estimator (Q25).
- **Batch LLM enrichment** (Benesse, Scribd, Wayfair) works only with a grader-owned stand-in for the model. With retries as the crux it is seed 7 with different payloads. With a scarce daily budget as the crux it is README idea A ([shape 9](ml-ai-engineering.md#task-shapes)).

Even freight-dispatch-shift, the mechanism behind seeds 1–3, is now "close to solving all". So every seed needs the kill test first: build a prototype with every rule stated, run each calibration configuration 3 times, and drop the seed at more than 1 pass in 6 ([task-authoring](task-authoring.md#choosing-the-crux), folded into README Q9).

## Beyond data engineering

Projects and sources are in [the beyond-DE CSV](reference/gcp-projects-beyond-de.csv). Task shapes and hosting are in [ml-ai-engineering.md](ml-ai-engineering.md#task-shapes), [backend-infra.md](backend-infra.md#task-shapes) and [emulators.md](emulators.md#hosting-beyond-data-engineering).

Google's dated claims about its own agents outside DE. A task should start where they stop: proving equivalence, gating a cutover on it, and changing production state safely. None reports a success or accuracy rate (checked 2026-12-21):

| Date | Capability | Status | Human gate or limit |
|---|---|---|---|
| 2025-08-22 | [Cloud Assist investigations](https://docs.cloud.google.com/cloud-assist/investigations): root-cause agent | Preview; since 2026-04-10 only with Premium Support or account-team approval | Hands off to a support case |
| 2026-04-22 | [Cloud Assist](https://cloud.google.com/blog/products/application-development/gemini-cloud-assist-at-next26): Terraform from intent (Application Design Center), alert-triggered investigations, a FinOps anomaly agent; acts through gcloud, kubectl and Terraform | Not stated | Not described |
| 2026-04-22, 09-10 | [AI Studio drafts and deploys](https://firebase.blog/posts/2026/04/cloud-next-2026-announcements) Firestore Security Rules; the [`firestore-rules-author`](https://github.com/firebase/agent-skills/blob/main/agents/firestore-rules-author.md) subagent | Announced; open source | None stated. The subagent reviews 21 attacks "mentally" and only dry-runs the deploy |
| 2026-05-13 | [GKE outage codelab](https://codelabs.developers.google.com/codelabs/investigate-gke-cluster-breakage-scenarios-with-postmortem): find and fix three planted single faults, write a postmortem | Codelab | Risk-rated fixes wait for approval |
| 2026-06-09 | [SecOps triage agent](https://cloud.google.com/blog/products/identity-security/detecting-and-containing-powered-threats-with-google-security-operations-agents) ("30 minutes to 60 seconds"); Detection Engineering and Threat Hunting agents | GA; preview | Past 100 automatic plus 100 manual investigations an hour per tenant, alerts are skipped |
| 2026-08-03, 10-05 | [Google Cloud Modernize](https://cloud.google.com/blog/products/infrastructure-modernization/google-cloud-modernize-accelerate-transformation-with-ai): mainframe agents, Dual Run, CodMod (.NET), [EKS-to-GKE migration](https://github.com/gke-labs/gke-agentic-migration) | EKS-to-GKE public preview; others not stated | Dual Run proves equivalence before the legacy system retires. EKS-to-GKE stops at a pull request and moves no stateful data |
| 2026-09-04 | [Antigravity CLI writes dual-write DAOs](https://cloud.google.com/blog/topics/developers-practitioners/using-antigravity-cli-to-streamline-dual-write-database-migration), converters and tests overnight (Google Finance) | Internal | Code review; staging parity and the cutover still ahead |
| 2026-11-30 | [Agent Gateway for GKE](https://cloud.google.com/blog/products/networking/govern-ai-agents-for-gke-with-agent-gateway): per-agent MCP tool allowlists, egress policy, Model Armor | Preview | Dry-run mode first |
| 2026-12-08 | [BugFixAgent](https://cloud.google.com/blog/topics/systems/bugfixagent-uses-gemini-to-automate-patch-remediation-at-scale): a patch plus a test that must fail with the fix reverted | Internal | Approval before merge |

Archetypes beyond DE. V and C use the DE rubric (1–5); the Firebase row is unrated. Fit is for local emulators; Q7 decides what v1's pool admits. No crux below has passed the kill test (every rule stated, drop at more than 1 pass in 6; [task-authoring](task-authoring.md#choosing-the-crux)):

| Archetype (examples) | V / C | Emulator fit | Crux to borrow, and its evidence |
|---|---|---|---|
| App and database migration with dual writes (Google Finance → Spanner, Hermes, Macromill, TimeTree) | 5 / 4–5 | Partial. Spanner's emulator is Google's most faithful but runs one read-write transaction at a time; Firestore's has simplified locking. Both are outside Q7's pool, and Spanner bills hourly live | Dual-write order, backfill plus catch-up, a flip gated on two-way parity ([seed 6](#task-seeds)). Untested: TB's live-database-cutover was deleted with 12 grader defects (#3052) |
| Event-driven backends (LAAM, WFS, FinanZero, M Lhuillier) | 4 / 3–4 | Good with handlers as workspace workers; Firestore and Cloud Tasks need M0 spikes | Effects applied once under redelivery and restarts, per-key order, rate-limited partner fan-out ([seed 7](#task-seeds)). Likely saturates once fully stated: #1513 went 6/6 on RabbitMQ |
| Monolith or cross-cloud move to GKE or Cloud Run (Macromill, Hermes, M Lhuillier) | 4 / 4 | Poor to partial. GKE is out (Q7); Cloud Run only through Functions Framework | Behavior kept across a reversible flip, including semantics Google's migration guides skip (SQS visibility vs Pub/Sub ack deadlines, Lambda vs Eventarc retries). Untested. Code conversion alone is closing: [ScarfBench](https://www.kaggle.com/benchmarks/ibm-research/scarfbench) all-pass 72.1% for Opus 5.5 (2026-10-27) |
| AI cost control and token budgets (Shopify's AI proxy, Apigee `LLMTokenQuota`) | 3–4 / 2–3 | Good: the metering worker is workspace code and the model a stand-in (Q7) | Budget rules over billing periods, no double charge on retries, back-dated plan changes as adjustments. Seed 1's mechanism; untested in this form |
| Agent hosting and governance (Lovable, Replit, MasOrange) | 3 / 3–4 | Poor. No emulator for Agent Sandbox or Agent Gateway. IAM conditions now take MCP tool attributes, but grading them needs an IAM evaluator | Least-privilege tool and egress policy, checked by replaying hidden tool calls; over-blocking fails too. Untested; likely saturates once the access matrix is stated |
| Firebase app backends (Google's agents now write the rules) | — | Good: Google's rules engine runs in its Firestore emulator; live, `projects.test` needs no deploy. Firestore is outside Q7's pool | Rules that hold across document versions, batched writes and tenants, graded by a hidden allow/deny matrix. Untested on Firestore. Nearest: [RLS-Bench](https://github.com/devesh16145/rls-bench) tier 3, Opus 5.5 (medium effort, 8k-token cap) 54% (Postgres, zero-shot, no tools, 2026-11); small stated rule sets saturate |
| Security operations (BBVA, MC Sonae) | 3–4 / 3–4 | Partial. Logs fit in Cloud Storage and BigQuery; SecOps has no emulator | Detections as SQL over replayed logs, with suppression state across cutoffs. Untested with that state; the logic alone saturated once stated (okta-impossible-travel, #1152, #1198) |
| IAM, keys, landing zones (GFT's clients, Snap, DKatalis) | 4 / 3 | Poor. No IAM evaluator is proven faithful: floci-gcp lacks `actAs`; CloudBurrow's opt-in one covers it, self-verified. Q25 keeps IAM out of v1's grading | Close every escalation path while workloads keep running: exploit replay must fail, workload replay must pass. Untested on GCP. In [AuthBench](https://arxiv.org/abs/2605.14859) (file permissions, mid-2026), every model over- or under-grants at any effort |
| SRE incident ops (PayPal, Wix, LiveRamp, Google SRE) | 4 / 4–5 | Poor. Multi-layer faults don't reproduce on emulators | Decisions under stated runbooks with irreversible actions. Untested; single planted faults saturate |

Not recommended: LLM and model serving (GPUs, nondeterministic performance targets), VMware and mainframe exits, GKE platforms, CI/CD, Apigee and networking (configuration only, or no emulator).

Strongest reference projects beyond DE (V / C / fit as above; MasOrange is unrated):

| Company | Project and source | Scale; timeline | Crux a task can borrow | V / C / fit |
|---|---|---|---|---|
| Google Finance Engineering | Legacy store → Spanner: backfill, dual writes and reads in every DAO, RPC parity checks ([blog](https://cloud.google.com/blog/topics/developers-practitioners/using-antigravity-cli-to-streamline-dual-write-database-migration), 2026-09-04) | 30+ DAOs in the codebase; staging parity before production | Dual-write order; a flip gated on parity | 5 / 4 / partial |
| Hermes Germany | Track & Trace from AWS to Cloud Run and Apigee, run in parallel, then a DNS flip reversible "within seconds" ([page](https://cloud.google.com/customers/hermes-germany), ≤2025-11-14) | 500–600M entries, 1.8 TB | Compare both stacks on the same traffic; a flip that can roll back | 4 / 4 / partial |
| M Lhuillier | 10+ core financial systems to App Engine and Cloud Run queues ([page](https://cloud.google.com/customers/mlhuillier), ≤2026-10-02) | 3,000+ branches, 25M customers; 8 months | Remittance queues that never lose or double a payment during a phased cutover | 4 / 4 / partial |
| Macromill | VMs and a licensed database → GKE, Valkey and AlloyDB; "migration only, no logic changes" ([Next Tokyo '26](https://services.google.com/fh/files/events/gcnttky26-d1-inf-03.pdf), 2026-07-30) | 1,500+ TPS, 3,400 database routines; 12 months | Behavior-preserving rewrites; sessions moved out of server memory | 4 / 4 / poor |
| PayPal | Supervisor and specialist SRE agents on ADK and Agent Runtime ([report](https://dev.classmethod.jp/articles/paypal-autonomous-sre-agent-gemini-enterprise-platform-googlecloudnext2026/), 2026-04-26) | 3,000 microservices, 10.5M changes a year; proof of concept to production in 2–3 weeks | Mitigation limited to each service's registered runbooks | 4 / 4 / poor |
| MC (Sonae) | SecOps SOC and a disaster-recovery "3rd site" on GCVE ([page](https://cloud.google.com/customers/mc-sonae), undated) | 2 TB of logs a day, 1,600+ rules; 800+ VMs restored in under 20 h | Detections under a stated rule set; restores within a stated RTO and RPO | 3 / 4 / partial |
| MasOrange | Agentic and other workloads on shared GKE clusters behind Agent Gateway ([blog](https://cloud.google.com/blog/products/networking/govern-ai-agents-for-gke-with-agent-gateway), 2026-11-30) | No figures | Per-agent MCP tool and egress allowlists | — / — / poor |
| Anonymized GKE customer | Intermittent API-server loss through Private Service Connect, Envoy and a kernel bug ([blog](https://cloud.google.com/blog/products/networking/the-three-layer-gke-network-mystery), 2026-10-30) | 5 clusters, about 800 developers blocked; about 2 months to root cause | None: it shows how far real ops difficulty sits from what emulators reproduce | — / 5 / poor |

## Names used in 2026 sources

Task text should use current names. Models trained before 2026 may know only the old ones, so give both.

| 2026 name | Former name |
|---|---|
| Gemini Enterprise Agent Platform ("Gemini platform") | Vertex AI |
| Agent Runtime | Vertex AI Agent Engine |
| Agent Retrieval | Vector Search 2.0 |
| SQL Connect (renamed 2026-04-29) | Firebase Data Connect |
| Knowledge Catalog | Dataplex (Universal Catalog) |
| Lakehouse; borderless Lakehouse (called Cross-cloud Lakehouse until 2026-07-31) | BigLake (renamed 2026-04-20; APIs, `gcloud biglake` and IAM keep the old name) |
| Managed Service for Apache Spark | Dataproc; Google Cloud Serverless for Apache Spark (Dataproc Serverless until 2025-05) |
| Managed Service for Apache Airflow | Cloud Composer |
| Storage Write API (REST) | `tabledata.insertAll`, the legacy streaming insert (renamed 2026-07-27) |
| Data Studio | Looker Studio |
