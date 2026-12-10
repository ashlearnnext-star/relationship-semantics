⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.04 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

SELECT
  sales - returns AS net_sales
FROM (
  SELECT
    MAX(subq_5.sales) AS sales
    , MAX(subq_11.returns) AS returns
  FROM (
    SELECT
      SUM(ss_ext_sales_price) AS sales
    FROM "mf"."main"."store_sales" store_sales_src_10000
  ) subq_5
  CROSS JOIN (
    SELECT
      SUM(sr_return_amt) AS returns
    FROM "mf"."main"."store_returns" store_returns_src_10000
  ) subq_11
) subq_12
