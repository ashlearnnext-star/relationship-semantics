⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.06 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

SELECT
  SUM(ss_ext_sales_price) AS total_sales
FROM "mf"."main"."ss" store_sales_src_10000
