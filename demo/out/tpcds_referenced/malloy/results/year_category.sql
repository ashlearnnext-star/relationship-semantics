SELECT 
   date_dim_0."d_year" as "d_year",
   item_0."i_category" as "i_category",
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
 LEFT JOIN date_dim.parquet AS date_dim_0
  ON date_dim_0."d_date_sk"=base."ss_sold_date_sk"
 LEFT JOIN item.parquet AS item_0
  ON item_0."i_item_sk"=base."ss_item_sk"
GROUP BY 1,2
ORDER BY 3 desc NULLS LAST
