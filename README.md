| `results/v2/` | The files behind every number in the paper: NULL-safe RQ1 rerun, fan-out test, RQ2 rerun (false positives for all five checks), and the RQ3 and MetricFlow comparisons under the same comparison rule (`rq3_nullsafe.json`, `mf_results_nullsafe.json`). Files directly in `results/` are the first run, kept as a record. |# Relationship semantics in semantic layers

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25028948.svg)](https://doi.org/10.5281/zenodo.25028948) (concept DOI: resolves to the latest version; each release also has its own version DOI, listed on the Zenodo page)

Code, vocabulary and results for the paper *Beyond Cardinality: Aggregation Semantics of Relationships in
Semantic Layers* (submitted to the ESWC 2027 In-Use track).

A semantic layer defines metrics once over related tables. Whether a row with an unmatched key is kept, and
whether a join that repeats rows is summed twice, is usually decided by the tool that runs the query rather
than by the model. This repository measures the effect of those decisions on TPC-DS, compares what OWL 2 and
SHACL can express and detect, proposes a small vocabulary that states the decisions, and runs dbt MetricFlow on
the same data. A converter (`demo/`) reads a model written with the vocabulary, checks it with SHACL shapes, and
writes dbt MetricFlow and Malloy configurations or reports which statement a target cannot express.

## Contents

| Path | What it is |
|---|---|
| `design/vocab.ttl` | The vocabulary (`rs:` terms: unmatchedRows, cardinality, measureGrain, fanOut, memberScope, joinScope, traversal). The namespace IRI is a placeholder until a permanent one is registered. |
| `code/generate_data.py` | Generates TPC-DS SF1 into `tpcds_sf1.duckdb` with DuckDB's `tpcds` extension. |
| `code/rq1.py` | RQ1: 6 metrics x 6 groupings under 8 join and aggregation interpretations. |
| `code/rq2.py` | RQ2: RDF view of a 5,000-row sample with planted violations; SHACL (pySHACL) vs OWL 2 RL (owlrl). |
| `code/rq3.py` | RQ3: tool profiles with and without explicit statements; SHACL shapes generated from the statements; rerun on conforming data. |
| `code/mf/` | dbt project with MetricFlow semantic models and metrics for the same star model. |
| `code/mf_run.sh`, `code/mf_compare.py` | Run the 36 queries through MetricFlow and compare each result with the 8 interpretations. |
| `code/rq1_nullsafe.py` | RQ1 rerun with a NULL-safe comparison (group-set, NULL and value differences reported separately). |
| `code/fanout_test.py` | Controlled fan-out test: total returns counted once vs once per sale of the same customer. |
| `demo/` | Converter from `rs:` statements to dbt MetricFlow and Malloy, model-level SHACL-SPARQL shapes, toy and TPC-DS M4 models, and the executed outcomes (`demo/out/outcome.json`). See `demo/README.md`. |
| `results/v2/` | Outputs of the NULL-safe rerun and the fan-out test. |
| `results/` | All raw outputs and a summary per experiment (`rq1-summary.md`, `rq2-summary.md`, `rq3-summary.md`, `mf-summary.md`). `results/mf_out/` holds MetricFlow's CSV results, generated SQL and logs. |

## Reproducing

Run everything from the repository root. The paper's runs used Python 3.12 on a 2 vCPU, 8 GB machine; each step
takes a few minutes.

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python code/generate_data.py          # tpcds_sf1.duckdb (about 1 GB)
.venv/bin/python code/rq1.py                    # results/rq1_*
.venv/bin/python code/rq2.py                    # results/rq2_*
.venv/bin/python code/rq3.py                    # results/rq3_*

python -m venv .mfvenv && .mfvenv/bin/pip install -r requirements-mf.txt
PATH=$PWD/.mfvenv/bin:$PATH bash code/mf_run.sh  # results/mf_out/
.venv/bin/python code/mf_compare.py             # results/mf_results.json

.venv/bin/python code/rq1_nullsafe.py tpcds_sf1.duckdb results/v2
.venv/bin/python code/fanout_test.py tpcds_sf1.duckdb results/v2
.venv/bin/python code/rq2.py tpcds_sf1.duckdb results/v2
.venv/bin/python code/rq3_nullsafe.py tpcds_sf1.duckdb results/v2   # after mf_run.sh

# Converter demo: export the six tables to parquet, then run both engines
mkdir -p parquet && .venv/bin/python -c "import duckdb; c=duckdb.connect('tpcds_sf1.duckdb', read_only=True); [c.execute(f\"copy {t} to 'parquet/{t}.parquet' (format parquet)\") for t in ['store_sales','store','date_dim','customer','item','store_returns']]"
python -m venv .malvenv && .malvenv/bin/pip install -r requirements-malloy.txt
PY=$PWD/.venv/bin/python MF_BIN=$PWD/.mfvenv/bin MALLOY_PY=$PWD/.malvenv/bin/python demo/run_demo.sh $PWD/parquet
```

TPC-DS is a benchmark of the Transaction Processing Performance Council; the data is generated locally and is not
included.

## License

Apache License 2.0. See `LICENSE`.
