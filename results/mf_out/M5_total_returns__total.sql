⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.04 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

SELECT
  SUM(sr_return_amt) AS total_returns
FROM "mf"."main"."sr" store_returns_src_10000
