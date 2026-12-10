"""RQ3 and the MetricFlow comparison rerun with the comparison rule of rq1_nullsafe.py (revision, 10 Dec 2026).

Changes from rq3.py and mf_compare.py (both kept unchanged for the historical run):
  1. Every comparison uses rq1_nullsafe.compare: group sets compared with NULL keys equal; a NULL against a value
     diverges; values diverge if |v - r| / |r| > 1e-9, or |v - r| > 1e-6 where r == 0. This is the rule stated in
     the paper (Sect. 5).
  2. SQL comes from rq1_nullsafe.sql_for (flat net sales with COALESCE, as in the v2 RQ1 rerun).
  3. Part A predicts no tool's M4 result, since no documentation settles member scope: predicted profiles are
     compared on the 30 queries without M4, and M4 comes from the executed MetricFlow run. The mapping of Drop
     to Tableau and Power BI is recorded as conditional.

Usage, from the repository root after code/mf_run.sh:
    python code/rq3_nullsafe.py tpcds_sf1.duckdb results/v2
Writes results/v2/rq3_nullsafe.json, results/v2/mf_results_nullsafe.json and results/v2/rq3_generated_shapes.ttl.
"""
import csv, itertools, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import duckdb
import rq1
import rq1_nullsafe

rq1.sql_for = rq1_nullsafe.sql_for          # rq3 calls rq1.sql_for at run time
import rq3                                   # reads DB and OUT from sys.argv

DIFF_KEYS = ("groups_missing", "groups_extra", "null_mismatch", "value_differs")


def diverges(ref, cur):
    c = rq1_nullsafe.compare(ref, cur)
    return any(c[k] for k in DIFF_KEYS)


rq3.same = lambda a, b: not diverges(a, b)  # used by rq3.agreement and rq3.main (Part B)

QUERIES = list(itertools.product(rq1.METRICS, rq1.GROUPINGS))
NO_M4 = [(m, g) for m, g in QUERIES if not m.startswith("M4")]
NAMED = ["Tableau", "Power BI", "Looker", "MetricFlow"]
CONDITIONAL_DROP = {"Tableau": "All records match: assumes every key matches",
                    "Power BI": "Assume referential integrity: DirectQuery only, assumes every key matches"}


def values(con, interps):
    vals = {}
    for m, g in QUERIES:
        n = len(rq1.GROUPINGS[g])
        for I in interps:
            vals[(m, g, I)] = {rq1.key(x, n): x[n] for x in con.execute(rq1.sql_for(m, g, *I)).fetchall()}
    return vals


def disagree(vals, chosen, queries):
    names = list(chosen)
    return [f"{m}|{g}" for m, g in queries
            if any(diverges(vals[(m, g, chosen[names[0]])], vals[(m, g, chosen[p])]) for p in names[1:])]


def differs_from_ref(vals, I, queries):
    return [f"{m}|{g}" for m, g in queries if diverges(vals[(m, g, rq1.REF)], vals[(m, g, I)])]


def mf_compare(con, mf_dir):
    def norm(v):
        if v in ("", None, "None", "nan", "<NULL>"):
            return "<NULL>"
        try:
            f = float(v)
            return str(int(f)) if f == int(f) else v
        except ValueError:
            return v
    res = {}
    for m, g in QUERIES:
        n = len(rq1.GROUPINGS[g])
        base = f"{mf_dir}/{m}__{g}"
        if os.path.exists(base + ".fail"):
            log = open(base + ".log").read().strip()
            res[f"{m}|{g}"] = {"status": "refused", "message": log.splitlines()[-1][:300] if log else ""}
            continue
        rows = list(csv.reader(open(base + ".csv")))
        mf = {tuple(norm(r[i]) for i in range(n)): (None if r[-1] in ("", "None") else float(r[-1]))
              for r in rows[1:]}
        matches = []
        for I in rq1.INTERP:
            ref = {rq1.key(x, n): x[n] for x in con.execute(rq1.sql_for(m, g, *I)).fetchall()}
            ref = {tuple(norm(k) for k in kk): v for kk, v in ref.items()}
            if not diverges(ref, mf):
                matches.append("/".join(I))
        res[f"{m}|{g}"] = {"status": "ok", "groups": len(mf), "matches": matches,
                           "matches_reference": "/".join(rq1.REF) in matches}
    return res


