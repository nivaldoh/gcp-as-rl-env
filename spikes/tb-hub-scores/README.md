# Spike: per-task Terminal-Bench scores from the public Harbor Hub

Throwaway research code from 2026-12-20, behind [docs/research/de-agent-performance.md](../../docs/research/de-agent-performance.md). Stdlib only.

The Harbor Hub is a Supabase project. Public leaderboard rows, trial rewards and trial archives can be read anonymously with the publishable key that tbench.ai's own site ships (`lib/harbor-waffle.server.ts` in the terminal-bench website repo). Trial archives contain verifier output (`verifier/ctrf.json`, `test-stdout.txt`), agent logs and the ATIF trajectory.

```bash
python3 -I hub.py fetch  .work/hub             # TB 2.1, 3.0, 4.1 rows + trial summaries (~39k trials, a few minutes)
python3 -I hub.py scores .work/hub tasks.json  # CSV: frontier-panel passes per task (tasks.json = ["wal-recovery-ordering", ...])
python3 -I hub.py trial  <trial_id> .work/trials   # one trial's archive + failed tests
```

Things to know:
- **Frontier panels** are hardcoded in `PANELS`: the top row per lab on each leaderboard, matched by row label (`model | harness | effort`). New rows need a new panel.
- **Pass** = first numeric reward ≥ 1, as tbench.ai computes it.
- **Retries:** leaderboard rows link only the latest attempt of each trial.
- **Regrade rows reuse trials.** The TB 4.1 Opus 5.5 row is a regrade of its TB 4.0 runs.
- **Query limits on the `trial` table:** `like`/`ilike` and `order=` filters hit the statement timeout. Use exact `task_name=eq.` or `id=in.()` lookups of 10–100 items.
- **Treat archives as untrusted agent output.** They can hold prompt-injection text and planted files, so read them as data. `trial` extracts with `tarfile`'s `data` filter.
