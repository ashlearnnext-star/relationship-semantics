"""Converter demo: model variants -> SHACL check -> MetricFlow / Malloy configs -> executed results vs SQL reference.

    python run_demo.py TPCDS_PARQUET_DIR OUT_DIR
Needs: this venv (rdflib, pyshacl, duckdb), dbt-metricflow at $MF_BIN, Malloy at $MALLOY_PY.
"""
import csv, json, os, subprocess, sys
import duckdb
from rdflib import Graph, Namespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "code"))
import rq1  # noqa: E402  reference SQL of the paper (left outer, grain-safe, needed joins)

RS = Namespace("https://example.org/relsem#")
MF_BIN = os.environ.get("MF_BIN", "/opt/bonview/mfvenv/bin")
MALLOY_PY = os.environ.get("MALLOY_PY", "/opt/bonview/malvenv/bin/python")
TPCDS, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
TOY = os.path.join(OUT, "toy_data")

GROUPS_TOY = {"total": [], "state": [["store", "s_state"]]}
GROUPS_TPCDS = {g: [list(x) for x in cols] for g, cols in rq1.GROUPINGS.items()}


def variant(src, name, edit):
    g = Graph().parse(os.path.join(HERE, src), format="turtle")
    edit(g)
    p = os.path.join(OUT, "models", name + ".ttl")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    g.serialize(p, format="turtle")
    return p


def set_scope(value):
    def f(g):
        for m, _, _ in list(g.triples((None, RS.memberScope, None))):
            g.set((m, RS.memberScope, RS[value]))
    return f


def drop(prop):
    def f(g):
        g.remove((None, RS[prop], None))
    return f


def norm(x):
    if x is None or x == "" or x == "nan":
        return "<NULL>"
    try:
        v = float(x)
        return str(int(v)) if v.is_integer() else str(v)
    except ValueError:
        return str(x)


def read_csv(path):
    with open(path) as f:
        rows = list(csv.reader(f))[1:]
    return {tuple(norm(c) for c in r[:-1]): (None if r[-1] in ("", "nan") else float(r[-1])) for r in rows}


def sql_rows(con, sql, n):
    return {tuple(norm(None if c is None else str(c)) for c in r[:n]): (None if r[-1] is None else float(r[-1]))
            for r in con.execute(sql).fetchall()}


def all_members_sql(g):
    if g == "total":
        return ("SELECT (SELECT SUM(ss_ext_sales_price) FROM store_sales) / "
                "NULLIF((SELECT SUM(s_number_employees) FROM store), 0) AS v")
    if g == "state":
        return ("SELECT COALESCE(a.g0, b.g0) AS g0, a.num / NULLIF(b.den, 0) AS v FROM "
                "(SELECT s.s_state AS g0, SUM(ss.ss_ext_sales_price) AS num FROM store_sales ss "
                " LEFT JOIN store s ON ss.ss_store_sk = s.s_store_sk GROUP BY 1) a FULL OUTER JOIN "
                "(SELECT s_state AS g0, SUM(s_number_employees) AS den FROM store GROUP BY 1) b "
                "ON a.g0 IS NOT DISTINCT FROM b.g0")
    return None  # no all-members reference through a one-to-many path (MetricFlow refuses these)


def compare(ref, got):
    if ref is None or got is None:
        return None
    missing, extra = set(ref) - set(got), set(got) - set(ref)
    differs = 0
    for k in set(ref) & set(got):
        r, v = ref[k], got[k]
        if (r is None) != (v is None):
            differs += 1
        elif r is not None and abs(v - r) > max(1e-6 if r == 0 else 0, 1e-9 * abs(r)):
            differs += 1
    return {"groups": len(ref), "missing": len(missing), "extra": len(extra), "value_differs": differs,
            "match": not (missing or extra or differs)}


def run_mf(d, groups, metric):
    env = dict(os.environ, DBT_PROFILES_DIR=d, PATH=MF_BIN + ":" + os.environ["PATH"])
    p = subprocess.run(["dbt", "run"], cwd=d, env=env, capture_output=True, text=True)  # creates the views
    if p.returncode:
        return {g: {"status": "error", "message": p.stdout[-800:]} for g in groups}
    out = {}
    for g, cols in groups.items():
        csvp = os.path.join(d, f"q_{g}.csv")
        gb = ["--group-by", ",".join(f"{t}__{c}" for t, c in cols)] if cols else []
        q = subprocess.run(["mf", "query", "--metrics", metric, *gb, "--csv", csvp], cwd=d, env=env,
                           capture_output=True, text=True)
        subprocess.run(["mf", "query", "--metrics", metric, *gb, "--explain"], cwd=d, env=env,
                       stdout=open(os.path.join(d, f"q_{g}.sql"), "w"), stderr=subprocess.STDOUT)
        if q.returncode or not os.path.exists(csvp):
            msg = next((l.strip() for l in (q.stdout + q.stderr).splitlines() if "No valid join paths" in l),
                       (q.stdout + q.stderr).strip()[-300:])
            out[g] = {"status": "refused", "message": msg}
        else:
            out[g] = {"status": "ok", "rows": read_csv(csvp)}
    return out


