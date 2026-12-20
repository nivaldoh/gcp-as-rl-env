"""Feature probe for goccy/bigquery-emulator using the official Python client.

Run (always with -I):
  BQ_EMU_BIN=/path/to/bigquery-emulator python -I probe.py   # starts its own emulator on 19050/19060
  python -I probe.py --no-start                               # use an already running emulator
  python -I probe.py --only qualify "date/time"               # subset of features

Each feature runs in its own try/except (and a watchdog thread with a timeout)
and is recorded as works / partial / fails with notes. Output: $BQ_EMU_WORK/results.json (default ./.work/)
"""
import argparse
import base64
import concurrent.futures as cf
import datetime as dt
import decimal
import io
import json
import os
import random
import signal
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.environ.get("BQ_EMU_BIN", os.path.join(HERE, "bin", "bigquery-emulator"))
WORK_ROOT = os.environ.get("BQ_EMU_WORK", os.path.join(HERE, ".work"))
BASE = RUN_DIR = WORK_ROOT  # emulator cwd, logs, temp load files
SEED = os.path.join(HERE, "seed.yaml")
PROJECT = "test"
OTHER_PROJECT = "other-proj"
HTTP_PORT = 19050
GRPC_PORT = 19060
ENDPOINT = f"http://127.0.0.1:{HTTP_PORT}"
DS = "probe_ds"  # scratch dataset created by the probe
FEATURE_TIMEOUT = 90.0

from google.api_core import exceptions as gexc  # noqa: E402
from google.api_core.client_options import ClientOptions  # noqa: E402
from google.auth.credentials import AnonymousCredentials  # noqa: E402
from google.cloud import bigquery  # noqa: E402
from google.cloud.bigquery import SchemaField as F  # noqa: E402

UTC = dt.timezone.utc


# --------------------------------------------------------------------------- utils
RETRY_DEADLINE_S = 5.0


class ProbeClient(bigquery.Client):
    """Official client with retries capped.

    GOTCHA: the emulator reports nearly every query error with reason
    'jobInternalError' (HTTP 400) and many API errors as 'internalError' (HTTP 500).
    The stock client treats those as transient: job_retry (deadline 40 min) re-runs
    the query and DEFAULT_RETRY (deadline 10 min) re-sends API calls. Without this
    cap, a bad query "hangs" instead of raising.
    """

    def _call_api(self, retry, *a, **k):
        if retry is not None and hasattr(retry, "with_deadline"):
            retry = retry.with_deadline(RETRY_DEADLINE_S)
        return super()._call_api(retry, *a, **k)

    def query(self, *a, **k):
        k.setdefault("job_retry", None)
        return super().query(*a, **k)

    def query_and_wait(self, *a, **k):
        k.setdefault("job_retry", None)
        return super().query_and_wait(*a, **k)


def make_client(project=PROJECT, stock=False):
    cls = bigquery.Client if stock else ProbeClient
    return cls(project=project, credentials=AnonymousCredentials(),
               client_options=ClientOptions(api_endpoint=ENDPOINT))


CLIENT = None


def short(v, n=160):
    s = repr(v)
    return s if len(s) <= n else s[:n] + "..."


def err_text(e, n=500):
    if isinstance(e, gexc.GoogleAPICallError):
        s = f"{type(e).__name__} code={e.code} message={e.message!r} errors={e.errors!r}"
    else:
        s = f"{type(e).__name__}: {e}"
    s = s.replace("\n", " ")
    return s if len(s) <= n else s[:n] + "..."


def api_error_info(e):
    """Structured error info for fidelity comparisons."""
    info = {"exception": type(e).__name__}
    if isinstance(e, gexc.GoogleAPICallError):
        info["http_code"] = e.code
        info["message"] = (e.message or "")[:400]
        errs = e.errors or []
        info["reasons"] = [x.get("reason") for x in errs if isinstance(x, dict)]
        info["first_error"] = {k: (str(v)[:300]) for k, v in (errs[0].items() if errs and isinstance(errs[0], dict) else [])}
    else:
        info["message"] = str(e)[:400]
    return info


