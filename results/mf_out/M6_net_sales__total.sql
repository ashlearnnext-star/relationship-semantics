⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.06 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

SELECT
  total_sales - total_returns AS net_sales
FROM (
  SELECT
    MAX(subq_5.total_sales) AS total_sales
    , MAX(subq_11.total_returns) AS total_returns
  FROM (
    SELECT
      SUM(ss_ext_sales_price) AS total_sales
    FROM "mf"."main"."ss" store_sales_src_10000
  ) subq_5
  CROSS JOIN (
    SELECT
      SUM(sr_return_amt) AS total_returns
    FROM "mf"."main"."sr" store_returns_src_10000
  ) subq_11
) subq_12
