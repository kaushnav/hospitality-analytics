-- severity: error
-- description: Sanity bounds. Rates between 0 and 1, no negative sales.
select venue_id, business_date
from fct_venue_day
where net_sales_cents < 0
   or payment_failures > payment_attempts
   or voided_orders > all_orders
   or qr_orders > completed_orders