def run_malloy(path, data, groups, metric, outdir):
    os.makedirs(outdir, exist_ok=True)
    spec = os.path.join(outdir, "spec.json")
    json.dump({"fact": "store_sales", "metric": metric, "groups": groups}, open(spec, "w"))
    p = subprocess.run([MALLOY_PY, os.path.join(HERE, "run_malloy.py"), path, data, spec, outdir],
                       capture_output=True, text=True)
    if p.returncode:
        return {g: {"status": "error", "message": (p.stdout + p.stderr)[-800:]} for g in groups}
    return {g: {"status": "ok", "rows": read_csv(os.path.join(outdir, f"{g}.csv"))} for g in groups}


def main():
    os.makedirs(OUT, exist_ok=True)
    subprocess.run([sys.executable, os.path.join(HERE, "make_toy.py"), TOY], check=True)
    keep = lambda g: None
    P, M6 = ("productivity", "M4_store_productivity"), ("net_sales", "M6_net_sales")
    cases = [  # name, model, edit, data, groupings, (metric, RQ1 metric), reference kind
        ("toy_referenced", "model_toy.ttl", set_scope("ReferencedMembers"), TOY, GROUPS_TOY, P, "ref"),
        ("toy_all", "model_toy.ttl", set_scope("AllMembers"), TOY, GROUPS_TOY, P, "all"),
        ("toy_no_memberscope", "model_toy.ttl", drop("memberScope"), TOY, GROUPS_TOY, P, None),
        ("toy_no_fanout", "model_toy.ttl", drop("fanOut"), TOY, GROUPS_TOY, P, None),
        ("tpcds_referenced", "model_tpcds_m4.ttl", set_scope("ReferencedMembers"), TPCDS, GROUPS_TPCDS, P, "ref"),
        ("tpcds_all", "model_tpcds_m4.ttl", set_scope("AllMembers"), TPCDS, GROUPS_TPCDS, P, "all"),
        ("tpcds_m4_no_memberscope", "model_tpcds_m4.ttl", drop("memberScope"), TPCDS, GROUPS_TPCDS, P, None),
        ("tpcds_m6", "model_tpcds_m6.ttl", keep, TPCDS, GROUPS_TPCDS, M6, "ref"),
        ("tpcds_m6_no_fanout", "model_tpcds_m6.ttl", drop("fanOut"), TPCDS, GROUPS_TPCDS, M6, None),
    ]
    results = {}
    for name, src, edit, data, groups, (metric, rq1metric), refkind in cases:
        model = variant(src, name, edit)
        od = os.path.join(OUT, name)
        p = subprocess.run([sys.executable, os.path.join(HERE, "rs_convert.py"), model, "--data-dir", data, "--out", od],
                           capture_output=True, text=True)
        rep = json.load(open(os.path.join(od, "report.json")))
        res = {"shacl_conforms": rep["shacl_conforms"], "convert_exit": p.returncode, "targets": {}}
        if not rep["shacl_conforms"]:
            res["shacl_messages"] = sorted({l.strip()[len("Message: "):] for l in rep["shacl_report"].splitlines()
                                            if l.strip().startswith("Message:")})
            results[name] = res
            continue
        con = duckdb.connect()
        for t in os.listdir(data):
            if t.endswith(".parquet"):
                con.execute(f"CREATE VIEW {t[:-8]} AS SELECT * FROM read_parquet('{os.path.join(data, t)}')")
        for target, info in rep["targets"].items():
            if info["status"] != "emitted":
                res["targets"][target] = {"status": "unsupported", "gaps": info["gaps"]}
                continue
            runs = (run_mf(info["path"], groups, metric) if target == "metricflow"
                    else run_malloy(info["path"], data, groups, metric, os.path.join(od, "malloy", "results")))
            allowed = [set(r["group_by_only"]) for r in info.get("restrictions", [])]
            per = {}
            for g, r in runs.items():
                n = len(groups[g])
                sql = (rq1.sql_for(rq1metric, g, "left", "safe", "needed") if refkind == "ref" else all_members_sql(g))
                ref = sql_rows(con, sql, n) if sql else None
                predicted_refused = any(not {t for t, _ in groups[g]} <= a for a in allowed)
                entry = {"status": r["status"], "predicted": "refused" if predicted_refused else "ok",
                         "prediction_holds": (r["status"] == "refused") == predicted_refused}
                if r["status"] == "ok":
                    entry["compare"] = compare(ref, r["rows"])
                    entry["value_total"] = r["rows"].get(()) if g == "total" else None
                    entry["ref_total"] = ref.get(()) if (ref and g == "total") else None
                else:
                    entry["message"] = r["message"]
                per[g] = entry
            res["targets"][target] = {"status": "executed", "per_grouping": per}
        results[name] = res
    json.dump(results, open(os.path.join(OUT, "outcome.json"), "w"), indent=1, default=str)
    print(json.dumps(results, indent=1, default=str))


if __name__ == "__main__":
    main()
