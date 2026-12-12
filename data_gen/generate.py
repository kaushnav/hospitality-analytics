"""
Generate a synthetic, seeded dataset for a multi-venue hospitality platform (POS + payments + reservations).

Story baked into the data
-------------------------
* 40 venues (cafés, restaurants, bars, coffee shops) across 8 European countries, Jan–Jun 2025.
* On 2025-04-01 a new feature, "QR table ordering", is switched on for a random half of the venues.
  - It lifts average order value and tips a little (the success metrics).
  - It also raises the payment failure rate on QR payments (a guardrail the release check should catch).
* A handful of realistic data-quality problems are injected on purpose (duplicate payments,
  unclosed orders, negative quantities, orphan payments) so the checks in /checks have something to find.

All numbers are synthetic. Run:  python data_gen/generate.py
"""
from pathlib import Path
import numpy as np
import pandas as pd
import duckdb

SEED = 42
START, END = pd.Timestamp("2025-01-01"), pd.Timestamp("2025-06-30")
LAUNCH = pd.Timestamp("2025-04-01")
OUT = Path(__file__).resolve().parents[1] / "data" / "raw"

rng = np.random.default_rng(SEED)

COUNTRIES = {  # country: (cities, currency-neutral price multiplier)
    "NL": (["Amsterdam", "Utrecht", "Rotterdam"], 1.00),
    "UK": (["London", "Manchester"], 1.10),
    "ES": (["Madrid", "Barcelona"], 0.85),
    "IT": (["Milan", "Rome"], 0.90),
    "DE": (["Berlin", "Hamburg"], 0.95),
    "DK": (["Copenhagen"], 1.25),
    "FI": (["Helsinki"], 1.10),
    "IE": (["Dublin"], 1.10),
}
VENUE_TYPES = {  # type: (orders/day mean, covers mean, menu categories)
    "coffee_shop": (95, 1.2, ["coffee", "pastry", "breakfast"]),
    "cafe": (70, 1.6, ["coffee", "breakfast", "lunch", "pastry"]),
    "restaurant": (45, 2.6, ["starter", "main", "dessert", "wine", "soft_drink"]),
    "bar": (60, 2.1, ["beer", "wine", "cocktail", "snack"]),
}
CATEGORY_PRICE = {  # base price in cents, food-cost %
    "coffee": (350, .22), "pastry": (380, .35), "breakfast": (1150, .30), "lunch": (1450, .32),
    "starter": (1050, .30), "main": (2250, .33), "dessert": (850, .28), "wine": (750, .35),
    "soft_drink": (400, .20), "beer": (600, .25), "cocktail": (1200, .22), "snack": (650, .30),
}
DOW_FACTOR = np.array([0.85, 0.90, 0.95, 1.00, 1.20, 1.30, 1.05])  # Mon..Sun