def to_jsonable(v):
    if isinstance(v, (decimal.Decimal,)):
        return str(v)
    if isinstance(v, (dt.datetime, dt.date, dt.time)):
        return v.isoformat()
    if isinstance(v, bytes):
        return base64.b64encode(v).decode()
    if isinstance(v, dict):
        return {k: to_jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [to_jsonable(x) for x in v]
    return v


def q(sql, params=None, client=None, timeout=60, **cfg):
    client = client or CLIENT
    jc = bigquery.QueryJobConfig(query_parameters=params or [], **cfg)
    job = client.query(sql, job_config=jc)
    res = job.result(timeout=timeout)
    rows = [dict(r.items()) for r in res]
    return rows, job


def q1(sql, **kw):
    rows, _ = q(sql, **kw)
    return rows


def status_from(ok, bad):
    if not bad:
        return "works"
    return "partial" if ok else "fails"


EXPECT_ERROR = "__EXPECT_ERROR__"


def battery(cases):
    """cases: (label, sql_or_expr, expected value | callable(v)->bool | None(just run) | EXPECT_ERROR)."""
    ok, bad = [], []
    for label, expr, expect in cases:
        sql = expr if expr.lstrip().upper().startswith(("SELECT", "WITH", "DECLARE", "CREATE")) else f"SELECT {expr} AS v"
        if expect == EXPECT_ERROR:
            try:
                rows = q1(sql)
                bad.append(f"{label}: expected an error but got {short(rows, 120)}")
            except Exception as e:
                ok.append(label)
            continue
        try:
            rows = q1(sql)
            v = rows[0]["v"] if rows and "v" in rows[0] else rows
            if expect is None:
                good = True
            elif callable(expect):
                good = bool(expect(v))
            else:
                good = v == expect
            if good:
                ok.append(label)
            else:
                bad.append(f"{label}: got {short(v, 120)} expected {short(expect, 120) if not callable(expect) else 'predicate'}")
        except Exception as e:
            bad.append(f"{label}: ERROR {err_text(e, 260)}")
    notes = f"{len(ok)}/{len(cases)} ok"
    if bad:
        notes += "; failures: " + " || ".join(bad)
    return status_from(ok, bad), notes, {"ok": ok, "bad": bad}


def steps():
    """Collects named sub-steps: s('name', fn) -> value or None; then s.result()."""
    class Steps:
        def __init__(self):
            self.ok, self.bad, self.details = [], [], {}

        def __call__(self, name, fn, check=None):
            try:
                v = fn()
                if check is not None and not check(v):
                    self.bad.append(f"{name}: unexpected {short(v, 200)}")
                    self.details[name] = to_jsonable(v) if _small(v) else short(v, 300)
                    return v
                self.ok.append(name)
                if _small(v):
                    self.details[name] = to_jsonable(v)
                return v
            except Exception as e:
                self.bad.append(f"{name}: {err_text(e, 300)}")
                return None

        def result(self, extra=""):
            notes = f"{len(self.ok)}/{len(self.ok) + len(self.bad)} steps ok"
            if self.bad:
                notes += "; failed: " + " || ".join(self.bad)
            if extra:
                notes += "; " + extra
            return status_from(self.ok, self.bad), notes, self.details
    return Steps()


def _small(v):
    try:
        return len(json.dumps(to_jsonable(v), default=str)) < 1500
    except Exception:
        return False


def rest(method, path, body=None):
    req = urllib.request.Request(f"{ENDPOINT}{path}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw.strip() else None), raw
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw), raw
        except Exception:
            return e.code, None, raw


# --------------------------------------------------------------------------- API seeding
ORDERS_SCHEMA = [
    F("order_id", "INT64", mode="REQUIRED"), F("customer_id", "INT64"), F("amount", "NUMERIC"),
    F("status", "STRING"), F("created_at", "TIMESTAMP"),
    F("items", "RECORD", mode="REPEATED", fields=[F("sku", "STRING"), F("qty", "INT64"), F("price", "FLOAT64")]),
    F("attrs", "JSON"),
]


def _o(i, c, amt, st, ts, items, attrs):
    return {"order_id": i, "customer_id": c, "amount": amt, "status": st, "created_at": ts,
            "items": [{"sku": a, "qty": b, "price": p} for a, b, p in items], "attrs": json.dumps(attrs)}


ORDERS_ROWS = [
    _o(1, 1, "120.50", "paid", "2026-06-01T10:00:00Z", [("A1", 1, 100.0), ("B2", 2, 10.25)], {"channel": "web", "coupon": None, "tags": ["new", "promo"]}),
    _o(2, 1, "35.00", "refunded", "2026-06-03T12:30:00Z", [("C3", 1, 35.0)], {"channel": "app", "coupon": "SUMMER", "tags": []}),
    _o(3, 2, "250.00", "paid", "2026-06-02T08:15:00Z", [("A1", 2, 100.0), ("D4", 1, 50.0)], {"channel": "web", "coupon": None, "tags": ["vip"]}),
    _o(4, 3, "15.75", "paid", "2026-06-05T19:45:00Z", [("E5", 3, 5.25)], {"channel": "store", "coupon": None, "tags": []}),
    _o(5, 4, "999.99", "paid", "2026-06-06T23:59:59Z", [("Z9", 1, 999.99)], {"channel": "web", "coupon": "BIG", "tags": ["vip", "promo"]}),
    _o(6, 4, "42.00", "pending", "2026-06-07T07:00:00Z", [("B2", 4, 10.5)], {"channel": "app", "coupon": None, "tags": []}),
    _o(7, 5, "80.00", "paid", "2026-06-08T14:00:00Z", [("C3", 2, 40.0)], {"channel": "web", "coupon": None, "tags": ["new"]}),
    _o(8, 2, "60.00", "refunded", "2026-06-09T09:30:00Z", [("D4", 1, 60.0)], {"channel": "store", "coupon": None, "tags": []}),
]


def setup_state(client):
    d = bigquery.Dataset(f"{PROJECT}.{DS}")
    d.labels = {"purpose": "probe"}
    client.create_dataset(d, exists_ok=True)
    client.create_table(bigquery.Table(f"{PROJECT}.shop.orders", schema=ORDERS_SCHEMA), exists_ok=True)
    errs = client.insert_rows_json(f"{PROJECT}.shop.orders", ORDERS_ROWS)
    if errs:
        raise RuntimeError(f"seeding orders failed: {errs}")


# --------------------------------------------------------------------------- registry
FEATURES = []


def feature(name, timeout=FEATURE_TIMEOUT):
    def deco(fn):
        FEATURES.append((name, fn, timeout))
        return fn
    return deco


# --------------------------------------------------------------------------- features
@feature("dataset CRUD (create/list/get/update/delete)")
def f_dataset_crud():
    s = steps()
    ds_id = f"{PROJECT}.probe_crud"
    d = bigquery.Dataset(ds_id)
    d.location = "US"
    d.description = "first"
    d.labels = {"env": "test"}
    created = s("create", lambda: CLIENT.create_dataset(d))
    s("create.returned_fields", lambda: {"location": created.location, "labels": created.labels,
                                         "description": created.description, "created": str(created.created),
                                         "etag": created.etag},
      check=lambda v: v["labels"] == {"env": "test"} and v["description"] == "first")
    s("list", lambda: sorted(x.dataset_id for x in CLIENT.list_datasets()),
      check=lambda v: "probe_crud" in v and "shop" in v)
    got = s("get", lambda: CLIENT.get_dataset(ds_id))
    if got is not None:
        s("get.created_timestamp_sane", lambda: str(got.created),
          check=lambda v: got.created is not None and got.created.year >= 2026)
        got.description = "second"
        got.labels = {"env": "prod", "team": "rl"}
        s("update(description,labels)", lambda: CLIENT.update_dataset(got, ["description", "labels"]))
        s("get after update", lambda: (lambda g: {"description": g.description, "labels": g.labels})(CLIENT.get_dataset(ds_id)),
          check=lambda v: v["description"] == "second" and v["labels"] == {"env": "prod", "team": "rl"})
        got2 = CLIENT.get_dataset(ds_id)
        got2.labels = {"env": None}  # remove a label (client sends null)
        s("update remove label", lambda: CLIENT.update_dataset(got2, ["labels"]).labels, check=lambda v: v == {"team": "rl"})
        got3 = CLIENT.get_dataset(ds_id)
        got3.default_table_expiration_ms = 3600 * 1000
        s("update default_table_expiration_ms", lambda: CLIENT.update_dataset(got3, ["default_table_expiration_ms"]).default_table_expiration_ms,
          check=lambda v: v == 3600 * 1000)
    s("delete", lambda: CLIENT.delete_dataset(ds_id, delete_contents=True))
    s("get after delete -> NotFound", lambda: _expect_exc(lambda: CLIENT.get_dataset(ds_id), gexc.NotFound))
    return s.result()


def _expect_exc(fn, exc_type):
    try:
        fn()
    except exc_type as e:
        return f"raised {type(e).__name__}"
    except Exception as e:
        raise AssertionError(f"wrong exception {err_text(e, 200)}")
    raise AssertionError("no exception raised")


COMPLEX_SCHEMA = [
    F("id", "INT64", mode="REQUIRED", description="pk"),
    F("tags", "STRING", mode="REPEATED"),
    F("rec", "RECORD", fields=[F("a", "INT64"), F("b", "STRING"),
                               F("sub", "RECORD", mode="REPEATED", fields=[F("x", "FLOAT64")])]),
    F("j", "JSON"),
    F("n", "NUMERIC"),
    F("bn", "BIGNUMERIC"),
    F("ts", "TIMESTAMP"),
    F("d", "DATE"),
    F("g", "GEOGRAPHY"),
    F("dtm", "DATETIME"),
    F("t", "TIME"),
    F("by", "BYTES"),
    F("f", "FLOAT64"),
    F("bo", "BOOL"),
]
NORM = {"INT64": "INTEGER", "FLOAT64": "FLOAT", "BOOL": "BOOLEAN", "STRUCT": "RECORD"}


def _flat_schema(fields, prefix=""):
    out = []
    for f in fields:
        out.append((prefix + f.name, NORM.get(f.field_type, f.field_type), f.mode or "NULLABLE"))
        if f.fields:
            out.extend(_flat_schema(f.fields, prefix + f.name + "."))
    return out


@feature("table create with complex schema (REPEATED, RECORD, JSON, NUMERIC, BIGNUMERIC, TIMESTAMP, DATE, GEOGRAPHY, ...)")
def f_table_complex():
    s = steps()
    tid = f"{PROJECT}.{DS}.complex_t"
    t = bigquery.Table(tid, schema=COMPLEX_SCHEMA)
    s("create_table", lambda: CLIENT.create_table(t))
    got = s("get_table", lambda: CLIENT.get_table(tid))
    if got is not None:
        want = _flat_schema(COMPLEX_SCHEMA)
        have = _flat_schema(got.schema)
        s("schema round-trip (name,type,mode)", lambda: [w for w in want if w not in have],
          check=lambda missing: not missing)
        s("column description kept", lambda: got.schema[0].description, check=lambda v: v == "pk")
        s("created timestamp sane", lambda: str(got.created), check=lambda v: got.created and got.created.year >= 2026)
        s("table_type", lambda: got.table_type, check=lambda v: v == "TABLE")
    return s.result()


COMPLEX_ROWS = [
    {"id": 1, "tags": ["a", "b"], "rec": {"a": 1, "b": "x", "sub": [{"x": 1.5}, {"x": 2.5}]},
     "j": json.dumps({"k": "v", "n": [1, 2]}), "n": "123.456789",
     "bn": "1234567890.12345678901234567890123456789", "ts": "2026-01-02T03:04:05.123456Z",
     "d": "2026-01-02", "g": "POINT(-122.35 47.62)", "dtm": "2026-01-02T03:04:05",
     "t": "12:34:56", "by": base64.b64encode(b"hello").decode(), "f": 1.25, "bo": True},
    {"id": 2, "tags": [], "rec": None, "j": None, "n": None, "bn": None, "ts": None, "d": None,
     "g": None, "dtm": None, "t": None, "by": None, "f": None, "bo": None},
]


@feature("streaming insert_rows_json + read back (all complex types)")
def f_streaming_insert():
    s = steps()
    tid = f"{PROJECT}.{DS}.complex_t"
    CLIENT.create_table(bigquery.Table(tid, schema=COMPLEX_SCHEMA), exists_ok=True)
    s("insert_rows_json returns no errors", lambda: CLIENT.insert_rows_json(tid, COMPLEX_ROWS), check=lambda v: v == [])
    rows = s("query back", lambda: q1(f"SELECT * FROM `{tid}` ORDER BY id"))
    if rows:
        r = rows[0]
        expect = {
            "tags": ["a", "b"],
            "rec": {"a": 1, "b": "x", "sub": [{"x": 1.5}, {"x": 2.5}]},
            "j": {"k": "v", "n": [1, 2]},
            "n": decimal.Decimal("123.456789"),
            "bn": decimal.Decimal("1234567890.12345678901234567890123456789"),
            "ts": dt.datetime(2026, 1, 2, 3, 4, 5, 123456, tzinfo=UTC),
            "d": dt.date(2026, 1, 2),
            "g": "POINT(-122.35 47.62)",
            "dtm": dt.datetime(2026, 1, 2, 3, 4, 5),
            "t": dt.time(12, 34, 56),
            "by": b"hello",
            "f": 1.25,
            "bo": True,
        }
        mism = {k: f"got {short(r.get(k), 90)} want {short(v, 90)}" for k, v in expect.items() if r.get(k) != v}
        s("values round-trip", lambda: mism, check=lambda m: not m)
        s("row 2 nulls/empty array", lambda: {k: v for k, v in rows[1].items() if k != "id"},
          check=lambda v: v.get("tags") == [] and all(x is None for k, x in v.items() if k != "tags"))
    # JSON column given as an object instead of a string
    s("JSON column as object in insertAll", lambda: CLIENT.insert_rows_json(tid, [{"id": 3, "j": {"obj": True}}]),
      check=lambda v: v == [])
    s("list_rows (tabledata.list)", lambda: CLIENT.get_table(tid).num_rows, check=lambda v: v == 3)
    # immediate visibility (#470) and DML over "streaming buffer" rows (real BQ rejects for ~30 min)
    s("UPDATE right after streaming insert (real BQ: rejected while rows are in streaming buffer)",
      lambda: q(f"UPDATE `{tid}` SET f = 9.0 WHERE id = 1")[1].num_dml_affected_rows)
    return s.result(extra="real BigQuery forbids UPDATE/DELETE on rows still in the streaming buffer; emulator does not emulate the buffer" )


@feature("insertAll error reporting (unknown field / bad type)")
def f_insert_errors():
    s = steps()
    tid = f"{PROJECT}.{DS}.complex_t"
    CLIENT.create_table(bigquery.Table(tid, schema=COMPLEX_SCHEMA), exists_ok=True)
    e1 = s("unknown field", lambda: CLIENT.insert_rows_json(tid, [{"id": 10, "nope": 1}]))
    e2 = s("bad type", lambda: CLIENT.insert_rows_json(tid, [{"id": "not-an-int"}]))
    e3 = s("missing REQUIRED", lambda: CLIENT.insert_rows_json(tid, [{"tags": ["x"]}]))
    notes = f"unknown_field={short(e1, 250)} bad_type={short(e2, 250)} missing_required={short(e3, 250)}; real BQ: [{{'index':0,'errors':[{{'reason':'invalid','location':'nope','message':'no such field: nope.'}}]}}]"
    good = [x for x in (e1, e2, e3) if x]
    st = "works" if len(good) == 3 else ("partial" if good else "fails")
    return st, notes, {"unknown_field": to_jsonable(e1), "bad_type": to_jsonable(e2), "missing_required": to_jsonable(e3)}


@feature("load job: NDJSON from local file")
def f_load_ndjson():
    s = steps()
    path = f"{RUN_DIR}/load.ndjson"
    with open(path, "w") as fh:
        for i in range(1, 4):
            fh.write(json.dumps({"id": i, "name": f"n{i}", "tags": ["t", str(i)], "rec": {"k": f"k{i}", "v": i * 1.5},
                                 "ts": f"2026-01-0{i}T00:00:00Z"}) + "\n")
    schema = [F("id", "INT64"), F("name", "STRING"), F("tags", "STRING", mode="REPEATED"),
              F("rec", "RECORD", fields=[F("k", "STRING"), F("v", "FLOAT64")]), F("ts", "TIMESTAMP")]
    cfg = bigquery.LoadJobConfig(source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON, schema=schema)
    tid = f"{PROJECT}.{DS}.load_ndjson"

    def load():
        with open(path, "rb") as fh:
            job = CLIENT.load_table_from_file(fh, tid, job_config=cfg, num_retries=1)
        job.result(timeout=60)
        return {"output_rows": job.output_rows, "state": job.state}
    s("load (explicit schema)", load)
    s("rows visible", lambda: q1(f"SELECT COUNT(*) c, SUM(rec.v) s, MAX(ARRAY_LENGTH(tags)) m FROM `{tid}`")[0],
      check=lambda v: v["c"] == 3 and abs(v["s"] - 9.0) < 1e-9 and v["m"] == 2)

    cfg2 = bigquery.LoadJobConfig(source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON, autodetect=True)
    tid2 = f"{PROJECT}.{DS}.load_ndjson_auto"

    def load_auto():
        with open(path, "rb") as fh:
            job = CLIENT.load_table_from_file(fh, tid2, job_config=cfg2, num_retries=1)
        job.result(timeout=60)
        return _flat_schema(CLIENT.get_table(tid2).schema)
    s("load (autodetect) schema", load_auto)

    cfg3 = bigquery.LoadJobConfig(source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON, schema=schema,
                                  write_disposition="WRITE_TRUNCATE")

    def load_trunc():
        with open(path, "rb") as fh:
            CLIENT.load_table_from_file(fh, tid, job_config=cfg3, num_retries=1).result(timeout=60)
        return q1(f"SELECT COUNT(*) c FROM `{tid}`")[0]["c"]
    s("WRITE_TRUNCATE keeps 3 rows", load_trunc, check=lambda v: v == 3)
    return s.result()


@feature("load job: CSV from local file")
def f_load_csv():
    s = steps()
    path = f"{RUN_DIR}/load.csv"
    with open(path, "w") as fh:
        fh.write("id,name,amount,day\n1,alpha,10.5,2026-01-01\n2,\"beta, inc\",20,2026-01-02\n3,gamma,,2026-01-03\n")
    tid = f"{PROJECT}.{DS}.load_csv"
    cfg = bigquery.LoadJobConfig(source_format=bigquery.SourceFormat.CSV, skip_leading_rows=1,
                                 schema=[F("id", "INT64"), F("name", "STRING"), F("amount", "NUMERIC"), F("day", "DATE")])

    def load(c, t):
        with open(path, "rb") as fh:
            job = CLIENT.load_table_from_file(fh, t, job_config=c, num_retries=1)
        job.result(timeout=60)
        return job.output_rows
    s("load (explicit schema)", lambda: load(cfg, tid))
    s("values", lambda: q1(f"SELECT id, name, amount, day FROM `{tid}` ORDER BY id"),
      check=lambda v: len(v) == 3 and v[1]["name"] == "beta, inc" and v[2]["amount"] is None and v[0]["amount"] == decimal.Decimal("10.5"))
    tid2 = f"{PROJECT}.{DS}.load_csv_auto"
    cfg2 = bigquery.LoadJobConfig(source_format=bigquery.SourceFormat.CSV, skip_leading_rows=1, autodetect=True)
    s("load (autodetect)", lambda: load(cfg2, tid2))
    s("autodetected schema", lambda: _flat_schema(CLIENT.get_table(tid2).schema))
    return s.result()


@feature("basic SELECT (WHERE/ORDER BY/LIMIT/default dataset)")
def f_basic_select():
    s = steps()
    s("filtered", lambda: q1("SELECT customer_id, name FROM `test.shop.customers` WHERE country = 'US' ORDER BY customer_id LIMIT 5"),
      check=lambda v: [r["name"] for r in v] == ["alice", "carol"])
    s("unqualified dataset.table", lambda: q1("SELECT COUNT(*) c FROM shop.orders")[0]["c"], check=lambda v: v == 8)
    s("default_dataset in job config", lambda: q1("SELECT COUNT(*) c FROM customers",
                                                   default_dataset=f"{PROJECT}.shop")[0]["c"], check=lambda v: v == 6)
    s("SELECT * EXCEPT/REPLACE", lambda: list(q1("SELECT * EXCEPT(email, home) REPLACE(UPPER(name) AS name) FROM shop.customers WHERE customer_id=1")[0].keys()),
      check=lambda v: "email" not in v and "name" in v)
    s("query_and_wait (jobs.query fast path)", lambda: [dict(r) for r in CLIENT.query_and_wait("SELECT 1 AS x, 'a' AS y")],
      check=lambda v: v == [{"x": 1, "y": "a"}])
    s("ARRAY/STRUCT literals", lambda: q1("SELECT [1,2,3] AS arr, STRUCT(1 AS a, 'x' AS b) AS st")[0],
      check=lambda v: v["arr"] == [1, 2, 3] and v["st"] == {"a": 1, "b": "x"})
    return s.result()


@feature("type round-trip of literals (NUMERIC, BIGNUMERIC, TIMESTAMP, DATETIME, TIME, BYTES, GEOGRAPHY, JSON, INTERVAL, RANGE)")
def f_types():
    return battery([
        ("NUMERIC", "NUMERIC '123.456789'", decimal.Decimal("123.456789")),
        ("BIGNUMERIC", "BIGNUMERIC '1234567890.12345678901234567890123456789'", decimal.Decimal("1234567890.12345678901234567890123456789")),
        ("TIMESTAMP", "TIMESTAMP '2026-01-02 03:04:05.123456 UTC'", dt.datetime(2026, 1, 2, 3, 4, 5, 123456, tzinfo=UTC)),
        ("DATETIME", "DATETIME '2026-01-02 03:04:05'", dt.datetime(2026, 1, 2, 3, 4, 5)),
        ("TIME", "TIME '12:34:56'", dt.time(12, 34, 56)),
        ("DATE", "DATE '2026-01-02'", dt.date(2026, 1, 2)),
        ("BYTES", "b'hello'", b"hello"),
        ("GEOGRAPHY", "ST_GEOGPOINT(1, 2)", "POINT(1 2)"),
        ("JSON", "JSON '{\"a\": [1, 2]}'", {"a": [1, 2]}),
        ("INTERVAL", "INTERVAL 1 DAY", lambda v: v is not None),
        ("RANGE<DATE>", "RANGE(DATE '2026-01-01', DATE '2026-02-01')", lambda v: v is not None),
        ("FLOAT64 NaN/Inf", "SELECT [CAST('inf' AS FLOAT64), CAST('-inf' AS FLOAT64)] AS v", lambda v: v == [float("inf"), float("-inf")]),
        ("INT64 max", "9223372036854775807", 9223372036854775807),
    ])


@feature("aggregates (COUNT/SUM/AVG/COUNTIF/ARRAY_AGG/STRING_AGG/HAVING)")
def f_aggregates():
    s = steps()
    s("group by + having", lambda: q1("""
        SELECT country, COUNT(*) c, COUNTIF(vip) v, ARRAY_AGG(name ORDER BY name) names,
               STRING_AGG(name, ',' ORDER BY name) s
        FROM shop.customers GROUP BY country HAVING c >= 2 ORDER BY country"""),
      check=lambda v: [(r["country"], r["c"], r["v"], r["s"]) for r in v] == [("BR", 2, 0, "bob,erin"), ("US", 2, 1, "alice,carol")])
    s("NUMERIC SUM/AVG", lambda: q1("SELECT SUM(amount) s, AVG(amount) a, MIN(amount) mn, MAX(amount) mx FROM shop.orders")[0],
      check=lambda v: v["s"] == decimal.Decimal("1603.24") and v["mx"] == decimal.Decimal("999.99"))
    s("LOGICAL_AND/BIT_OR/ANY_VALUE/COUNT DISTINCT", lambda: q1(
        "SELECT LOGICAL_AND(amount > 0) la, BIT_OR(order_id) bo, COUNT(DISTINCT customer_id) cd FROM shop.orders")[0],
      check=lambda v: v["la"] is True and v["bo"] == 15 and v["cd"] == 5)
    s("GROUP BY ROLLUP", lambda: q1("SELECT country, COUNT(*) c FROM shop.customers GROUP BY ROLLUP(country) ORDER BY country NULLS FIRST")[0],
      check=lambda v: v["country"] is None and v["c"] == 6)
    return s.result()


@feature("JOINs (INNER/LEFT/FULL/CROSS/USING, cross-project)")
def f_joins():
    s = steps()
    s("LEFT JOIN USING + agg", lambda: q1("""
        SELECT c.name, COALESCE(SUM(o.amount), 0) total FROM shop.customers c
        LEFT JOIN shop.orders o USING (customer_id) GROUP BY c.name ORDER BY c.name"""),
      check=lambda v: len(v) == 6 and v[-1]["name"] == "frank" and v[-1]["total"] == 0)
    s("INNER JOIN ON", lambda: q1("SELECT COUNT(*) c FROM shop.orders o JOIN shop.customers c ON o.customer_id = c.customer_id")[0]["c"],
      check=lambda v: v == 8)
    s("FULL OUTER JOIN", lambda: q1("""
        SELECT COUNT(*) c FROM (SELECT 1 k UNION ALL SELECT 2) a FULL OUTER JOIN (SELECT 2 k UNION ALL SELECT 3) b USING (k)""")[0]["c"],
      check=lambda v: v == 3)
    s("CROSS JOIN", lambda: q1("SELECT COUNT(*) c FROM shop.customers CROSS JOIN shop.orders")[0]["c"], check=lambda v: v == 48)
    s("cross-project JOIN", lambda: q1("""
        SELECT c.name, f.currency FROM shop.customers c JOIN `other-proj.ext.fx_rates` f USING (country) ORDER BY c.customer_id"""),
      check=lambda v: len(v) == 6 and v[0]["currency"] == "USD")
    return s.result()


@feature("window functions")
def f_window():
    s = steps()
    rows = s("ROW_NUMBER/SUM OVER ROWS/LAG/RANK", lambda: q1("""
        SELECT order_id, customer_id, amount,
          ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY created_at) rn,
          SUM(amount) OVER (PARTITION BY customer_id ORDER BY created_at ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) running,
          LAG(amount) OVER (PARTITION BY customer_id ORDER BY created_at) prev,
          RANK() OVER (ORDER BY amount DESC) rk,
          NTILE(2) OVER (ORDER BY order_id) nt,
          FIRST_VALUE(order_id) OVER (PARTITION BY customer_id ORDER BY created_at DESC) last_order
        FROM shop.orders ORDER BY order_id"""))
    if rows:
        r2 = rows[1]
        s("values", lambda: (r2["rn"], r2["running"], r2["prev"], rows[4]["rk"]),
          check=lambda v: v == (2, decimal.Decimal("155.5"), decimal.Decimal("120.5"), 1))
    s("RANGE window + PERCENTILE_CONT", lambda: q1("""
        SELECT PERCENTILE_CONT(x, 0.5) OVER () p, SUM(x) OVER (ORDER BY x RANGE BETWEEN 1 PRECEDING AND CURRENT ROW) r
        FROM UNNEST([1,2,3,4]) x ORDER BY x"""), check=lambda v: v[0]["p"] == 2.5 and v[3]["r"] == 7)
    return s.result()


@feature("QUALIFY")
def f_qualify():
    s = steps()
    s("with WHERE", lambda: q1("""SELECT customer_id, order_id FROM shop.orders WHERE TRUE
        QUALIFY ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY amount DESC) = 1 ORDER BY customer_id"""),
      check=lambda v: [r["order_id"] for r in v] == [1, 3, 4, 5, 7])
    s("without WHERE/GROUP BY", lambda: q1("""SELECT customer_id, order_id FROM shop.orders
        QUALIFY ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY amount DESC) = 1 ORDER BY customer_id"""),
      check=lambda v: len(v) == 5)
    # GOTCHA (goccy #502): a whole-table OVER () window fails without a WHERE clause; WHERE TRUE avoids it
    s("whole-table OVER () without WHERE", lambda: q1("""SELECT order_id FROM shop.orders
        QUALIFY amount = MAX(amount) OVER ()"""), check=lambda v: [r["order_id"] for r in v] == [5])
    return s.result()


@feature("UNNEST of ARRAY<STRUCT> (+ WITH OFFSET, correlated)")
def f_unnest():
    s = steps()
    s("table column", lambda: q1("""SELECT o.order_id, i.sku, i.qty, off FROM shop.orders o, UNNEST(o.items) i WITH OFFSET off
        ORDER BY o.order_id, off"""), check=lambda v: len(v) == 10 and v[1]["sku"] == "B2" and v[1]["off"] == 1)
    s("literal array of structs", lambda: q1("SELECT a, b FROM UNNEST([STRUCT(1 AS a, 'x' AS b), (2, 'y')]) ORDER BY a"),
      check=lambda v: v == [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}])
    s("ARRAY subquery + EXISTS", lambda: q1("""SELECT order_id, ARRAY(SELECT sku FROM UNNEST(items) ORDER BY sku) skus
        FROM shop.orders WHERE EXISTS(SELECT 1 FROM UNNEST(items) WHERE qty >= 3) ORDER BY order_id"""),
      check=lambda v: [r["order_id"] for r in v] == [4, 6])
    s("TO_JSON_STRING(items) keeps STRUCT field order", lambda: [r["j"] for r in q1(
        "SELECT TO_JSON_STRING(items) j FROM shop.orders ORDER BY order_id")],
      check=lambda v: all(x.find('"sku"') < x.find('"qty"') < x.find('"price"') for x in v if x != "[]"))
    return s.result()


