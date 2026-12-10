select sr.*, d.d_date as returned_date
from tpcds.main.store_returns sr left join tpcds.main.date_dim d on sr.sr_returned_date_sk = d.d_date_sk
