SELECT 
   customer_0."c_birth_country" as "c_birth_country",
   CASE WHEN NOT(COALESCE((COALESCE((
        SELECT SUM(a.val) as value
        FROM (
          SELECT UNNEST(list(distinct {key:store_0."s_store_sk", val: store_0."s_number_employees"})) a
        )
      ),0))=0, FALSE)) THEN (COALESCE(SUM(base."ss_ext_sales_price"),0))*1.0/(COALESCE((
        SELECT SUM(a.val) as value
        FROM (
          SELECT UNNEST(list(distinct {key:store_0."s_store_sk", val: store_0."s_number_employees"})) a
        )
      ),0)) ELSE NULL END as "productivity"
FROM store_sales.parquet as base
 LEFT JOIN store.parquet AS store_0
  ON store_0."s_store_sk"=base."ss_store_sk"
 LEFT JOIN customer.parquet AS customer_0
  ON customer_0."c_customer_sk"=base."ss_customer_sk"
GROUP BY 1
ORDER BY 2 desc NULLS LAST
