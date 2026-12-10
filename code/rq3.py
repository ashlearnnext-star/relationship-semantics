"""RQ3: with explicit relationship semantics, do tools agree, and does validation catch data that would make them
disagree?

Part A (agreement). Each tool profile maps a model to one interpretation (J, A, E) from rq1.py, either from its
documented defaults (no explicit semantics) or from explicit statements in the vocabulary (design/vocab.ttl),
translated into the tool's own settings. A statement the tool has no setting for is reported as unsupported
instead of being silently replaced. We run the 36 RQ1 queries for every profile and count queries on which the
profiles disagree.

Part B (validation). (1) SHACL shapes are generated from the vocabulary statements and run on the RQ2 sample.
(2) On the full SF1 data restricted to rows that conform to the generated shapes, inner and outer joins must give
identical results; fan-out must still differ, because it is structural, not a data error.
"""
import itertools, json, sys
import duckdb
import rq1

DB = sys.argv[1] if len(sys.argv) > 1 else "tpcds_sf1.duckdb"
OUT = sys.argv[2] if len(sys.argv) > 2 else "results"

# Explicit statements (vocabulary terms) for this model.
RETAIN = {"unmatchedRows": "Retain", "fanOut": "GrainSafe", "joinScope": "WhenReferenced"}
DROP = {"unmatchedRows": "Drop", "fanOut": "GrainSafe", "joinScope": "WhenReferenced"}

# Tool profiles. Defaults and settings as documented (sources in plan.md; re-verify each against the live page
# before the paper cites it). Each returns (J, A, E) or ("unsupported", reason).
def tableau(s):
    if s is None:   # relationships; Performance Options default "Some records match"; measures at native level
        return ("left", "safe", "needed")
    j = {"Retain": "left", "Drop": "inner"}[s["unmatchedRows"]]   # Some records match / All records match
    if s["fanOut"] != "GrainSafe":
        return ("unsupported", "no setting to reject fan-out")
    return (j, "safe", "needed")

def powerbi(s):
    if s is None:   # Assume Referential Integrity off by default (opt-in, DirectQuery only)
        return ("left", "safe", "needed")
    j = {"Retain": "left", "Drop": "inner"}[s["unmatchedRows"]]   # RI off / RI on
    return (j, "safe", "needed")

def looker(s):
    if s is None:   # join type default left_outer; relationship default many_to_one, so no symmetric
        return ("left", "flat", "needed")   # aggregates on an undeclared fan-out join
    j = {"Retain": "left", "Drop": "inner"}[s["unmatchedRows"]]   # type: left_outer / inner
    return (j, "safe", "needed")            # relationship declared, so symmetric aggregates apply

def metricflow(s):
    if s is None:   # left joins chosen by entity type; fan-out joins blocked; facts aggregated separately
        return ("left", "safe", "needed")
    if s["unmatchedRows"] == "Drop":
        return ("unsupported", "join type is chosen by MetricFlow (left joins); no inner-join setting")
    return ("left", "safe", "needed")

def flattening(s):
    if s is None:   # a converter that writes one wide table with inner joins (Ossie #835: silent INNER)
        return ("inner", "flat", "all")
    j = {"Retain": "left", "Drop": "inner"}[s["unmatchedRows"]]
    if s["fanOut"] == "GrainSafe":
        return ("unsupported", "a single flattened table cannot aggregate measures at different grains")
    return (j, "flat", "all")

PROFILES = {"Tableau": tableau, "Power BI": powerbi, "Looker": looker, "MetricFlow": metricflow,
            "Flattening converter": flattening}


def run_all(con, interps):
    vals = {}
    for metric, g in itertools.product(rq1.METRICS, rq1.GROUPINGS):
        n = len(rq1.GROUPINGS[g])
        for I in interps:
            r = con.execute(rq1.sql_for(metric, g, *I)).fetchall()
            vals[(metric, g, I)] = {rq1.key(x, n): x[n] for x in r}
    return vals


