"""Compare dbt MetricFlow results (mf_run.sh) with the eight RQ1 interpretations on the same data."""
import csv, glob, itertools, json, os, sys
import duckdb
sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(__file__))
import rq1, rq3
OUT = "results/mf_out"  # run from the repository root after code/mf_run.sh
con = duckdb.connect("tpcds_sf1.duckdb", read_only=True)

def norm(v):
    if v in ("", None, "None", "nan", "<NULL>"):
        return "<NULL>"
    try:
        f = float(v)
        return str(int(f)) if f == int(f) else v
    except ValueError:
        return v

res = {}
for metric, g in itertools.product(rq1.METRICS, rq1.GROUPINGS):
    n = len(rq1.GROUPINGS[g])
    base = f"{OUT}/{metric}__{g}"
    if os.path.exists(base + ".fail"):
        log = open(base + ".log").read()
        res[f"{metric}|{g}"] = {"status": "error", "message": log.strip().splitlines()[-1][:300] if log.strip() else ""}
        continue
    rows = list(csv.reader(open(base + ".csv")))
    hdr, body = rows[0], rows[1:]
    # group columns come first in the order requested; metric column last
    mf = {tuple(norm(r[i]) for i in range(n)): (None if r[-1] in ("", "None") else float(r[-1])) for r in body}
    matches = []
    for I in rq1.INTERP:
        ref = {rq1.key(x, n): x[n] for x in con.execute(rq1.sql_for(metric, g, *I)).fetchall()}
        ref = {tuple(norm(k) for k in kk): v for kk, v in ref.items()}
        if rq3.same(ref, mf):
            matches.append("/".join(I))
    res[f"{metric}|{g}"] = {"status": "ok", "groups": len(mf), "header": hdr, "matches": matches}
json.dump(res, open("results/mf_results.json", "w"), indent=1)
ok = [k for k, v in res.items() if v["status"] == "ok"]
print("ran", len(ok), "of 36; errors", 36 - len(ok))
from collections import Counter
print("matched interpretation sets:", Counter(tuple(res[k]["matches"]) for k in ok))
for k, v in res.items():
    if v["status"] == "error": print("ERR", k, v["message"])
    elif not v["matches"]: print("NOMATCH", k, v["header"], v["groups"])