def main():
    os.makedirs(rq3.OUT, exist_ok=True)
    con = duckdb.connect(rq3.DB, read_only=True)
    con.execute("SET threads TO 2")

    # Executed MetricFlow, compared with all eight interpretations
    mf = mf_compare(con, "results/mf_out")
    with open(f"{rq3.OUT}/mf_results_nullsafe.json", "w") as f:
        json.dump(mf, f, indent=1)
    mf_m4 = {k: v for k, v in mf.items() if k.startswith("M4")}
    mf_m4_differ = sorted(k for k, v in mf_m4.items() if v["status"] == "refused" or not v["matches_reference"])

    # Part A: predicted profiles on the 30 queries without M4
    scenarios = {"documented defaults": None, "explicit: Retain + GrainSafe": rq3.RETAIN,
                 "explicit: Drop + GrainSafe": rq3.DROP}
    vals = values(con, rq1.INTERP)
    part_a = {}
    for sc, s in scenarios.items():
        chosen, unsupported = {}, {}
        for p, f in rq3.PROFILES.items():
            r = f(s)
            (unsupported if r[0] == "unsupported" else chosen)[p] = r[1] if r[0] == "unsupported" else r
        named = {p: I for p, I in chosen.items() if p in NAMED}
        part_a[sc] = {
            "profiles": {p: "/".join(I) for p, I in chosen.items()},
            "unsupported": unsupported,
            "conditional": CONDITIONAL_DROP if s is not None and s["unmatchedRows"] == "Drop" else {},
            "named_products_disagree_of_30_without_M4": disagree(vals, named, NO_M4),
            "all_profiles_disagree_of_30_without_M4": disagree(vals, chosen, NO_M4),
            "differs_from_reference_of_30_without_M4": {p: differs_from_ref(vals, I, NO_M4)
                                                        for p, I in chosen.items()},
        }
    d = part_a["documented defaults"]
    pred_named = sorted({q for p in NAMED if p in d["differs_from_reference_of_30_without_M4"]
                         for q in d["differs_from_reference_of_30_without_M4"][p]})
    flat_all = differs_from_ref(vals, ("inner", "flat", "all"), QUERIES)
    summary = {
        "named_products_at_defaults_differ_from_reference": {
            "predicted_without_M4": len(pred_named),
            "executed_MetricFlow_M4": len(mf_m4_differ),
            "total_of_36": len(pred_named) + len(mf_m4_differ),
            "queries": pred_named + mf_m4_differ},
        "flattening_converter_differs_from_reference_of_36": len(flat_all),
        "MetricFlow_matches_reference_of_36": sum(1 for v in mf.values() if v.get("matches_reference")),
        "MetricFlow_M4": {k: (v["status"] if v["status"] == "refused" else
                              ("matches reference" if v["matches_reference"] else "differs")) for k, v in mf_m4.items()},
    }

    # Part B (generated shapes, conforming data) from rq3.main, now with the NULL-safe rule and SQL
    rq3.main()
    old = os.path.join(rq3.OUT, "rq3_results.json")
    part_b = {k: v for k, v in json.load(open(old)).items() if k.startswith("part_b")}
    os.remove(old)
    res = {"rule": "rq1_nullsafe.compare (relative 1e-9; absolute 1e-6 at zero; NULL vs value diverges; NULL keys equal)",
           "summary": summary, "part_a": part_a, **part_b}
    with open(f"{rq3.OUT}/rq3_nullsafe.json", "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({"summary": summary, **{k: v for k, v in part_b.items() if k != "part_b_generated_shapes"},
                      "part_b_generated_shapes": part_b.get("part_b_generated_shapes")}, indent=1))


if __name__ == "__main__":
    main()
