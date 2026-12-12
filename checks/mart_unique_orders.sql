-- severity: error
-- description: fct_orders must have exactly one row per order_id.
select order_id, count(*) from fct_orders group by 1 having count(*) > 1
