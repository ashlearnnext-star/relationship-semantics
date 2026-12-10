"""Generate TPC-DS at scale factor 1 into tpcds_sf1.duckdb with DuckDB's tpcds extension
(CALL dsdgen, which embeds the TPC-DS data generator). Run from the repository root."""
import duckdb
con = duckdb.connect("tpcds_sf1.duckdb")
con.execute("INSTALL tpcds; LOAD tpcds; CALL dsdgen(sf=1)")
print(con.execute("SELECT count(*), count(ss_customer_sk), count(ss_store_sk), count(ss_sold_date_sk) FROM store_sales").fetchall())
