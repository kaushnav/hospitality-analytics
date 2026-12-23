# Product analytics on BigQuery

A product-analytics layer for a restaurant software platform, built in **BigQuery** with plain SQL.
All data is **synthetic** and is generated inside BigQuery by `01_generate_synthetic_product_data.sql`
(deterministic: every random draw is a hash of an id, so reruns give identical tables).

| Table / view | Grain | What it answers |
|---|---|---|
| `synthetic_venues` | venue | Who signed up, when, from which channel, on which plan |
| `synthetic_funnel_events` | event | Onboarding steps: signed up → menu created → payments enabled → first order → QR ordering enabled |
| `synthetic_venue_weeks` | venue × week | Orders, GMV, QR orders, staff logins and reports viewed while the venue stays active |
| `fct_venue_onboarding` | venue | Which onboarding steps each venue reached |
| `rpt_activation_funnel` | signup month | Share of sign-ups reaching each step |
| `rpt_weekly_active` | week | Weekly active venues, GMV, QR order share |
| `rpt_cohort_retention` | cohort month × week | Share of each first-order cohort still active N weeks later |
| `rpt_retention_by_qr` | QR adopter × week | Retention at weeks 4, 12 and 26 for QR adopters vs non-adopters |

## Results (synthetic)

- **3,000 venues**, 10,035 onboarding events, 23,850 venue-weeks; peak of 871 weekly active venues.
- **Activation:** 59.9% of sign-ups reach a first order. The biggest drop is at **payments setup**.
- **Payments onboarding fix (1 July 2025):** the share of sign-ups that enable payments rose from **60.3% to 68.5%**.
  This is a before/after comparison; a holdout or the release check in this repo would be needed to attribute it causally.
- **Retention:** venues that adopt QR ordering keep using the product longer: **48% vs 32% still active at week 26**
  (72% vs 54% at week 12). This is an association: adopters differ in other ways (for example, more are on the pro plan),
  so the next step would be a controlled comparison before claiming QR ordering *causes* retention.

## Run it

In the BigQuery console (or `bq query --use_legacy_sql=false < file.sql`), run in order:

1. `01_generate_synthetic_product_data.sql` creates the dataset `hospitality_product` and the three synthetic tables.
2. `02_product_models.sql` creates the model and report views.

The dataset is created in the `US` location. Total data is a few MB, well within BigQuery's free tier.
