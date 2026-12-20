"""Optional data point: transpile representative BigQuery queries with SQLGlot
(read="bigquery", write="duckdb") and run them on DuckDB over equivalent tiny data.

Run: python -I sqlglot_duckdb.py   -> $BQ_EMU_WORK/sqlglot_duckdb_results.json (default ./.work/)
"""
import datetime as dt
import os
import decimal
import json

import duckdb
import sqlglot

WORK_ROOT = os.environ.get("BQ_EMU_WORK", os.path.join(os.path.dirname(os.path.abspath(__file__)), ".work"))
os.makedirs(WORK_ROOT, exist_ok=True)
OUT = os.path.join(WORK_ROOT, "sqlglot_duckdb_results.json")

SETUP = r"""
CREATE SCHEMA shop;
CREATE TABLE shop.customers (customer_id BIGINT, name VARCHAR, email VARCHAR, country VARCHAR, signup_date DATE, vip BOOLEAN);
INSERT INTO shop.customers VALUES
 (1,'alice','alice@example.com','US','2026-01-05',true),(2,'bob','bob@example.org','BR','2026-02-11',false),
 (3,'carol','carol@example.com','US','2026-03-20',false),(4,'dave','dave@example.net','DE','2026-03-21',true),
 (5,'erin','erin@example.com','BR','2026-04-02',false),(6,'frank','frank@example.org','JP','2026-05-30',false);
CREATE TABLE shop.orders (order_id BIGINT, customer_id BIGINT, amount DECIMAL(38,9), status VARCHAR, created_at TIMESTAMPTZ,
  items STRUCT(sku VARCHAR, qty BIGINT, price DOUBLE)[], attrs JSON);
INSERT INTO shop.orders VALUES
 (1,1,120.50,'paid','2026-06-01 10:00:00+00',[{'sku':'A1','qty':1,'price':100.0},{'sku':'B2','qty':2,'price':10.25}],'{"channel":"web","coupon":null,"tags":["new","promo"]}'),
 (2,1,35.00,'refunded','2026-06-03 12:30:00+00',[{'sku':'C3','qty':1,'price':35.0}],'{"channel":"app","coupon":"SUMMER","tags":[]}'),
 (3,2,250.00,'paid','2026-06-02 08:15:00+00',[{'sku':'A1','qty':2,'price':100.0},{'sku':'D4','qty':1,'price':50.0}],'{"channel":"web","coupon":null,"tags":["vip"]}'),
 (4,3,15.75,'paid','2026-06-05 19:45:00+00',[{'sku':'E5','qty':3,'price':5.25}],'{"channel":"store","coupon":null,"tags":[]}'),
 (5,4,999.99,'paid','2026-06-06 23:59:59+00',[{'sku':'Z9','qty':1,'price':999.99}],'{"channel":"web","coupon":"BIG","tags":["vip","promo"]}'),
 (6,4,42.00,'pending','2026-06-07 07:00:00+00',[{'sku':'B2','qty':4,'price':10.5}],'{"channel":"app","coupon":null,"tags":[]}'),
 (7,5,80.00,'paid','2026-06-08 14:00:00+00',[{'sku':'C3','qty':2,'price':40.0}],'{"channel":"web","coupon":null,"tags":["new"]}'),
 (8,2,60.00,'refunded','2026-06-09 09:30:00+00',[{'sku':'D4','qty':1,'price':60.0}],'{"channel":"store","coupon":null,"tags":[]}');
CREATE TABLE shop.events_20260101 (event_id BIGINT, user_id BIGINT, event_type VARCHAR);
INSERT INTO shop.events_20260101 VALUES (1,1,'view'),(2,2,'click');
CREATE TABLE shop.events_20260102 (event_id BIGINT, user_id BIGINT, event_type VARCHAR);
INSERT INTO shop.events_20260102 VALUES (3,1,'purchase'),(4,3,'view'),(5,3,'click');
CREATE TABLE shop.dml_t (id BIGINT, v VARCHAR, n BIGINT);
INSERT INTO shop.dml_t VALUES (2,'b',21),(3,'c',31);
"""

