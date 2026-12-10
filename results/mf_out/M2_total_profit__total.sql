⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.05 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

SELECT
  SUM(ss_net_profit) AS total_profit
FROM "mf"."main"."ss" store_sales_src_10000
