-- One row per venue. Feature-flag timestamp tells us when QR ordering went live.
create or replace table stg_venues as
select
    venue_id,
    venue_type,
    country,
    city,
    seats,
    plan,
    cast(onboarded_at as date)              as onboarded_at,
    cast(qr_ordering_enabled_at as date)    as qr_ordering_enabled_at
from read_parquet('data/raw/venues.parquet');
