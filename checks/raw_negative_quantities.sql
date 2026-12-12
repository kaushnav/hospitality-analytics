-- severity: warn
-- description: Order lines with zero or negative quantity (excluded in stg_order_items).
select order_item_id, quantity
from read_parquet('data/raw/order_items.parquet')
where quantity <= 0
