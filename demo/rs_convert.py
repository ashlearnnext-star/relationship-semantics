"""Convert a semantic model with relationship statements (vocabulary rs:) to tool configurations.

    python rs_convert.py MODEL.ttl --data-dir DIR --out OUTDIR [--shapes shapes_model.ttl]

Steps:
  1. Check the model with SHACL (shapes_model.ttl). A model that leaves a decision open is refused (exit 2).
  2. For each target (dbt MetricFlow, Malloy), look up every statement in the target's capability table.
     If every statement is supported, emit the configuration; otherwise emit nothing for that target and
     report which statement it cannot express and why. No target silently falls back to its default.
  3. Record restrictions: queries the target is expected to refuse although the configuration is written
     (MetricFlow and a dimension measure under rs:AllMembers).
  4. Write OUTDIR/report.json.

The capability tables record documented or observed behaviour (paper, Sect. 6 and RQ3):
  MetricFlow joins fact to dimension with left outer joins and has no inner-join setting (rs:Drop unsupported);
  it aggregates each semantic model separately (rs:GrainSafe) and sums a measure stored on a dimension over all
  rows of that dimension (rs:AllMembers; observed by executing it, no setting for rs:ReferencedMembers).
  Malloy joins are left outer; a measure on a join_one dimension uses symmetric aggregates, which sum each
  referenced dimension row once (rs:ReferencedMembers). Summing over all members needs a source based on the
  dimension, which drops fact rows that match no dimension row; this converter emits that only when the
  relationship states rs:Drop (not implemented here), so rs:AllMembers is reported as unsupported.
"""
import argparse, json, os, sys
from rdflib import Graph, Namespace, RDF

RS = Namespace("https://example.org/relsem#")


def local(u):
    return str(u).split("#")[-1].split("/")[-1]


def load(path):
    g = Graph()
    g.parse(path, format="turtle")
    ds = {}
    for d in g.subjects(RDF.type, RS.Dataset):
        ds[local(d)] = {"table": str(g.value(d, RS.table)), "key": g.value(d, RS.key),
                        "attributes": sorted(str(a) for a in g.objects(d, RS.attribute))}
    rels = []
    for r in g.subjects(RDF.type, RS.Relationship):
        rels.append({"name": local(r), "from": local(g.value(r, RS["from"])), "to": local(g.value(r, RS.to)),
                     "fromKey": str(g.value(r, RS.fromKey)), "toKey": str(g.value(r, RS.toKey)),
                     **{p: local(g.value(r, RS[p])) if g.value(r, RS[p]) is not None else None
                        for p in ("cardinality", "unmatchedRows", "joinScope", "traversal")}})
    meas = {}
    for m in g.subjects(RDF.type, RS.Measure):
        meas[local(m)] = {"dataset": local(g.value(m, RS.measureGrain)), "column": str(g.value(m, RS.column)),
                          "memberScope": local(g.value(m, RS.memberScope)) if g.value(m, RS.memberScope) else None}
    mets = {}
    for m in g.subjects(RDF.type, RS.Metric):
        if g.value(m, RS.numerator) is not None:
            kind, a, b = "ratio", g.value(m, RS.numerator), g.value(m, RS.denominator)
        else:
            kind, a, b = "difference", g.value(m, RS.minuend), g.value(m, RS.subtrahend)
        mets[local(m)] = {"kind": kind, "a": local(a), "b": local(b),
                          "fanOut": local(g.value(m, RS.fanOut)) if g.value(m, RS.fanOut) else None}
    return g, {"datasets": ds, "relationships": rels, "measures": meas, "metrics": mets}


def check(g, shapes):
    from pyshacl import validate
    sg = Graph().parse(shapes, format="turtle")
    ok, _, text = validate(g, shacl_graph=sg, advanced=True, inference="none")
    return ok, text


def statements(m):
    """Every statement in the model, as (subject, term, value)."""
    out = []
    for r in m["relationships"]:
        for p in ("unmatchedRows", "joinScope", "traversal"):
            if r[p]:
                out.append((r["name"], p, r[p]))
    for name, x in m["measures"].items():
        if x["memberScope"]:
            out.append((name, "memberScope", x["memberScope"]))
    for name, x in m["metrics"].items():
        if x["fanOut"]:
            out.append((name, "fanOut", x["fanOut"]))
    return out


