⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.07 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

WITH rss_10001_cte AS (
  SELECT
    c_birth_country
    , c_customer_sk AS customer
  FROM "mf"."main"."customer" customer_src_10000
)

SELECT
  customer__c_birth_country AS customer__c_birth_country
  , total_sales - total_returns AS net_sales
FROM (
  SELECT
    COALESCE(subq_8.customer__c_birth_country, subq_17.customer__c_birth_country) AS customer__c_birth_country
    , MAX(subq_8.total_sales) AS total_sales
    , MAX(subq_17.total_returns) AS total_returns
  FROM (
    SELECT
      rss_10001_cte.c_birth_country AS customer__c_birth_country
      , SUM(store_sales_src_10000.ss_ext_sales_price) AS total_sales
    FROM "mf"."main"."ss" store_sales_src_10000
    LEFT OUTER JOIN
      rss_10001_cte
    ON
      store_sales_src_10000.ss_customer_sk = rss_10001_cte.customer
    GROUP BY
      rss_10001_cte.c_birth_country
  ) subq_8
  FULL OUTER JOIN (
    SELECT
      rss_10001_cte.c_birth_country AS customer__c_birth_country
      , SUM(store_returns_src_10000.sr_return_amt) AS total_returns
    FROM "mf"."main"."sr" store_returns_src_10000
    LEFT OUTER JOIN
      rss_10001_cte
    ON
      store_returns_src_10000.sr_customer_sk = rss_10001_cte.customer
    GROUP BY
      rss_10001_cte.c_birth_country
  ) subq_17
  ON
    subq_8.customer__c_birth_country = subq_17.customer__c_birth_country
  GROUP BY
    COALESCE(subq_8.customer__c_birth_country, subq_17.customer__c_birth_country)
) subq_18
