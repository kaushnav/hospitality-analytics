# Data dictionary

_Generated from `data_dictionary/*.yml`. Edit the YAML, not this file._

## Metrics

| Metric | Definition | Formula | Source | Caveats |
|---|---|---|---|---|
| **Net sales (EUR)** (`net_sales`) | Value of completed orders after line discounts, excluding tips and voided or refunded orders. | `sum(net_sales_cents) / 100.0` | `fct_venue_day` | Prices are synthetic and not currency-converted; compare countries on trends, not levels. |
| **Completed orders** (`completed_orders`) | Orders with status = completed. Voided and refunded orders are excluded. | `sum(completed_orders)` | `fct_venue_day` |  |
| **Orders per venue-day** (`orders_per_venue_day`) | Completed orders divided by the number of venue trading days. Normalises volume for venue count. | `sum(completed_orders) * 1.0 / count(*)` | `fct_venue_day` |  |
| **Average order value (AOV)** (`average_order_value`) | Net sales divided by completed orders. | `sum(net_sales_cents) / 100.0 / nullif(sum(completed_orders), 0)` | `fct_venue_day` | Ratio of sums, not the average of daily averages. |
| **Tip rate** (`tip_rate`) | Captured tips as a share of net sales. | `sum(tip_cents) / nullif(sum(net_sales_cents), 0)` | `fct_venue_day` |  |
| **Payment failure rate** (`payment_failure_rate`) | Failed payment attempts divided by all payment attempts (failed + captured). | `sum(payment_failures) / nullif(sum(payment_attempts), 0)` | `fct_venue_day` | A failure followed by a successful retry still counts as one failure. It is friction for the guest even if the sale is saved. |
| **Void rate** (`void_rate`) | Voided orders divided by all orders opened. | `sum(voided_orders) / nullif(sum(all_orders), 0)` | `fct_venue_day` |  |
| **Gross margin %** (`gross_margin_pct`) | (Net sales minus food cost) divided by net sales. Food cost uses the menu item's cost price. | `(sum(net_sales_cents) - sum(food_cost_cents)) / nullif(sum(net_sales_cents), 0)` | `fct_venue_day` |  |
| **Covers per order** (`covers_per_order`) | Guests served divided by completed orders. | `sum(covers) / nullif(sum(completed_orders), 0)` | `fct_venue_day` |  |
| **QR ordering adoption** (`qr_adoption`) | Share of completed orders placed through QR table ordering. Only meaningful for venues where the feature is live. | `sum(qr_orders) / nullif(sum(completed_orders), 0)` | `fct_venue_day` |  |
| **Reservation no-show rate** (`no_show_rate`) | Reservations with status = no_show divided by reservations that were not cancelled. | `count(*) filter (where status = 'no_show') / nullif(count(*) filter (where status <> 'cancelled'), 0)` | `stg_reservations` |  |

## Tables

### `dim_venues`

Grain: One row per venue.

| Column | Description |
|---|---|
| `venue_id` | Unique venue identifier. |
| `venue_type` | coffee_shop, cafe, restaurant or bar. |
| `country` | ISO country code of the venue. |
| `city` | City of the venue. |
| `seats` | Number of seats. |
| `plan` | Subscription plan (starter or pro). |
| `onboarded_at` | Date the venue started using the platform. |
| `qr_ordering_enabled_at` | Date the QR table ordering feature flag was switched on. Null if never enabled. |
| `is_qr_rollout_group` | True if the venue was selected for the QR ordering rollout. |

### `fct_orders`

Grain: One row per order (all statuses).

| Column | Description |
|---|---|
| `order_id` | Unique order identifier. |
| `venue_id` | Venue that took the order. |
| `business_date` | Date the order was opened, in venue local time. |
| `opened_at` | Timestamp the order was opened. |
| `channel` | How the order was placed (counter, table or qr). |
| `covers` | Number of guests on the order. |
| `status` | completed, voided or refunded. |
| `is_closed` | False if the order was never closed (for example a device went offline). |
| `has_invalid_lines` | True if the raw order had lines with zero or negative quantity, which were dropped. Net sales for these orders may not match payments. |
| `is_qr_rollout_group` | True if the venue is in the QR rollout group. |
| `is_qr_live` | True if QR ordering was live at the venue on the order date. |
| `items` | Number of items on the order, excluding invalid negative lines. |
| `net_sales_cents` | Line value after discounts for completed orders; 0 otherwise. Excludes tips. |
| `food_cost_cents` | Cost price of items for completed orders; 0 otherwise. |
| `tip_cents` | Tips on captured payments. |
| `captured_cents` | Amount captured by payments, excluding tips. |
| `payment_attempts` | Number of payment attempts, failed and captured. |
| `payment_failures` | Number of failed payment attempts. |
| `payment_method` | card, cash or qr_pay. |

### `fct_venue_day`

Grain: One row per venue per business date.

| Column | Description |
|---|---|
| `venue_id` | Venue identifier. |
| `business_date` | Business date. |
| `is_qr_rollout_group` | True if the venue is in the QR rollout group. |
| `is_qr_live` | True if QR ordering was live that day. |
| `completed_orders` | Orders with status completed. |
| `voided_orders` | Orders with status voided. |
| `all_orders` | All orders opened. |
| `qr_orders` | Completed orders placed through QR. |
| `net_sales_cents` | Sum of net sales. |
| `food_cost_cents` | Sum of food cost. |
| `tip_cents` | Sum of tips. |
| `covers` | Guests on completed orders. |
| `payment_attempts` | Payment attempts. |
| `payment_failures` | Failed payment attempts. |