# (term, value) -> None if supported, else the reason it is not
MF_CAPS = {
    ("unmatchedRows", "Retain"): None,
    ("unmatchedRows", "Drop"): "MetricFlow joins fact to dimension with left outer joins; it documents no inner-join setting.",
    ("joinScope", "WhenReferenced"): None,
    ("traversal", "Forward"): None,
    ("fanOut", "GrainSafe"): None,
    ("memberScope", "AllMembers"): None,
    ("memberScope", "ReferencedMembers"): "MetricFlow sums a measure of a dimension's semantic model over all of its rows; it has no setting that restricts it to the rows the facts reference.",
}


def malloy_caps(m):
    def cap(subject, term, value):
        if (term, value) in {("unmatchedRows", "Retain"), ("joinScope", "WhenReferenced"), ("traversal", "Forward"),
                             ("fanOut", "GrainSafe"), ("memberScope", "ReferencedMembers")}:
            return None
        if (term, value) == ("memberScope", "AllMembers"):
            dim = m["measures"][subject]["dataset"]
            if all(r["unmatchedRows"] == "Drop" for r in m["relationships"] if r["to"] == dim):
                return "Exact with rs:Drop from a source based on the dimension; not implemented in this converter."
            return ("Summing over all members needs a Malloy source based on the dimension, which drops fact rows "
                    "without a matching dimension row; the relationship states rs:Retain.")
        return f"No translation of rs:{term} rs:{value} to Malloy in this converter."
    return cap


def facts(m):
    return sorted({r["from"] for r in m["relationships"]})


def structural_gaps(m, target):
    """Model structures a target cannot express, independent of the statements."""
    if target == "malloy" and len(facts(m)) > 1:
        return [{"subject": k, "statement": "metric over two fact datasets",
                 "reason": "A Malloy source has one base table; a metric over two facts grouped by shared dimensions "
                           "needs a dimension reached from both, which this converter does not build."}
                for k, v in m["metrics"].items() if m["measures"][v["a"]]["dataset"] != m["measures"][v["b"]]["dataset"]]
    return []


def restrictions(m, target):
    """Queries a target is expected to refuse although the configuration is written."""
    out = []
    if target == "metricflow":
        for k, v in m["measures"].items():
            if v["memberScope"] == "AllMembers":
                out.append({"subject": k, "group_by_only": [v["dataset"]],
                            "reason": "MetricFlow reaches no other dimension from a measure on a dimension's semantic "
                                      "model, because the path would cross a one-to-many relationship."})
    return out


def unsupported(m, cap):
    out = []
    for s, t, v in statements(m):
        why = cap(s, t, v) if callable(cap) else cap.get((t, v), f"No documented setting for rs:{t} rs:{v}.")
        if why:
            out.append({"subject": s, "statement": f"rs:{t} rs:{v}", "reason": why})
    return out