D = decimal.Decimal
CASES = [
    ("aggregates COUNTIF/ARRAY_AGG/STRING_AGG/HAVING alias",
     """SELECT country, COUNT(*) c, COUNTIF(vip) v, STRING_AGG(name, ',' ORDER BY name) s
        FROM shop.customers GROUP BY country HAVING c >= 2 ORDER BY country""",
     [("BR", 2, 0, "bob,erin"), ("US", 2, 1, "alice,carol")]),
    ("LEFT JOIN USING + COALESCE(SUM)",
     """SELECT c.name, COALESCE(SUM(o.amount), 0) total FROM shop.customers c
        LEFT JOIN shop.orders o USING (customer_id) GROUP BY c.name ORDER BY c.name""",
     lambda rows: len(rows) == 6 and rows[-1][0] == "frank" and rows[-1][1] == 0),
    ("window ROWS BETWEEN / LAG / RANK",
     """SELECT order_id, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY created_at) rn,
          SUM(amount) OVER (PARTITION BY customer_id ORDER BY created_at ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) running,
          LAG(amount) OVER (PARTITION BY customer_id ORDER BY created_at) prev,
          RANK() OVER (ORDER BY amount DESC) rk
        FROM shop.orders ORDER BY order_id""",
     lambda rows: rows[1][1] == 2 and rows[1][2] == D("155.5") and rows[1][3] == D("120.5") and rows[4][4] == 1),
    ("QUALIFY",
     """SELECT customer_id, order_id FROM shop.orders WHERE TRUE
        QUALIFY ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY amount DESC) = 1 ORDER BY customer_id""",
     [(1, 1), (2, 3), (3, 4), (4, 5), (5, 7)]),
    ("UNNEST ARRAY<STRUCT> WITH OFFSET",
     """SELECT o.order_id, i.sku, i.qty, off FROM shop.orders o, UNNEST(o.items) i WITH OFFSET off
        ORDER BY o.order_id, off""",
     lambda rows: len(rows) == 10 and rows[1][1] == "B2" and rows[1][3] == 1),
    ("correlated ARRAY subquery + EXISTS over UNNEST",
     """SELECT order_id, ARRAY(SELECT sku FROM UNNEST(items) ORDER BY sku) skus
        FROM shop.orders WHERE EXISTS(SELECT 1 FROM UNNEST(items) WHERE qty >= 3) ORDER BY order_id""",
     [(4, ["E5"]), (6, ["B2"])]),
    ("JSON_VALUE / JSON_QUERY on JSON column",
     """SELECT JSON_VALUE(attrs, '$.channel') ch, JSON_QUERY(attrs, '$.tags') tags FROM shop.orders WHERE order_id = 1""",
     lambda rows: rows[0][0] == "web" and "promo" in str(rows[0][1])),
    ("date functions (TRUNC/ADD MONTH/DIFF/FORMAT/PARSE/DAYOFWEEK/GENERATE_DATE_ARRAY)",
     """SELECT DATE_TRUNC(DATE '2026-03-15', MONTH) a, DATE_ADD(DATE '2026-01-31', INTERVAL 1 MONTH) b,
          DATE_DIFF(DATE '2026-03-01', DATE '2026-01-01', DAY) c, FORMAT_DATE('%Y/%m/%d', DATE '2026-01-02') d,
          PARSE_DATE('%Y%m%d', '20260102') e, EXTRACT(DAYOFWEEK FROM DATE '2026-12-19') f,
          GENERATE_DATE_ARRAY('2026-01-01', '2026-01-05', INTERVAL 2 DAY) g""",
     [(dt.date(2026, 3, 1), dt.date(2026, 2, 28), 59, "2026/01/02", dt.date(2026, 1, 2), 7,
       [dt.date(2026, 1, 1), dt.date(2026, 1, 3), dt.date(2026, 1, 5)])]),
    ("SAFE_CAST / SAFE_DIVIDE / SAFE.PARSE_DATE",
     """SELECT SAFE_CAST('abc' AS INT64) a, SAFE_DIVIDE(1, 0) b, SAFE.PARSE_DATE('%Y-%m-%d', 'nope') c, SAFE_CAST('42' AS INT64) d""",
     [(None, None, None, 42)]),
    ("REGEXP_CONTAINS / EXTRACT / REPLACE backrefs",
     r"""SELECT REGEXP_CONTAINS('foo@bar.com', r'@bar\.com$') a, REGEXP_EXTRACT('order-123-x', r'(\d+)') b,
          REGEXP_REPLACE('2026-12-19', r'(\d+)-(\d+)-(\d+)', r'\3/\2/\1') c""",
     [(True, "123", "19/12/2026")]),
    ("APPROX_COUNT_DISTINCT / APPROX_QUANTILES",
     """SELECT APPROX_COUNT_DISTINCT(x) a, APPROX_QUANTILES(x, 4) q FROM UNNEST(GENERATE_ARRAY(1, 1000)) x""",
     lambda rows: 980 <= rows[0][0] <= 1020 and len(rows[0][1]) == 5),
    ("PIVOT",
     """SELECT * FROM (SELECT customer_id, status, amount FROM shop.orders)
        PIVOT (SUM(amount) FOR status IN ('paid', 'refunded', 'pending')) ORDER BY customer_id""",
     lambda rows: len(rows) == 5 and rows[0][1] == D("120.5") and rows[0][2] == D("35")),
    ("WITH RECURSIVE",
     """WITH RECURSIVE r AS (SELECT 1 AS n UNION ALL SELECT n + 1 FROM r WHERE n < 10) SELECT SUM(n) AS s FROM r""",
     [(55,)]),
    ("wildcard table + _TABLE_SUFFIX",
     """SELECT _TABLE_SUFFIX AS sfx, COUNT(*) c FROM `shop.events_*`
        WHERE _TABLE_SUFFIX BETWEEN '20260101' AND '20260102' GROUP BY sfx ORDER BY sfx""",
     [("20260101", 2), ("20260102", 3)]),
    ("MERGE with subquery source",
     """MERGE shop.dml_t T USING (SELECT 2 AS id, 'bb' AS v, 0 AS n UNION ALL SELECT 4, 'd', 40) S ON T.id = S.id
        WHEN MATCHED THEN UPDATE SET v = S.v WHEN NOT MATCHED THEN INSERT (id, v, n) VALUES (S.id, S.v, S.n)""",
     None),
    ("scripting DECLARE/LOOP/SET",
     """DECLARE i INT64 DEFAULT 0; LOOP SET i = i + 1; IF i >= 10 THEN LEAVE; END IF; END LOOP; SELECT i""",
     [(10,)]),
]


