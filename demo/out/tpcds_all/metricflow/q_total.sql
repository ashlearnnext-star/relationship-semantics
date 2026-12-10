⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.04 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

SELECT
  CAST(MAX(subq_5.sales) AS DOUBLE) / CAST(NULLIF(MAX(subq_11.employees), 0) AS DOUBLE) AS productivity
FROM (
  SELECT
    SUM(ss_ext_sales_price) AS sales
  FROM "mf"."main"."store_sales" store_sales_src_10000
) subq_5
CROSS JOIN (
  SELECT
    SUM(s_number_employees) AS employees
  FROM "mf"."main"."store" store_src_10000
) subq_11
