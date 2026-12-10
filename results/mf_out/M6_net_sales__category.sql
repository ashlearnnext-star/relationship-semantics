⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.08 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

WITH rss_10003_cte AS (
  SELECT
    i_category
    , i_item_sk AS item
  FROM "mf"."main"."item" item_src_10000
)

SELECT
  item__i_category AS item__i_category
  , total_sales - total_returns AS net_sales
FROM (
  SELECT
    COALESCE(subq_8.item__i_category, subq_17.item__i_category) AS item__i_category
    , MAX(subq_8.total_sales) AS total_sales
    , MAX(subq_17.total_returns) AS total_returns
  FROM (
    SELECT
      rss_10003_cte.i_category AS item__i_category
      , SUM(store_sales_src_10000.ss_ext_sales_price) AS total_sales
    FROM "mf"."main"."ss" store_sales_src_10000
    LEFT OUTER JOIN
      rss_10003_cte
    ON
      store_sales_src_10000.ss_item_sk = rss_10003_cte.item
    GROUP BY
      rss_10003_cte.i_category
  ) subq_8
  FULL OUTER JOIN (
    SELECT
      rss_10003_cte.i_category AS item__i_category
      , SUM(store_returns_src_10000.sr_return_amt) AS total_returns
    FROM "mf"."main"."sr" store_returns_src_10000
    LEFT OUTER JOIN
      rss_10003_cte
    ON
      store_returns_src_10000.sr_item_sk = rss_10003_cte.item
    GROUP BY
      rss_10003_cte.i_category
  ) subq_17
  ON
    subq_8.item__i_category = subq_17.item__i_category
  GROUP BY
    COALESCE(subq_8.item__i_category, subq_17.item__i_category)
) subq_18