def same(a, b):
    if set(a) != set(b):
        return False
    for k in a:
        x, y = a[k], b[k]
        if (x is None) != (y is None):
            return False
        if x is not None and abs(float(x) - float(y)) > 1e-9 * max(1.0, abs(float(x))):
            return False
    return True


def agreement(vals, chosen):
    """chosen: profile -> interpretation (supported only). Queries where at least two profiles differ."""
    names = list(chosen)
    dis = 0
    for metric, g in itertools.product(rq1.METRICS, rq1.GROUPINGS):
        base = vals[(metric, g, chosen[names[0]])]
        if any(not same(base, vals[(metric, g, chosen[p])]) for p in names[1:]):
            dis += 1
    return dis


def shapes_from_vocab(rels):
    """Generate SHACL from relationship statements: ManyToOne -> maxCount 1 on the reference and on the
    dimension's attributes (key uniqueness); every relationship -> sh:class (orphans); Drop -> minCount 1 as an
    sh:Info result (the row will be excluded), Retain -> minCount 1 as sh:Warning (the row lands in 'unknown')."""
    out = ["@prefix sh: <http://www.w3.org/ns/shacl#> .", "@prefix v: <https://example.org/tpcds/vocab#> ."]
    for name, r in rels.items():
        sev = "sh:Info" if r["unmatchedRows"] == "Drop" else "sh:Warning"
        out.append(f"""v:{name}Shape a sh:NodeShape ; sh:targetClass v:{r['from']} ;
  sh:property [ sh:path v:{r['prop']} ; sh:maxCount 1 ; sh:message "R2: more than one {r['prop']}" ] ;
  sh:property [ sh:path v:{r['prop']} ; sh:minCount 1 ; sh:severity {sev} ; sh:message "R1: no {r['prop']}" ] ;
  sh:property [ sh:path v:{r['prop']} ; sh:class v:{r['to']} ; sh:message "R1/R6: {r['prop']} key matches no {r['to']}" ] .""")
        if r["cardinality"] == "ManyToOne":
            for a in r["to_attributes"]:
                out.append(f"""v:{name}KeyShape_{a} a sh:NodeShape ; sh:targetClass v:{r['to']} ;
  sh:property [ sh:path v:{a} ; sh:maxCount 1 ; sh:message "R2/R6: {r['to']} key not unique" ] .""")
    return "\n".join(out)


