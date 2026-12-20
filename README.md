# gcp-as-rl-env

Research notes and a plan for an RL environment in which LLM agents operate a simulated Google Cloud Platform, built on local emulators.

- [docs/plan.md](docs/plan.md): goal, build-vs-reuse, components, milestones, risks.
- [docs/research/README.md](docs/research/README.md): research verdict, recommended stack and an index of the notes.

```
docs/plan.md               project plan
docs/research/             investigation notes
docs/research/reference/   upstream schema snapshots (BigQuery MCP tools); data-engineering benchmark catalog (CSV)
spikes/bigquery-emulator/  probe and reset benchmark behind the goccy emulator results
spikes/tb-hub-scores/      per-task Terminal-Bench scores and trial digests from the public Harbor Hub
```
