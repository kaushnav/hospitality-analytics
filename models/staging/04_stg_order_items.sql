-- Order lines. Negative quantities come from a known refund bug: excluded here, counted in checks/.
create or replace table stg_order_items as
select
    order_item_id,
    order_id,
    menu_item_id,
    quantity,
    unit_price_cents,
    discount_cents,
    quantity * unit_price_cents - discount_cents  as line_net_cents
from read_parquet('data/raw/order_items.parquet')
where quantity > 0;
