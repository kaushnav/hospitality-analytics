"""
Query any metric from the data dictionary, sliced by any column. Used by the dashboard,
by humans on the command line and by the agent skill in .claude/skills/metric-question.

    python analysis/metrics.py average_order_value --by country
    python analysis/metrics.py payment_failure_rate --by venue_type --where "business_date >= '2025-04-01'"
    python analysis/metrics.py --list
"""
from pathlib import Path
import argparse
import duckdb
import yaml

ROOT = Path(__file__).resolve().parents[1]
METRICS = yaml.safe_load((ROOT / "data_dictionary" / "metrics.yml").read_text())["metrics"]
VENUE_COLS = {"venue_type", "country", "city", "plan", "seats"}


def metric(name, by=None, where=None, con=None):
    m = METRICS[name]
    by = [by] if isinstance(by, str) else (by or [])
    src = m["source"]
    if any(b in VENUE_COLS for b in by) or (where and any(c in where for c in VENUE_COLS)):
        src = f"{src} join dim_venues using (venue_id)"
    sel = ", ".join(by + [f"{m['sql']} as {name}"])
    sql = f"select {sel} from {src}" + (f" where {where}" if where else "")
    if by:
        sql += " group by all order by all"
    own = con is None
    con = con or duckdb.connect(str(ROOT / "data" / "warehouse.duckdb"), read_only=True)
    df = con.execute(sql).df()
    if own:
        con.close()
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("metric", nargs="?")
    ap.add_argument("--by", nargs="*", default=[])
    ap.add_argument("--where")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list or not a.metric:
        for k, v in METRICS.items():
            print(f"{k:<24} {v['definition']}")
    else:
        print(f"{METRICS[a.metric]['label']}: {METRICS[a.metric]['definition']}\n")
        print(metric(a.metric, a.by, a.where).to_string(index=False))
