⠋ Initiating query…⠙ Initiating query…⠹ Initiating query…✔ Success 🦄 - query completed after 0.10 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

WITH sma_10001_cte AS (
  SELECT
    s_store_sk AS store
    , s_state
  FROM "mf"."main"."store" store_src_10000
)

SELECT
  store__s_state AS store__s_state
  , total_sales - total_returns AS net_sales
FROM (
  SELECT
    COALESCE(subq_9.store__s_state, subq_18.store__s_state) AS store__s_state
    , MAX(subq_9.total_sales) AS total_sales
    , MAX(subq_18.total_returns) AS total_returns
  FROM (
    SELECT
      sma_10001_cte.s_state AS store__s_state
      , SUM(store_sales_src_10000.ss_ext_sales_price) AS total_sales
    FROM "mf"."main"."ss" store_sales_src_10000
    LEFT OUTER JOIN
      sma_10001_cte
    ON
      store_sales_src_10000.ss_store_sk = sma_10001_cte.store
    GROUP BY
      sma_10001_cte.s_state
  ) subq_9
  FULL OUTER JOIN (
    SELECT
      sma_10001_cte.s_state AS store__s_state
      , SUM(store_returns_src_10000.sr_return_amt) AS total_returns
    FROM "mf"."main"."sr" store_returns_src_10000
    LEFT OUTER JOIN
      sma_10001_cte
    ON
      store_returns_src_10000.sr_store_sk = sma_10001_cte.store
    GROUP BY
      sma_10001_cte.s_state
  ) subq_18
  ON
    subq_9.store__s_state = subq_18.store__s_state
  GROUP BY
    COALESCE(subq_9.store__s_state, subq_18.store__s_state)
) subq_19
