⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.07 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

WITH rss_10002_cte AS (
  SELECT
    d_year
    , d_date_sk AS date_dim
  FROM "mf"."main"."date_dim" date_dim_src_10000
)

SELECT
  date_dim__d_year AS date_dim__d_year
  , sales - returns AS net_sales
FROM (
  SELECT
    COALESCE(subq_8.date_dim__d_year, subq_17.date_dim__d_year) AS date_dim__d_year
    , MAX(subq_8.sales) AS sales
    , MAX(subq_17.returns) AS returns
  FROM (
    SELECT
      rss_10002_cte.d_year AS date_dim__d_year
      , SUM(store_sales_src_10000.ss_ext_sales_price) AS sales
    FROM "mf"."main"."store_sales" store_sales_src_10000
    LEFT OUTER JOIN
      rss_10002_cte
    ON
      store_sales_src_10000.ss_sold_date_sk = rss_10002_cte.date_dim
    GROUP BY
      rss_10002_cte.d_year
  ) subq_8
  FULL OUTER JOIN (
    SELECT
      rss_10002_cte.d_year AS date_dim__d_year
      , SUM(store_returns_src_10000.sr_return_amt) AS returns
    FROM "mf"."main"."store_returns" store_returns_src_10000
    LEFT OUTER JOIN
      rss_10002_cte
    ON
      store_returns_src_10000.sr_returned_date_sk = rss_10002_cte.date_dim
    GROUP BY
      rss_10002_cte.d_year
  ) subq_17
  ON
    subq_8.date_dim__d_year = subq_17.date_dim__d_year
  GROUP BY
    COALESCE(subq_8.date_dim__d_year, subq_17.date_dim__d_year)
) subq_18