def make_venues(n=40):
    rows = []
    countries = list(COUNTRIES)
    for i in range(n):
        c = countries[i % len(countries)]
        vtype = rng.choice(list(VENUE_TYPES), p=[.3, .25, .3, .15])
        rows.append(dict(
            venue_id=f"V{i+1:03d}",
            venue_type=vtype,
            country=c,
            city=rng.choice(COUNTRIES[c][0]),
            seats=int(rng.integers(20, 120)),
            plan=rng.choice(["starter", "pro"], p=[.6, .4]),
            onboarded_at=(START - pd.Timedelta(days=int(rng.integers(30, 700)))).date(),
        ))
    v = pd.DataFrame(rows)
    # randomised rollout: half the venues get the feature flag
    v["qr_ordering_enabled_at"] = pd.NaT
    treated = rng.choice(v.index, size=n // 2, replace=False)
    v.loc[treated, "qr_ordering_enabled_at"] = LAUNCH
    return v


def make_menu(venues):
    rows, k = [], 0
    for _, v in venues.iterrows():
        mult = COUNTRIES[v.country][1]
        for cat in VENUE_TYPES[v.venue_type][2]:
            for j in range(int(rng.integers(3, 7))):
                base, cost_pct = CATEGORY_PRICE[cat]
                price = int(round(base * mult * rng.uniform(.8, 1.3), -1))
                k += 1
                rows.append(dict(menu_item_id=f"M{k:05d}", venue_id=v.venue_id, category=cat,
                                 item_name=f"{cat.replace('_', ' ').title()} {j+1}",
                                 price_cents=price, cost_cents=int(price * cost_pct * rng.uniform(.85, 1.15))))
    return pd.DataFrame(rows)


def make_orders(venues, menu):
    days = pd.date_range(START, END, freq="D")
    O, I, P = [], [], []
    for _, v in venues.iterrows():
        mean_orders, mean_covers, _ = VENUE_TYPES[v.venue_type]
        m = menu[menu.venue_id == v.venue_id].reset_index(drop=True)
        treated = pd.notna(v.qr_ordering_enabled_at)
        season = 1 + 0.15 * (days.month.values - 1) / 5
        lam = mean_orders * rng.uniform(.6, 1.4) * DOW_FACTOR[days.dayofweek.values] * season
        per_day = rng.poisson(lam)
        n = per_day.sum()
        day = np.repeat(days.values, per_day)
        live = treated & (day >= LAUNCH.to_datetime64())
        hour = rng.normal(20 if v.venue_type == "bar" else 13, 3, n).clip(7, 23.5)
        opened = day + (hour * 3600e9).astype("timedelta64[ns]")
        u = rng.random(n)
        channel = np.where(live, np.select([u < .35, u < .65], ["counter", "table"], "qr"),
                           np.where(u < .55, "counter", "table"))
        is_qr = channel == "qr"
        covers = np.maximum(1, rng.poisson(mean_covers, n))
        n_items = np.maximum(1, rng.poisson(1.3 * covers + .25 * is_qr))
        # order lines
        line_order = np.repeat(np.arange(n), n_items)
        k = len(line_order)
        pick = rng.integers(0, len(m), k)
        price = m.price_cents.values[pick]
        qty = np.where(rng.random(k) < .1, 2, 1)
        disc = np.where(rng.random(k) < .05, (price * .1).astype(int), 0)
        total = np.bincount(line_order, weights=qty * price - disc, minlength=n).astype(int)
        r = rng.random(n)
        status = np.where(r < np.where(is_qr, .018, .012), "voided", np.where(r < .022, "refunded", "completed"))
        dur = rng.gamma(2, 8 if v.venue_type in ("coffee_shop", "cafe") else 22, n)
        closed = opened + (dur * 60e9).astype("timedelta64[ns]")
        O.append(pd.DataFrame(dict(_n=np.arange(n), venue_id=v.venue_id, opened_at=opened, closed_at=closed,
                                   channel=channel, covers=covers, status=status,
                                   staff_id=[f"S{v.venue_id[1:]}{s}" for s in rng.integers(1, 7, n)])))
        I.append(pd.DataFrame(dict(_n=line_order, menu_item_id=m.menu_item_id.values[pick], quantity=qty,
                                   unit_price_cents=price, discount_cents=disc)).assign(venue_id=v.venue_id))
        # payments for non-voided orders
        paid = status != "voided"
        method = np.where(is_qr, "qr_pay", np.where(rng.random(n) < .82, "card", "cash"))
        tip_rate = np.select([method == "card", method == "cash"], [.045, .02], .07)
        if v.country == "UK":
            tip_rate = np.full(n, .10)
        tip = np.where(rng.random(n) < .45, (total * tip_rate * rng.uniform(0, 2, n)).astype(int), 0)
        fail_p = np.select([method == "card", method == "cash"], [.015, 0.0], .032)
        failed = paid & (rng.random(n) < fail_p)
        f = pd.DataFrame(dict(_n=np.where(failed)[0], method=method[failed], amount_cents=total[failed],
                              tip_cents=0, status="failed", created_at=closed[failed]))
        c = pd.DataFrame(dict(_n=np.where(paid)[0], method=method[paid], amount_cents=total[paid],
                              tip_cents=tip[paid], status="captured",
                              created_at=closed[paid] + np.where(failed[paid], np.timedelta64(120, "s"),
                                                                 np.timedelta64(0, "s"))))
        P.append(pd.concat([f, c]).assign(venue_id=v.venue_id))
    # global ids
    orders = pd.concat(O, ignore_index=True)
    orders["order_id"] = [f"O{i+1:08d}" for i in range(len(orders))]
    key = orders.set_index(["venue_id", "_n"]).order_id
    items = pd.concat(I, ignore_index=True)
    items["order_id"] = key.reindex(pd.MultiIndex.from_arrays([items.venue_id, items._n])).values
    items["order_item_id"] = [f"OI{i+1:08d}" for i in range(len(items))]
    pays = pd.concat(P, ignore_index=True).sort_values("created_at", kind="stable")
    pays["order_id"] = key.reindex(pd.MultiIndex.from_arrays([pays.venue_id, pays._n])).values
    pays["payment_id"] = [f"P{i+1:08d}" for i in range(len(pays))]
    orders = orders[["order_id", "venue_id", "opened_at", "closed_at", "channel", "covers", "status", "staff_id"]]
    items = items[["order_item_id", "order_id", "menu_item_id", "quantity", "unit_price_cents", "discount_cents"]]
    pays = pays[["payment_id", "order_id", "method", "amount_cents", "tip_cents", "status", "created_at"]].reset_index(drop=True)
    return orders, items, pays


def make_reservations(venues):
    rows, rid = [], 0
    days = pd.date_range(START, END, freq="D")
    for _, v in venues[venues.venue_type.isin(["restaurant", "bar", "cafe"])].iterrows():
        for d in days:
            for _ in range(rng.poisson(6 * DOW_FACTOR[d.dayofweek])):
                rid += 1
                booked_for = d + pd.Timedelta(hours=float(rng.choice([12, 12.5, 13, 18.5, 19, 19.5, 20, 21])))
                rows.append((f"R{rid:07d}", v.venue_id, booked_for - pd.Timedelta(days=int(rng.integers(0, 21))),
                             booked_for, max(1, rng.poisson(2.8)),
                             rng.choice(["seated", "no_show", "cancelled"], p=[.84, .06, .10])))
    return pd.DataFrame(rows, columns=["reservation_id", "venue_id", "created_at", "booked_for", "party_size", "status"])


def inject_quality_issues(orders, items, pays):
    """Realistic defects the /checks should detect and the staging layer should handle."""
    # 1) duplicate captured payments (webhook delivered twice)
    dup = pays[pays.status == "captured"].sample(40, random_state=SEED)
    pays = pd.concat([pays, dup], ignore_index=True)
    # 2) orders never closed (tablet went offline)
    orders.loc[orders.sample(25, random_state=SEED).index, "closed_at"] = pd.NaT
    # 3) negative quantities from a buggy refund flow
    items.loc[items.sample(15, random_state=SEED).index, "quantity"] = -1
    # 4) payments pointing at orders that don't exist
    orphan = pays.sample(10, random_state=SEED + 1).copy()
    orphan["order_id"] = "O99999999"
    orphan["payment_id"] = [f"PX{i:07d}" for i in range(len(orphan))]
    pays = pd.concat([pays, orphan], ignore_index=True)
    return orders, items, pays


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    venues = make_venues()
    menu = make_menu(venues)
    orders, items, pays = make_orders(venues, menu)
    res = make_reservations(venues)
    orders, items, pays = inject_quality_issues(orders, items, pays)
    con = duckdb.connect()
    for name, df in dict(venues=venues, menu_items=menu, orders=orders, order_items=items,
                         payments=pays, reservations=res).items():
        con.register("df", df)
        con.execute(f"COPY df TO '{OUT / (name + '.parquet')}' (FORMAT parquet)")
        con.unregister("df")
        print(f"{name:<13} {len(df):>9,} rows")


if __name__ == "__main__":
    main()
