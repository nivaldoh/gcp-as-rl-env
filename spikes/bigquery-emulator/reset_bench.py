"""Reset / isolation benchmark for goccy/bigquery-emulator as an RL-episode backend.

Strategies measured:
  (a) restart process with YAML (here: JSON-in-YAML) seed
  (b) drop + recreate dataset through the REST API in a long-lived process
  (c) snapshot/restore of the --database SQLite file between runs
  (d) 4 simultaneous instances on different ports (startup, RSS, isolation)
  (e) long-lived process degradation: SELECT 1 loop and CREATE/DROP loop (memory, latency, crash)

Run: BQ_EMU_BIN=/path/to/bigquery-emulator python -I reset_bench.py [--quick]
Writes $BQ_EMU_WORK/reset_results.json (default ./.work/). Uses ports 19150-19199; kills every process it starts.
"""
import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.environ.get("BQ_EMU_BIN", os.path.join(HERE, "bin", "bigquery-emulator"))
WORK_ROOT = os.environ.get("BQ_EMU_WORK", os.path.join(HERE, ".work"))
WORK = os.path.join(WORK_ROOT, "reset")
OUT = os.path.join(WORK_ROOT, "reset_results.json")
PROJECT = "test"
STARTED = []  # every Popen we create, for guaranteed cleanup


# ------------------------------------------------------------------ process helpers
def rss_mb(pid):
    try:
        with open(f"/proc/{pid}/status") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return round(int(line.split()[1]) / 1024, 1)
    except FileNotFoundError:
        return None


def start(port, yaml_path=None, database=None, log_name=None, timeout=120):
    env = dict(os.environ, TZ="UTC", STORAGE_EMULATOR_HOST="http://127.0.0.1:1")
    args = [BIN, "--host=127.0.0.1", f"--port={port}", f"--grpc-port={port + 1000}",
            f"--project={PROJECT}", "--log-level=error"]
    if yaml_path:
        args.append(f"--data-from-yaml={yaml_path}")
    if database:
        args.append(f"--database={database}")
    log = open(f"{WORK}/{log_name or f'emu_{port}'}.log", "ab")
    t0 = time.monotonic()
    p = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         env=env, start_new_session=True, cwd=WORK)
    STARTED.append(p)
    url = f"http://127.0.0.1:{port}/bigquery/v2/projects/{PROJECT}/datasets"
    while time.monotonic() - t0 < timeout:
        if p.poll() is not None:
            raise RuntimeError(f"emulator on {port} exited with {p.returncode}")
        try:
            urllib.request.urlopen(url, timeout=1).read()
            return p, time.monotonic() - t0
        except urllib.error.HTTPError:
            return p, time.monotonic() - t0
        except Exception:
            time.sleep(0.005)
    p.kill()
    raise RuntimeError("not ready")


def stop(p, timeout=15):
    t0 = time.monotonic()
    if p.poll() is None:
        p.send_signal(signal.SIGTERM)
        try:
            p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
    return time.monotonic() - t0


