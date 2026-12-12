create or replace table stg_menu_items as
select menu_item_id, venue_id, category, item_name, price_cents, cost_cents
from read_parquet('data/raw/menu_items.parquet');
