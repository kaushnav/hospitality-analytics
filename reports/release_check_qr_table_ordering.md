# Release check: QR table ordering

_Guests scan a QR code at the table to order and pay from their phone._

Rollout group: 20 venues · Holdout: 20 venues · Launch: 2025-04-01 · Pre: 2025-01-01 to 2025-03-31 · Post: 2025-04-01 to 2025-06-30

## Decision

**HOLD the wider rollout.** The feature works (Average order value (AOV), Tip rate), but these guardrails broke: **Payment failure rate**. Fix, then re-run this check.

## Results

Effect = relative difference-in-differences: change in the rollout group beyond the change in the holdout group. 95% CI from a venue-level bootstrap (1000 resamples).

| Type | Metric | Rollout pre | Rollout post | Holdout pre | Holdout post | Effect | 95% CI | Tolerance % | Verdict |
|---|---|---:|---:|---:|---:|---:|---|---:|---|
| success | Average order value (AOV) | €28.99 | €29.66 | €25.62 | €25.62 | +2.3% | [+1.4%, +3.3%] |  | IMPROVED |
| success | Tip rate | 2.26% | 2.71% | 2.10% | 2.08% | +21.5% | [+14.9%, +29.8%] |  | IMPROVED |
| guardrail | Payment failure rate | 1.18% | 1.90% | 1.23% | 1.19% | +68.0% | [+55.4%, +83.3%] | 10 | BREACH |
| guardrail | Void rate | 1.23% | 1.43% | 1.16% | 1.22% | +9.6% | [+0.5%, +19.5%] | 10 | WATCH |
| guardrail | Orders per venue-day | 63.0 | 68.8 | 76.6 | 83.2 | +0.5% | [-0.4%, +1.5%] | 3 | PASS |

Verdicts: success metrics are IMPROVED when the whole CI is above zero. Guardrails BREACH when the effect is worse than tolerance and the CI excludes zero, and WATCH when the CI still allows harm beyond tolerance.

## Trends

![Average order value (AOV)](figures/qr_table_ordering_average_order_value.png)
![Tip rate](figures/qr_table_ordering_tip_rate.png)
![Payment failure rate](figures/qr_table_ordering_payment_failure_rate.png)
![Void rate](figures/qr_table_ordering_void_rate.png)
![Orders per venue-day](figures/qr_table_ordering_orders_per_venue_day.png)
