⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.06 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

SELECT
  store_src_10000.s_state AS store__s_state
  , SUM(store_returns_src_10000.sr_return_amt) AS total_returns
FROM "mf"."main"."sr" store_returns_src_10000
LEFT OUTER JOIN
  "mf"."main"."store" store_src_10000
ON
  store_returns_src_10000.sr_store_sk = store_src_10000.s_store_sk
GROUP BY
  store_src_10000.s_state