@feature("JSON functions")
def f_json():
    return battery([
        ("JSON_VALUE on JSON col", "SELECT JSON_VALUE(attrs, '$.channel') AS v FROM shop.orders WHERE order_id = 1", "web"),
        ("JSON_QUERY", "SELECT TO_JSON_STRING(JSON_QUERY(attrs, '$.tags')) AS v FROM shop.orders WHERE order_id = 1", '["new","promo"]'),
        ("field access attrs.channel", "SELECT STRING(attrs.channel) AS v FROM shop.orders WHERE order_id = 2", "app"),
        ("JSON_EXTRACT_SCALAR(string)", "JSON_EXTRACT_SCALAR('{\"a\":{\"b\":5}}', '$.a.b')", "5"),
        ("PARSE_JSON + subscript", "INT64(PARSE_JSON('{\"a\":[10,20]}').a[1])", 20),
        ("TO_JSON(STRUCT)", "TO_JSON_STRING(TO_JSON(STRUCT(1 AS x, 'y' AS z)))", '{"x":1,"z":"y"}'),
        ("JSON_TYPE", "JSON_TYPE(PARSE_JSON('[1]'))", "array"),
        ("LAX_INT64", "LAX_INT64(PARSE_JSON('\"10\"'))", 10),
        ("JSON_EXTRACT_ARRAY", "ARRAY_LENGTH(JSON_EXTRACT_ARRAY('[1,2,3]'))", 3),
        ("JSON_VALUE_ARRAY", "JSON_VALUE_ARRAY('[\"a\",\"b\"]')", ["a", "b"]),
        ("JSON_SET", "TO_JSON_STRING(JSON_SET(JSON '{\"a\":1}', '$.b', 2))", '{"a":1,"b":2}'),
        ("JSON_KEYS", "JSON_KEYS(JSON '{\"a\":1,\"b\":{\"c\":2}}')", lambda v: v is not None and "a" in v),
        ("JSON_OBJECT", "TO_JSON_STRING(JSON_OBJECT('a', 1))", '{"a":1}'),
        ("filter on JSON", "SELECT COUNT(*) AS v FROM shop.orders WHERE JSON_VALUE(attrs, '$.coupon') IS NOT NULL", 2),
    ])


@feature("date/time functions")
def f_datetime():
    return battery([
        ("DATE_TRUNC", "DATE_TRUNC(DATE '2026-03-15', MONTH)", dt.date(2026, 3, 1)),
        ("DATE_ADD month end", "DATE_ADD(DATE '2026-01-31', INTERVAL 1 MONTH)", dt.date(2026, 2, 28)),
        ("DATE_DIFF", "DATE_DIFF(DATE '2026-03-01', DATE '2026-01-01', DAY)", 59),
        ("DATE_DIFF WEEK", "DATE_DIFF(DATE '2026-12-19', DATE '2026-12-01', WEEK)", 2),
        ("FORMAT_DATE", "FORMAT_DATE('%Y/%m/%d', DATE '2026-01-02')", "2026/01/02"),
        ("PARSE_DATE", "PARSE_DATE('%Y%m%d', '20260102')", dt.date(2026, 1, 2)),
        ("EXTRACT DAYOFWEEK", "EXTRACT(DAYOFWEEK FROM DATE '2026-12-19')", 7),
        ("EXTRACT ISOWEEK", "EXTRACT(ISOWEEK FROM DATE '2026-12-19')", 51),
        ("TIMESTAMP_TRUNC", "TIMESTAMP_TRUNC(TIMESTAMP '2026-01-02 03:04:05+00', HOUR)", dt.datetime(2026, 1, 2, 3, 0, tzinfo=UTC)),
        ("TIMESTAMP_DIFF", "TIMESTAMP_DIFF(TIMESTAMP '2026-01-02', TIMESTAMP '2026-01-01', HOUR)", 24),
        ("FORMAT_TIMESTAMP tz", "FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%S', TIMESTAMP '2026-01-02 03:04:05+00', 'America/Sao_Paulo')", "2026-01-02T00:04:05"),
        ("DATETIME(ts, tz)", "DATETIME(TIMESTAMP '2026-01-02 03:04:05+00', 'Asia/Tokyo')", dt.datetime(2026, 1, 2, 12, 4, 5)),
        ("GENERATE_DATE_ARRAY", "GENERATE_DATE_ARRAY('2026-01-01', '2026-01-05', INTERVAL 2 DAY)", [dt.date(2026, 1, 1), dt.date(2026, 1, 3), dt.date(2026, 1, 5)]),
        ("LAST_DAY", "LAST_DAY(DATE '2026-02-10')", dt.date(2026, 2, 28)),
        ("UNIX_SECONDS", "UNIX_SECONDS(TIMESTAMP '2026-01-01 00:00:00+00')", 1767225600),
        ("TIME_ADD wrap", "TIME_ADD(TIME '23:30:00', INTERVAL 1 HOUR)", dt.time(0, 30)),
        ("CURRENT_DATE type", "CURRENT_DATE()", lambda v: isinstance(v, dt.date)),
        ("CURRENT_TIMESTAMP near now", "CURRENT_TIMESTAMP()", lambda v: abs((v - dt.datetime.now(UTC)).total_seconds()) < 120),
        ("DATE_BUCKET", "DATE_BUCKET(DATE '2026-01-17', INTERVAL 7 DAY)", lambda v: isinstance(v, dt.date)),
        ("TIMESTAMP_SECONDS", "TIMESTAMP_SECONDS(0)", dt.datetime(1970, 1, 1, tzinfo=UTC)),
        ("PARSE_TIMESTAMP %Ez", "PARSE_TIMESTAMP('%Y-%m-%d %H:%M:%E*S%Ez', '2026-01-02 03:04:05.5+02:00')", dt.datetime(2026, 1, 2, 1, 4, 5, 500000, tzinfo=UTC)),
        # GOTCHA (googlesqlite #107): zone-less timestamp *strings* are read as America/Los_Angeles, even with TZ=UTC
        ("CAST zone-less string AS TIMESTAMP is UTC", "UNIX_SECONDS(CAST('2026-01-01 00:00:00' AS TIMESTAMP))", 1767225600),
        ("zone-less string coerced in TIMESTAMP compare", "TIMESTAMP '2026-01-01 00:00:00+00' = '2026-01-01 00:00:00'", True),
    ])


@feature("SAFE. prefix and SAFE_* functions")
def f_safe():
    return battery([
        ("SAFE_CAST", "SAFE_CAST('abc' AS INT64)", lambda v: v is None),
        ("SAFE.PARSE_DATE", "SAFE.PARSE_DATE('%Y-%m-%d', 'nope')", lambda v: v is None),
        ("SAFE_DIVIDE", "SAFE_DIVIDE(1, 0)", lambda v: v is None),
        ("SAFE.SQRT(-1)", "SAFE.SQRT(-1)", lambda v: v is None),
        ("SAFE_ADD overflow", "SAFE_ADD(9223372036854775807, 1)", lambda v: v is None),
        ("SAFE.PARSE_JSON", "SAFE.PARSE_JSON('{bad')", lambda v: v is None),
        ("SAFE.SUBSTR", "SAFE.SUBSTR('abc', 1, -1)", lambda v: v is None),
        ("SAFE_CAST ok", "SAFE_CAST('42' AS INT64)", 42),
        ("SAFE_OFFSET", "[1,2,3][SAFE_OFFSET(10)]", lambda v: v is None),
        ("unsafe CAST raises error", "CAST('abc' AS INT64)", EXPECT_ERROR),
    ])


@feature("REGEXP functions")
def f_regexp():
    return battery([
        ("REGEXP_CONTAINS", "REGEXP_CONTAINS('foo@bar.com', r'@bar\\.com$')", True),
        ("REGEXP_EXTRACT group", "REGEXP_EXTRACT('order-123-x', r'(\\d+)')", "123"),
        ("REGEXP_EXTRACT_ALL", "REGEXP_EXTRACT_ALL('a1b22c333', r'\\d+')", ["1", "22", "333"]),
        ("REGEXP_REPLACE backrefs", "REGEXP_REPLACE('2026-12-19', r'(\\d+)-(\\d+)-(\\d+)', r'\\3/\\2/\\1')", "19/12/2026"),
        ("REGEXP_INSTR", "REGEXP_INSTR('abcabc', 'c')", 3),
        ("REGEXP_SUBSTR", "REGEXP_SUBSTR('abc123', '[0-9]+')", "123"),
        ("RE2 named class", "REGEXP_CONTAINS('abc', r'^[[:alpha:]]+$')", True),
        ("on table", "SELECT COUNT(*) AS v FROM shop.customers WHERE REGEXP_CONTAINS(email, r'\\.com$')", 3),
    ])


@feature("approximate aggregates (APPROX_COUNT_DISTINCT/QUANTILES/TOP_COUNT, HLL_COUNT)")
def f_approx():
    return battery([
        ("APPROX_COUNT_DISTINCT", "SELECT APPROX_COUNT_DISTINCT(x) AS v FROM UNNEST(GENERATE_ARRAY(1, 1000)) x", lambda v: 980 <= v <= 1020),
        ("APPROX_QUANTILES", "SELECT APPROX_QUANTILES(x, 4) AS v FROM UNNEST(GENERATE_ARRAY(1, 1000)) x", lambda v: len(v) == 5 and v[0] == 1 and v[-1] == 1000),
        ("APPROX_TOP_COUNT", "SELECT APPROX_TOP_COUNT(x, 2) AS v FROM UNNEST(['a','a','b','c','a','b']) x",
         [{"value": "a", "count": 3}, {"value": "b", "count": 2}]),
        ("APPROX_TOP_SUM", "SELECT APPROX_TOP_SUM(x, w, 1) AS v FROM UNNEST([STRUCT('a' AS x, 5 AS w), ('b', 7)])", [{"value": "b", "sum": 7}]),
        ("HLL_COUNT.MERGE(INIT)", "SELECT HLL_COUNT.MERGE(s) AS v FROM (SELECT HLL_COUNT.INIT(x) s FROM UNNEST(GENERATE_ARRAY(1, 1000)) x)", lambda v: 950 <= v <= 1050),
    ])


@feature("PIVOT / UNPIVOT")
def f_pivot():
    s = steps()
    s("PIVOT", lambda: q1("""SELECT * FROM (SELECT customer_id, status, amount FROM shop.orders)
        PIVOT (SUM(amount) FOR status IN ('paid', 'refunded', 'pending')) ORDER BY customer_id"""),
      check=lambda v: len(v) == 5 and v[0]["paid"] == decimal.Decimal("120.5") and v[0]["refunded"] == decimal.Decimal("35"))
    s("UNPIVOT", lambda: q1("""SELECT * FROM (SELECT 1 AS id, 10 AS q1, 20 AS q2)
        UNPIVOT (sales FOR quarter IN (q1, q2)) ORDER BY quarter"""),
      check=lambda v: [(r["quarter"], r["sales"]) for r in v] == [("q1", 10), ("q2", 20)])
    return s.result()


@feature("CTEs and recursive CTEs")
def f_cte():
    s = steps()
    s("WITH chain", lambda: q1("WITH a AS (SELECT 1 x), b AS (SELECT x + 1 y FROM a) SELECT y FROM b")[0]["y"], check=lambda v: v == 2)
    s("WITH RECURSIVE sum 1..10", lambda: q1("""WITH RECURSIVE r AS (SELECT 1 AS n UNION ALL SELECT n + 1 FROM r WHERE n < 10)
        SELECT SUM(n) AS s FROM r""")[0]["s"], check=lambda v: v == 55)
    s("WITH RECURSIVE hierarchy", lambda: q1("""WITH RECURSIVE emp AS (
          SELECT * FROM UNNEST([STRUCT(1 AS id, CAST(NULL AS INT64) AS mgr), (2, 1), (3, 2), (4, 2)])),
        chain AS (SELECT id, 0 AS depth FROM emp WHERE mgr IS NULL
                  UNION ALL SELECT e.id, c.depth + 1 FROM emp e JOIN chain c ON e.mgr = c.id)
        SELECT MAX(depth) AS d, COUNT(*) AS c FROM chain""")[0], check=lambda v: v == {"d": 2, "c": 4})
    return s.result()


