-- severity: warn
-- description: Payments that reference an order that does not exist (removed in stg_payments).
select p.payment_id, p.order_id
from read_parquet('data/raw/payments.parquet') p
left join read_parquet('data/raw/orders.parquet') o using (order_id)
where o.order_id is null
