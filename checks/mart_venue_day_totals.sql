-- severity: error
-- description: Net sales in fct_venue_day must add up to fct_orders (no rows lost in aggregation).
select a.total as venue_day_total, b.total as orders_total
from (select sum(net_sales_cents) as total from fct_venue_day) a,
     (select sum(net_sales_cents) as total from fct_orders) b
where a.total <> b.total
