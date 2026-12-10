"""Controlled fan-out test for total returns (revision, 10 Dec 2026).

Isolates the effect of joining returns to sales through the customer dimension from every other choice:
same store_returns rows (those with a customer key), no date/item/store joins, no grouping.

  A: SUM(sr_return_amt) over those returns, each return counted once.
  B: the same returns joined to store_sales on the customer key (the flat chasm join): each return repeats once
     per sale of its customer. Left join keeps returns whose customer has no sales (counted once, with NULL sale).
  B_inner: inner join, which also drops returns whose customer has no sales.

Also reports the distribution of sales rows per returning customer, which explains the multiplier:
B / A equals the return-amount-weighted mean of max(1, sales per customer).

Usage: python fanout_test.py <tpcds_sf1.duckdb> <out_dir>
"""
import json, os, sys
import duckdb


def main():
    db, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    con = duckdb.connect(db, read_only=True)
    con.execute("SET threads TO 2")
    con.execute("CREATE TEMP VIEW r AS SELECT sr_customer_sk AS c, sr_return_amt AS amt FROM store_returns "
                "WHERE sr_customer_sk IS NOT NULL")
    con.execute("CREATE TEMP VIEW spc AS SELECT ss_customer_sk AS c, COUNT(*) AS n FROM store_sales "
                "WHERE ss_customer_sk IS NOT NULL GROUP BY 1")
    q = lambda s: con.execute(s).fetchone()
    a, n_ret = q("SELECT SUM(amt), COUNT(*) FROM r")
    b_left, rows_left = q("SELECT SUM(r.amt), COUNT(*) FROM r LEFT JOIN store_sales ss ON ss.ss_customer_sk = r.c")
    b_inner, rows_inner = q("SELECT SUM(r.amt), COUNT(*) FROM r JOIN store_sales ss ON ss.ss_customer_sk = r.c")
    weighted = q("SELECT SUM(r.amt * GREATEST(COALESCE(spc.n, 0), 1)) / SUM(r.amt) FROM r LEFT JOIN spc USING (c)")[0]
    no_sales = q("SELECT COUNT(*), SUM(amt) FROM r LEFT JOIN spc USING (c) WHERE spc.n IS NULL")
    dist = q("""SELECT COUNT(*), MIN(n), quantile_cont(n, 0.25), median(n), quantile_cont(n, 0.75), MAX(n), AVG(n)
                FROM (SELECT DISTINCT c FROM r) JOIN spc USING (c)""")
    out = {
        "returns_rows_with_customer": n_ret,
        "A_returns_counted_once": float(a),
        "B_left_join_through_customer": float(b_left), "B_left_rows": rows_left,
        "B_inner_join_through_customer": float(b_inner), "B_inner_rows": rows_inner,
        "ratio_B_left_over_A": float(b_left) / float(a),
        "ratio_B_inner_over_A": float(b_inner) / float(a),
        "check_weighted_mean_multiplicity": float(weighted),
        "returns_whose_customer_has_no_sales": {"rows": no_sales[0], "amount": float(no_sales[1] or 0)},
        "sales_rows_per_returning_customer": dict(zip(
            ["customers", "min", "p25", "median", "p75", "max", "mean"], [float(x) for x in dist])),
    }
    with open(f"{outdir}/fanout_test.json", "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