@feature("DML INSERT/UPDATE/DELETE/MERGE (+affected rows, TRUNCATE)")
def f_dml():
    s = steps()
    t = f"`{PROJECT}.{DS}.dml_t`"
    s("CREATE TABLE", lambda: q1(f"CREATE TABLE {t} (id INT64, v STRING, n INT64)"))
    s("INSERT VALUES", lambda: q(f"INSERT INTO {t} (id, v, n) VALUES (1,'a',10),(2,'b',20),(3,'c',30)")[1].num_dml_affected_rows,
      check=lambda v: v == 3)
    s("UPDATE", lambda: q(f"UPDATE {t} SET n = n + 1 WHERE id >= 2")[1].num_dml_affected_rows, check=lambda v: v == 2)
    s("DELETE", lambda: q(f"DELETE FROM {t} WHERE id = 1")[1].num_dml_affected_rows, check=lambda v: v == 1)
    s("MERGE", lambda: q(f"""MERGE {t} T USING (SELECT 2 AS id, 'bb' AS v, 0 AS n UNION ALL SELECT 4, 'd', 40) S
        ON T.id = S.id WHEN MATCHED THEN UPDATE SET v = S.v
        WHEN NOT MATCHED THEN INSERT (id, v, n) VALUES (S.id, S.v, S.n)""")[1].num_dml_affected_rows, check=lambda v: v == 2)
    s("MERGE from a plain table source", lambda: (q1(f"CREATE TABLE `{PROJECT}.{DS}.dml_src` AS SELECT 2 AS id, 'bb' AS v, 0 AS n UNION ALL SELECT 4, 'd', 40"),
                                                  q(f"""MERGE {t} T USING `{PROJECT}.{DS}.dml_src` S ON T.id = S.id WHEN MATCHED THEN UPDATE SET v = S.v
        WHEN NOT MATCHED THEN INSERT (id, v, n) VALUES (S.id, S.v, S.n)"""))[1][1].statement_type)
    s("final state", lambda: [tuple(r.values()) for r in q1(f"SELECT id, v, n FROM {t} ORDER BY id")],
      check=lambda v: v == [(2, "bb", 21), (3, "c", 31), (4, "d", 40)])
    s("INSERT SELECT", lambda: q(f"INSERT INTO {t} SELECT id + 100, v, n FROM {t}")[1].num_dml_affected_rows, check=lambda v: v == 3)
    s("MERGE ... WHEN NOT MATCHED BY SOURCE THEN DELETE", lambda: q(f"""MERGE {t} T USING (SELECT 2 AS id) S ON T.id = S.id
        WHEN NOT MATCHED BY SOURCE AND T.id > 100 THEN DELETE""")[1].num_dml_affected_rows, check=lambda v: v == 3)
    s("dml_stats", lambda: (lambda j: (j.statement_type, j.dml_stats and j.dml_stats.updated_row_count))(
        q(f"UPDATE {t} SET n = 0 WHERE id = 2")[1]), check=lambda v: v[0] == "UPDATE")
    s("TRUNCATE TABLE", lambda: (q1(f"TRUNCATE TABLE {t}"), q1(f"SELECT COUNT(*) c FROM {t}")[0]["c"])[1], check=lambda v: v == 0)
    return s.result()


@feature("DDL: CTAS, CREATE OR REPLACE, IF NOT EXISTS, CREATE VIEW, ALTER TABLE, DROP, CREATE SCHEMA")
def f_ddl():
    s = steps()
    ctas = f"`{PROJECT}.{DS}.ctas_t`"
    s("CTAS", lambda: (q1(f"CREATE TABLE {ctas} AS SELECT customer_id, name FROM shop.customers"),
                       CLIENT.get_table(f"{PROJECT}.{DS}.ctas_t").num_rows)[1], check=lambda v: v == 6)
    s("CREATE TABLE IF NOT EXISTS (exists)", lambda: q1(f"CREATE TABLE IF NOT EXISTS {ctas} (x INT64)"))
    s("CREATE OR REPLACE TABLE (new name)", lambda: q1(f"CREATE OR REPLACE TABLE `{PROJECT}.{DS}.cor_new` AS SELECT 1 AS x"))
    s("CREATE OR REPLACE TABLE (existing table)", lambda: (q1(f"CREATE TABLE `{PROJECT}.{DS}.cor_t` (id INT64, v STRING)"),
                                                           q1(f"CREATE OR REPLACE TABLE `{PROJECT}.{DS}.cor_t` AS SELECT 1 AS x, 'y' AS y"),
                                                           [f.name for f in CLIENT.get_table(f"{PROJECT}.{DS}.cor_t").schema])[2],
      check=lambda v: v == ["x", "y"])
    s("table still queryable after failed CREATE OR REPLACE", lambda: q1(f"SELECT * FROM `{PROJECT}.{DS}.cor_t`"))
    s("CREATE TABLE plain fails if exists (expect 409/400)", lambda: _expect_exc(lambda: q1(f"CREATE TABLE {ctas} (x INT64)"), Exception))
    view = f"`{PROJECT}.{DS}.v_paid`"
    s("CREATE VIEW", lambda: q1(f"CREATE VIEW {view} OPTIONS(description='paid orders') AS SELECT order_id, amount FROM shop.orders WHERE status = 'paid'"))
    s("query view", lambda: q1(f"SELECT COUNT(*) c FROM {view}")[0]["c"], check=lambda v: v == 5)
    s("view metadata", lambda: (lambda t: (t.table_type, (t.view_query or "")[:40], t.description))(CLIENT.get_table(f"{PROJECT}.{DS}.v_paid")),
      check=lambda v: v[0] == "VIEW" and v[1])
    s("CREATE OR REPLACE VIEW", lambda: q1(f"CREATE OR REPLACE VIEW {view} AS SELECT order_id FROM shop.orders"))
    s("ALTER TABLE ADD COLUMN", lambda: (q1(f"ALTER TABLE {ctas} ADD COLUMN z STRING"),
                                         [f.name for f in CLIENT.get_table(f"{PROJECT}.{DS}.ctas_t").schema])[1],
      check=lambda v: "z" in v)
    s("ALTER TABLE ADD COLUMN IF NOT EXISTS", lambda: q1(f"ALTER TABLE {ctas} ADD COLUMN IF NOT EXISTS z STRING"))
    s("ALTER TABLE SET OPTIONS(description)", lambda: (q1(f"ALTER TABLE {ctas} SET OPTIONS(description='hello')"),
                                                       CLIENT.get_table(f"{PROJECT}.{DS}.ctas_t").description)[1], check=lambda v: v == "hello")
    s("ALTER TABLE RENAME COLUMN", lambda: q1(f"ALTER TABLE {ctas} RENAME COLUMN y TO y2"))
    s("ALTER TABLE DROP COLUMN", lambda: (q1(f"ALTER TABLE {ctas} DROP COLUMN z"),
                                          [f.name for f in CLIENT.get_table(f"{PROJECT}.{DS}.ctas_t").schema])[1], check=lambda v: "z" not in v)
    s("ALTER COLUMN SET DATA TYPE (INT64->NUMERIC)", lambda: q1(f"ALTER TABLE {ctas} ALTER COLUMN x SET DATA TYPE NUMERIC"))
    s("ALTER TABLE RENAME TO", lambda: (q1(f"ALTER TABLE {ctas} RENAME TO ctas_t2"), CLIENT.get_table(f"{PROJECT}.{DS}.ctas_t2").table_id)[1])
    s("DROP TABLE", lambda: (q1(f"DROP TABLE `{PROJECT}.{DS}.ctas_t2`"),
                             _expect_exc(lambda: CLIENT.get_table(f"{PROJECT}.{DS}.ctas_t2"), gexc.NotFound))[1])
    s("DROP TABLE IF EXISTS (missing)", lambda: q1(f"DROP TABLE IF EXISTS `{PROJECT}.{DS}.nope_t`"))
    s("DROP VIEW", lambda: q1(f"DROP VIEW {view}"))
    s("CREATE SCHEMA / DROP SCHEMA", lambda: (q1(f"CREATE SCHEMA `{PROJECT}.ddl_schema` OPTIONS(location='US', description='x')"),
                                              CLIENT.get_dataset(f"{PROJECT}.ddl_schema").description,
                                              q1(f"DROP SCHEMA `{PROJECT}.ddl_schema` CASCADE"))[1], check=lambda v: v == "x")
    return s.result()


@feature("partitioned + clustered tables (DDL and API), partition filter, _PARTITIONTIME")
def f_partition():
    s = steps()
    t = f"{PROJECT}.{DS}.part_t"
    s("DDL PARTITION BY DATE(ts) CLUSTER BY", lambda: q1(f"""CREATE TABLE `{t}` (ts TIMESTAMP, cust INT64, amt NUMERIC)
        PARTITION BY DATE(ts) CLUSTER BY cust
        OPTIONS(description='p', labels=[('k','v')], partition_expiration_days=30, require_partition_filter=TRUE)"""))
    tb = s("get_table", lambda: CLIENT.get_table(t))
    if tb is not None:
        s("time_partitioning metadata", lambda: (tb.time_partitioning and tb.time_partitioning.type_,
                                                 tb.time_partitioning and tb.time_partitioning.field),
          check=lambda v: v == ("DAY", "ts"))
        s("clustering_fields", lambda: tb.clustering_fields, check=lambda v: v == ["cust"])
        s("description/labels from OPTIONS", lambda: (tb.description, tb.labels), check=lambda v: v == ("p", {"k": "v"}))
        s("require_partition_filter flag", lambda: tb.require_partition_filter, check=lambda v: v is True)
    s("insert", lambda: q(f"INSERT INTO `{t}` VALUES (TIMESTAMP '2026-01-01 10:00:00', 1, 5), (TIMESTAMP '2026-01-02 10:00:00', 2, 7)")[1].num_dml_affected_rows)
    s("query with partition filter", lambda: q1(f"SELECT SUM(amt) s FROM `{t}` WHERE DATE(ts) = '2026-01-02'")[0]["s"],
      check=lambda v: v == decimal.Decimal("7"))
    s("query WITHOUT partition filter is rejected (real BQ: 400 'Cannot query over table ... without a filter')",
      lambda: _expect_exc(lambda: q1(f"SELECT SUM(amt) s FROM `{t}`"), gexc.BadRequest))
    ti = f"{PROJECT}.{DS}.part_ing"
    s("ingestion-time PARTITION BY _PARTITIONDATE", lambda: q1(f"CREATE TABLE `{ti}` (x INT64) PARTITION BY _PARTITIONDATE"))
    s("insert + select _PARTITIONTIME/_PARTITIONDATE", lambda: (q1(f"INSERT INTO `{ti}` (x) VALUES (1)"),
                                                              q1(f"SELECT x, _PARTITIONTIME pt, _PARTITIONDATE pd FROM `{ti}`"))[1],
      check=lambda v: v and v[0]["pd"] is not None)
    s("integer RANGE_BUCKET partitioning", lambda: (q1(f"CREATE TABLE `{PROJECT}.{DS}.part_int` (k INT64) PARTITION BY RANGE_BUCKET(k, GENERATE_ARRAY(0, 100, 10))"),
                                                    (lambda tt: tt.range_partitioning and tt.range_partitioning.field)(CLIENT.get_table(f"{PROJECT}.{DS}.part_int")))[1],
      check=lambda v: v == "k")
    ta = bigquery.Table(f"{PROJECT}.{DS}.part_api", schema=[F("ts", "TIMESTAMP"), F("c", "STRING")])
    ta.time_partitioning = bigquery.TimePartitioning(type_=bigquery.TimePartitioningType.HOUR, field="ts")
    ta.clustering_fields = ["c"]
    s("API-created HOUR partition + clustering round-trip", lambda: (lambda tt: (tt.time_partitioning.type_, tt.time_partitioning.field, tt.clustering_fields))(
        CLIENT.create_table(ta)), check=lambda v: v == ("HOUR", "ts", ["c"]))
    s("INFORMATION_SCHEMA.PARTITIONS", lambda: q1(f"SELECT partition_id, total_rows FROM `{PROJECT}.{DS}.INFORMATION_SCHEMA.PARTITIONS` WHERE table_name='part_t' ORDER BY partition_id"))
    return s.result()


@feature("materialized views")
def f_mview():
    s = steps()
    base = f"`{PROJECT}.{DS}.mv_base`"
    mv = f"`{PROJECT}.{DS}.mv_totals`"
    s("base table", lambda: q1(f"CREATE TABLE {base} AS SELECT customer_id, amount FROM shop.orders"))
    s("CREATE MATERIALIZED VIEW", lambda: q1(f"CREATE MATERIALIZED VIEW {mv} AS SELECT customer_id, SUM(amount) total, COUNT(*) n FROM {base} GROUP BY customer_id"))
    s("query MV", lambda: q1(f"SELECT total FROM {mv} WHERE customer_id = 4")[0]["total"], check=lambda v: v == decimal.Decimal("1041.99"))
    s("table_type", lambda: CLIENT.get_table(f"{PROJECT}.{DS}.mv_totals").table_type, check=lambda v: v == "MATERIALIZED_VIEW")
    s("MV reflects base-table change (real BQ: always fresh)", lambda: (q1(f"INSERT INTO {base} VALUES (4, 1)"),
                                                                      q1(f"SELECT total FROM {mv} WHERE customer_id = 4")[0]["total"])[1],
      check=lambda v: v == decimal.Decimal("1042.99"))
    s("CALL BQ.REFRESH_MATERIALIZED_VIEW", lambda: q1(f"CALL BQ.REFRESH_MATERIALIZED_VIEW('{PROJECT}.{DS}.mv_totals')"))
    s("DROP MATERIALIZED VIEW", lambda: q1(f"DROP MATERIALIZED VIEW {mv}"))
    return s.result()


@feature("multi-statement scripts (DECLARE/SET/IF/LOOP/WHILE/FOR/EXECUTE IMMEDIATE/exceptions/transactions)")
def f_script():
    s = steps()
    s("DECLARE ... DEFAULT + top-level SET", lambda: q1("DECLARE i INT64 DEFAULT 1; SET i = i + 9; SELECT i AS v"), check=lambda v: v == [{"v": 10}])
    s("multi SELECT returns last result", lambda: q1("SELECT 1 AS v; SELECT 2 AS v"), check=lambda v: v == [{"v": 2}])
    s("IF ... THEN SELECT", lambda: q1("DECLARE i INT64 DEFAULT 3; IF i > 2 THEN SELECT 'big' AS v; ELSE SELECT 'small' AS v; END IF;"),
      check=lambda v: v == [{"v": "big"}])
    s("SET inside IF (var non-NULL)", lambda: q1("DECLARE i INT64 DEFAULT 0; IF TRUE THEN SET i = 5; END IF; SELECT i AS v"), check=lambda v: v == [{"v": 5}])
    s("LOOP with SET i = i + 1 / LEAVE", lambda: q1("""DECLARE i INT64 DEFAULT 0;
        LOOP SET i = i + 1; IF i >= 10 THEN LEAVE; END IF; END LOOP; SELECT i AS v"""), check=lambda v: v == [{"v": 10}])
    s("WHILE loop", lambda: q1("DECLARE i INT64 DEFAULT 0; WHILE i < 5 DO SET i = i + 1; END WHILE; SELECT i AS v"), check=lambda v: v == [{"v": 5}])
    s("FOR ... IN loop", lambda: q1("""DECLARE acc INT64 DEFAULT 0;
        FOR r IN (SELECT x FROM UNNEST([1,2,3]) x) DO SET acc = acc + r.x; END FOR;
        SELECT acc AS v"""), check=lambda v: v == [{"v": 6}])
    s("EXECUTE IMMEDIATE ... INTO ... USING", lambda: q1("""DECLARE out INT64;
        EXECUTE IMMEDIATE 'SELECT @a * 2' INTO out USING 21 AS a; SELECT out AS v"""), check=lambda v: v == [{"v": 42}])
    s("BEGIN ... EXCEPTION WHEN ERROR", lambda: q1("""BEGIN SELECT 1/0; EXCEPTION WHEN ERROR THEN
        SELECT 'caught' AS v; END"""), check=lambda v: v == [{"v": "caught"}])
    s("CREATE TEMP TABLE in script", lambda: q1("""CREATE TEMP TABLE tt AS SELECT 1 AS x UNION ALL SELECT 2;
        INSERT INTO tt VALUES (3); SELECT SUM(x) AS v FROM tt"""), check=lambda v: v == [{"v": 6}])
    t = f"`{PROJECT}.{DS}.txn_t`"
    s("BEGIN TRANSACTION / ROLLBACK", lambda: (q1(f"CREATE TABLE {t} (x INT64)"),
                                               q1(f"BEGIN TRANSACTION; INSERT INTO {t} VALUES (1); ROLLBACK TRANSACTION;"),
                                               q1(f"SELECT COUNT(*) c FROM {t}")[0]["c"])[2], check=lambda v: v == 0)
    s("BEGIN TRANSACTION / COMMIT", lambda: (q1(f"BEGIN TRANSACTION; INSERT INTO {t} VALUES (1); COMMIT TRANSACTION;"),
                                             q1(f"SELECT COUNT(*) c FROM {t}")[0]["c"])[1], check=lambda v: v == 1)
    s("system variable @@project_id", lambda: q1("SELECT @@project_id AS p"), check=lambda v: v == [{"p": PROJECT}])
    _, job = q("DECLARE x INT64 DEFAULT 1; SELECT x AS v; SELECT x + 1 AS v")
    s("script job statement_type / child jobs", lambda: (job.statement_type, job.num_child_jobs,
                                                         len(list(CLIENT.list_jobs(parent_job=job.job_id)))),
      check=lambda v: v[0] == "SCRIPT" and (v[1] or 0) >= 2)
    return s.result()


