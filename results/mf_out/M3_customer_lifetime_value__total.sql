⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.05 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

SELECT
  CAST(SUM(ss_ext_sales_price) AS DOUBLE) / CAST(NULLIF(COUNT(DISTINCT ss_customer_sk), 0) AS DOUBLE) AS customer_lifetime_value
FROM "mf"."main"."ss" store_sales_src_10000
