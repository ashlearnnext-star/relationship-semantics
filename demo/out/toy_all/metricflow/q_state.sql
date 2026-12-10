⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.05 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

WITH sma_10001_cte AS (
  SELECT
    s_store_sk AS store
    , s_state
    , s_state AS store__s_state
    , s_number_employees AS __employees
  FROM "mf"."main"."store" store_src_10000
)

SELECT
  store__s_state AS store__s_state
  , CAST(sales AS DOUBLE) / CAST(NULLIF(employees, 0) AS DOUBLE) AS productivity
FROM (
  SELECT
    COALESCE(subq_9.store__s_state, subq_14.store__s_state) AS store__s_state
    , MAX(subq_9.sales) AS sales
    , MAX(subq_14.employees) AS employees
  FROM (
    SELECT
      sma_10001_cte.s_state AS store__s_state
      , SUM(store_sales_src_10000.ss_ext_sales_price) AS sales
    FROM "mf"."main"."store_sales" store_sales_src_10000
    LEFT OUTER JOIN
      sma_10001_cte
    ON
      store_sales_src_10000.ss_store_sk = sma_10001_cte.store
    GROUP BY
      sma_10001_cte.s_state
  ) subq_9
  FULL OUTER JOIN (
    SELECT
      store__s_state
      , SUM(__employees) AS employees
    FROM sma_10001_cte
    GROUP BY
      store__s_state
  ) subq_14
  ON
    subq_9.store__s_state = subq_14.store__s_state
  GROUP BY
    COALESCE(subq_9.store__s_state, subq_14.store__s_state)
) subq_15