@feature("stored procedures (CREATE PROCEDURE / CALL, OUT params) + routines API")
def f_procs():
    s = steps()
    s("create table", lambda: q1(f"CREATE TABLE `{PROJECT}.{DS}.proc_t` (x INT64)"))
    s("CREATE PROCEDURE (IN param, DML body)", lambda: q1(f"""CREATE OR REPLACE PROCEDURE `{PROJECT}.{DS}.add_row`(x INT64)
        BEGIN INSERT INTO `{PROJECT}.{DS}.proc_t` (x) VALUES (x); END"""))
    s("CALL", lambda: q1(f"CALL `{PROJECT}.{DS}.add_row`(21)"))
    s("side effect visible", lambda: q1(f"SELECT COUNT(*) c, MAX(x) m FROM `{PROJECT}.{DS}.proc_t`")[0], check=lambda v: v == {"c": 1, "m": 21})
    s("CALL procedure that SELECTs returns rows", lambda: (q1(f"CREATE PROCEDURE `{PROJECT}.{DS}.sel`(x INT64) BEGIN SELECT x * 2 AS v; END"),
                                                          q1(f"CALL `{PROJECT}.{DS}.sel`(21)"))[1], check=lambda v: v == [{"v": 42}])
    s("CREATE PROCEDURE with OUT param", lambda: q1(f"CREATE PROCEDURE `{PROJECT}.{DS}.dbl`(x INT64, OUT y INT64) BEGIN SET y = x * 2; END"))
    s("CALL with OUT param propagates value", lambda: q1(f"DECLARE d INT64; CALL `{PROJECT}.{DS}.dbl`(21, d); SELECT d AS v"),
      check=lambda v: v == [{"v": 42}])
    s("routines.list", lambda: sorted(r.routine_id for r in CLIENT.list_routines(f"{PROJECT}.{DS}")))
    s("routines.get", lambda: CLIENT.get_routine(f"{PROJECT}.{DS}.add_row").type_)
    s("INFORMATION_SCHEMA.ROUTINES", lambda: q1(f"SELECT routine_name, routine_type FROM `{PROJECT}.{DS}.INFORMATION_SCHEMA.ROUTINES`"))
    return s.result()


@feature("UDFs: SQL (temp/persistent/templated), JavaScript (temp/persistent), table functions")
def f_udf():
    s = steps()
    s("temp SQL UDF", lambda: q1("CREATE TEMP FUNCTION add1(x INT64) AS (x + 1); SELECT add1(41) AS v"), check=lambda v: v == [{"v": 42}])
    s("persistent SQL UDF (created+called as `project.dataset.fn`)", lambda: (q1(f"CREATE FUNCTION `{PROJECT}.{DS}.mul`(x INT64, y INT64) RETURNS INT64 AS (x * y)"),
                                     q1(f"SELECT `{PROJECT}.{DS}.mul`(6, 7) AS v"))[1], check=lambda v: v == [{"v": 42}])
    s("same UDF called as dataset.fn (unquoted)", lambda: q1(f"SELECT {DS}.mul(6, 7) AS v"), check=lambda v: v == [{"v": 42}])
    s("templated ANY TYPE UDF", lambda: q1("CREATE TEMP FUNCTION ident(x ANY TYPE) AS (x); SELECT ident('a') AS a, ident(1) AS b"),
      check=lambda v: v == [{"a": "a", "b": 1}])
    s("temp JS UDF", lambda: q1('CREATE TEMP FUNCTION js_double(x FLOAT64) RETURNS FLOAT64 LANGUAGE js AS r"""return x * 2;"""; SELECT js_double(21) AS v'),
      check=lambda v: v == [{"v": 42.0}])
    s("JS UDF with STRUCT/ARRAY", lambda: q1('''CREATE TEMP FUNCTION js_sum(a ARRAY<INT64>) RETURNS INT64 LANGUAGE js AS r"""
        return a.reduce((p, c) => p + Number(c), 0);"""; SELECT js_sum([1,2,3]) AS v'''), check=lambda v: v == [{"v": 6}])
    s("persistent JS UDF", lambda: (q1(f'CREATE FUNCTION `{PROJECT}.{DS}.js_up`(x STRING) RETURNS STRING LANGUAGE js AS r"""return x.toUpperCase();"""'),
                                    q1(f"SELECT `{PROJECT}.{DS}.js_up`('abc') AS v"))[1], check=lambda v: v == [{"v": "ABC"}])
    s("table function (TVF)", lambda: (q1(f"""CREATE TABLE FUNCTION `{PROJECT}.{DS}.big_orders`(min_amt NUMERIC) AS
        SELECT order_id FROM `test.shop.orders` WHERE amount >= min_amt"""),
                                        q1(f"SELECT COUNT(*) AS v FROM `{PROJECT}.{DS}.big_orders`(100)"))[1], check=lambda v: v == [{"v": 3}])
    s("UDF via routines.insert API", lambda: CLIENT.create_routine(bigquery.Routine(
        f"{PROJECT}.{DS}.api_add2", type_="SCALAR_FUNCTION", language="SQL", body="x + 2",
        arguments=[bigquery.RoutineArgument(name="x", data_type=bigquery.StandardSqlDataType(type_kind=bigquery.StandardSqlTypeNames.INT64))],
        return_type=bigquery.StandardSqlDataType(type_kind=bigquery.StandardSqlTypeNames.INT64))).routine_id)
    s("call API-created UDF", lambda: q1(f"SELECT `{PROJECT}.{DS}.api_add2`(40) AS v"), check=lambda v: v == [{"v": 42}])
    return s.result()


@feature("query parameters (named, positional, array, struct, typed)")
def f_params():
    s = steps()
    P = bigquery.ScalarQueryParameter
    s("named scalars", lambda: q1("SELECT @x + 1 AS v, @s AS s, @d AS d, @n AS n, @ts AS ts", params=[
        P("x", "INT64", 41), P("s", "STRING", "hi"), P("d", "DATE", dt.date(2026, 1, 1)),
        P("n", "NUMERIC", decimal.Decimal("1.23")), P("ts", "TIMESTAMP", dt.datetime(2026, 1, 1, tzinfo=UTC))]),
      check=lambda v: v[0]["v"] == 42 and v[0]["s"] == "hi" and v[0]["d"] == dt.date(2026, 1, 1) and v[0]["n"] == decimal.Decimal("1.23"))
    s("positional", lambda: q1("SELECT ? + ? AS v", params=[P(None, "INT64", 40), P(None, "INT64", 2)]), check=lambda v: v == [{"v": 42}])
    s("array param + IN UNNEST", lambda: q1("SELECT COUNT(*) AS v FROM shop.customers WHERE country IN UNNEST(@cs)",
                                            params=[bigquery.ArrayQueryParameter("cs", "STRING", ["US", "BR"])]), check=lambda v: v == [{"v": 4}])
    s("struct param", lambda: q1("SELECT @st.a AS a, @st.b AS b", params=[bigquery.StructQueryParameter(
        "st", P("a", "INT64", 1), P("b", "STRING", "x"))]), check=lambda v: v == [{"a": 1, "b": "x"}])
    s("param in WHERE on table", lambda: q1("SELECT name FROM shop.customers WHERE country = @c ORDER BY name",
                                            params=[P("c", "STRING", "BR")]), check=lambda v: [r["name"] for r in v] == ["bob", "erin"])
    s("NULL typed param", lambda: q1("SELECT @x IS NULL AS v", params=[P("x", "INT64", None)]), check=lambda v: v == [{"v": True}])
    s("missing param -> error (real BQ: 400 'Query parameter ... not found')", lambda: _expect_exc(
        lambda: q1("SELECT @nope AS v"), gexc.BadRequest))
    return s.result()


@feature("INFORMATION_SCHEMA (SCHEMATA, TABLES, COLUMNS, TABLE_OPTIONS, VIEWS, COLUMN_FIELD_PATHS, JOBS, JOBS_BY_PROJECT)")
def f_infoschema():
    cases = [
        ("SCHEMATA (region-us)", "SELECT ARRAY_AGG(schema_name ORDER BY schema_name) AS v FROM `region-us`.INFORMATION_SCHEMA.SCHEMATA", lambda v: v and "shop" in v),
        ("SCHEMATA (project.region-us)", "SELECT ARRAY_AGG(schema_name ORDER BY schema_name) AS v FROM `test`.`region-us`.INFORMATION_SCHEMA.SCHEMATA", lambda v: v and "shop" in v),
        ("SCHEMATA (project.INFORMATION_SCHEMA)", "SELECT ARRAY_AGG(schema_name ORDER BY schema_name) AS v FROM `test`.INFORMATION_SCHEMA.SCHEMATA", lambda v: v and "shop" in v),
        ("TABLES", "SELECT ARRAY_AGG(STRUCT(table_name, table_type) ORDER BY table_name) AS v FROM `test.shop`.INFORMATION_SCHEMA.TABLES",
         lambda v: v and {"table_name": "orders", "table_type": "BASE TABLE"} in v),
        ("TABLES (region-us, all datasets)", "SELECT COUNT(*) AS v FROM `region-us`.INFORMATION_SCHEMA.TABLES", lambda v: v and v >= 5),
        ("COLUMNS data_type of ARRAY<STRUCT>", "SELECT data_type AS v FROM `test.shop`.INFORMATION_SCHEMA.COLUMNS WHERE table_name='orders' AND column_name='items'",
         "ARRAY<STRUCT<sku STRING, qty INT64, price FLOAT64>>"),
        ("COLUMNS is_nullable/ordinal", "SELECT ARRAY_AGG(STRUCT(column_name, is_nullable, ordinal_position) ORDER BY ordinal_position LIMIT 2) AS v FROM `test.shop`.INFORMATION_SCHEMA.COLUMNS WHERE table_name='orders'",
         lambda v: v and v[0]["column_name"] == "order_id" and v[0]["is_nullable"] == "NO"),
        ("TABLE_OPTIONS", "SELECT COUNT(*) AS v FROM `test.probe_ds`.INFORMATION_SCHEMA.TABLE_OPTIONS", lambda v: v is not None),
        ("VIEWS", "SELECT COUNT(*) AS v FROM `test.probe_ds`.INFORMATION_SCHEMA.VIEWS", lambda v: v is not None),
        ("COLUMN_FIELD_PATHS", "SELECT COUNT(*) AS v FROM `test.shop`.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS WHERE table_name='orders'", lambda v: v and v >= 10),
        ("JOBS_BY_PROJECT", "SELECT COUNT(*) AS v FROM `region-us`.INFORMATION_SCHEMA.JOBS_BY_PROJECT", lambda v: v and v > 0),
        ("JOBS", "SELECT COUNT(*) AS v FROM `region-us`.INFORMATION_SCHEMA.JOBS WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY)", lambda v: v and v > 0),
        ("TABLE_STORAGE", "SELECT COUNT(*) AS v FROM `region-us`.INFORMATION_SCHEMA.TABLE_STORAGE", lambda v: v is not None),
    ]
    return battery(cases)


@feature("dry_run (total_bytes_processed, schema, no side effects, validation)")
def f_dry_run():
    s = steps()
    cfg = dict(dry_run=True, use_query_cache=False)

    def dry(sql):
        job = CLIENT.query(sql, job_config=bigquery.QueryJobConfig(**cfg))
        return job
    j = s("dry run SELECT", lambda: dry("SELECT * FROM `test.shop.orders`"))
    if j is not None:
        s("total_bytes_processed > 0 (real BQ estimates bytes)", lambda: j.total_bytes_processed, check=lambda v: v is not None and v > 0)
        s("state DONE / no job persisted", lambda: (j.state, j.job_id))
        s("schema available", lambda: [f.name for f in (j.schema or [])], check=lambda v: "order_id" in v)
    s("dry run invalid SQL raises", lambda: _expect_exc(lambda: dry("SELEC 1"), gexc.BadRequest))
    s("dry run missing table raises NotFound", lambda: _expect_exc(lambda: dry("SELECT * FROM test.shop.nope"), gexc.NotFound))
    t = f"`{PROJECT}.{DS}.dry_t`"
    s("dry run DELETE does NOT mutate", lambda: (q1(f"CREATE TABLE {t} AS SELECT x FROM UNNEST([1,2,3]) x"),
                                                 dry(f"DELETE FROM {t} WHERE TRUE"),
                                                 q1(f"SELECT COUNT(*) c FROM {t}")[0]["c"])[2], check=lambda v: v == 3)
    s("dry run CREATE TABLE does NOT create", lambda: (dry(f"CREATE TABLE `{PROJECT}.{DS}.dry_created` (x INT64)"),
                                                       _expect_exc(lambda: CLIENT.get_table(f"{PROJECT}.{DS}.dry_created"), gexc.NotFound))[1])
    s("maximum_bytes_billed enforcement (real BQ: 400 bytesBilledLimitExceeded)", lambda: _expect_exc(
        lambda: q1("SELECT * FROM `test.shop.orders`", maximum_bytes_billed=1, use_query_cache=False), gexc.GoogleAPICallError))
    return s.result()


@feature("job statistics (bytes processed/billed, slot ms, cache hit, timestamps, referenced tables)")
def f_job_stats():
    s = steps()
    rows, job = q("SELECT * FROM `test.shop.orders`", use_query_cache=False)
    stats = {
        "total_bytes_processed": job.total_bytes_processed, "total_bytes_billed": job.total_bytes_billed,
        "slot_millis": job.slot_millis, "cache_hit": job.cache_hit, "statement_type": job.statement_type,
        "created": str(job.created), "started": str(job.started), "ended": str(job.ended),
        "referenced_tables": [str(t) for t in (job.referenced_tables or [])],
        "destination": str(job.destination), "location": job.location, "billing_tier": job.billing_tier,
        "total_rows": job.result().total_rows,
    }
    s("stats object", lambda: stats)
    s("bytes processed > 0", lambda: stats["total_bytes_processed"], check=lambda v: v is not None and v > 0)
    s("bytes billed >= 10MB min (real BQ on-demand)", lambda: stats["total_bytes_billed"], check=lambda v: v is not None and v >= 10 * 1024 * 1024)
    s("slot_millis present", lambda: stats["slot_millis"], check=lambda v: v is not None)
    s("timestamps sane (created<=started<=ended, year>=2026)", lambda: (job.created, job.started, job.ended),
      check=lambda v: all(x is not None and x.year >= 2026 for x in v) and v[0] <= v[1] <= v[2])
    s("referenced_tables", lambda: stats["referenced_tables"], check=lambda v: any("orders" in x for x in v))
    s("anonymous destination table", lambda: stats["destination"], check=lambda v: v and v != "None")
    _, j1 = q("SELECT COUNT(*) FROM `test.shop.customers` WHERE vip", use_query_cache=True)
    _, j2 = q("SELECT COUNT(*) FROM `test.shop.customers` WHERE vip", use_query_cache=True)
    s("second identical query cache_hit=True (real BQ)", lambda: (j1.cache_hit, j2.cache_hit), check=lambda v: v[1] is True)
    _, jd = q(f"CREATE TABLE `{PROJECT}.{DS}.stats_ddl` (x INT64)")
    s("DDL job: statement_type/ddl_operation_performed/ddl_target_table", lambda: (jd.statement_type, jd.ddl_operation_performed, str(jd.ddl_target_table)),
      check=lambda v: v[0] == "CREATE_TABLE" and v[1] == "CREATE")
    return s.result()