def norm(v):
    if isinstance(v, list):
        return [norm(x) for x in v]
    if isinstance(v, tuple):
        return tuple(norm(x) for x in v)
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def main():
    con = duckdb.connect()
    con.execute("SET TimeZone='UTC'")
    for stmt in SETUP.strip().split(";\n"):
        if stmt.strip():
            con.execute(stmt)
    out = []
    for label, bq_sql, expect in CASES:
        rec = {"case": label}
        try:
            stmts = sqlglot.transpile(bq_sql, read="bigquery", write="duckdb", unsupported_level=sqlglot.ErrorLevel.RAISE)
            rec["transpiled"] = stmts
        except Exception as e:
            rec["status"] = "transpile_error"
            rec["error"] = f"{type(e).__name__}: {str(e)[:300]}"
            out.append(rec)
            continue
        try:
            rows = None
            for st in stmts:
                rows = con.execute(st).fetchall()
            rec["rows"] = json.loads(json.dumps(rows[:6], default=str))
            if expect is None:
                rec["status"] = "ran"
                if label.startswith("MERGE"):
                    rec["after"] = json.loads(json.dumps(con.execute("SELECT * FROM shop.dml_t ORDER BY id").fetchall(), default=str))
                    rec["status"] = "ok" if rec["after"] == [[2, "bb", 21], [4, "d", 40]] or rec["after"] == [[2, "bb", 21], [3, "c", 31], [4, "d", 40]] else "wrong_result"
            elif callable(expect):
                rec["status"] = "ok" if expect(rows) else "wrong_result"
            else:
                rec["status"] = "ok" if norm(rows) == norm(expect) else "wrong_result"
                if rec["status"] != "ok":
                    rec["expected"] = json.loads(json.dumps(expect, default=str))
        except Exception as e:
            rec["status"] = "duckdb_error"
            rec["error"] = f"{type(e).__name__}: {str(e)[:300]}"
        out.append(rec)
    summary = {}
    for r in out:
        summary[r["status"]] = summary.get(r["status"], 0) + 1
    res = {"sqlglot": sqlglot.__version__, "duckdb": duckdb.__version__, "summary": summary, "cases": out}
    with open(OUT, "w") as f:
        json.dump(res, f, indent=2, default=str)
    print(json.dumps(summary))
    for r in out:
        print(f"[{r['status']:15s}] {r['case']}  {r.get('error', '')[:160]}")
        if r["status"] != "ok":
            print("      ->", (r.get("transpiled") or [""])[0][:300].replace("\n", " "))


if __name__ == "__main__":
    main()
