"""RQ2: which relationship semantics can OWL 2 and SHACL express or check, and which need new vocabulary?

Builds an RDF view of a TPC-DS SF1 sample (R2RML-style IRI templates on keys), plants known violations, and runs
  - SHACL Core shapes (pySHACL) for: missing key (R1), more than one match (R2), orphan key (R1/R6),
    duplicate dimension key (R2/R6, shows up as a multi-valued attribute once rows share an IRI);
  - OWL 2 RL reasoning (owlrl) with the same constraints stated as OWL axioms (functional properties).
Reports detections against the planted ground truth. Query semantics (keep or drop unmatched rows, fan-out-safe
aggregation, traversal direction) are not data constraints; the paper argues they need vocabulary (vocab.ttl).
"""
import json, random, sys, time
import duckdb
from rdflib import Graph, Literal, Namespace, RDF, XSD, OWL, RDFS
from pyshacl import validate

DB = sys.argv[1] if len(sys.argv) > 1 else "tpcds_sf1.duckdb"
OUT = sys.argv[2] if len(sys.argv) > 2 else "results"
N_SALES = int(sys.argv[3]) if len(sys.argv) > 3 else 5000
random.seed(20261209)

EX = Namespace("https://example.org/tpcds/")
V = Namespace("https://example.org/tpcds/vocab#")

SHAPES = """
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix v: <https://example.org/tpcds/vocab#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

v:StoreSaleShape a sh:NodeShape ; sh:targetClass v:StoreSale ;
  sh:property [ sh:path v:customer ; sh:maxCount 1 ; sh:message "R2: more than one customer" ] ;
  sh:property [ sh:path v:customer ; sh:minCount 1 ; sh:message "R1: no customer (row would be dropped by an inner join)" ] ;
  sh:property [ sh:path v:customer ; sh:class v:Customer ; sh:message "R1/R6: customer key matches no customer" ] ;
  sh:property [ sh:path v:store ; sh:maxCount 1 ; sh:message "R2: more than one store" ] ;
  sh:property [ sh:path v:store ; sh:minCount 1 ; sh:message "R1: no store (row would be dropped by an inner join)" ] ;
  sh:property [ sh:path v:store ; sh:class v:Store ; sh:message "R1/R6: store key matches no store" ] .

v:CustomerShape a sh:NodeShape ; sh:targetClass v:Customer ;
  sh:property [ sh:path v:birthCountry ; sh:maxCount 1 ; sh:message "R2/R6: customer key not unique (two rows share it)" ] ;
  sh:property [ sh:path v:customerId ; sh:maxCount 1 ; sh:message "R2/R6: customer key not unique (two rows share it)" ] .

v:StoreShape a sh:NodeShape ; sh:targetClass v:Store ;
  sh:property [ sh:path v:employees ; sh:maxCount 1 ; sh:message "R2/R6: store key not unique (two rows share it)" ] .
"""

OWL_AXIOMS = """
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix v: <https://example.org/tpcds/vocab#> .
v:customer a owl:ObjectProperty, owl:FunctionalProperty ; rdfs:domain v:StoreSale ; rdfs:range v:Customer .
v:store a owl:ObjectProperty, owl:FunctionalProperty ; rdfs:domain v:StoreSale ; rdfs:range v:Store .
v:birthCountry a owl:DatatypeProperty, owl:FunctionalProperty .
v:customerId a owl:DatatypeProperty, owl:FunctionalProperty .
v:employees a owl:DatatypeProperty, owl:FunctionalProperty .
v:StoreSale rdfs:subClassOf [ a owl:Restriction ; owl:onProperty v:customer ; owl:minCardinality 1 ] .
"""


def build(con):
    sales = con.execute(f"""SELECT ss_ticket_number, ss_item_sk, ss_customer_sk, ss_store_sk, ss_ext_sales_price
        FROM store_sales USING SAMPLE {N_SALES} ROWS (reservoir, 20261209)""").fetchall()
    cust_keys = sorted({r[2] for r in sales if r[2] is not None})
    store_keys = sorted({r[3] for r in sales if r[3] is not None})
    custs = con.execute(f"SELECT c_customer_sk, c_customer_id, c_birth_country FROM customer WHERE c_customer_sk IN ({','.join(map(str, cust_keys))})").fetchall()
    stores = con.execute("SELECT s_store_sk, s_number_employees FROM store").fetchall()
    stores = [s for s in stores if s[0] in set(store_keys)]

    truth = {"missing_customer": [], "missing_store": [], "orphan_customer": [], "duplicate_customer": [],
             "duplicate_store": []}
    # plant violations
    sales = [list(r) for r in sales]
    with_cust = [i for i, r in enumerate(sales) if r[2] is not None]
    for i in random.sample(with_cust, 25):                 # orphan keys: point at customers that do not exist
        sales[i][2] = 9_000_000 + i
        truth["orphan_customer"].append(i)
    dup_c = random.sample(custs, 10)                          # duplicate dimension keys: a second row per key
    extra_c = [(c[0], c[1] + "X", (c[2] or "UNKNOWN") + " (dup)") for c in dup_c]
    truth["duplicate_customer"] = [c[0] for c in dup_c]
    dup_s = random.sample(stores, 1)
    extra_s = [(s[0], (s[1] or 0) + 1) for s in dup_s]
    truth["duplicate_store"] = [s[0] for s in dup_s]
    for i, r in enumerate(sales):
        if r[2] is None:
            truth["missing_customer"].append(i)
        if r[3] is None:
            truth["missing_store"].append(i)

    g = Graph()
    for i, (tk, it, ck, sk, price) in enumerate(sales):
        s = EX[f"sale/{i}"]
        g.add((s, RDF.type, V.StoreSale))
        if price is not None:
            g.add((s, V.extSalesPrice, Literal(float(price), datatype=XSD.decimal)))
        if ck is not None:
            g.add((s, V.customer, EX[f"customer/{ck}"]))
        if sk is not None:
            g.add((s, V.store, EX[f"store/{sk}"]))
    for ck, cid, country in custs + extra_c:
        c = EX[f"customer/{ck}"]
        g.add((c, RDF.type, V.Customer))
        g.add((c, V.customerId, Literal(cid)))
        if country is not None:
            g.add((c, V.birthCountry, Literal(country)))
    for sk, emp in stores + extra_s:
        s = EX[f"store/{sk}"]
        g.add((s, RDF.type, V.Store))
        if emp is not None:
            g.add((s, V.employees, Literal(int(emp), datatype=XSD.integer)))
    return g, sales, truth


