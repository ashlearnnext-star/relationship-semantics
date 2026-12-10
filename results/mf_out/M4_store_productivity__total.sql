⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.06 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

SELECT
  CAST(MAX(subq_5.total_sales) AS DOUBLE) / CAST(NULLIF(MAX(subq_11.store_employees), 0) AS DOUBLE) AS store_productivity
FROM (
  SELECT
    SUM(ss_ext_sales_price) AS total_sales
  FROM "mf"."main"."ss" store_sales_src_10000
) subq_5
CROSS JOIN (
  SELECT
    SUM(s_number_employees) AS store_employees
  FROM "mf"."main"."store" store_src_10000
) subq_11
