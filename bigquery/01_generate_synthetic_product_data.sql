-- SYNTHETIC product data for a restaurant software platform, generated entirely in BigQuery.
-- Deterministic: every "random" draw is a hash of an id and a salt, so reruns give the same data.
-- Tables: synthetic_venues, synthetic_funnel_events, synthetic_venue_weeks.
-- Story built in: activation drops at each onboarding step; venues that adopt QR ordering keep
-- using the product longer; paid social sign-ups activate less; a payments onboarding fix
-- shipped on 2025-07-01 lifts the "payments enabled" step.

CREATE SCHEMA IF NOT EXISTS hospitality_product OPTIONS (location = 'US');

CREATE TEMP FUNCTION u(id STRING, salt STRING) AS (
  MOD(ABS(FARM_FINGERPRINT(CONCAT(id, '|', salt))), 1000000) / 1000000.0
);

-- 1. Venues: 3,000 sign-ups across 2025
CREATE OR REPLACE TABLE hospitality_product.synthetic_venues AS
WITH base AS (
  SELECT
    FORMAT('V%05d', n) AS venue_id,
    n
  FROM UNNEST(GENERATE_ARRAY(1, 3000)) AS n
)
SELECT
  venue_id,
  DATE_ADD(DATE '2025-01-01', INTERVAL CAST(FLOOR(POW(u(venue_id, 'day'), 0.85) * 365) AS INT64) DAY) AS signup_date,
  ['NL', 'UK', 'ES', 'IT', 'DK', 'DE', 'FI', 'IE'][OFFSET(CAST(FLOOR(u(venue_id, 'country') * 8) AS INT64))] AS country,
  CASE
    WHEN u(venue_id, 'type') < .30 THEN 'restaurant'
    WHEN u(venue_id, 'type') < .55 THEN 'cafe'
    WHEN u(venue_id, 'type') < .80 THEN 'bar'
    ELSE 'coffee_shop'
  END AS venue_type,
  CASE
    WHEN u(venue_id, 'chan') < .35 THEN 'organic'
    WHEN u(venue_id, 'chan') < .55 THEN 'referral'
    WHEN u(venue_id, 'chan') < .75 THEN 'sales_team'
    ELSE 'paid_social'
  END AS acquisition_channel,
  IF(u(venue_id, 'plan') < .35, 'pro', 'starter') AS plan
FROM base;

-- 2. Onboarding funnel events: signed_up -> menu_created -> payments_enabled -> first_order -> qr_ordering_enabled
CREATE OR REPLACE TABLE hospitality_product.synthetic_funnel_events AS
WITH v AS (
  SELECT
    *,
    CASE acquisition_channel WHEN 'referral' THEN .05 WHEN 'sales_team' THEN .07 WHEN 'paid_social' THEN -.12 ELSE 0 END AS chan_lift,
    IF(signup_date >= DATE '2025-07-01', .10, 0) AS payments_fix_lift
  FROM hospitality_product.synthetic_venues
),
steps AS (
  SELECT
    venue_id, signup_date,
    TRUE AS s1,
    u(venue_id, 'menu') < .88 + chan_lift / 2 AS s2,
    u(venue_id, 'pay') < .70 + chan_lift + payments_fix_lift AS s3,
    u(venue_id, 'order') < .93 AS s4,
    u(venue_id, 'qr') < IF(plan = 'pro', .55, .30) AS s5
  FROM v
)
SELECT venue_id, 'signed_up' AS event_name, 1 AS step, TIMESTAMP(signup_date) AS event_ts FROM steps
UNION ALL
SELECT venue_id, 'menu_created', 2, TIMESTAMP_ADD(TIMESTAMP(signup_date), INTERVAL CAST(2 + u(venue_id, 't2') * 70 AS INT64) HOUR)
FROM steps WHERE s2
UNION ALL
SELECT venue_id, 'payments_enabled', 3, TIMESTAMP_ADD(TIMESTAMP(signup_date), INTERVAL CAST(24 + u(venue_id, 't3') * 220 AS INT64) HOUR)
FROM steps WHERE s2 AND s3
UNION ALL
SELECT venue_id, 'first_order', 4, TIMESTAMP_ADD(TIMESTAMP(signup_date), INTERVAL CAST(72 + u(venue_id, 't4') * 300 AS INT64) HOUR)
FROM steps WHERE s2 AND s3 AND s4
UNION ALL
SELECT venue_id, 'qr_ordering_enabled', 5, TIMESTAMP_ADD(TIMESTAMP(signup_date), INTERVAL CAST(14 + u(venue_id, 't5') * 60 AS INT64) DAY)
FROM steps WHERE s2 AND s3 AND s4 AND s5;

