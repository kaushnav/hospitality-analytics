"""
Business overview dashboard, built only from metrics in the data dictionary.
Writes reports/dashboard.png.  Run: python analysis/dashboard.py
"""
from pathlib import Path
import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from metrics import metric, METRICS

ROOT = Path(__file__).resolve().parents[1]
BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"


def style(ax, title):
    ax.set_title(title, loc="left", fontsize=11, color=INK, pad=8)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(colors=MUTED, labelsize=8, length=0)
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)


def main():
    con = duckdb.connect(str(ROOT / "data" / "warehouse.duckdb"), read_only=True)
    kpis = [(METRICS[k]["label"], metric(k, con=con).iloc[0, 0], f) for k, f in [
        ("net_sales", lambda v: f"€{v/1e6:,.2f}M"), ("completed_orders", lambda v: f"{v/1e3:,.0f}k"),
        ("average_order_value", lambda v: f"€{v:,.2f}"), ("gross_margin_pct", lambda v: f"{v:.1%}"),
        ("payment_failure_rate", lambda v: f"{v:.2%}"), ("no_show_rate", lambda v: f"{v:.1%}")]]

    weekly = metric("net_sales", by="date_trunc('week', business_date) as week", con=con)
    weekly = weekly[(weekly.week > weekly.week.min()) & (weekly.week < weekly.week.max())]  # drop partial weeks
    aov = metric("average_order_value", by="venue_type", con=con).sort_values("average_order_value")
    margin = metric("gross_margin_pct", by="country", con=con).sort_values("gross_margin_pct")
    pfr = con.execute(f"""
        select date_trunc('month', business_date) as month, payment_method,
               sum(payment_failures) / nullif(sum(payment_attempts), 0) as rate
        from fct_orders where payment_method in ('card', 'qr_pay')
        group by all order by all""").df()
    con.close()

    fig = plt.figure(figsize=(12, 8.2), dpi=130)
    fig.text(0.03, 0.965, "Hospitality platform overview · Jan–Jun 2025 (synthetic data)",
             fontsize=14, color=INK, weight="bold")
    for i, (label, val, f) in enumerate(kpis):
        x = 0.03 + i * 0.16
        fig.text(x, 0.905, label, fontsize=8.5, color=MUTED)
        fig.text(x, 0.865, f(val), fontsize=17, color=INK)
    gs = fig.add_gridspec(2, 2, left=0.06, right=0.97, top=0.80, bottom=0.07, hspace=0.45, wspace=0.28)

    ax = fig.add_subplot(gs[0, 0])
    ax.plot(weekly.week, weekly.net_sales / 1e3, color=BLUE, lw=2)
    style(ax, "Weekly net sales (€k)")
    ax.set_ylim(0, None)

    ax = fig.add_subplot(gs[0, 1])
    ax.barh(aov.venue_type.str.replace("_", " "), aov.average_order_value, color=BLUE, height=0.55)
    for y, v in enumerate(aov.average_order_value):
        ax.text(v + 0.5, y, f"€{v:.2f}", va="center", fontsize=8, color=INK)
    style(ax, "Average order value by venue type")
    ax.grid(axis="y", visible=False); ax.grid(axis="x", color=GRID, lw=0.6)

    ax = fig.add_subplot(gs[1, 0])
    for meth, color, lab in [("card", BLUE, "Card"), ("qr_pay", ORANGE, "QR pay")]:
        s = pfr[pfr.payment_method == meth]
        ax.plot(s.month, s.rate * 100, color=color, lw=2, marker="o", ms=5, label=lab)
        ax.text(s.month.iloc[-1] + pd.Timedelta(days=4), s.rate.iloc[-1] * 100, lab, color=INK, fontsize=8, va="center")
    style(ax, "Payment failure rate by method (%)")
    ax.set_ylim(0, None)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    ax.set_xlim(None, pfr.month.max() + pd.Timedelta(days=25))

    ax = fig.add_subplot(gs[1, 1])
    ax.barh(margin.country, margin.gross_margin_pct * 100, color=BLUE, height=0.55)
    for y, v in enumerate(margin.gross_margin_pct):
        ax.text(v * 100 + 0.5, y, f"{v:.1%}", va="center", fontsize=8, color=INK)
    style(ax, "Gross margin % by country")
    ax.grid(axis="y", visible=False); ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_xlim(0, 85)

    out = ROOT / "reports" / "dashboard.png"
    fig.savefig(out)
    print(f"  wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
