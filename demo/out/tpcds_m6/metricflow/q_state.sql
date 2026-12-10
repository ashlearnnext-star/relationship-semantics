⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.06 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

WITH rss_10004_cte AS (
  SELECT
    s_state
    , s_store_sk AS store
  FROM "mf"."main"."store" store_src_10000
)

SELECT
  store__s_state AS store__s_state
  , sales - returns AS net_sales
FROM (
  SELECT
    COALESCE(subq_8.store__s_state, subq_17.store__s_state) AS store__s_state
    , MAX(subq_8.sales) AS sales
    , MAX(subq_17.returns) AS returns
  FROM (
    SELECT
      rss_10004_cte.s_state AS store__s_state
      , SUM(store_sales_src_10000.ss_ext_sales_price) AS sales
    FROM "mf"."main"."store_sales" store_sales_src_10000
    LEFT OUTER JOIN
      rss_10004_cte
    ON
      store_sales_src_10000.ss_store_sk = rss_10004_cte.store
    GROUP BY
      rss_10004_cte.s_state
  ) subq_8
  FULL OUTER JOIN (
    SELECT
      rss_10004_cte.s_state AS store__s_state
      , SUM(store_returns_src_10000.sr_return_amt) AS returns
    FROM "mf"."main"."store_returns" store_returns_src_10000
    LEFT OUTER JOIN
      rss_10004_cte
    ON
      store_returns_src_10000.sr_store_sk = rss_10004_cte.store
    GROUP BY
      rss_10004_cte.s_state
  ) subq_17
  ON
    subq_8.store__s_state = subq_17.store__s_state
  GROUP BY
    COALESCE(subq_8.store__s_state, subq_17.store__s_state)
) subq_18
