create or replace table stg_reservations as
select reservation_id, venue_id, created_at, booked_for, cast(booked_for as date) as booked_date,
       party_size, status
from read_parquet('data/raw/reservations.parquet');
