-- One row per venue per business day. Feeds dashboards and the release checks.
create or replace table fct_venue_day as
select
    venue_id,
    business_date,
    any_value(is_qr_rollout_group)                              as is_qr_rollout_group,
    bool_or(is_qr_live)                                         as is_qr_live,
    count(*) filter (where status = 'completed')                as completed_orders,
    count(*) filter (where status = 'voided')                   as voided_orders,
    count(*)                                                    as all_orders,
    count(*) filter (where channel = 'qr' and status = 'completed') as qr_orders,
    sum(net_sales_cents)                                        as net_sales_cents,
    sum(food_cost_cents)                                        as food_cost_cents,
    sum(tip_cents)                                              as tip_cents,
    sum(covers) filter (where status = 'completed')             as covers,
    sum(payment_attempts)                                       as payment_attempts,
    sum(payment_failures)                                       as payment_failures
from fct_orders
group by 1, 2;
