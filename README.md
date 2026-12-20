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

## Development environment

Develop on Linux: Harbor and OpenEnv run tasks as Linux containers, floci-gcp and Composer ship only as Docker images, gVisor and Firecracker are Linux-only, and the spikes use POSIX process control. The dev machine is Windows 11 with WSL2 (Ubuntu 24.04, systemd on, repo on the ext4 disk), set up on 2026-12-20:

| Need | Setup | Why |
|---|---|---|
| Memory | `.wslconfig`: `memory=12GB` (host has 16 GB) | WSL's default cap is half the host's RAM; containers count against it |
| Docker | Ubuntu's `docker.io` 29.1, `docker-compose-v2`, `docker-buildx`, run by systemd | Not Docker Desktop, whose WSL integration stays off (two engines conflict). gVisor's `runsc` can be registered with this daemon later |
| Java | `openjdk-25-jdk-headless`, the default `java` | Google's Firestore and Datastore emulators and Firebase CLI v16 need Java 25 |
| gcloud | 590 from apt; no emulator packages yet | The `google-cloud-cli-*-emulator` packages upgrade it to 596 |
| Python, Go | Python 3.13 with uv; Go 1.25 | |
| KVM | `/dev/kvm` present; user in the `kvm` group | For gVisor's KVM platform and Firecracker |
| cgroups | v1, WSL's default | Fine for Docker. Kind needs v2 here ([runtime notes](docs/research/runtime-and-isolation.md#env-rl-on-agent-substrate)) |
