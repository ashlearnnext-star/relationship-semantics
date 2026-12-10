⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.07 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

WITH rss_10002_cte AS (
  SELECT
    d_year
    , d_date_sk AS date_dim
  FROM "mf"."main"."date_dim" date_dim_src_10000
)

, rss_10003_cte AS (
  SELECT
    i_category
    , i_item_sk AS item
  FROM "mf"."main"."item" item_src_10000
)

SELECT
  date_dim__d_year AS date_dim__d_year
  , item__i_category AS item__i_category
  , sales - returns AS net_sales
FROM (
  SELECT
    COALESCE(subq_10.date_dim__d_year, subq_21.date_dim__d_year) AS date_dim__d_year
    , COALESCE(subq_10.item__i_category, subq_21.item__i_category) AS item__i_category
    , MAX(subq_10.sales) AS sales
    , MAX(subq_21.returns) AS returns
  FROM (
    SELECT
      rss_10002_cte.d_year AS date_dim__d_year
      , rss_10003_cte.i_category AS item__i_category
      , SUM(store_sales_src_10000.ss_ext_sales_price) AS sales
    FROM "mf"."main"."store_sales" store_sales_src_10000
    LEFT OUTER JOIN
      rss_10002_cte
    ON
      store_sales_src_10000.ss_sold_date_sk = rss_10002_cte.date_dim
    LEFT OUTER JOIN
      rss_10003_cte
    ON
      store_sales_src_10000.ss_item_sk = rss_10003_cte.item
    GROUP BY
      rss_10002_cte.d_year
      , rss_10003_cte.i_category
  ) subq_10
  FULL OUTER JOIN (
    SELECT
      rss_10002_cte.d_year AS date_dim__d_year
      , rss_10003_cte.i_category AS item__i_category
      , SUM(store_returns_src_10000.sr_return_amt) AS returns
    FROM "mf"."main"."store_returns" store_returns_src_10000
    LEFT OUTER JOIN
      rss_10002_cte
    ON
      store_returns_src_10000.sr_returned_date_sk = rss_10002_cte.date_dim
    LEFT OUTER JOIN
      rss_10003_cte
    ON
      store_returns_src_10000.sr_item_sk = rss_10003_cte.item
    GROUP BY
      rss_10002_cte.d_year
      , rss_10003_cte.i_category
  ) subq_21
  ON
    (
      subq_10.date_dim__d_year = subq_21.date_dim__d_year
    ) AND (
      subq_10.item__i_category = subq_21.item__i_category
    )
  GROUP BY
    COALESCE(subq_10.date_dim__d_year, subq_21.date_dim__d_year)
    , COALESCE(subq_10.item__i_category, subq_21.item__i_category)
) subq_22
