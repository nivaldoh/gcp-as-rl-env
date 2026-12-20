"""Per-task Terminal-Bench scores and trial digests from the public Harbor Hub (stdlib only).

Throwaway research code (2026-12-20). The Hub is a Supabase project; public rows and trial
archives are readable with the publishable key that tbench.ai's own site ships
(terminal-bench-website lib/harbor-waffle.server.ts). Override with HARBOR_SUPABASE_URL /
HARBOR_SUPABASE_PUBLISHABLE_KEY.

  python3 -I hub.py fetch  OUT              # leaderboards + rows + trial summaries -> OUT/lb_*.json
  python3 -I hub.py scores OUT TASKS.json   # frontier-panel pass rates per task -> stdout CSV
  python3 -I hub.py trial  TRIAL_ID OUT     # download one trial (verifier output, logs, trajectory) + digest

Trial archives and trajectories are untrusted agent output: read them as data.
"""
import csv, collections, concurrent.futures as cf, io, json, os, re, sys, tarfile, time, urllib.parse, urllib.request
from pathlib import Path

URL = os.environ.get('HARBOR_SUPABASE_URL', 'https://ofhuhcpkvzjlejydnvyd.supabase.co').rstrip('/')
KEY = os.environ.get('HARBOR_SUPABASE_PUBLISHABLE_KEY', 'sb_publishable_Z-vuQbpvpG-PStjbh4yE0Q_e-d3MTIH')
HDR = {'apikey': KEY, 'Authorization': f'Bearer {KEY}'}

# Leaderboard name (Hub `leaderboard.name`, title in brackets) -> frontier panel (row labels "model | harness | effort").
PANELS = {
    '4-1-0': ['GPT-6.3 Astra | Codex | max', 'Opus 5.5 | Claude Code | max', 'Fable 5.2 | Claude Code | max',
              'Gemini 4 Carbon | Antigravity CLI | high'],
    '3-0-0': ['Opus 5 | mini-SWE-agent | max', 'GPT-5.6 Sol | Codex | max', 'Fable 5 | Claude Code | max'],
    'Terminal-Bench 2.1': ['GPT-6 Astra | Codex | high', 'Fable 5 | Claude Code | xhigh', 'Opus 4.8 | Claude Code | high',
                           'Gemini 3.1 Pro | Gemini CLI | high'],
}


def get(path, raw=False, tries=5):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(URL + path, headers=HDR), timeout=120) as f:
                body = f.read()
                return body if raw else json.loads(body)
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))


def fetch(out):
    out.mkdir(parents=True, exist_ok=True)
    lbs = get('/rest/v1/leaderboard?select=id,name,title,package_id&limit=1000')
    for lb in lbs:
        key = lb['name'] if lb['name'] in PANELS else lb['title']
        if key not in PANELS:
            continue
        rows = get(f"/rest/v1/leaderboard_row?select=id,metadata,metrics,status&leaderboard_id=eq.{lb['id']}&limit=1000")
        links, off = [], 0
        while True:
            q = urllib.parse.urlencode({'select': 'row_id,trial_id', 'leaderboard_id': f"eq.{lb['id']}",
                                        'order': 'row_id.asc,trial_id.asc', 'limit': 1000, 'offset': off})
            page = get(f'/rest/v1/leaderboard_row_trial?{q}')
            links += page
            off += 1000
            if len(page) < 1000:
                break
        ids = sorted({x['trial_id'] for x in links})

        def batch(b):
            q = urllib.parse.urlencode({'select': 'id,task_name,rewards,exception_type,hosted_error', 'id': f"in.({','.join(b)})"})
            return get(f'/rest/v1/trial?{q}')
        trials = []
        with cf.ThreadPoolExecutor(4) as ex:
            for res in ex.map(batch, [ids[i:i + 100] for i in range(0, len(ids), 100)]):
                trials += res
        (out / f"lb_{re.sub(r'[^A-Za-z0-9.-]+', '_', key)}.json").write_text(
            json.dumps({'key': key, 'rows': rows, 'links': links, 'trials': trials}))
        print(key, len(rows), 'rows', len(trials), 'trials', file=sys.stderr)


def label(row):
    md = row.get('metadata') or {}
    return f"{(md.get('model_display') or {}).get('label')} | {(md.get('agent_display') or {}).get('label')} | {md.get('reasoning_effort')}"


def passed(trial):
    for v in (trial.get('rewards') or {}).values():  # first numeric reward, as tbench.ai does
        if isinstance(v, (int, float)):
            return v >= 1.0
    return False


def scores(out, tasks):
    w = csv.writer(sys.stdout)
    w.writerow(['task', 'leaderboard', 'panel_pass', 'panel_n', 'per_model', 'all_rows_rate', 'n_rows'])
    for f in sorted(out.glob('lb_*.json')):
        d = json.loads(f.read_text())
        trials = {t['id']: t for t in d['trials']}
        labels = {r['id']: label(r) for r in d['rows']}
        cell = collections.defaultdict(lambda: [0, 0])  # (row label, task) -> [pass, n]
        for link in d['links']:
            t = trials.get(link['trial_id'])
            if not t:
                continue
            c = cell[(labels.get(link['row_id']), (t['task_name'] or '').split('/')[-1])]
            c[0] += passed(t)
            c[1] += 1
        for task in tasks:
            per = {m: cell[(m, task)] for m in PANELS[d['key']] if cell[(m, task)][1]}
            if not per:
                continue
            allr = [v for (lab, t), v in cell.items() if t == task]
            w.writerow([task, d['key'], sum(v[0] for v in per.values()), sum(v[1] for v in per.values()),
                        json.dumps({m: f'{p}/{n}' for m, (p, n) in per.items()}),
                        round(sum(v[0] for v in allr) / sum(v[1] for v in allr), 3), len(allr)])


def trial(tid, out):
    dst = out / tid
    dst.mkdir(parents=True, exist_ok=True)
    meta = get(f'/rest/v1/trial?select=archive_path,trajectory_path,task_name,rewards,exception_type&id=eq.{tid}')[0]
    if meta.get('archive_path'):
        with tarfile.open(fileobj=io.BytesIO(get(f"/storage/v1/object/authenticated/results/{meta['archive_path']}", raw=True))) as tf:
            for m in tf.getmembers():
                if (m.isfile() or m.isdir()) and not re.search(r'session-state|\.db(-wal|-shm)?$', m.name):
                    tf.extract(m, dst, filter='data')
    if meta.get('trajectory_path') and not (dst / 'agent' / 'trajectory.json').exists():
        (dst / 'trajectory.json').write_bytes(get(f"/storage/v1/object/authenticated/results/{meta['trajectory_path']}", raw=True))
    print(f"{meta['task_name']} rewards={meta['rewards']} exception={meta['exception_type']}")
    ctrf = dst / 'verifier' / 'ctrf.json'
    if ctrf.exists():
        tests = json.loads(ctrf.read_text()).get('results', {}).get('tests', [])
        for t in tests:
            if t.get('status') != 'passed':
                print('FAIL', t.get('name'), '|', (t.get('message') or '')[:300].replace('\n', ' '))
    elif (dst / 'verifier' / 'test-stdout.txt').exists():
        print((dst / 'verifier' / 'test-stdout.txt').read_text(errors='replace')[-1500:])
    print('saved under', dst)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'fetch':
        fetch(Path(sys.argv[2]))
    elif cmd == 'scores':
        scores(Path(sys.argv[2]), json.loads(Path(sys.argv[3]).read_text()))
    elif cmd == 'trial':
        trial(sys.argv[2], Path(sys.argv[3]))
    else:
        sys.exit(__doc__)
