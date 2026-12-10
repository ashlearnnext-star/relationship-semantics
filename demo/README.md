# Converter demo: relationship statements to dbt MetricFlow and Malloy

`rs_convert.py` reads a semantic model written with the `rs:` vocabulary (`../design/vocab.ttl`), checks it with
the SHACL shapes in `shapes_model.ttl`, and then, for each target tool, either writes a configuration or reports
which statement the tool cannot express. It never falls back to the tool's default.

| File | Purpose |
|---|---|
| `model_toy.ttl` | Four stores with 10 employees each; 1,000 of sales at store 1 and one sale of 200 with no store |
| `model_tpcds_m4.ttl` | TPC-DS store productivity (M4) with the statements of the paper's reference profile |
| `model_tpcds_m6.ttl` | TPC-DS net sales (M6): sales minus returns, two facts sharing four dimensions |
| `shapes_model.ttl` | SHACL Core and SHACL-SPARQL shapes on the model: a relationship must state `rs:unmatchedRows`; a metric over two datasets must state `rs:fanOut`; a measure on the one side of a many-to-one relationship, used with a measure of the many side, must state `rs:memberScope`. Measures state their dataset with `rs:measureGrain`; metrics are ratios (`rs:numerator`, `rs:denominator`) or differences (`rs:minuend`, `rs:subtrahend`) |
| `rs_convert.py` | The converter: MetricFlow `semantic.yml` plus dbt project, or a Malloy source |
| `run_demo.py`, `run_malloy.py`, `make_toy.py` | Build the model variants, convert, execute and compare with SQL references |

Run: `PY=... MF_BIN=... MALLOY_PY=... ./run_demo.sh /path/to/tpcds_parquet`. Versions used: dbt-core 1.12.8, MetricFlow 0.214.0, dbt-duckdb 1.11.1 with DuckDB 2.0.1;
Malloy Python package 2024.1096 with DuckDB 1.4.5; references, rdflib 7.6.0 and pySHACL 0.40.2 with DuckDB 1.4.5.

## Results (`out/outcome.json`)

| Model variant | SHACL | dbt MetricFlow | Malloy |
|---|---|---|---|
| toy, `rs:ReferencedMembers` | conforms | unsupported (memberScope) | 120 (reference 120); by state matches |
| toy, `rs:AllMembers` | conforms | 30 (reference 30); by state matches | unsupported (memberScope with `rs:Retain`) |
| toy without `rs:memberScope` | fails | not converted | not converted |
| toy without `rs:fanOut` | fails | not converted | not converted |
| TPC-DS M4, `rs:ReferencedMembers` | conforms | unsupported (memberScope) | 6 of 6 queries match the reference, 310 groups (total 3,356,167.50) |
| TPC-DS M4, `rs:AllMembers` | conforms | total and state match the all-members reference (total 1,654,864.98); the converter reports at conversion time that only store attributes can be grouped by, and MetricFlow refuses the other 4 groupings ("No valid join paths") | unsupported |
| TPC-DS M4 without `rs:memberScope` | fails | not converted | not converted |
| TPC-DS M6 (net sales) | conforms | 6 of 6 queries match the reference, 310 groups (total 4,991,646,037.27) | unsupported (metric over two facts) |
| TPC-DS M6 without `rs:fanOut` | fails | not converted | not converted |

References: `rs:ReferencedMembers` uses the paper's reference SQL (`../code/rq1.py`, left outer, grain-safe,
needed joins); `rs:AllMembers` sums sales over all sales rows and employees over all stores (per state when grouped).

Notes:
- MetricFlow requires a time dimension for every measure. The model has none, so the converter adds a constant
  one (`rs_time`); no query uses it.
- Malloy sums over no rows to 0, so a plain ratio returned +inf for the group of sales without a store, where SQL
  and MetricFlow return NULL. The converter writes the ratio with an explicit zero guard.
- Malloy can sum a dimension measure over all members only from a source based on the dimension, which drops
  fact rows without a match. That is exact only under `rs:Drop`, which this converter does not implement.
