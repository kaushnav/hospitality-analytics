-- One row per order with revenue, cost, tips and payment outcome. The grain every sales metric is built on.
create or replace table fct_orders as
with lines as (
    select
        i.order_id,
        sum(i.quantity)                         as items,
        sum(i.line_net_cents)                   as line_net_cents,
        sum(i.quantity * m.cost_cents)          as food_cost_cents
    from stg_order_items i
    join stg_menu_items m using (menu_item_id)
    group by 1
),
invalid as (
    -- orders that had lines dropped in staging (negative quantity bug)
    select distinct order_id
    from read_parquet('data/raw/order_items.parquet')
    where quantity <= 0
),
pay as (
    select
        order_id,
        count(*)                                          as payment_attempts,
        count(*) filter (where status = 'failed')         as payment_failures,
        sum(tip_cents) filter (where status = 'captured') as tip_cents,
        sum(amount_cents) filter (where status = 'captured') as captured_cents,
        any_value(method)                                 as payment_method
    from stg_payments
    group by 1
)
select
    o.order_id,
    o.venue_id,
    o.business_date,
    o.opened_at,
    o.channel,
    o.covers,
    o.status,
    o.is_closed,
    x.order_id is not null                                            as has_invalid_lines,
    v.is_qr_rollout_group,
    v.qr_ordering_enabled_at is not null and o.business_date >= v.qr_ordering_enabled_at as is_qr_live,
    coalesce(l.items, 0)                                              as items,
    case when o.status = 'completed' then coalesce(l.line_net_cents, 0) else 0 end as net_sales_cents,
    case when o.status = 'completed' then coalesce(l.food_cost_cents, 0) else 0 end as food_cost_cents,
    coalesce(p.tip_cents, 0)                                          as tip_cents,
    coalesce(p.captured_cents, 0)                                     as captured_cents,
    coalesce(p.payment_attempts, 0)                                   as payment_attempts,
    coalesce(p.payment_failures, 0)                                   as payment_failures,
    p.payment_method
from stg_orders o
join dim_venues v using (venue_id)
left join lines l using (order_id)
left join pay p using (order_id)
left join invalid x using (order_id);
