-- severity: error
-- description: For completed orders, captured payments must equal net sales (catches double-counted payments). Orders with known invalid lines are excluded and counted by raw_negative_quantities.
select order_id, net_sales_cents, captured_cents
from fct_orders
where status = 'completed' and not has_invalid_lines and captured_cents <> net_sales_cents
