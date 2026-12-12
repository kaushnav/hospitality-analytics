-- severity: error
-- description: fct_venue_day must have one row per venue and date.
select venue_id, business_date, count(*) from fct_venue_day group by 1, 2 having count(*) > 1
