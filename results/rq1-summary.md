> **Superseded by results/v2/** (NULL-safe comparison rule, used for every number in the paper). The counts are unchanged; this file and rq1_pairs.csv are kept as the record of the first run.

# RQ1 results (run 9 Dec 2026, AWS EC2 t3.large, DuckDB 1.4.5, TPC-DS SF1 from dsdgen)

Code: code/rq1.py. Raw output: rq1_pairs.csv (one row per query x interpretation, compared with the
reference), rq1_runs.csv (timings), rq1_sql_examples.json (generated SQL).

Design: 6 metrics x 6 groupings = 36 queries; 8 interpretations = join type (inner / left outer) x aggregation
(flat / grain-safe) x joins used (only needed / all declared relationships). Reference: left outer, grain-safe,
only needed joins. A query "diverges" under an interpretation if any group's value differs or a group appears or
disappears.

Data facts: store_sales has 2,880,404 rows; 226,895 (7.9 %) have a NULL date, customer or store key (129,392
customer, 129,461 store, 129,850 date; item never NULL). No non-NULL key is orphaned. 3,439 of 100,000 customers
have no birth country.

## Findings

1. **Every one of the 36 queries changes value under at least one documented interpretation.**
2. **Join type (R1).** With inner joins across all declared relationships, total sales and profit fall by 4.1 %
   (5.262 bn to 5.046 bn). With only the needed joins, totals do not change, because no join is needed: the
   difference appears only once a query groups by a dimension (R5). The "unknown country" group changes by up to
   42 %, because inner joins drop sales with no customer but keep customers with no country.
3. **Fan-out across two facts (R2).** Flat aggregation through the shared customer dimension inflates total returns
   36-fold (0.271 bn to 9.82 bn) and net sales by 87-95 %. Grain-safe aggregation is exact.
4. **Dimension measure (R2).** Store productivity (sales / store employees) is wrong by almost 100 % under flat
   aggregation in every grouping, because each store's employee count is summed once per sales row. The metric
   definition comes unchanged from the public TPC-DS example model.
5. **Joins used (R3/R5).** Joining every declared relationship (a flattened table) changes results only together
   with inner joins (the 4.1 % loss); with left outer joins and grain-safe aggregation, "needed" and "all" agree on
   all 36 queries.
6. Only one combination (left outer + grain-safe) is stable across both join-use choices. Each of the other six
   diverges on 18 to 36 of the 36 queries.

Divergent queries per interpretation (out of 36):
inner/flat/all 36, inner/flat/needed 32, inner/safe/all 36, inner/safe/needed 28, left/flat/all 18,
left/flat/needed 18, left/safe/all 0.
