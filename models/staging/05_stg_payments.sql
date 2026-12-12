-- Payment attempts. Removes webhook duplicates (same payment delivered twice)
-- and payments that reference an order we don't have.
create or replace table stg_payments as
with raw as (
    select *, row_number() over (partition by payment_id order by created_at) as rn
    from read_parquet('data/raw/payments.parquet')
)
select payment_id, p.order_id, method, amount_cents, tip_cents, p.status, created_at
from raw p
join (select order_id from read_parquet('data/raw/orders.parquet')) o using (order_id)
where rn = 1;
