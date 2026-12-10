"""RQ1 rerun with one NULL/zero rule for all eight interpretations (revision, 10 Dec 2026).

Changes from rq1.py (kept unchanged for the historical run):
  1. Net sales under flat aggregation now uses COALESCE(SUM(sales),0) - COALESCE(SUM(returns),0), the same
     absent-is-zero rule the grain-safe interpretations already used. Before, a group with sales but no returns
     gave NULL under flat aggregation and a number under grain-safe aggregation.
  2. Comparison is NULL-safe and reports group-set and value differences separately:
       - groups_missing / groups_extra: group keys (NULL keys compared as equal) present only in one result;
       - null_mismatch: shared group where exactly one value is NULL;
       - value_differs: shared group, both non-NULL, and
             |v - r| / |r| > 1e-9 for r != 0, or |v - r| > 1e-6 for r == 0 (flagged zero_ref).
     A query diverges if any of the four counts is non-zero.
  3. Value ratios v / r are reported separately (only for r > 0 and v > 0), with the group that gives the
     largest ratio, so a reader can see where a headline factor comes from.

Usage: python rq1_nullsafe.py <tpcds_sf1.duckdb> <out_dir>
"""
import csv, itertools, json, os, sys, time
import duckdb

import rq1
from rq1 import METRICS, GROUPINGS, INTERP, REF, key

REL_TOL, ABS_TOL = 1e-9, 1e-6

_orig_sql_for = rq1.sql_for


def sql_for(metric, g, J, A, E):
    q = _orig_sql_for(metric, g, J, A, E)
    if METRICS[metric] == "net" and A == "flat":
        q = q.replace("SUM(ss.ss_ext_sales_price) - SUM(sr.sr_return_amt)",
                      "COALESCE(SUM(ss.ss_ext_sales_price), 0) - COALESCE(SUM(sr.sr_return_amt), 0)", 1)
    return q


def compare(ref, cur):
    shared = [k for k in ref if k in cur]
    out = {"groups_ref": len(ref), "groups": len(cur),
           "groups_missing": sum(1 for k in ref if k not in cur),
           "groups_extra": sum(1 for k in cur if k not in ref),
           "null_mismatch": 0, "value_differs": 0, "zero_ref_differs": 0,
           "max_rel_diff": 0.0, "max_ratio": None, "max_ratio_group": None}
    for k in shared:
        r, v = ref[k], cur[k]
        if r is None and v is None:
            continue
        if (r is None) != (v is None):
            out["null_mismatch"] += 1
            continue
        r, v = float(r), float(v)
        if r == 0:
            if abs(v - r) > ABS_TOL:
                out["value_differs"] += 1
                out["zero_ref_differs"] += 1
            continue
        rel = abs(v - r) / abs(r)
        if rel > REL_TOL:
            out["value_differs"] += 1
        out["max_rel_diff"] = max(out["max_rel_diff"], rel)
        if r > 0 and v > 0:
            ratio = v / r
            if out["max_ratio"] is None or max(ratio, 1 / ratio) > max(out["max_ratio"], 1 / out["max_ratio"]):
                out["max_ratio"], out["max_ratio_group"] = ratio, "|".join(k) or "(total)"
    out["diverges"] = int(any(out[c] for c in ("groups_missing", "groups_extra", "null_mismatch", "value_differs")))
    out["group_set_only"] = int(out["diverges"] and not out["null_mismatch"] and not out["value_differs"])
    return out


def main():
    db, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    con = duckdb.connect(db, read_only=True)
    con.execute("SET threads TO 2")
    rows = []
    for metric, g in itertools.product(METRICS, GROUPINGS):
        n = len(GROUPINGS[g])
        res = {}
        for I in INTERP:
            res[I] = {key(x, n): x[n] for x in con.execute(sql_for(metric, g, *I)).fetchall()}
        for I in INTERP:
            c = compare(res[REF], res[I])
            rows.append({"metric": metric, "grouping": g, "J": I[0], "A": I[1], "E": I[2], **c})
        print(metric, g, "done", flush=True)

    with open(f"{outdir}/rq1_pairs_nullsafe.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

    summary = {"per_interpretation": {}, "total_divergent_pairs": 0, "group_set_only_pairs": 0,
               "null_mismatch_pairs": 0, "zero_ref_pairs": 0, "queries_divergent_under_some": 0,
               "largest_ratio": None}
    for I in INTERP:
        if I == REF:
            continue
        sel = [r for r in rows if (r["J"], r["A"], r["E"]) == I]
        summary["per_interpretation"]["/".join(I)] = {
            "divergent_queries": sum(r["diverges"] for r in sel),
            "by_metric": {m: sum(r["diverges"] for r in sel if r["metric"] == m) for m in METRICS}}
    nonref = [r for r in rows if (r["J"], r["A"], r["E"]) != REF]
    summary["total_divergent_pairs"] = sum(r["diverges"] for r in nonref)
    summary["group_set_only_pairs"] = sum(r["group_set_only"] for r in nonref)
    summary["null_mismatch_pairs"] = sum(1 for r in nonref if r["null_mismatch"])
    summary["zero_ref_pairs"] = sum(1 for r in nonref if r["zero_ref_differs"])
    qs = {(r["metric"], r["grouping"]) for r in nonref if r["diverges"]}
    summary["queries_divergent_under_some"] = len(qs)
    best = max((r for r in nonref if r["max_ratio"]), key=lambda r: max(r["max_ratio"], 1 / r["max_ratio"]))
    summary["largest_ratio"] = {k: best[k] for k in ("metric", "grouping", "J", "A", "E", "max_ratio", "max_ratio_group")}
    # named-product view: Tableau, Power BI and MetricFlow defaults share the reference profile, so only the
    # misdeclared Looker profile (left/flat/needed) can differ among the four named products
    summary["named_products_defaults_divergent_queries"] = summary["per_interpretation"]["left/flat/needed"]["divergent_queries"]
    with open(f"{outdir}/rq1_nullsafe_summary.json", "w") as f:
        json.dump(summary, f, indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
