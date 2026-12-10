# RQ2 results (run 9 Dec 2026, AWS EC2 t3.large; rdflib, pySHACL, owlrl; code/rq2.py)

Setup: RDF view of a 5,000-row reservoir sample of TPC-DS SF1 store_sales with its customers and stores (33,105
triples), using R2RML-style IRI templates on keys. Planted: 25 orphan customer keys, 10 duplicated customer keys,
1 duplicated store key. Natural: 213 sales with no customer, 226 with no store.

## SHACL Core (shapes: rq2_shapes.ttl), 2.3 s

| Check | Shape | Ground truth | Detected | False positives |
|---|---|---|---|---|
| R1 missing key (row an inner join would drop) | sh:minCount 1 | 213 customer, 226 store | 213, 226 | 0 |
| R1/R6 orphan key | sh:class | 25 | 25 | 0 |
| R2/R6 duplicate dimension key | sh:maxCount 1 on the dimension's attributes (rows sharing a key IRI merge, so the attribute becomes multi-valued) | 10 customer, 1 store | 10, 1 | 0 |

## OWL 2 RL (axioms: rq2_owl_axioms.ttl: functional properties, domain/range, minCardinality 1), 21.5 s

- No inconsistency reported for any planted or natural violation.
- The 25 orphan keys were **inferred to be customers** (4,632 typed customers before reasoning, 4,657 after): under
  the open-world assumption the range axiom creates the missing customers instead of flagging the broken link.
- The 10 duplicated keys produced 42 owl:sameAs statements between different literal values (for example two birth
  countries), with no inconsistency raised.
- minCardinality 1 does not flag the 213 sales with no customer: an unknown customer is assumed to exist.

## Mapping (to be written up as a table in the paper)

| Req | OWL 2 | SHACL | Needs vocabulary |
|---|---|---|---|
| R1 unmatched rows | No (open world infers the missing individual) | Tests the data (minCount, sh:class); cannot state keep vs drop | rs:unmatchedRows (Retain / Drop) |
| R2 cardinality / fan-out | States cardinality (functional properties); does not detect violations under OWA without UNA | Tests cardinality (maxCount) and key uniqueness; cannot state how to aggregate | rs:cardinality, rs:measureGrain, rs:fanOut (GrainSafe / Reject) |
| R3 relationship vs join | No | No | rs:joinScope (WhenReferenced / Always) |
| R4 direction | Inverse properties name both directions; nothing about which a query may follow | No | rs:traversal |
| R5 detectability | No | Yes, for the data conditions under which interpretations agree (see RQ3) | Shapes generated from the vocabulary |
| R6 data conformance | No (no inconsistency raised) | Yes (all planted violations found, no false positives) | n/a |

Key point for the paper: SHACL can verify the data conditions under which the interpretations agree (every key
present and matching: inner = outer; dimension keys unique: no fan-out from the dimension side). It cannot say
what a query must do when those conditions fail. That is the role of the vocabulary (design/vocab.ttl).
