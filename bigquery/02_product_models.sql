-- Product-analytics models on the synthetic data. Views, so they always reflect the source tables.

-- One row per venue: which onboarding steps it reached, and when.
CREATE OR REPLACE VIEW hospitality_product.fct_venue_onboarding AS
SELECT
  v.venue_id, v.signup_date, DATE_TRUNC(v.signup_date, MONTH) AS signup_month,
  v.country, v.venue_type, v.acquisition_channel, v.plan,
  LOGICAL_OR(e.event_name = 'menu_created')        AS reached_menu,
  LOGICAL_OR(e.event_name = 'payments_enabled')    AS reached_payments,
  LOGICAL_OR(e.event_name = 'first_order')         AS reached_first_order,
  LOGICAL_OR(e.event_name = 'qr_ordering_enabled') AS adopted_qr,
  MIN(IF(e.event_name = 'first_order', e.event_ts, NULL)) AS first_order_ts
FROM hospitality_product.synthetic_venues v
LEFT JOIN hospitality_product.synthetic_funnel_events e USING (venue_id)
GROUP BY 1, 2, 3, 4, 5, 6, 7;

-- Activation funnel by signup month: share of sign-ups reaching each step.
CREATE OR REPLACE VIEW hospitality_product.rpt_activation_funnel AS
SELECT
  signup_month,
  COUNT(*)                                                 AS signups,
  COUNTIF(reached_menu) / COUNT(*)                         AS pct_menu_created,
  COUNTIF(reached_payments) / COUNT(*)                     AS pct_payments_enabled,
  COUNTIF(reached_first_order) / COUNT(*)                  AS pct_activated,
  COUNTIF(adopted_qr) / NULLIF(COUNTIF(reached_first_order), 0) AS pct_qr_adoption_of_activated
FROM hospitality_product.fct_venue_onboarding
GROUP BY 1;

-- Weekly active venues and GMV (a venue is active in a week if it took at least one order).
CREATE OR REPLACE VIEW hospitality_product.rpt_weekly_active AS
SELECT
  week_start,
  COUNT(DISTINCT IF(orders > 0, venue_id, NULL)) AS weekly_active_venues,
  SUM(gmv_eur)                                   AS gmv_eur,
  SAFE_DIVIDE(SUM(qr_orders), SUM(orders))       AS qr_order_share
FROM hospitality_product.synthetic_venue_weeks
GROUP BY 1;

-- Retention: share of each first-order cohort still active N weeks later.
CREATE OR REPLACE VIEW hospitality_product.rpt_cohort_retention AS
WITH cohort AS (
  SELECT venue_id, DATE_TRUNC(DATE(first_order_ts), MONTH) AS cohort_month, adopted_qr, plan, acquisition_channel
  FROM hospitality_product.fct_venue_onboarding
  WHERE reached_first_order
),
sizes AS (SELECT cohort_month, COUNT(*) AS cohort_size FROM cohort GROUP BY 1)
SELECT
  c.cohort_month, w.week_number, s.cohort_size,
  COUNT(DISTINCT w.venue_id) / s.cohort_size AS retention
FROM cohort c
JOIN hospitality_product.synthetic_venue_weeks w USING (venue_id)
JOIN sizes s USING (cohort_month)
GROUP BY 1, 2, 3;

-- Retention by QR adoption (association, not causation: adopters may differ in other ways).
CREATE OR REPLACE VIEW hospitality_product.rpt_retention_by_qr AS
WITH cohort AS (
  SELECT venue_id, adopted_qr FROM hospitality_product.fct_venue_onboarding
  WHERE reached_first_order AND DATE(first_order_ts) <= DATE '2025-06-30'   -- 26+ weeks of possible history
),
sizes AS (SELECT adopted_qr, COUNT(*) AS n FROM cohort GROUP BY 1)
SELECT c.adopted_qr, w.week_number, COUNT(DISTINCT w.venue_id) / s.n AS retention
FROM cohort c
JOIN hospitality_product.synthetic_venue_weeks w USING (venue_id)
JOIN sizes s USING (adopted_qr)
WHERE w.week_number IN (4, 12, 26)
GROUP BY 1, 2, s.n;