def call(port, method, path, body=None, timeout=60):
    req = urllib.request.Request(f"http://127.0.0.1:{port}/bigquery/v2/projects/{PROJECT}{path}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw.strip() and raw.strip() != b"null" else None)
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw[:300]


def sql(port, query, timeout=60):
    t0 = time.monotonic()
    code, body = call(port, "POST", "/queries", {"query": query, "useLegacySql": False, "timeoutMs": 60000}, timeout=timeout)
    return code, body, time.monotonic() - t0


def scalar(port, query):
    code, body, _ = sql(port, query)
    if code != 200:
        raise RuntimeError(f"{code} {str(body)[:300]}")
    return body["rows"][0]["f"][0]["v"]


# ------------------------------------------------------------------ seed generation
CUSTOMER_COLS = [
    {"name": "customer_id", "type": "INTEGER", "mode": "REQUIRED"},
    {"name": "name", "type": "STRING"}, {"name": "country", "type": "STRING"},
    {"name": "signup_date", "type": "DATE"}, {"name": "vip", "type": "BOOLEAN"},
    {"name": "score", "type": "FLOAT"},
]
ORDER_COLS = [
    {"name": "order_id", "type": "INTEGER", "mode": "REQUIRED"},
    {"name": "customer_id", "type": "INTEGER"}, {"name": "amount", "type": "NUMERIC"},
    {"name": "status", "type": "STRING"}, {"name": "created_at", "type": "TIMESTAMP"},
    {"name": "tags", "type": "STRING", "mode": "REPEATED"},
    {"name": "attrs", "type": "JSON"},
]
# YAML seeds with REPEATED RECORD fail nondeterministically at startup ("failed to convert struct from string",
# array elements merged into one struct with duplicate keys) and flow-style RECORDs get random field order,
# so the main seeds use REPEATED STRING; the STRUCT variant is only used by the reliability test below.
ITEMS_COL = {"name": "items", "type": "RECORD", "mode": "REPEATED",
             "fields": [{"name": "sku", "type": "STRING"}, {"name": "qty", "type": "INTEGER"}]}
COUNTRIES = ["US", "BR", "DE", "JP", "IN", "FR"]
STATUSES = ["paid", "refunded", "pending"]


def gen_rows(n_customers, n_orders):
    cust = [{"customer_id": i, "name": f"c{i}", "country": COUNTRIES[i % 6],
             "signup_date": f"2026-{(i % 12) + 1:02d}-{(i % 28) + 1:02d}", "vip": i % 7 == 0,
             "score": round((i * 37 % 1000) / 10.0, 1)} for i in range(1, n_customers + 1)]
    orders = [{"order_id": i, "customer_id": (i * 13) % n_customers + 1, "amount": f"{(i * 7919) % 100000 / 100:.2f}",
               "status": STATUSES[i % 3], "created_at": f"2026-06-{(i % 28) + 1:02d}T{i % 24:02d}:00:00",
               "tags": [f"S{i % 50}", f"S{(i + 1) % 50}"],
               "attrs": json.dumps({"channel": ["web", "app", "store"][i % 3], "n": i})} for i in range(1, n_orders + 1)]
    return cust, orders


def write_seed(path, n_customers, n_orders, with_struct=False):
    cust, orders = gen_rows(n_customers, n_orders)
    cols = ORDER_COLS
    if with_struct:
        cols = ORDER_COLS + [ITEMS_COL]
        for o in orders:
            i = o["order_id"]
            o["items"] = [{"sku": f"S{i % 50}", "qty": i % 5 + 1}, {"sku": f"S{(i + 1) % 50}", "qty": 1}]
    seed = {"projects": [{"id": PROJECT, "datasets": [{"id": "shop", "tables": [
        {"id": "customers", "columns": CUSTOMER_COLS, "data": cust},
        {"id": "orders", "columns": cols, "data": orders}]}]}]}
    # JSON is valid YAML flow style. The emulator's Mode.UnmarshalYAML compares the RAW scalar bytes, so a quoted
    # "REPEATED" (or a block-style `mode:` line that is not the last line of the file) is silently dropped.
    # Leave mode values UNQUOTED: {"name": "tags", "type": "STRING", "mode": REPEATED} is still valid YAML.
    text = json.dumps(seed)
    for m in ("REPEATED", "REQUIRED", "NULLABLE"):
        text = text.replace(f'"mode": "{m}"', f'"mode": {m}')
    with open(path, "w") as f:
        f.write(text)
    return os.path.getsize(path)


def to_api_schema(cols):
    out = []
    for c in cols:
        d = {"name": c["name"], "type": c["type"], "mode": c.get("mode", "NULLABLE")}
        if "fields" in c:
            d["fields"] = to_api_schema(c["fields"])
        out.append(d)
    return out


def verify(port, n_c, n_o):
    c = int(scalar(port, "SELECT COUNT(*) FROM shop.customers"))
    o = int(scalar(port, "SELECT COUNT(*) FROM shop.orders"))
    tags = int(scalar(port, "SELECT SUM(ARRAY_LENGTH(tags)) FROM shop.orders"))
    return c == n_c and o == n_o and tags == 2 * n_o, {"customers": c, "orders": o, "tags": tags}


def strat_yaml_struct_reliability(port, n_o=300, attempts=10):
    """Start N times from a YAML seed holding a REPEATED RECORD column; count start failures and wrong values."""
    path = f"{WORK}/seed_struct.yaml"
    write_seed(path, 100, n_o, with_struct=True)
    exp_qty = sum(i % 5 + 1 + 1 for i in range(1, n_o + 1))
    exp_sku = sum(int(f"{i % 50}") + int(f"{(i + 1) % 50}") for i in range(1, n_o + 1))
    rec = {"attempts": attempts, "orders": n_o, "start_failures": 0, "wrong_values": 0, "correct": 0, "runs": []}
    for k in range(attempts):
        try:
            p, t = start(port, yaml_path=path, log_name=f"struct_{k}")
        except Exception as e:
            rec["start_failures"] += 1
            tail = open(f"{WORK}/struct_{k}.log", errors="replace").read()[-160:]
            rec["runs"].append({"k": k, "start": "FAILED", "log_tail": tail})
            continue
        try:
            qty = scalar(port, "SELECT SUM(it.qty) FROM shop.orders, UNNEST(items) it")
            sku = scalar(port, "SELECT SUM(CAST(SUBSTR(it.sku, 2) AS INT64)) FROM shop.orders, UNNEST(items) it")
            ok = (int(qty), int(sku)) == (exp_qty, exp_sku)
        except Exception as e:
            qty, sku, ok = None, f"error: {str(e)[:150]}", False
        rec["correct" if ok else "wrong_values"] += 1
        rec["runs"].append({"k": k, "start_s": round(t, 3), "sum_qty": qty, "sum_sku": sku, "ok": ok})
        stop(p)
    rec["expected"] = {"sum_qty": exp_qty, "sum_sku": exp_sku}
    return rec


# ------------------------------------------------------------------ strategies
def strat_restart_yaml(port, seed_path, n_c, n_o, reps):
    rec = {"reps": []}
    p, t = start(port, yaml_path=seed_path)
    for i in range(reps):
        t_stop = stop(p)
        p, t_start = start(port, yaml_path=seed_path)
        ok, counts = verify(port, n_c, n_o)
        rec["reps"].append({"stop_s": round(t_stop, 3), "start_ready_s": round(t_start, 3),
                            "reset_total_s": round(t_stop + t_start, 3), "verified": ok, "rss_mb": rss_mb(p.pid)})
    stop(p)
    return summarize(rec, "reset_total_s")


def api_seed(port, n_c, n_o, batch=500):
    cust, orders = gen_rows(n_c, n_o)
    code, _ = call(port, "POST", "/datasets", {"datasetReference": {"projectId": PROJECT, "datasetId": "shop"}})
    assert code == 200, code
    for tid, cols, rows in (("customers", CUSTOMER_COLS, cust), ("orders", ORDER_COLS, orders)):
        code, body = call(port, "POST", "/datasets/shop/tables", {
            "tableReference": {"projectId": PROJECT, "datasetId": "shop", "tableId": tid},
            "schema": {"fields": to_api_schema(cols)}})
        assert code == 200, (code, body)
        for k in range(0, len(rows), batch):
            code, body = call(port, "POST", f"/datasets/shop/tables/{tid}/insertAll",
                              {"rows": [{"json": r} for r in rows[k:k + batch]]}, timeout=300)
            assert code == 200 and not (body or {}).get("insertErrors"), (code, str(body)[:300])


def strat_api_drop_recreate(port, n_c, n_o, reps):
    rec = {"reps": []}
    p, _ = start(port)
    api_seed(port, n_c, n_o)
    rec["rss_mb_initial"] = rss_mb(p.pid)
    for i in range(reps):
        if p.poll() is not None:
            rec["crashed_at_rep"] = i
            break
        t0 = time.monotonic()
        try:
            code, body = call(port, "DELETE", "/datasets/shop?deleteContents=true")
            t_drop = time.monotonic() - t0
            api_seed(port, n_c, n_o)
            t_total = time.monotonic() - t0
            ok, counts = verify(port, n_c, n_o)
            _, _, lat = sql(port, "SELECT COUNT(*) FROM shop.orders WHERE status = 'paid'")
            rec["reps"].append({"rep": i, "drop_s": round(t_drop, 3), "reset_total_s": round(t_total, 3),
                                "verified": ok, "probe_query_s": round(lat, 4), "rss_mb": rss_mb(p.pid)})
        except Exception as e:
            rec["reps"].append({"rep": i, "error": str(e)[:300], "alive": p.poll() is None})
            if p.poll() is not None:
                rec["crashed_at_rep"] = i
                break
    rec["alive_at_end"] = p.poll() is None
    stop(p)
    return summarize(rec, "reset_total_s")


def strat_db_snapshot(port, seed_path, n_c, n_o, reps):
    rec = {"reps": []}
    golden = f"{WORK}/golden_{n_o}.db"
    working = f"{WORK}/working_{n_o}.db"
    for f in (golden, working):
        if os.path.exists(f):
            os.remove(f)
    t0 = time.monotonic()
    p, t_build = start(port, yaml_path=seed_path, database=golden)
    ok, counts = verify(port, n_c, n_o)
    stop(p)
    rec["golden_build_s"] = round(time.monotonic() - t0, 3)
    rec["golden_size_mb"] = round(os.path.getsize(golden) / 1e6, 2)
    rec["golden_verified"] = ok
    files = sorted(f for f in os.listdir(WORK) if f.startswith(f"golden_{n_o}.db"))
    rec["golden_files"] = files  # -wal / -shm presence
    p = None
    for i in range(reps):
        t0 = time.monotonic()
        if p is not None:
            stop(p)
        t_stop = time.monotonic() - t0
        t1 = time.monotonic()
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(working + suffix):
                os.remove(working + suffix)
            if os.path.exists(golden + suffix):
                shutil.copyfile(golden + suffix, working + suffix)
        t_copy = time.monotonic() - t1
        p, t_start = start(port, database=working)
        ok, counts = verify(port, n_c, n_o)
        # mutate, to prove the next restore really resets
        sql(port, "DELETE FROM shop.orders WHERE TRUE")
        sql(port, "CREATE TABLE shop.agent_made (x INT64)")
        rec["reps"].append({"stop_s": round(t_stop, 3), "copy_s": round(t_copy, 3), "start_ready_s": round(t_start, 3),
                            "reset_total_s": round(t_stop + t_copy + t_start, 3), "verified_restored": ok,
                            "counts": counts, "rss_mb": rss_mb(p.pid)})
    # after restore, the agent-made table must be gone
    stop(p)
    for suffix in ("", "-wal", "-shm"):
        if os.path.exists(working + suffix):
            os.remove(working + suffix)
        if os.path.exists(golden + suffix):
            shutil.copyfile(golden + suffix, working + suffix)
    p, _ = start(port, database=working)
    code, _ = call(port, "GET", "/datasets/shop/tables/agent_made")
    rec["agent_table_absent_after_restore"] = code == 404
    # YAML + existing database file together: duplicate rows?
    stop(p)
    try:
        p, _ = start(port, yaml_path=seed_path, database=working)
        rec["yaml_plus_existing_db"] = {"ok": True, "counts": verify(port, n_c, n_o)[1]}
    except Exception as e:
        rec["yaml_plus_existing_db"] = {"ok": False, "error": str(e)[:300],
                                        "log_tail": open(f"{WORK}/emu_{port}.log", errors="replace").read()[-400:]}
        p = None
    if p is not None:
        stop(p)
    # live swap: overwrite the db file under a RUNNING emulator (unsafe, documenting behavior)
    p, _ = start(port, database=working)
    sql(port, "DELETE FROM shop.orders WHERE TRUE")
    shutil.copyfile(golden, working)
    try:
        rec["live_file_swap_orders_count"] = int(scalar(port, "SELECT COUNT(*) FROM shop.orders"))
    except Exception as e:
        rec["live_file_swap_orders_count"] = f"error: {str(e)[:200]}"
    stop(p)
    return summarize(rec, "reset_total_s")


def strat_parallel(base_port, seed_path, n=4):
    rec = {}
    import threading
    res = [None] * n

    def go(i):
        try:
            p, t = start(base_port + 2 * i, yaml_path=seed_path, log_name=f"par_{i}")
            res[i] = (p, t)
        except Exception as e:
            res[i] = (None, str(e))
    t0 = time.monotonic()
    th = [threading.Thread(target=go, args=(i,)) for i in range(n)]
    [t.start() for t in th]
    [t.join() for t in th]
    rec["all_ready_wall_s"] = round(time.monotonic() - t0, 3)
    procs = [r[0] for r in res]
    rec["startup_s"] = [round(r[1], 3) if isinstance(r[1], float) else r[1] for r in res]
    time.sleep(2)
    rec["idle_rss_mb"] = [rss_mb(p.pid) if p else None for p in procs]
    rec["total_idle_rss_mb"] = round(sum(x for x in rec["idle_rss_mb"] if x), 1)
    # isolation: dataset created in #0 must not exist in #1
    call(base_port, "POST", "/datasets", {"datasetReference": {"projectId": PROJECT, "datasetId": "only_in_0"}})
    code, _ = call(base_port + 2, "GET", "/datasets/only_in_0")
    rec["isolated"] = code == 404
    # concurrent workload: 50 queries per instance in parallel
    lat = [None] * n

    def work(i):
        t = time.monotonic()
        for k in range(50):
            sql(base_port + 2 * i, "SELECT country, COUNT(*) c FROM shop.customers GROUP BY country")
        lat[i] = round((time.monotonic() - t) / 50, 4)
    th = [threading.Thread(target=work, args=(i,)) for i in range(n)]
    [t.start() for t in th]
    [t.join() for t in th]
    rec["avg_query_s_under_4x_parallel_load"] = lat
    rec["rss_mb_after_load"] = [rss_mb(p.pid) if p else None for p in procs]
    for p in procs:
        if p:
            stop(p)
    return rec


def strat_degradation(port, n_select=600, n_ddl=150):
    rec = {"select1": [], "create_drop": []}
    p, _ = start(port)
    call(port, "POST", "/datasets", {"datasetReference": {"projectId": PROJECT, "datasetId": "d"}})
    t0 = time.monotonic()
    for i in range(1, n_select + 1):
        code, _, lat = sql(port, "SELECT 1")
        if i == 1 or i % 100 == 0:
            rec["select1"].append({"n": i, "latency_s": round(lat, 4), "rss_mb": rss_mb(p.pid)})
    rec["select1_total_s"] = round(time.monotonic() - t0, 2)
    t0 = time.monotonic()
    for i in range(1, n_ddl + 1):
        if p.poll() is not None:
            rec["crashed_after_create_drop_iterations"] = i - 1
            break
        try:
            t1 = time.monotonic()
            c1, b1, _ = sql(port, f"CREATE TABLE d.t{i} (a INT64, b STRING, c FLOAT64)")
            c2, b2, _ = sql(port, f"INSERT INTO d.t{i} VALUES (1, 'x', 1.5)")
            c3, b3, _ = sql(port, f"DROP TABLE d.t{i}")
            lat = time.monotonic() - t1
            if (c1, c2, c3) != (200, 200, 200):
                rec.setdefault("errors", []).append({"i": i, "codes": [c1, c2, c3], "body": str(b3 or b2 or b1)[:200]})
        except Exception as e:
            rec.setdefault("errors", []).append({"i": i, "error": str(e)[:200]})
            lat = None
        if i == 1 or i % 25 == 0:
            rec["create_drop"].append({"n": i, "iteration_s": round(lat, 4) if lat else None, "rss_mb": rss_mb(p.pid)})
    rec["create_drop_total_s"] = round(time.monotonic() - t0, 2)
    rec["alive_at_end"] = p.poll() is None
    if p.poll() is not None:
        rec["log_tail"] = open(f"{WORK}/emu_{port}.log", errors="replace").read()[-600:]
    stop(p)
    return rec


def summarize(rec, key):
    vals = [r[key] for r in rec.get("reps", []) if key in r]
    if vals:
        s = sorted(vals)
        rec["median_" + key] = s[len(s) // 2]
        rec["min_" + key] = s[0]
        rec["max_" + key] = s[-1]
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    os.makedirs(WORK, exist_ok=True)
    results = {"emulator_version": subprocess.run([BIN, "--version"], capture_output=True, text=True).stdout.strip()}
    if os.path.exists(OUT):
        try:
            results.update(json.load(open(OUT)))
        except Exception:
            pass
    sizes = {"small": (100, 300), "large": (5000, 20000)}
    seeds = {}
    for name, (nc, no) in sizes.items():
        path = f"{WORK}/seed_{name}.yaml"
        seeds[name] = (path, nc, no, write_seed(path, nc, no))
    results["seeds"] = {k: {"customers": v[1], "orders": v[2], "bytes": v[3]} for k, v in seeds.items()}

    def want(x):
        return not a.only or x in a.only

    def save():
        with open(OUT, "w") as f:
            json.dump(results, f, indent=2)
    try:
        if want("s"):
            results["s_yaml_struct_reliability"] = strat_yaml_struct_reliability(19180, 300, 10)
            save()
            print("s done", flush=True)
        if want("a"):
            results["a_restart_yaml"] = {k: strat_restart_yaml(19150, v[0], v[1], v[2], 5 if k == "small" else 3)
                                         for k, v in seeds.items()}
            save()
            print("a done", flush=True)
        if want("b"):
            results["b_api_drop_recreate"] = {
                "small": strat_api_drop_recreate(19152, 100, 300, 10 if a.quick else 40),
                "large": strat_api_drop_recreate(19154, 5000, 20000, 2)}
            save()
            print("b done", flush=True)
        if want("c"):
            results["c_db_snapshot"] = {k: strat_db_snapshot(19156, v[0], v[1], v[2], 5 if k == "small" else 3)
                                        for k, v in seeds.items()}
            save()
            print("c done", flush=True)
        if want("d"):
            results["d_parallel_4"] = strat_parallel(19160, seeds["small"][0], 4)
            save()
            print("d done", flush=True)
        if want("e"):
            results["e_degradation"] = strat_degradation(19170, 600, 60 if a.quick else 150)
            save()
            print("e done", flush=True)
    finally:
        for p in STARTED:
            if p.poll() is None:
                p.kill()
                p.wait()
        results["all_processes_stopped"] = all(p.poll() is not None for p in STARTED)
        results["pids_started"] = [p.pid for p in STARTED]
        save()
        print(json.dumps(results, indent=1)[:6000])


if __name__ == "__main__":
    main()
