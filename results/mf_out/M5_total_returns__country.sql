⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.05 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

SELECT
  customer_src_10000.c_birth_country AS customer__c_birth_country
  , SUM(store_returns_src_10000.sr_return_amt) AS total_returns
FROM "mf"."main"."sr" store_returns_src_10000
LEFT OUTER JOIN
  "mf"."main"."customer" customer_src_10000
ON
  store_returns_src_10000.sr_customer_sk = customer_src_10000.c_customer_sk
GROUP BY
  customer_src_10000.c_birth_country
