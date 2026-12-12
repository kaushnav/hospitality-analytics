-- severity: warn
-- description: Payments delivered more than once in the raw feed (removed in stg_payments).
select payment_id, count(*) as copies
from read_parquet('data/raw/payments.parquet')
group by 1 having count(*) > 1