@feature("jobs API: list_jobs / get_job / cancel_job / custom job_id / labels")
def f_jobs_api():
    s = steps()
    _, job = q("SELECT 1 AS x", labels={"episode": "e1"})
    s("get_job", lambda: (lambda g: (g.state, g.job_type, g.labels))(CLIENT.get_job(job.job_id)),
      check=lambda v: v[0] == "DONE" and v[1] == "query")
    s("job labels round-trip", lambda: CLIENT.get_job(job.job_id).labels, check=lambda v: v == {"episode": "e1"})
    jobs = s("list_jobs(max_results=50)", lambda: [j.job_id for j in CLIENT.list_jobs(max_results=50)])
    if jobs:
        s("list contains latest job", lambda: job.job_id in jobs, check=lambda v: v)
        s("list order newest-first (real BQ)", lambda: jobs.index(job.job_id), check=lambda v: v <= 2)
    s("list_jobs(state_filter='done')", lambda: len(list(CLIENT.list_jobs(state_filter="done", max_results=10))), check=lambda v: v > 0)
    s("list_jobs(all_users=True)", lambda: len(list(CLIENT.list_jobs(all_users=True, max_results=10))), check=lambda v: v > 0)
    s("list_jobs(min_creation_time)", lambda: len(list(CLIENT.list_jobs(min_creation_time=dt.datetime.now(UTC) - dt.timedelta(minutes=30), max_results=10))),
      check=lambda v: v > 0)
    s("cancel_job on DONE job", lambda: CLIENT.cancel_job(job.job_id).state, check=lambda v: v == "DONE")
    jid = f"probe_job_{int(time.time() * 1000)}"
    s("custom job_id", lambda: CLIENT.query("SELECT 2 AS y", job_id=jid).result().total_rows, check=lambda v: v == 1)
    s("get custom job_id", lambda: CLIENT.get_job(jid).job_id, check=lambda v: v == jid)
    s("duplicate job_id -> 409 Conflict (real BQ)", lambda: _expect_exc(lambda: CLIENT.query("SELECT 3", job_id=jid).result(), gexc.Conflict))
    s("get_job missing -> NotFound", lambda: _expect_exc(lambda: CLIENT.get_job("does_not_exist_123"), gexc.NotFound))
    s("delete_job_metadata", lambda: CLIENT.delete_job_metadata(jid))
    s("BATCH priority", lambda: CLIENT.query("SELECT 1", job_config=bigquery.QueryJobConfig(priority="BATCH")).result().total_rows)
    return s.result()


@feature("table copy job (API) and COPY/CLONE/SNAPSHOT DDL")
def f_copy():
    s = steps()
    s("copy_table", lambda: CLIENT.copy_table("test.shop.customers", f"{PROJECT}.{DS}.cust_copy").result(timeout=30).state)
    s("CREATE TABLE ... COPY", lambda: q1(f"CREATE TABLE `{PROJECT}.{DS}.cust_copy2` COPY `test.shop.customers`"))
    s("CREATE TABLE ... CLONE", lambda: q1(f"CREATE TABLE `{PROJECT}.{DS}.cust_clone` CLONE `test.shop.customers`"))
    s("CREATE SNAPSHOT TABLE", lambda: q1(f"CREATE SNAPSHOT TABLE `{PROJECT}.{DS}.cust_snap` CLONE `test.shop.customers`"))
    s("workaround: CTAS copy", lambda: (q1(f"CREATE TABLE `{PROJECT}.{DS}.cust_ctas_copy` AS SELECT * FROM `test.shop.customers`"),
                                        CLIENT.get_table(f"{PROJECT}.{DS}.cust_ctas_copy").num_rows)[1], check=lambda v: v == 6)
    return s.result()


@feature("extract job (to gs://; STORAGE_EMULATOR_HOST points at a dead local port, no GCS emulator)", timeout=40)
def f_extract():
    s = steps()
    s("extract_table CSV", lambda: CLIENT.extract_table("test.shop.customers", "gs://probe-bucket/customers-*.csv").result(timeout=30).state)
    s("extract_table NDJSON", lambda: CLIENT.extract_table("test.shop.orders", "gs://probe-bucket/orders-*.json",
                                                           job_config=bigquery.ExtractJobConfig(destination_format="NEWLINE_DELIMITED_JSON")).result(timeout=30).state)
    s("EXPORT DATA statement", lambda: q1("EXPORT DATA OPTIONS(uri='gs://probe-bucket/exp-*.csv', format='CSV', overwrite=true) AS SELECT * FROM `test.shop.customers`"))
    s("load_table_from_uri gs://", lambda: CLIENT.load_table_from_uri("gs://probe-bucket/in.csv", f"{PROJECT}.{DS}.from_gcs",
                                                                      job_config=bigquery.LoadJobConfig(autodetect=True, source_format="CSV")).result(timeout=30).state)
    st, notes, det = s.result(extra="all GCS paths need a GCS emulator via STORAGE_EMULATOR_HOST (unset => emulator falls back to the REAL GCS with anonymous creds)")
    if st == "fails" and all("127.0.0.1:1" in b or "connection refused" in b.lower() or "connect" in b.lower() for b in s.bad[:2]):
        st = "untested"
    return st, notes, det


@feature("to_dataframe via REST (create_bqstorage_client=False)")
def f_df_rest():
    s = steps()
    df = s("query -> DataFrame", lambda: CLIENT.query("SELECT order_id, amount, created_at, items, attrs FROM shop.orders ORDER BY order_id").to_dataframe(create_bqstorage_client=False))
    if df is not None:
        s("shape/dtypes", lambda: (df.shape, {k: str(v) for k, v in df.dtypes.items()}), check=lambda v: v[0] == (8, 5))
        s("values", lambda: (str(df["amount"].iloc[0]), str(df["created_at"].iloc[0]), len(df["items"].iloc[0])),
          check=lambda v: decimal.Decimal(v[0]) == decimal.Decimal("120.5") and v[1].startswith("2026-06-01 10:00:00") and v[2] == 2)
    s("list_rows -> DataFrame", lambda: CLIENT.list_rows("test.shop.customers").to_dataframe(create_bqstorage_client=False).shape,
      check=lambda v: v == (6, 7))
    s("to_arrow", lambda: CLIENT.query("SELECT 1 AS x, 'a' AS y").to_arrow(create_bqstorage_client=False).num_rows, check=lambda v: v == 1)
    return s.result()


def _read_client(insecure=True):
    from google.cloud import bigquery_storage
    if insecure:
        import grpc
        from google.cloud.bigquery_storage_v1.services.big_query_read.transports import BigQueryReadGrpcTransport
        channel = grpc.insecure_channel(f"127.0.0.1:{GRPC_PORT}")
        return bigquery_storage.BigQueryReadClient(transport=BigQueryReadGrpcTransport(channel=channel))
    return bigquery_storage.BigQueryReadClient(client_options=ClientOptions(api_endpoint=f"127.0.0.1:{GRPC_PORT}"),
                                               credentials=AnonymousCredentials())


@feature("Storage Read API (gRPC) direct + to_dataframe(bqstorage_client=...)")
def f_storage_read():
    from google.cloud.bigquery_storage_v1 import types as bqs
    s = steps()
    rc = _read_client(insecure=True)
    calls = {"create_read_session": 0}
    orig = rc.create_read_session

    def spy(*a, **k):
        calls["create_read_session"] += 1
        return orig(*a, **k)
    rc.create_read_session = spy

    def direct(fmt):
        sess = rc.create_read_session(parent=f"projects/{PROJECT}", read_session=bqs.ReadSession(
            table=f"projects/{PROJECT}/datasets/shop/tables/orders", data_format=fmt), max_stream_count=1, timeout=20)
        reader = rc.read_rows(sess.streams[0].name, timeout=20)
        return [dict(r) for r in reader.rows(sess)]
    s("direct ReadSession ARROW", lambda: len(direct(bqs.DataFormat.ARROW)), check=lambda v: v == 8)
    s("direct ReadSession AVRO", lambda: len(direct(bqs.DataFormat.AVRO)), check=lambda v: v == 8)

    def direct_opts():
        sess = rc.create_read_session(parent=f"projects/{PROJECT}", read_session=bqs.ReadSession(
            table=f"projects/{PROJECT}/datasets/shop/tables/orders", data_format=bqs.DataFormat.ARROW,
            read_options=bqs.ReadSession.TableReadOptions(selected_fields=["order_id", "amount"], row_restriction="amount > 100")),
            max_stream_count=1, timeout=20)
        reader = rc.read_rows(sess.streams[0].name, timeout=20)
        return sorted(r["order_id"] for r in reader.rows(sess))
    s("selected_fields + row_restriction", direct_opts, check=lambda v: v == [1, 3, 5])
    before = calls["create_read_session"]
    s("list_rows().to_dataframe(bqstorage_client)", lambda: CLIENT.list_rows("test.shop.orders").to_dataframe(bqstorage_client=rc).shape,
      check=lambda v: v[0] == 8)
    s("...used Storage API", lambda: calls["create_read_session"] - before, check=lambda v: v >= 1)
    before = calls["create_read_session"]
    s("large query result -> to_dataframe(bqstorage_client) (page_size=100 forces Storage API)",
      lambda: CLIENT.query("SELECT x, MOD(x, 7) m FROM UNNEST(GENERATE_ARRAY(1, 5000)) x").result(page_size=100).to_dataframe(bqstorage_client=rc).shape,
      check=lambda v: v == (5000, 2))
    s("...used Storage API for query result", lambda: calls["create_read_session"] - before, check=lambda v: v >= 1)

    def readme_style():
        rc2 = _read_client(insecure=False)
        sess = rc2.create_read_session(parent=f"projects/{PROJECT}", read_session=bqs.ReadSession(
            table=f"projects/{PROJECT}/datasets/shop/tables/orders", data_format=bqs.DataFormat.ARROW),
            max_stream_count=1, timeout=10, retry=None)
        return len(sess.streams)
    s("README-style client (client_options api_endpoint + AnonymousCredentials, TLS)", readme_style)

    # AVRO path (needs fastavro) on a table declared with legacy type names (INTEGER/FLOAT/BOOLEAN)
    CLIENT.create_table(bigquery.Table(f"{PROJECT}.{DS}.legacy_names", schema=[F("a", "INTEGER"), F("b", "FLOAT"), F("c", "BOOLEAN"), F("d", "STRING")]))
    CLIENT.insert_rows_json(f"{PROJECT}.{DS}.legacy_names", [{"a": i, "b": i * 1.5, "c": i % 2 == 0, "d": f"r{i}"} for i in range(1, 6)])

    def avro(table, **ro):
        sess = rc.create_read_session(parent=f"projects/{PROJECT}", read_session=bqs.ReadSession(
            table=table, data_format=bqs.DataFormat.AVRO,
            read_options=bqs.ReadSession.TableReadOptions(**ro) if ro else None), max_stream_count=1, timeout=20)
        return [dict(r) for r in rc.read_rows(sess.streams[0].name, timeout=20).rows(sess)]
    s("AVRO ReadSession on legacy-typed table (INTEGER/FLOAT/BOOLEAN)", lambda: len(avro(f"projects/{PROJECT}/datasets/{DS}/tables/legacy_names")),
      check=lambda v: v == 5)
    s("AVRO selected_fields + row_restriction", lambda: sorted(r["a"] for r in avro(f"projects/{PROJECT}/datasets/{DS}/tables/legacy_names",
                                                                                     selected_fields=["a", "d"], row_restriction="a > 3")),
      check=lambda v: v == [4, 5])
    s("AVRO on YAML table with GEOGRAPHY column", lambda: len(avro(f"projects/{PROJECT}/datasets/shop/tables/customers")), check=lambda v: v == 6)
    return s.result(extra="client default for to_dataframe/to_arrow is ARROW")


@feature("result pagination (list_rows page_size, query page_size, max_results)")
def f_pagination():
    s = steps()
    t = f"{PROJECT}.{DS}.page_t"
    s("create 250-row table", lambda: q1(f"CREATE TABLE `{t}` AS SELECT x FROM UNNEST(GENERATE_ARRAY(1, 250)) x"))
    s("list_rows(page_size=100) pages", lambda: (lambda it: [len(list(p)) for p in it.pages])(CLIENT.list_rows(t, page_size=100)),
      check=lambda v: v == [100, 100, 50])
    s("list_rows(max_results=30)", lambda: len(list(CLIENT.list_rows(t, max_results=30))), check=lambda v: v == 30)
    s("list_rows(start_index=240)", lambda: [r["x"] for r in CLIENT.list_rows(t, start_index=240)], check=lambda v: len(v) == 10)
    res = s("query result(page_size=100) pages", lambda: (lambda it: [len(list(p)) for p in it.pages])(
        CLIENT.query(f"SELECT x FROM `{t}` ORDER BY x").result(page_size=100)), check=lambda v: v == [100, 100, 50])
    s("query result pages: no dup/missing rows", lambda: (lambda xs: (len(xs), len(set(xs)), min(xs), max(xs)))(
        [r["x"] for r in CLIENT.query(f"SELECT x FROM `{t}` ORDER BY x").result(page_size=70)]), check=lambda v: v == (250, 250, 1, 250))
    s("query_and_wait(max_results=30)", lambda: len(list(CLIENT.query_and_wait(f"SELECT x FROM `{t}`", max_results=30))), check=lambda v: v == 30)
    s("query_and_wait(page_size=100) total_rows", lambda: (lambda it: (it.total_rows, sum(1 for _ in it)))(
        CLIENT.query_and_wait(f"SELECT x FROM `{t}`", page_size=100)), check=lambda v: v == (250, 250))
    return s.result()


@feature("wildcard tables with _TABLE_SUFFIX")
def f_wildcard():
    s = steps()
    s("BETWEEN suffix filter", lambda: [(r["sfx"], r["c"]) for r in q1("""SELECT _TABLE_SUFFIX AS sfx, COUNT(*) c
        FROM `test.shop.events_*` WHERE _TABLE_SUFFIX BETWEEN '20260101' AND '20260102' GROUP BY sfx ORDER BY sfx""")],
      check=lambda v: v == [("20260101", 2), ("20260102", 3)])
    s("all shards", lambda: q1("SELECT COUNT(*) c FROM `test.shop.events_*`")[0]["c"], check=lambda v: v == 6)
    s("longer prefix events_2026010*", lambda: q1("SELECT COUNT(*) c FROM `test.shop.events_2026010*` WHERE _TABLE_SUFFIX = '3'")[0]["c"],
      check=lambda v: v == 1)
    return s.result()


