-- severity: warn
-- description: Orders opened but never closed. Kept in the models and flagged with is_closed.
select order_id, venue_id, opened_at
from stg_orders
where not is_closed
