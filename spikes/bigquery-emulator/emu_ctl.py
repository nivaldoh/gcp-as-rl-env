"""Start / stop bigquery-emulator instances and measure startup time + RSS.

Usage (always run with python -I):
  python -I emu_ctl.py start --port 19050 --grpc-port 19060 --project test \
      [--yaml seed.yaml] [--database file.db] [--dataset ds] [--log path]
  python -I emu_ctl.py stop PID [PID ...]
  python -I emu_ctl.py rss PID

`start` launches the emulator detached (new session), waits until the REST API
answers GET /bigquery/v2/projects/<project>/datasets, then prints JSON with
pid, startup seconds and RSS.
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.environ.get("BQ_EMU_BIN", os.path.join(HERE, "bin", "bigquery-emulator"))
WORK_ROOT = os.environ.get("BQ_EMU_WORK", os.path.join(HERE, ".work"))
BQ_EMU_DIR = WORK_ROOT  # emulator cwd
BINARY = BIN
os.makedirs(BQ_EMU_DIR, exist_ok=True)


def rss_mb(pid):
    out = {}
    with open(f"/proc/{pid}/status") as f:
        for line in f:
            if line.startswith(("VmRSS:", "VmHWM:")):
                k, v = line.split(":", 1)
                out[k] = round(int(v.strip().split()[0]) / 1024.0, 1)
    return out


def wait_ready(port, project, timeout=60.0, proc=None):
    url = f"http://127.0.0.1:{port}/bigquery/v2/projects/{project}/datasets"
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        if proc is not None and proc.poll() is not None:
            raise RuntimeError(f"emulator exited early with code {proc.returncode}")
        try:
            with urllib.request.urlopen(url, timeout=1) as r:
                r.read()
                return True
        except urllib.error.HTTPError:
            return True  # server answers (even with an error code)
        except Exception:
            time.sleep(0.01)
    return False


def start(port, grpc_port, project, yaml_path=None, database=None, dataset=None,
          log_path=None, log_level="error", host="127.0.0.1"):
    args = [BINARY, f"--host={host}", f"--port={port}", f"--grpc-port={grpc_port}",
            f"--project={project}", f"--log-level={log_level}"]
    if yaml_path:
        args.append(f"--data-from-yaml={yaml_path}")
    if database:
        args.append(f"--database={database}")
    if dataset:
        args.append(f"--dataset={dataset}")
    log = open(log_path or os.devnull, "ab")
    t0 = time.monotonic()
    proc = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, start_new_session=True,
                            cwd=BQ_EMU_DIR)
    ok = wait_ready(port, project, proc=proc)
    startup = time.monotonic() - t0
    if not ok:
        proc.kill()
        raise RuntimeError("emulator did not become ready")
    return proc, startup


def stop(pid, timeout=10.0):
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        return "gone"
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return "terminated"
        # reap if it is our child
        try:
            os.waitpid(pid, os.WNOHANG)
        except ChildProcessError:
            pass
        time.sleep(0.05)
    os.kill(pid, signal.SIGKILL)
    return "killed"


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start")
    s.add_argument("--port", type=int, required=True)
    s.add_argument("--grpc-port", type=int, required=True)
    s.add_argument("--project", default="test")
    s.add_argument("--yaml")
    s.add_argument("--database")
    s.add_argument("--dataset")
    s.add_argument("--log")
    s.add_argument("--log-level", default="error")
    s.add_argument("--idle-wait", type=float, default=2.0)
    s.add_argument("--retries", type=int, default=1,
                   help="attempts; the YAML loader can fail nondeterministically")
    p = sub.add_parser("stop")
    p.add_argument("pids", type=int, nargs="+")
    r = sub.add_parser("rss")
    r.add_argument("pid", type=int)
    a = ap.parse_args()
    if a.cmd == "start":
        failures = []
        for attempt in range(1, a.retries + 1):
            try:
                proc, startup = start(a.port, a.grpc_port, a.project, a.yaml,
                                      a.database, a.dataset, a.log, a.log_level)
                break
            except RuntimeError as e:
                failures.append(str(e))
        else:
            print(json.dumps({"error": "all attempts failed", "failures": failures}))
            sys.exit(1)
        time.sleep(a.idle_wait)
        print(json.dumps({"pid": proc.pid, "startup_s": round(startup, 3),
                          "attempts": attempt, **rss_mb(proc.pid)}))
    elif a.cmd == "stop":
        for pid in a.pids:
            print(pid, stop(pid))
    elif a.cmd == "rss":
        print(json.dumps(rss_mb(a.pid)))


if __name__ == "__main__":
    main()
