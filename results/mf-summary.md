# Executed engine: dbt MetricFlow on the TPC-DS testbed (run 9 Dec 2026, AWS EC2 t3.large)

Versions: dbt-core 1.12.8, MetricFlow 0.214.0 (dbt-metricflow 0.16.0), dbt-duckdb 1.11.1 (DuckDB 2.0.1), over the
same tpcds_sf1.duckdb (attached read-only). Project: code/mf/ (semantic models for store_sales, store_returns,
customer, item, date_dim, store; metrics M1-M6 as in RQ1). Scripts: code/mf_run.sh, code/mf_compare.py. Raw output
(CSV, generated SQL, logs): results/mf_out/; comparison: results/mf_results.json. `mf validate-configs`: 0 errors.

## Results (36 queries)

- 32 ran, 4 refused.
- All 30 queries of M1, M2, M3, M5, M6 return exactly the reference values (left outer / grain-safe / needed
  joins). This confirms the documentation-based MetricFlow profile used in RQ3 for these metrics.
- Generated SQL (results/mf_out/, e.g. M6 by country): each fact is aggregated in its own subquery with LEFT OUTER
  joins to the dimension, and the two subqueries are combined with a FULL OUTER JOIN on the group columns. This is
  the grain-safe pattern; the documentation did not state it (only "restricts fan-out and chasm joins" and "full
  outer joins" for multiple fact models).
- M4 store productivity (sales / store employees):
  - by year, country, category, year x category: refused. MetricFlow error: "No valid join paths exist from the
    measure to the group-by-item. (fan-out join support is pending)". The employee measure lives on `store`, and
    reaching date, customer or item from it would cross a one-to-many relationship.
  - total and by state: values differ from every RQ1 interpretation. MetricFlow sums employees over all 12 stores
    (3,180 employees): 5.262 bn / 3,180 = 1,654,865. The RQ1 grain-safe reference sums employees only over stores
    reached by sales: 6 of the 12 SF1 stores have sales (1,568 employees), giving 3,356,168. By state (all stores
    in TN): 1,616,154 vs 3,277,660. Both avoid double counting; they differ in which rows of the dimension a
    dimension-level measure covers (all members vs members referenced by the facts in scope).

## Consequence for the paper

- New decision not in R1-R6 terms and not visible in any tool documentation read: member scope of a
  dimension-level measure. Proposed term rs:memberScope (rs:AllMembers / rs:ReferencedMembers).
- RQ3 agreement (0/36) holds for the executed MetricFlow on 30/36; for M4 it refuses 4 queries and gives a
  different but defensible value on 2.