@feature("labels and descriptions (dataset, table, column, view, job)")
def f_labels():
    s = steps()
    tid = f"{PROJECT}.{DS}.label_t"
    t = bigquery.Table(tid, schema=[F("a", "STRING", description="col a")])
    t.description = "table desc"
    t.labels = {"owner": "rl", "tier": "gold"}
    t.friendly_name = "Label table"
    s("create with desc/labels/friendly_name", lambda: CLIENT.create_table(t))
    g = s("read back", lambda: (lambda x: (x.description, x.labels, x.friendly_name, x.schema[0].description))(CLIENT.get_table(tid)),
          check=lambda v: v == ("table desc", {"owner": "rl", "tier": "gold"}, "Label table", "col a"))
    tb = CLIENT.get_table(tid)
    tb.description = "new desc"
    tb.labels = {"owner": "rl2", "tier": None}
    tb.expires = dt.datetime.now(UTC) + dt.timedelta(days=1)
    s("update_table(description, labels incl. delete, expires)", lambda: (lambda x: (x.description, x.labels, x.expires is not None))(
        CLIENT.update_table(tb, ["description", "labels", "expires"])), check=lambda v: v == ("new desc", {"owner": "rl2"}, True))
    s("list_tables shows labels", lambda: [x.labels for x in CLIENT.list_tables(f"{PROJECT}.{DS}") if x.table_id == "label_t"],
      check=lambda v: v == [{"owner": "rl2"}])
    s("filter datasets by label", lambda: [d.dataset_id for d in CLIENT.list_datasets(filter="labels.purpose:probe")],
      check=lambda v: v == [DS])
    return s.result()


@feature("schema update through the client (add column, relax mode, invalid changes rejected)")
def f_schema_update():
    s = steps()
    tid = f"{PROJECT}.{DS}.schema_t"
    s("create", lambda: CLIENT.create_table(bigquery.Table(tid, schema=[F("a", "INT64", mode="REQUIRED"), F("b", "STRING")])))
    tb = CLIENT.get_table(tid)
    tb.schema = list(tb.schema) + [F("c", "STRING"), F("d", "RECORD", fields=[F("x", "INT64")])]
    s("add NULLABLE columns incl. RECORD", lambda: [f.name for f in CLIENT.update_table(tb, ["schema"]).schema],
      check=lambda v: v == ["a", "b", "c", "d"])
    s("insert/query new column", lambda: (CLIENT.insert_rows_json(tid, [{"a": 1, "c": "new", "d": {"x": 5}}]),
                                          q1(f"SELECT c, d.x AS x FROM `{tid}`"))[1], check=lambda v: v == [{"c": "new", "x": 5}])
    tb = CLIENT.get_table(tid)
    tb.schema = [F("a", "INT64", mode="NULLABLE")] + list(tb.schema)[1:]
    s("relax REQUIRED -> NULLABLE", lambda: CLIENT.update_table(tb, ["schema"]).schema[0].mode, check=lambda v: v == "NULLABLE")
    tb = CLIENT.get_table(tid)
    tb.schema = list(tb.schema) + [F("e", "STRING", mode="REQUIRED")]
    s("add REQUIRED column rejected (real BQ: 400)", lambda: _expect_exc(lambda: CLIENT.update_table(tb, ["schema"]), gexc.BadRequest))
    tb = CLIENT.get_table(tid)
    tb.schema = [F("a", "STRING")] + list(tb.schema)[1:]
    s("change type INT64->STRING rejected (real BQ: 400)", lambda: _expect_exc(lambda: CLIENT.update_table(tb, ["schema"]), gexc.BadRequest))
    tb = CLIENT.get_table(tid)
    tb.schema = list(tb.schema)[:2]
    s("drop column via schema update rejected (real BQ: 400)", lambda: _expect_exc(lambda: CLIENT.update_table(tb, ["schema"]), gexc.BadRequest))
    return s.result()


@feature("stock Python client surfaces a failing query promptly (default retry settings)", timeout=60)
def f_stock_client_hang():
    code = (
        "import time\n"
        "from google.api_core.client_options import ClientOptions\n"
        "from google.auth.credentials import AnonymousCredentials\n"
        "from google.cloud import bigquery\n"
        f"c = bigquery.Client(project='{PROJECT}', credentials=AnonymousCredentials(), client_options=ClientOptions(api_endpoint='{ENDPOINT}'))\n"
        "t0 = time.time()\n"
        "try:\n"
        "    c.query('SELECT 1/0 AS v').result()\n"
        "    print('NOERROR', round(time.time()-t0, 1))\n"
        "except Exception as e:\n"
        "    print('RAISED', round(time.time()-t0, 1), type(e).__name__, str(e)[:200].replace(chr(10), ' '))\n"
    )
    try:
        out = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=30)
        return ("works", f"stock client: {out.stdout.strip()[:300]}", None)
    except subprocess.TimeoutExpired:
        return ("fails", "client.query('SELECT 1/0').result() with default settings still blocked after 30 s (subprocess killed): "
                "the emulator labels query errors reason='jobInternalError', which the stock client treats as transient and "
                "re-submits the query (job_retry deadline 2*(2*600 s) = 40 min). Workaround: client.query(..., job_retry=None) and "
                "retry=bigquery.DEFAULT_RETRY.with_deadline(N), or rewrite error reasons in a proxy", None)


# Expected real-BigQuery behavior (from the public error docs / observed API behavior).
ERROR_CASES = [
    ("bad SQL syntax", lambda: q1("SELEC 1"), 400, "invalidQuery", 'Syntax error: Unexpected identifier "SELEC" at [1:1]'),
    ("missing table in query", lambda: q1("SELECT * FROM `test.shop.nope`"), 404, "notFound",
     "Not found: Table test:shop.nope was not found in location US"),
    ("missing dataset in query", lambda: q1("SELECT * FROM `test.nope_ds.t`"), 404, "notFound",
     "Not found: Dataset test:nope_ds was not found in location US"),
    ("unknown column", lambda: q1("SELECT nope FROM `test.shop.customers`"), 400, "invalidQuery", "Unrecognized name: nope at [1:8]"),
    ("type mismatch", lambda: q1("SELECT 1 + 'a'"), 400, "invalidQuery",
     "No matching signature for operator + for argument types: INT64, STRING. Supported signatures: ..."),
    ("division by zero (runtime)", lambda: q1("SELECT 1 / 0"), 400, "invalidQuery", "division by zero: 1 / 0"),
    ("DELETE without WHERE", lambda: q1("DELETE FROM `test.shop.orders`"), 400, "invalidQuery", "DELETE must have a WHERE clause at [1:1]"),
    ("get_dataset missing", lambda: CLIENT.get_dataset("test.nope_ds"), 404, "notFound", "Not found: Dataset test:nope_ds"),
    ("get_table missing", lambda: CLIENT.get_table("test.shop.nope"), 404, "notFound", "Not found: Table test:shop.nope"),
    ("create duplicate dataset", lambda: CLIENT.create_dataset("test.shop"), 409, "duplicate", "Already Exists: Dataset test:shop"),
    ("create duplicate table", lambda: CLIENT.create_table(bigquery.Table("test.shop.customers", schema=[F("a", "STRING")])), 409, "duplicate",
     "Already Exists: Table test:shop.customers"),
    ("delete non-empty dataset w/o delete_contents", lambda: CLIENT.delete_dataset("test.shop"), 400, "resourceInUse",
     "Dataset test:shop is still in use"),
    ("delete missing table", lambda: CLIENT.delete_table("test.shop.nope"), 404, "notFound", "Not found: Table test:shop.nope"),
    ("insert_rows_json into missing table", lambda: CLIENT.insert_rows_json("test.shop.nope", [{"a": 1}]), 404, "notFound",
     "Not found: Table test:shop.nope"),
]


@feature("error fidelity vs real BigQuery (HTTP code, reason, message)")
def f_errors():
    details, matched_code, matched_reason, raised = [], 0, 0, 0
    for label, fn, code, reason, real_msg in ERROR_CASES:
        rec = {"case": label, "real_bq": {"http_code": code, "reason": reason, "message": real_msg}}
        try:
            fn()
            rec["emulator"] = "NO ERROR RAISED"
        except Exception as e:
            raised += 1
            info = api_error_info(e)
            rec["emulator"] = info
            if info.get("http_code") == code:
                matched_code += 1
            if reason in (info.get("reasons") or []):
                matched_reason += 1
        details.append(rec)
    n = len(ERROR_CASES)
    notes = f"{raised}/{n} raised; HTTP code matches real BQ in {matched_code}/{n}; reason matches in {matched_reason}/{n}. " + \
        " || ".join(f"{d['case']}: " + (d['emulator'] if isinstance(d['emulator'], str) else
                                        f"{d['emulator'].get('http_code')} {d['emulator'].get('reasons')} {d['emulator'].get('message', '')[:110]!r}")
                    for d in details)
    st = "works" if matched_code == n and matched_reason == n else ("partial" if raised else "fails")
    return st, notes, details


@feature("raw REST response shape vs real BigQuery (kind/id/etag/creationTime units/204)")
def f_rest_shape():
    s = steps()
    code, body, raw = rest("GET", f"/bigquery/v2/projects/{PROJECT}/datasets")
    s("datasets.list kind/id format ('test:shop' in real BQ)", lambda: (body.get("kind"), body["datasets"][0].get("id"), body["datasets"][0].get("kind"),
                                                                         body["datasets"][0].get("location")),
      check=lambda v: v[0] == "bigquery#datasetList" and ":" in (v[1] or ""))
    code, body, raw = rest("GET", f"/bigquery/v2/projects/{PROJECT}/datasets/shop/tables/orders")
    s("tables.get creationTime in ms", lambda: (body.get("creationTime"), body.get("lastModifiedTime"), body.get("numBytes"), body.get("location"), body.get("etag")),
      check=lambda v: v[0] and len(str(v[0])) >= 13)
    code, body, raw = rest("GET", f"/bigquery/v2/projects/{PROJECT}/datasets/shop")
    s("datasets.get creationTime in ms", lambda: (body.get("creationTime"), body.get("location"), body.get("etag"), body.get("kind")),
      check=lambda v: v[0] and len(str(v[0])) >= 13)
    code, body, raw = rest("POST", f"/bigquery/v2/projects/{PROJECT}/datasets", {"datasetReference": {"projectId": PROJECT, "datasetId": "shape_tmp"}})
    code2, body2, raw2 = rest("DELETE", f"/bigquery/v2/projects/{PROJECT}/datasets/shape_tmp")
    s("datasets.delete -> 204 empty body (real BQ)", lambda: (code2, raw2[:20]), check=lambda v: v[0] == 204 and v[1] == "")
    code, body, raw = rest("POST", f"/bigquery/v2/projects/{PROJECT}/queries", {"query": "SELECT 1 AS x", "useLegacySql": False})
    s("jobs.query response keys", lambda: sorted(body.keys()), check=lambda v: "kind" in v and "jobComplete" in v)
    code, body, raw = rest("POST", f"/bigquery/v2/projects/{PROJECT}/queries", {"query": "SELECT 1 AS x"})
    s("jobs.query without useLegacySql (real BQ default = legacy SQL)", lambda: (code, body.get("rows") if body else raw[:200]))
    code, body, raw = rest("POST", f"/bigquery/v2/projects/{PROJECT}/queries", {"query": "SELECT 1 AS x", "useLegacySql": True})
    s("legacy SQL query", lambda: (code, (body or {}).get("rows") or (body or {}).get("error", {}).get("message", raw[:200])))
    return s.result()


@feature("multiple projects in one emulator")
def f_multiproject():
    s = steps()
    s("projects.list", lambda: sorted(p.project_id for p in CLIENT.list_projects()), check=lambda v: v == ["other-proj", "test"])
    c2 = make_client(OTHER_PROJECT)
    s("list_datasets(other-proj)", lambda: [d.dataset_id for d in c2.list_datasets()], check=lambda v: v == ["ext"])
    s("query fully-qualified other project", lambda: q1("SELECT COUNT(*) c FROM `other-proj.ext.fx_rates`")[0]["c"], check=lambda v: v == 4)
    s("query from other-proj client w/ unqualified dataset", lambda: q1("SELECT COUNT(*) c FROM ext.fx_rates", client=c2)[0]["c"], check=lambda v: v == 4)
    s("create dataset in other-proj", lambda: c2.create_dataset("other-proj.created_by_probe").dataset_id)
    s("create dataset in UNDECLARED project (real BQ: 403/404)", lambda: make_client("brand-new-proj").create_dataset("brand-new-proj.ds_x").dataset_id)
    s("query in UNDECLARED project", lambda: q1("SELECT 1 AS v", client=make_client("ghost-proj")))
    s("same dataset name in two projects isolated", lambda: (c2.create_dataset("other-proj.shop"),
                                                             [t.table_id for t in c2.list_tables("other-proj.shop")])[1], check=lambda v: v == [])
    s("same dataset.table in two projects (other-proj.shop.orders, 1 row)", lambda: (
        c2.create_table(bigquery.Table("other-proj.shop.orders", schema=[F("x", "INT64")])),
        c2.insert_rows_json("other-proj.shop.orders", [{"x": 1}]))[1], check=lambda v: v == [])
    s("unqualified shop.orders from test still resolves to test.shop (cf. #470)", lambda: q1("SELECT COUNT(*) c FROM shop.orders")[0]["c"],
      check=lambda v: v == 8)
    return s.result()


@feature("8 concurrent queries (reads) + 8 concurrent writers")
def f_concurrency():
    s = steps()
    sql = "SELECT COUNT(*) c, SUM(x) sm FROM UNNEST(GENERATE_ARRAY(1, 200000)) x WHERE MOD(x, 7) = 0"
    clients = [make_client() for _ in range(8)]

    def one(i):
        t0 = time.monotonic()
        r = q1(sql, client=clients[i], use_query_cache=False)
        return r[0]["c"], time.monotonic() - t0
    t0 = time.monotonic()
    serial = [one(0) for _ in range(3)]
    t_single = (time.monotonic() - t0) / 3
    t0 = time.monotonic()
    with cf.ThreadPoolExecutor(8) as ex:
        par = list(ex.map(one, range(8)))
    t_par = time.monotonic() - t0
    s("8 concurrent reads correct", lambda: [c for c, _ in par], check=lambda v: all(c == 28571 for c in v))
    s("timing", lambda: {"single_query_s": round(t_single, 3), "8_concurrent_wall_s": round(t_par, 3),
                         "speedup_vs_serial": round(8 * t_single / t_par, 2)})
    tid = f"{PROJECT}.{DS}.conc_t"
    q1(f"CREATE TABLE `{tid}` (w INT64, i INT64)")

    def writer(w):
        errs = clients[w].insert_rows_json(tid, [{"w": w, "i": i} for i in range(50)])
        r = q(f"INSERT INTO `{tid}` (w, i) VALUES ({w}, 1000)", client=clients[w])
        return errs, r[1].num_dml_affected_rows
    t0 = time.monotonic()
    with cf.ThreadPoolExecutor(8) as ex:
        res = list(ex.map(writer, range(8)))
    t_w = time.monotonic() - t0
    s("8 concurrent writers (insertAll + DML) no errors", lambda: [r for r in res if r[0] or r[1] != 1], check=lambda v: v == [])
    s("final row count 8*51=408", lambda: q1(f"SELECT COUNT(*) c FROM `{tid}`")[0]["c"], check=lambda v: v == 408)
    s("writers wall time", lambda: round(t_w, 3))
    return s.result()


