⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.06 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

SELECT
  store__s_state
  , CAST(total_sales AS DOUBLE) / CAST(NULLIF(customer_count, 0) AS DOUBLE) AS customer_lifetime_value
FROM (
  SELECT
    store_src_10000.s_state AS store__s_state
    , SUM(store_sales_src_10000.ss_ext_sales_price) AS total_sales
    , COUNT(DISTINCT store_sales_src_10000.ss_customer_sk) AS customer_count
  FROM "mf"."main"."ss" store_sales_src_10000
  LEFT OUTER JOIN
    "mf"."main"."store" store_src_10000
  ON
    store_sales_src_10000.ss_store_sk = store_src_10000.s_store_sk
  GROUP BY
    store_src_10000.s_state
) subq_9
