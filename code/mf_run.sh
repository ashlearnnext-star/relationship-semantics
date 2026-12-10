#!/bin/bash
# Run the 36 RQ1 queries through dbt MetricFlow on DuckDB; save results (CSV), generated SQL and logs.
# Run from the repository root after code/generate_data.py, with the packages in requirements-mf.txt.
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd)
export TPCDS_DB="$ROOT/tpcds_sf1.duckdb" MF_DB="$ROOT/mf.duckdb" DBT_PROFILES_DIR="$ROOT/code/mf"
OUT="$ROOT/results/mf_out"; mkdir -p "$OUT" && rm -f "$OUT"/*
cd "$ROOT/code/mf" && dbt run -q && mf validate-configs
declare -A M=([M1_total_sales]=total_sales [M2_total_profit]=total_profit [M3_customer_lifetime_value]=customer_lifetime_value
  [M4_store_productivity]=store_productivity [M5_total_returns]=total_returns [M6_net_sales]=net_sales)
declare -A G=([total]="" [year]=date_key__d_year [country]=customer__c_birth_country [category]=item__i_category
  [state]=store__s_state [year_category]=date_key__d_year,item__i_category)
for m in "${!M[@]}"; do for g in "${!G[@]}"; do
  gb=""; [ -n "${G[$g]}" ] && gb="--group-by ${G[$g]}"
  mf query --metrics ${M[$m]} $gb --csv "$OUT/${m}__${g}.csv" > "$OUT/${m}__${g}.log" 2>&1 || echo FAIL > "$OUT/${m}__${g}.fail"
  mf query --metrics ${M[$m]} $gb --explain > "$OUT/${m}__${g}.sql" 2>&1
done; done
echo "refused or failed: $(ls "$OUT"/*.fail 2>/dev/null | wc -l)"
