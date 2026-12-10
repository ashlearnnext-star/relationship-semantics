⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.06 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

SELECT
  item__i_category
  , CAST(total_sales AS DOUBLE) / CAST(NULLIF(customer_count, 0) AS DOUBLE) AS customer_lifetime_value
FROM (
  SELECT
    item_src_10000.i_category AS item__i_category
    , SUM(store_sales_src_10000.ss_ext_sales_price) AS total_sales
    , COUNT(DISTINCT store_sales_src_10000.ss_customer_sk) AS customer_count
  FROM "mf"."main"."ss" store_sales_src_10000
  LEFT OUTER JOIN
    "mf"."main"."item" item_src_10000
  ON
    store_sales_src_10000.ss_item_sk = item_src_10000.i_item_sk
  GROUP BY
    item_src_10000.i_category
) subq_8