def main():
    import os
    os.makedirs(OUT, exist_ok=True)
    res = {}
    con = duckdb.connect(DB, read_only=True)
    con.execute("SET threads TO 2")

    # ---- Part A
    scenarios = {"documented defaults": None, "explicit: Retain + GrainSafe": RETAIN, "explicit: Drop + GrainSafe": DROP}
    chosen, unsupported = {}, {}
    for sc, s in scenarios.items():
        chosen[sc], unsupported[sc] = {}, {}
        for p, f in PROFILES.items():
            r = f(s)
            if r[0] == "unsupported":
                unsupported[sc][p] = r[1]
            else:
                chosen[sc][p] = r
    interps = sorted({I for sc in chosen.values() for I in sc.values()})
    vals = run_all(con, interps)
    res["part_a"] = {sc: {"profiles": {p: "/".join(I) for p, I in chosen[sc].items()},
                          "unsupported": unsupported[sc],
                          "queries_with_disagreement_of_36": agreement(vals, chosen[sc])}
                     for sc in scenarios}

    # ---- Part B (1): generated shapes on the RQ2 sample
    rels = {"SaleCustomer": {"from": "StoreSale", "to": "Customer", "prop": "customer", "cardinality": "ManyToOne",
                             "unmatchedRows": "Retain", "to_attributes": ["birthCountry", "customerId"]},
            "SaleStore": {"from": "StoreSale", "to": "Store", "prop": "store", "cardinality": "ManyToOne",
                          "unmatchedRows": "Retain", "to_attributes": ["employees"]}}
    ttl = shapes_from_vocab(rels)
    with open(f"{OUT}/rq3_generated_shapes.ttl", "w") as f:
        f.write(ttl)
    import rq2
    from rdflib import Graph
    from pyshacl import validate
    g, sales, truth = rq2.build(con)
    conforms, rg, _ = validate(g, shacl_graph=Graph().parse(data=ttl, format="turtle"), inference="none")
    q = """PREFIX sh: <http://www.w3.org/ns/shacl#>
           SELECT ?msg ?sev (COUNT(DISTINCT ?f) AS ?n) WHERE { ?r a sh:ValidationResult ; sh:focusNode ?f ;
           sh:resultMessage ?msg ; sh:resultSeverity ?sev } GROUP BY ?msg ?sev"""
    res["part_b_generated_shapes"] = {"conforms": conforms, "planted_or_natural": {k: len(v) for k, v in truth.items()},
                                      "results": {f"{m} [{str(s).split('#')[-1]}]": int(n) for m, s, n in rg.query(q)}}

    # ---- Part B (2): conforming data -> join type no longer matters; fan-out still does
    mem = duckdb.connect()
    mem.execute(f"ATTACH '{DB}' AS t (READ_ONLY)")
    for tbl in ("date_dim", "customer", "item", "store", "store_returns"):
        mem.execute(f"CREATE VIEW {tbl} AS SELECT * FROM t.{tbl}")
    mem.execute("""CREATE VIEW store_sales AS SELECT * FROM t.store_sales WHERE ss_sold_date_sk IS NOT NULL
                   AND ss_customer_sk IS NOT NULL AND ss_store_sk IS NOT NULL AND ss_item_sk IS NOT NULL""")
    # store_returns keys are not filtered: count how many would violate, for the record
    res["part_b_conforming"] = {"store_returns_rows_with_a_missing_key": mem.execute(
        "SELECT COUNT(*) FROM store_returns WHERE sr_returned_date_sk IS NULL OR sr_customer_sk IS NULL OR sr_store_sk IS NULL").fetchone()[0]}
    mem.execute("""CREATE OR REPLACE VIEW store_returns AS SELECT * FROM t.store_returns WHERE sr_returned_date_sk IS NOT NULL
                   AND sr_customer_sk IS NOT NULL AND sr_store_sk IS NOT NULL AND sr_item_sk IS NOT NULL""")
    allI = rq1.INTERP
    v2 = run_all(mem, allI)
    def count(pred):
        return sum(1 for m, gg in itertools.product(rq1.METRICS, rq1.GROUPINGS)
                   if not same(v2[(m, gg, pred[0])], v2[(m, gg, pred[1])]))
    res["part_b_conforming"].update({
        "inner_vs_left_flat_all_differ_of_36": count([("inner", "flat", "all"), ("left", "flat", "all")]),
        "inner_vs_left_safe_needed_differ_of_36": count([("inner", "safe", "needed"), ("left", "safe", "needed")]),
        "inner_vs_left_safe_all_differ_of_36": count([("inner", "safe", "all"), ("left", "safe", "all")]),
        "flat_vs_safe_left_needed_differ_of_36": count([("left", "flat", "needed"), ("left", "safe", "needed")]),
        "inner_vs_left_flat_all_which": [
            {"metric": m, "grouping": gg,
             "inner_total": float(sum(float(x) for x in v2[(m, gg, ("inner", "flat", "all"))].values() if x is not None)),
             "left_total": float(sum(float(x) for x in v2[(m, gg, ("left", "flat", "all"))].values() if x is not None))}
            for m, gg in itertools.product(rq1.METRICS, rq1.GROUPINGS)
            if not same(v2[(m, gg, ("inner", "flat", "all"))], v2[(m, gg, ("left", "flat", "all"))])],
        "customers_with_sales_and_no_returns": mem.execute(
            "SELECT COUNT(DISTINCT ss_customer_sk) FROM store_sales WHERE ss_customer_sk NOT IN "
            "(SELECT sr_customer_sk FROM store_returns)").fetchone()[0],
        "any_interpretation_differs_of_36": sum(1 for m, gg in itertools.product(rq1.METRICS, rq1.GROUPINGS)
                                                 if any(not same(v2[(m, gg, allI[0])], v2[(m, gg, I)]) for I in allI[1:])),
    })
    with open(f"{OUT}/rq3_results.json", "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
