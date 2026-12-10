⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.06 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

SELECT
  customer__c_birth_country
  , CAST(total_sales AS DOUBLE) / CAST(NULLIF(customer_count, 0) AS DOUBLE) AS customer_lifetime_value
FROM (
  SELECT
    customer_src_10000.c_birth_country AS customer__c_birth_country
    , SUM(store_sales_src_10000.ss_ext_sales_price) AS total_sales
    , COUNT(DISTINCT store_sales_src_10000.ss_customer_sk) AS customer_count
  FROM "mf"."main"."ss" store_sales_src_10000
  LEFT OUTER JOIN
    "mf"."main"."customer" customer_src_10000
  ON
    store_sales_src_10000.ss_customer_sk = customer_src_10000.c_customer_sk
  GROUP BY
    customer_src_10000.c_birth_country
) subq_8
