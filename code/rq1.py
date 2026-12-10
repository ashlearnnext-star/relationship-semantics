"""RQ1: how much do metric values diverge under relationship interpretations used by real tools?

Data: TPC-DS SF1 in DuckDB (dsdgen). Model: star around store_sales (date_dim, customer, item, store, all
many-to-one) plus store_returns as a second fact sharing the customer dimension. Metrics M1-M4 follow Apache
Ossie's public TPC-DS example (examples/tpcds_semantic_model.yaml); M5-M6 add the second fact.

An interpretation is three independent choices, each documented by at least one tool:
  J  join type for fact->dimension steps: inner (Tableau "All records match", Power BI "Assume referential
     integrity") or left outer (Tableau default "Some records match", dbt MetricFlow left joins)
  A  aggregation: flat (aggregate over the joined rows, no fan-out protection) or safe (each measure at its own
     grain: Looker symmetric aggregates; MetricFlow aggregates each fact separately and full-outer-joins them)
  E  joins used: needed (only the tables the query references; the planner's join elimination) or all (every
     declared relationship, as in a flattened wide table)
"""
import csv, itertools, json, math, sys, time
import duckdb

DB = sys.argv[1] if len(sys.argv) > 1 else "tpcds_sf1.duckdb"
OUT = sys.argv[2] if len(sys.argv) > 2 else "results"

# dimension -> (fact key in store_sales, fact key in store_returns, dimension key)
DIMS = {
    "date_dim": ("ss_sold_date_sk", "sr_returned_date_sk", "d_date_sk"),
    "customer": ("ss_customer_sk", "sr_customer_sk", "c_customer_sk"),
    "item": ("ss_item_sk", "sr_item_sk", "i_item_sk"),
    "store": ("ss_store_sk", "sr_store_sk", "s_store_sk"),
}
ALIAS = {"date_dim": "d", "customer": "c", "item": "i", "store": "s"}

GROUPINGS = {  # name -> list of (dimension table, column)
    "total": [],
    "year": [("date_dim", "d_year")],
    "country": [("customer", "c_birth_country")],
    "category": [("item", "i_category")],
    "state": [("store", "s_state")],
    "year_category": [("date_dim", "d_year"), ("item", "i_category")],
}

# kind: fact (sum over store_sales), dimmeasure (sales / sum of a store attribute),
#       distinct (sales / distinct customers), returns (second fact), net (sales - returns)
METRICS = {
    "M1_total_sales": "fact:SUM(ss.ss_ext_sales_price)",
    "M2_total_profit": "fact:SUM(ss.ss_net_profit)",
    "M3_customer_lifetime_value": "distinct",
    "M4_store_productivity": "dimmeasure",
    "M5_total_returns": "returns",
    "M6_net_sales": "net",
}


def gcols(g):
    return [f"{ALIAS[t]}.{c}" for t, c in GROUPINGS[g]]


def gsel(g):
    cols = gcols(g)
    return (", ".join(f"{c} AS g{i}" for i, c in enumerate(cols)) + ", ") if cols else ""


def gby(g):
    n = len(GROUPINGS[g])
    return ("GROUP BY " + ", ".join(f"g{i}" for i in range(n))) if n else ""


def joins(fact, alias, tables, jt):
    k = 0 if fact == "store_sales" else 1
    out = []
    for t in tables:
        fk, dk = DIMS[t][k], DIMS[t][2]
        out.append(f"{jt} JOIN {t} {ALIAS[t]} ON {alias}.{fk} = {ALIAS[t]}.{dk}")
    return " ".join(out)


def needed(g, extra=()):
    ts = [t for t, _ in GROUPINGS[g]] + list(extra)
    return list(dict.fromkeys(ts))


