⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.06 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

SELECT
  date_dim_src_10000.d_year AS date_key__d_year
  , item_src_10000.i_category AS item__i_category
  , SUM(store_returns_src_10000.sr_return_amt) AS total_returns
FROM "mf"."main"."sr" store_returns_src_10000
LEFT OUTER JOIN
  "mf"."main"."date_dim" date_dim_src_10000
ON
  store_returns_src_10000.sr_returned_date_sk = date_dim_src_10000.d_date_sk
LEFT OUTER JOIN
  "mf"."main"."item" item_src_10000
ON
  store_returns_src_10000.sr_item_sk = item_src_10000.i_item_sk
GROUP BY
  date_dim_src_10000.d_year
  , item_src_10000.i_category