def emit_metricflow(m, data_dir, outdir):
    d = os.path.join(outdir, "metricflow")
    os.makedirs(os.path.join(d, "models"), exist_ok=True)
    with open(os.path.join(d, "dbt_project.yml"), "w") as f:
        f.write("name: rs_demo\nversion: '1.0'\nconfig-version: 2\nprofile: rs_demo\nmodel-paths: [models]\n"
                "models: {rs_demo: {+materialized: view}}\n")
    with open(os.path.join(d, "profiles.yml"), "w") as f:
        f.write(f"rs_demo:\n  target: dev\n  outputs:\n    dev: {{type: duckdb, path: {os.path.abspath(d)}/mf.duckdb, threads: 2}}\n")
    for name, x in m["datasets"].items():
        with open(os.path.join(d, "models", f"{name}.sql"), "w") as f:
            f.write(f"select * from read_parquet('{os.path.abspath(data_dir)}/{x['table']}.parquet')\n")
    with open(os.path.join(d, "models", "metricflow_time_spine.sql"), "w") as f:
        f.write("select cast(range as date) as date_day from range(date '1997-01-01', date '2005-01-01', interval 1 day)\n")
    y = ["models:", "  - name: metricflow_time_spine", "    time_spine: {standard_granularity_column: date_day}",
         "    columns: [{name: date_day, granularity: day}]", "", "semantic_models:"]
    for name, x in m["datasets"].items():
        y += [f"  - name: {name}", f"    model: ref('{name}')",
              # MetricFlow requires a time dimension for every measure; the model has none, so a constant one
              # is added. No demo query groups or filters by it.
              "    defaults: {agg_time_dimension: rs_time}"]
        ents = []
        if x["key"]:
            ents.append(f"{{name: {name}, type: primary, expr: {x['key']}}}")
        else:
            y.append(f"    primary_entity: {name}_row")
        for r in m["relationships"]:
            if r["from"] == name:
                ents.append(f"{{name: {r['to']}, type: foreign, expr: {r['fromKey']}}}")
        y.append(f"    entities: [{', '.join(ents)}]")
        dims = [f"{{name: {a}, type: categorical}}" for a in x["attributes"]]
        dims.append("{name: rs_time, type: time, expr: \"cast('2000-01-01' as date)\", type_params: {time_granularity: day}}")
        y.append(f"    dimensions: [{', '.join(dims)}]")
        ms = [f"{{name: {k}_measure, agg: sum, expr: {v['column']}}}" for k, v in m["measures"].items() if v["dataset"] == name]
        if ms:
            y.append(f"    measures: [{', '.join(ms)}]")
    y += ["", "metrics:"]
    for k in m["measures"]:
        y.append(f"  - {{name: {k}, type: simple, type_params: {{measure: {k}_measure}}}}")
    for k, v in m["metrics"].items():
        if v["kind"] == "ratio":
            y.append(f"  - {{name: {k}, type: ratio, type_params: {{numerator: {v['a']}, denominator: {v['b']}}}}}")
        else:
            y.append(f"  - {{name: {k}, type: derived, type_params: {{expr: {v['a']} - {v['b']}, "
                     f"metrics: [{{name: {v['a']}}}, {{name: {v['b']}}}]}}}}")
    with open(os.path.join(d, "models", "semantic.yml"), "w") as f:
        f.write("\n".join(y) + "\n")
    return d


def emit_malloy(m, outdir):
    """Source based on the fact dataset; dimensions joined join_one; dimension measures by symmetric aggregates."""
    d = os.path.join(outdir, "malloy")
    os.makedirs(d, exist_ok=True)
    fs = set(facts(m))
    lines = []
    for name, x in m["datasets"].items():
        if name not in fs:
            lines.append(f"source: {name} is duckdb.table('{x['table']}.parquet') extend {{ primary_key: {x['key']} }}")
    for fact in sorted(fs):
        body = [f"  join_one: {r['to']} with {r['fromKey']}" for r in m["relationships"] if r["from"] == fact]
        meas = []
        for k, v in m["measures"].items():
            meas.append(f"    {k} is {v['column']}.sum()" if v["dataset"] == fact
                        else f"    {k} is {v['dataset']}.{v['column']}.sum()")
        for k, v in m["metrics"].items():
            # Malloy sums over no rows to 0 (COALESCE(SUM(..), 0)), so a plain ratio gives +inf for a group
            # with no dimension rows; MetricFlow and SQL give NULL (NULLIF). The guard keeps the ratio the same.
            meas.append(f"    {k} is pick {v['a']} / {v['b']} when {v['b']} != 0 else null" if v["kind"] == "ratio"
                        else f"    {k} is {v['a']} - {v['b']}")
        x = m["datasets"][fact]
        lines.append(f"source: {fact} is duckdb.table('{x['table']}.parquet') extend {{\n" + "\n".join(body)
                     + "\n  measure:\n" + "\n".join(meas) + "\n}")
    path = os.path.join(d, "model.malloy")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--shapes", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "shapes_model.ttl"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    g, m = load(a.model)
    ok, text = check(g, a.shapes)
    report = {"model": os.path.basename(a.model), "shacl_conforms": ok, "targets": {}}
    if not ok:
        report["shacl_report"] = text
        json.dump(report, open(os.path.join(a.out, "report.json"), "w"), indent=1)
        print(text)
        sys.exit(2)
    for target, cap in (("metricflow", MF_CAPS), ("malloy", malloy_caps(m))):
        gaps = unsupported(m, cap) + structural_gaps(m, target)
        if gaps:
            report["targets"][target] = {"status": "unsupported", "gaps": gaps}
        else:
            path = emit_metricflow(m, a.data_dir, a.out) if target == "metricflow" else emit_malloy(m, a.out)
            report["targets"][target] = {"status": "emitted", "path": path, "restrictions": restrictions(m, target)}
    json.dump(report, open(os.path.join(a.out, "report.json"), "w"), indent=1)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
