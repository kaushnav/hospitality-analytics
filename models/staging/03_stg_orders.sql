-- One row per order. Orders that were never closed (device offline) are kept but flagged.
create or replace table stg_orders as
select
    order_id,
    venue_id,
    opened_at,
    closed_at,
    cast(opened_at as date)                       as business_date,
    channel,
    covers,
    status,
    staff_id,
    closed_at is not null                         as is_closed
from read_parquet('data/raw/orders.parquet');