@feature("row-order determinism without ORDER BY")
def f_determinism():
    s = steps()
    tid = f"{PROJECT}.{DS}.det_t"
    ids = list(range(1, 301))
    random.Random(7).shuffle(ids)
    CLIENT.create_table(bigquery.Table(tid, schema=[F("id", "INT64"), F("g", "INT64")]))
    CLIENT.insert_rows_json(tid, [{"id": i, "g": i % 5} for i in ids])
    runs = [[r["id"] for r in q1(f"SELECT id FROM `{tid}`", use_query_cache=False)] for _ in range(5)]
    s("SELECT * identical across 5 runs", lambda: all(r == runs[0] for r in runs), check=lambda v: v)
    s("order == insertion order", lambda: runs[0] == ids)
    gb = [[r["g"] for r in q1(f"SELECT g, COUNT(*) c FROM `{tid}` GROUP BY g", use_query_cache=False)] for _ in range(5)]
    s("GROUP BY output identical across runs", lambda: (all(r == gb[0] for r in gb), gb[0]), check=lambda v: v[0])
    lr = [[r["id"] for r in CLIENT.list_rows(tid)] for _ in range(3)]
    s("list_rows identical across runs", lambda: all(r == lr[0] for r in lr), check=lambda v: v)
    s("LIMIT without ORDER BY stable", lambda: len({tuple(r["id"] for r in q1(f"SELECT id FROM `{tid}` LIMIT 10", use_query_cache=False)) for _ in range(5)}),
      check=lambda v: v == 1)
    return s.result(extra="real BigQuery gives NO ordering guarantee without ORDER BY; emulator order is deterministic (SQLite rowid order)")


@feature("isolation between jobs: script variables do not leak into later queries")
def f_var_leak():
    s = steps()
    s("job 1: DECLARE x INT64 DEFAULT 1; SELECT x", lambda: q1("DECLARE x INT64 DEFAULT 1; SELECT x AS v"), check=lambda v: v == [{"v": 1}])
    s("job 2 (independent): SELECT 2 AS x", lambda: q1("SELECT 2 AS x"), check=lambda v: v == [{"x": 2}])
    s("job 3 (independent): column named x in DDL", lambda: q1(f"CREATE TABLE `{PROJECT}.{DS}.leak_t` (x INT64)"))
    s("job 4 (independent): tables.insert API with field x", lambda: CLIENT.create_table(
        bigquery.Table(f"{PROJECT}.{DS}.leak_api", schema=[F("x", "INT64")])).table_id)
    return s.result(extra="real BigQuery scopes script variables to the script job")


@feature("STRUCT edge cases: legacy FLOAT field in STRUCT + DML literal; nested REPEATED RECORD")
def f_struct_edges():
    s = steps()
    t1 = f"{PROJECT}.{DS}.legacy_float"
    s("create via API with legacy type names (RECORD/FLOAT/INTEGER)", lambda: CLIENT.create_table(bigquery.Table(t1, schema=[
        F("id", "INTEGER"), F("items", "RECORD", mode="REPEATED", fields=[F("sku", "STRING"), F("price", "FLOAT")])])).table_id)
    s("INSERT STRUCT literal into ARRAY<STRUCT<..FLOAT..>>", lambda: q1(
        f"INSERT INTO `{t1}` (id, items) VALUES (1, [STRUCT('Q' AS sku, 1.5 AS price)])"))
    s("read back", lambda: q1(f"SELECT i.sku, i.price FROM `{t1}`, UNNEST(items) i"), check=lambda v: v == [{"sku": "Q", "price": 1.5}])
    t2 = f"{PROJECT}.{DS}.nested_rep"
    s("create RECORD with nested REPEATED RECORD", lambda: CLIENT.create_table(bigquery.Table(t2, schema=[
        F("id", "INT64"), F("nest", "RECORD", fields=[F("a", "INT64"), F("sub", "RECORD", mode="REPEATED", fields=[F("y", "FLOAT64")])])])).table_id)
    s("insertAll nested repeated", lambda: CLIENT.insert_rows_json(t2, [{"id": 1, "nest": {"a": 7, "sub": [{"y": 1.5}, {"y": 2.5}]}}]),
      check=lambda v: v == [])
    s("TO_JSON_STRING(nest) round-trip", lambda: q1(f"SELECT TO_JSON_STRING(nest) AS v FROM `{t2}`"),
      check=lambda v: v == [{"v": '{"a":7,"sub":[{"y":1.5},{"y":2.5}]}'}])
    s("ARRAY_LENGTH(nest.sub)", lambda: q1(f"SELECT ARRAY_LENGTH(nest.sub) AS v FROM `{t2}`"), check=lambda v: v == [{"v": 2}])
    return s.result()


@feature("time travel (FOR SYSTEM_TIME AS OF) and table snapshots/undelete")
def f_time_travel():
    return battery([
        ("FOR SYSTEM_TIME AS OF", "SELECT COUNT(*) AS v FROM `test.shop.orders` FOR SYSTEM_TIME AS OF TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 SECOND)", 8),
    ])


@feature("geography functions")
def f_geo():
    return battery([
        ("ST_DISTANCE", "ST_DISTANCE(ST_GEOGPOINT(0, 0), ST_GEOGPOINT(0, 1))", lambda v: 110000 < v < 112500),
        ("ST_ASTEXT on column", "SELECT ST_ASTEXT(home) AS v FROM shop.customers WHERE customer_id = 1", "POINT(-122.4194 37.7749)"),
        ("ST_CONTAINS polygon", "ST_CONTAINS(ST_GEOGFROMTEXT('POLYGON((0 0, 10 0, 10 10, 0 10, 0 0))'), ST_GEOGPOINT(5, 5))", True),
        ("ST_DWITHIN on table", "SELECT COUNT(*) AS v FROM shop.customers WHERE ST_DWITHIN(home, ST_GEOGPOINT(-46.6, -23.5), 500000)", 2),
        ("ST_AREA", "ST_AREA(ST_GEOGFROMTEXT('POLYGON((0 0, 1 0, 1 1, 0 1, 0 0))'))", lambda v: 1.2e10 < v < 1.25e10),
        ("ST_GEOGFROMGEOJSON", "ST_ASTEXT(ST_GEOGFROMGEOJSON('{\"type\":\"Point\",\"coordinates\":[1,2]}'))", "POINT(1 2)"),
    ])


@feature("string/array/math function spot-check")
def f_strings():
    return battery([
        ("SPLIT/ARRAY_LENGTH", "ARRAY_LENGTH(SPLIT('a,b,c', ','))", 3),
        ("FORMAT %'d", "FORMAT('%\\'d', 1234567)", "1,234,567"),
        ("FORMAT %.2f", "FORMAT('%.2f', 3.14159)", "3.14"),
        ("LPAD/INITCAP", "CONCAT(LPAD('7', 3, '0'), INITCAP('hello world'))", "007Hello World"),
        ("NORMALIZE_AND_CASEFOLD", "NORMALIZE_AND_CASEFOLD('ÀB')", "àb"),
        ("ARRAY_CONCAT/REVERSE", "ARRAY_REVERSE(ARRAY_CONCAT([1,2],[3]))", [3, 2, 1]),
        ("ARRAY_TO_STRING", "ARRAY_TO_STRING(['a','b'], '-')", "a-b"),
        ("GENERATE_UUID format", "GENERATE_UUID()", lambda v: isinstance(v, str) and len(v) == 36),
        ("FARM_FINGERPRINT returns INT64", "FARM_FINGERPRINT('abc')", lambda v: isinstance(v, int)),
        ("MD5 hex", "TO_HEX(MD5('abc'))", "900150983cd24fb0d6963f7d28e17f72"),
        ("ROUND half away from zero", "ROUND(2.5)", 3.0),
        ("IEEE_DIVIDE", "IEEE_DIVIDE(1, 0)", float("inf")),
        ("CAST STRING->NUMERIC rounds to scale 9", "CAST('1.0000000005' AS NUMERIC)", decimal.Decimal("1.000000001")),
        ("COLLATE/LOWER compare", "'a' < 'B'", False),
        ("RANGE_BUCKET", "RANGE_BUCKET(15, [0, 10, 20])", 2),
        ("NET.HOST", "NET.HOST('https://www.example.com/x?y=1')", "www.example.com"),
    ])


@feature("BigQuery ML (CREATE MODEL / ML.PREDICT) - expected unsupported")
def f_ml():
    s = steps()
    s("CREATE MODEL", lambda: q1(f"CREATE MODEL `{PROJECT}.{DS}.m` OPTIONS(model_type='linear_reg', input_label_cols=['y']) AS SELECT x, 2*x AS y FROM UNNEST(GENERATE_ARRAY(1,20)) x"))
    s("ML.PREDICT", lambda: q1(f"SELECT * FROM ML.PREDICT(MODEL `{PROJECT}.{DS}.m`, (SELECT 1 AS x))"))
    return s.result()


# --------------------------------------------------------------------------- driver
def run_with_timeout(fn, timeout):
    box = {}

    def target():
        try:
            box["out"] = fn()
        except BaseException as e:  # noqa
            box["exc"] = e
            box["tb"] = traceback.format_exc(limit=3)
    th = threading.Thread(target=target, daemon=True)
    th.start()
    th.join(timeout)
    if th.is_alive():
        fr = sys._current_frames().get(th.ident)
        stack = " <- ".join(f"{f.filename.split('/')[-1]}:{f.name}:{f.lineno}" for f in traceback.extract_stack(fr)[-8:]) if fr else ""
        return ("fails", f"TIMEOUT after {timeout}s (feature hung); stack: {stack}", None)
    if "exc" in box:
        return ("fails", err_text(box["exc"]), {"traceback": box.get("tb")})
    return box["out"]


def rss_mb(pid):
    try:
        with open(f"/proc/{pid}/status") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return round(int(line.split()[1]) / 1024, 1)
    except FileNotFoundError:
        return None


def wait_ready(timeout=30):
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        try:
            urllib.request.urlopen(f"{ENDPOINT}/bigquery/v2/projects/{PROJECT}/datasets", timeout=1).read()
            return time.monotonic() - t0
        except urllib.error.HTTPError:
            return time.monotonic() - t0
        except Exception:
            time.sleep(0.01)
    return None


def stop_proc(proc):
    try:
        if proc.poll() is None:
            proc.send_signal(signal.SIGTERM)
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    except BaseException:
        try:
            proc.kill()
        except Exception:
            pass


def start_emulator(log_path, tz="UTC"):
    env = dict(os.environ)
    env["STORAGE_EMULATOR_HOST"] = "http://127.0.0.1:1"  # never touch real GCS
    if tz:
        env["TZ"] = tz  # GOTCHA: non-UTC host TZ shifts every DATE by a day (observed with UTC-3)
    else:
        env.pop("TZ", None)
    args = [BIN, "--host=127.0.0.1", f"--port={HTTP_PORT}", f"--grpc-port={GRPC_PORT}",
            f"--project={PROJECT}", f"--data-from-yaml={SEED}", "--log-level=error"]
    for attempt in range(1, 6):
        log = open(log_path, "ab")
        t0 = time.monotonic()
        proc = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                env=env, start_new_session=True, cwd=BASE)
        while time.monotonic() - t0 < 30:
            if proc.poll() is not None:
                break
            try:
                urllib.request.urlopen(f"{ENDPOINT}/bigquery/v2/projects/{PROJECT}/datasets", timeout=1).read()
                return proc, time.monotonic() - t0, attempt
            except Exception:
                time.sleep(0.01)
        proc.kill()
        proc.wait()
    raise RuntimeError("emulator failed to start")


def main():
    global CLIENT
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-start", action="store_true")
    ap.add_argument("--only", nargs="*", help="substring filter on feature names")
    ap.add_argument("--out", default=f"{RUN_DIR}/results.json")
    ap.add_argument("--tz", default="UTC", help="TZ for the emulator process; '' = inherit host TZ")
    ap.add_argument("--shared", action="store_true", help="one emulator for all features (default: fresh emulator per feature)")
    a = ap.parse_args()
    os.makedirs(RUN_DIR, exist_ok=True)
    proc = None
    meta = {"started_at": dt.datetime.now(UTC).isoformat(), "endpoint": ENDPOINT}
    try:
        if not a.no_start:
            proc, startup, attempts = start_emulator(f"{RUN_DIR}/probe_emulator.log", tz=a.tz)
            meta.update({"emulator_pid": proc.pid, "startup_s": round(startup, 3), "start_attempts": attempts,
                         "emulator_TZ": a.tz or f"inherited ({time.tzname[0]})"})
            time.sleep(1.0)
            meta["rss_mb_idle_after_seed"] = rss_mb(proc.pid)
        CLIENT = make_client()
        meta["emulator_version"] = subprocess.run([BIN, "--version"], capture_output=True, text=True).stdout.strip()
        import google.cloud.bigquery_storage as bqs_mod
        meta["client_versions"] = {"google-cloud-bigquery": bigquery.__version__, "google-cloud-bigquery-storage": bqs_mod.__version__,
                                   "python": sys.version.split()[0]}
        meta["mode"] = "shared emulator" if a.shared else "fresh emulator per feature"
        setup_state(CLIENT)
        results = []
        crashes = []
        meta["crashes"] = crashes
        t_all = time.monotonic()

        def save():
            summ = {}
            for r in results:
                summ[r["status"]] = summ.get(r["status"], 0) + 1
            meta["summary"] = summ
            with open(a.out, "w") as fh:
                json.dump({"meta": meta, "results": results}, fh, indent=2, default=str)
        for name, fn, timeout in FEATURES:
            if a.only and not any(x.lower() in name.lower() for x in a.only):
                continue
            if proc is not None and not a.shared and results:
                stop_proc(proc)
                proc, startup, attempts = start_emulator(f"{RUN_DIR}/probe_emulator.log", tz=a.tz)
                setup_state(CLIENT)
            if proc is not None and proc.poll() is not None:
                # emulator died during the previous feature: record, restart (fresh state), continue
                tail = open(f"{RUN_DIR}/probe_emulator.log", errors="replace").read()[-1500:]
                crashes.append({"detected_before": name, "exit_code": proc.returncode,
                                "after_feature": results[-1]["feature"] if results else None,
                                "uptime_s": round(time.monotonic() - t_all, 1), "log_tail": tail})
                print(f"!!! emulator died (exit {proc.returncode}); restarting before: {name}", flush=True)
                proc, startup, attempts = start_emulator(f"{RUN_DIR}/probe_emulator.log", tz=a.tz)
                setup_state(CLIENT)
            t0 = time.monotonic()
            out = run_with_timeout(fn, timeout)
            st, notes = out[0], out[1]
            det = out[2] if len(out) > 2 else None
            el = round(time.monotonic() - t0, 3)
            rec = {"feature": name, "status": st, "notes": notes, "seconds": el}
            if det is not None:
                rec["details"] = to_jsonable(det) if _small(det) or isinstance(det, list) else short(det, 2000)
            if proc is not None:
                rec["emulator_rss_mb_after"] = rss_mb(proc.pid)
                rec["emulator_pid"] = proc.pid
            if proc is not None and proc.poll() is not None:
                rec["emulator_crashed_during"] = True
            results.append(rec)
            save()
            print(f"[{st:8s}] {el:7.2f}s rss={rec.get('emulator_rss_mb_after')}MB  {name}\n           {notes[:600]}", flush=True)
        meta["total_seconds"] = round(time.monotonic() - t_all, 2)
        if proc is not None:
            meta["rss_mb_end"] = rss_mb(proc.pid)
            meta["emulator_alive_at_end"] = proc.poll() is None
        save()
        print(json.dumps({k: v for k, v in meta.items() if k != "crashes"}, indent=2, default=str))
        print("crashes:", [(c["detected_before"], c["uptime_s"]) for c in crashes])
    finally:
        if proc is not None:
            stop_proc(proc)


if __name__ == "__main__":
    main()
