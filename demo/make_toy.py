"""Toy data: four stores with 10 employees each (two in CA, two in TX); 1,000 in sales at store 1 and one sale
of 200 with no store. Productivity: ReferencedMembers 1,200 / 10 = 120; AllMembers 1,200 / 40 = 30."""
import os, sys, duckdb
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
c = duckdb.connect()
c.execute("CREATE TABLE store AS SELECT * FROM (VALUES (1,'CA',10),(2,'CA',10),(3,'TX',10),(4,'TX',10)) "
          "t(s_store_sk, s_state, s_number_employees)")
c.execute("CREATE TABLE store_sales AS SELECT * FROM (VALUES (1,1,600.0),(2,1,300.0),(3,1,100.0),(4,NULL,200.0)) "
          "t(ss_ticket_number, ss_store_sk, ss_ext_sales_price)")
for t in ("store", "store_sales"):
    c.execute(f"COPY {t} TO '{out}/{t}.parquet' (FORMAT parquet)")
print("toy data written to", out)
