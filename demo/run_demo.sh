#!/bin/bash
# Converter demo. Needs: TPC-DS SF1 tables as parquet in $1 (store_sales, store_returns, store, date_dim, customer, item),
# a Python with rdflib, pyshacl and duckdb ($PY), dbt-metricflow + dbt-duckdb ($MF_BIN), Malloy ($MALLOY_PY).
set -eu
PY=${PY:-python3}
cd "$(dirname "$0")"
rm -rf out
MF_BIN=${MF_BIN:?set MF_BIN to the bin directory of a dbt-metricflow install} \
MALLOY_PY=${MALLOY_PY:?set MALLOY_PY to a Python with the malloy package} \
  "$PY" run_demo.py "$1" out