def shacl(g):
    shapes = Graph().parse(data=SHAPES, format="turtle")
    t0 = time.time()
    conforms, rg, _ = validate(g, shacl_graph=shapes, inference="none", allow_warnings=True)
    q = """PREFIX sh: <http://www.w3.org/ns/shacl#>
           SELECT ?focus ?msg WHERE { ?r a sh:ValidationResult ; sh:focusNode ?focus ; sh:resultMessage ?msg }"""
    found = {}
    for focus, msg in rg.query(q):
        found.setdefault(str(msg), set()).add(str(focus))
    return conforms, found, round(time.time() - t0, 1)


def owl_check(g):
    import owlrl
    h = Graph()
    for t in g:
        h.add(t)
    h.parse(data=OWL_AXIOMS, format="turtle")
    before = len(h)
    typed_before = sum(1 for _ in h.triples((None, RDF.type, V.Customer)))
    t0 = time.time()
    owlrl.DeductiveClosure(owlrl.OWLRL_Semantics).expand(h)
    # owlrl records inconsistencies as triples on owlrl's error node
    errs = [str(o) for s, p, o in h if "error" in str(p).lower() or "error" in str(s).lower()]
    orphan_typed = sum(1 for _ in h.triples((None, RDF.type, V.Customer)))
    lit_same = sum(1 for a, _, b in h.triples((None, OWL.sameAs, None)) if isinstance(a, Literal) and a != b)
    return {"customers_typed_before_reasoning": typed_before, "sameAs_between_different_literals": lit_same,"triples_before": before, "triples_after": len(h), "seconds": round(time.time() - t0, 1),
            "error_markers": len(errs), "error_examples": errs[:5], "customers_typed_after_reasoning": orphan_typed}


def main():
    import os
    os.makedirs(OUT, exist_ok=True)
    con = duckdb.connect(DB, read_only=True)
    g, sales, truth = build(con)
    g.serialize(f"{OUT}/rq2_sample.ttl", format="turtle")
    conforms, found, secs = shacl(g)
    res = {"sales_rows": len(sales), "triples": len(g), "shacl_seconds": secs, "conforms": conforms,
           "planted_or_natural": {k: len(v) for k, v in truth.items()},
           "shacl_results_by_message": {k: len(v) for k, v in found.items()}}
    # match detections to ground truth
    sale = lambda i: str(EX[f"sale/{i}"])
    m = lambda key: next((v for k, v in found.items() if k.startswith(key)), set())
    res["detected"] = {
        "missing_customer": len({sale(i) for i in truth["missing_customer"]} & m("R1: no customer")),
        "missing_store": len({sale(i) for i in truth["missing_store"]} & m("R1: no store")),
        "orphan_customer": len({sale(i) for i in truth["orphan_customer"]} & m("R1/R6: customer key")),
        "duplicate_customer": len({str(EX[f"customer/{k}"]) for k in truth["duplicate_customer"]} & m("R2/R6: customer key")),
        "duplicate_store": len({str(EX[f"store/{k}"]) for k in truth["duplicate_store"]} & m("R2/R6: store key")),
    }
    res["false_positives"] = {
        "missing_customer": len(m("R1: no customer") - {sale(i) for i in truth["missing_customer"]}),
        "missing_store": len(m("R1: no store") - {sale(i) for i in truth["missing_store"]}),
        "orphan_customer": len(m("R1/R6: customer key") - {sale(i) for i in truth["orphan_customer"]}),
        "duplicate_customer": len(m("R2/R6: customer key") - {str(EX[f"customer/{k}"]) for k in truth["duplicate_customer"]}),
        "duplicate_store": len(m("R2/R6: store key") - {str(EX[f"store/{k}"]) for k in truth["duplicate_store"]}),
    }
    res["owl_rl"] = owl_check(g)
    with open(f"{OUT}/rq2_results.json", "w") as f:
        json.dump(res, f, indent=1)
    with open(f"{OUT}/rq2_shapes.ttl", "w") as f:
        f.write(SHAPES)
    with open(f"{OUT}/rq2_owl_axioms.ttl", "w") as f:
        f.write(OWL_AXIOMS)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