-- 3. Weekly usage per activated venue until it churns or the data ends (2025-12-28)
CREATE OR REPLACE TABLE hospitality_product.synthetic_venue_weeks AS
WITH activated AS (
  SELECT
    v.*,
    DATE(f.event_ts) AS first_order_date,
    q.event_ts IS NOT NULL AS adopts_qr,
    DATE(q.event_ts) AS qr_date
  FROM hospitality_product.synthetic_venues v
  JOIN hospitality_product.synthetic_funnel_events f
    ON f.venue_id = v.venue_id AND f.event_name = 'first_order'
  LEFT JOIN hospitality_product.synthetic_funnel_events q
    ON q.venue_id = v.venue_id AND q.event_name = 'qr_ordering_enabled'
),
lifetimes AS (
  SELECT
    *,
    -- weeks until churn: geometric-like draw; QR adopters and pro plans churn less
    CAST(FLOOR(LN(1 - u(venue_id, 'churn')) / LN(1 - (
      .045 * IF(adopts_qr, .55, 1) * IF(plan = 'pro', .8, 1) * IF(acquisition_channel = 'paid_social', 1.4, 1)
    ))) AS INT64) AS weeks_retained
  FROM activated
),
weeks AS (
  SELECT
    l.*,
    w AS week_number,
    DATE_ADD(DATE_TRUNC(first_order_date, WEEK(MONDAY)), INTERVAL w WEEK) AS week_start
  FROM lifetimes l, UNNEST(GENERATE_ARRAY(0, 52)) AS w
  WHERE w <= weeks_retained
)
SELECT
  venue_id,
  week_start,
  week_number,
  CAST(ROUND(base_orders * (0.85 + .3 * u(CONCAT(venue_id, CAST(week_number AS STRING)), 'noise'))) AS INT64) AS orders,
  ROUND(base_orders * (0.85 + .3 * u(CONCAT(venue_id, CAST(week_number AS STRING)), 'noise')) * avg_ticket, 2) AS gmv_eur,
  CAST(IF(adopts_qr AND week_start >= DATE_TRUNC(qr_date, WEEK(MONDAY)),
          ROUND(base_orders * (.25 + .2 * u(venue_id, 'qrshare'))), 0) AS INT64) AS qr_orders,
  CAST(FLOOR(1 + 6 * u(CONCAT(venue_id, CAST(week_number AS STRING)), 'logins')) AS INT64) AS staff_logins,
  CAST(FLOOR(3 * u(CONCAT(venue_id, CAST(week_number AS STRING)), 'reports')) AS INT64) AS reports_viewed
FROM (
  SELECT
    *,
    CASE venue_type WHEN 'restaurant' THEN 260 WHEN 'cafe' THEN 420 WHEN 'bar' THEN 350 ELSE 600 END
      * (0.6 + .8 * u(venue_id, 'size')) AS base_orders,
    CASE venue_type WHEN 'restaurant' THEN 34 WHEN 'cafe' THEN 12 WHEN 'bar' THEN 19 ELSE 6.5 END AS avg_ticket
  FROM weeks
)
WHERE week_start <= DATE '2025-12-28';
