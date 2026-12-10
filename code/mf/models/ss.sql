-- store_sales with its calendar date (left join: every sales row is kept; d_date_sk is unique)
select ss.*, d.d_date as sold_date
from tpcds.main.store_sales ss left join tpcds.main.date_dim d on ss.ss_sold_date_sk = d.d_date_sk
