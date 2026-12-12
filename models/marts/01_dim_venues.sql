create or replace table dim_venues as
select
    *,
    qr_ordering_enabled_at is not null as is_qr_rollout_group
from stg_venues;