def sql_for(metric, g, J, A, E):
    jt = "INNER" if J == "inner" else "LEFT"
    kind = METRICS[metric]
    alldims = list(DIMS)

    def tables(extra=()):
        return alldims if E == "all" else needed(g, extra)

    if kind.startswith("fact:"):
        expr = kind[5:]
        return f"SELECT {gsel(g)}{expr} AS v FROM store_sales ss {joins('store_sales','ss',tables(),jt)} {gby(g)}"

    if kind == "distinct":
        # COUNT(DISTINCT c_customer_sk) needs customer; distinct counting is fan-out safe by itself,
        # so A changes nothing here; J and E do.
        return (f"SELECT {gsel(g)}SUM(ss.ss_ext_sales_price) / COUNT(DISTINCT c.c_customer_sk) AS v "
                f"FROM store_sales ss {joins('store_sales','ss',tables(['customer']),jt)} {gby(g)}")

    if kind == "dimmeasure":
        base = f"FROM store_sales ss {joins('store_sales','ss',tables(['store']),jt)}"
        if A == "flat":  # the store attribute is summed once per sales row
            return (f"SELECT {gsel(g)}SUM(ss.ss_ext_sales_price) / NULLIF(SUM(s.s_number_employees), 0) AS v "
                    f"{base} {gby(g)}")
        n = len(GROUPINGS[g])
        keys = [f"g{i}" for i in range(n)]
        on = " AND ".join(f"a.{k} IS NOT DISTINCT FROM b.{k}" for k in keys) or "TRUE"
        return (f"SELECT {', '.join('a.'+k for k in keys) + (', ' if keys else '')}a.num / NULLIF(b.den, 0) AS v FROM "
                f"(SELECT {gsel(g)}SUM(ss.ss_ext_sales_price) AS num {base} {gby(g)}) a JOIN "
                f"(SELECT {', '.join(keys) + (', ' if keys else '')}SUM(emp) AS den FROM "
                f"(SELECT DISTINCT {gsel(g)}s.s_store_sk AS sk, s.s_number_employees AS emp {base}) "
                f"{gby(g)}) b ON {on}")

    if kind in ("returns", "net"):
        if A == "flat":
            # Flat join of both facts through the shared customer dimension (chasm): every sales row of a
            # customer pairs with every return row of that customer. Grouping columns come from the sales side.
            dims = [t for t in tables() if t != "customer"]
            sales_side = joins("store_sales", "ss", dims, jt)
            expr = "SUM(sr.sr_return_amt)" if kind == "returns" else "SUM(ss.ss_ext_sales_price) - SUM(sr.sr_return_amt)"
            return (f"SELECT {gsel(g)}{expr} AS v FROM store_sales ss {sales_side} "
                    f"{jt} JOIN customer c ON ss.ss_customer_sk = c.c_customer_sk "
                    f"{jt} JOIN store_returns sr ON sr.sr_customer_sk = c.c_customer_sk {gby(g)}")
        # safe: aggregate each fact at its own grain through its own relationships, then full outer join
        n = len(GROUPINGS[g])
        keys = [f"g{i}" for i in range(n)]
        r = (f"SELECT {gsel(g)}SUM(sr.sr_return_amt) AS r FROM store_returns sr "
             f"{joins('store_returns','sr',tables(),jt)} {gby(g)}")
        if kind == "returns":
            return r.replace(" AS r FROM", " AS v FROM", 1)
        s = (f"SELECT {gsel(g)}SUM(ss.ss_ext_sales_price) AS s FROM store_sales ss "
             f"{joins('store_sales','ss',tables(),jt)} {gby(g)}")
        on = " AND ".join(f"a.{k} IS NOT DISTINCT FROM b.{k}" for k in keys) or "TRUE"
        sel = ", ".join(f"COALESCE(a.{k}, b.{k}) AS {k}" for k in keys) + (", " if keys else "")
        return f"SELECT {sel}COALESCE(a.s,0) - COALESCE(b.r,0) AS v FROM ({s}) a FULL OUTER JOIN ({r}) b ON {on}"
    raise ValueError(kind)


INTERP = list(itertools.product(["inner", "left"], ["flat", "safe"], ["needed", "all"]))
REF = ("left", "safe", "needed")


def key(row, n):
    return tuple("<NULL>" if v is None else str(v) for v in row[:n])


def main():
    con = duckdb.connect(DB, read_only=True)
    con.execute("SET threads TO 2")
    rows, detail = [], []
    for metric, g in itertools.product(METRICS, GROUPINGS):
        n = len(GROUPINGS[g])
        res = {}
        for I in INTERP:
            q = sql_for(metric, g, *I)
            t0 = time.time()
            r = con.execute(q).fetchall()
            res[I] = {key(x, n): x[n] for x in r}
            detail.append({"metric": metric, "grouping": g, "J": I[0], "A": I[1], "E": I[2],
                           "groups": len(r), "seconds": round(time.time() - t0, 2)})
        ref = res[REF]
        for I in INTERP:
            cur = res[I]
            common = [k for k in ref if k in cur and ref[k] is not None and cur[k] is not None]
            rel = [abs(cur[k] - ref[k]) / abs(ref[k]) for k in common if ref[k] != 0]
            maxrel = max(rel) if rel else 0.0
            ndiff = sum(1 for x in rel if x > 1e-9)
            only_ref = [k for k in ref if k not in cur]
            only_cur = [k for k in cur if k not in ref]
            rows.append({
                "metric": metric, "grouping": g, "J": I[0], "A": I[1], "E": I[2],
                "groups_ref": len(ref), "groups": len(cur),
                "groups_missing": len(only_ref), "groups_extra": len(only_cur),
                "groups_value_differs": ndiff, "max_rel_diff": round(maxrel, 6),
                "total_ref": round(sum(v for v in ref.values() if v is not None), 2) if METRICS[metric].startswith(("fact", "returns", "net")) else "",
                "total": round(sum(v for v in cur.values() if v is not None), 2) if METRICS[metric].startswith(("fact", "returns", "net")) else "",
                "diverges": int(ndiff > 0 or bool(only_ref) or bool(only_cur)),
            })
        print(metric, g, "done", flush=True)
    import os
    os.makedirs(OUT, exist_ok=True)
    with open(f"{OUT}/rq1_pairs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    with open(f"{OUT}/rq1_runs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(detail[0]))
        w.writeheader(); w.writerows(detail)
    with open(f"{OUT}/rq1_sql_examples.json", "w") as f:
        json.dump({f"{m}|{g}|{'/'.join(I)}": sql_for(m, g, *I) for m in METRICS for g in ("total", "category")
                   for I in INTERP}, f, indent=1)


if __name__ == "__main__":
    main()
