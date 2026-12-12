"""
Reusable release check:  python analysis/release_check.py release_checks/<feature>.yml

Compares the rollout group with the holdout group, before and after launch
(difference-in-differences on relative change), with a venue-level bootstrap
for 95% confidence intervals. Metrics come only from data_dictionary/metrics.yml,
so a release is always judged on the same definitions as the dashboards.

Writes reports/release_check_<name>.md and a trend chart per metric.
"""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import duckdb
import yaml
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
N_BOOT = 1000
rng = np.random.default_rng(7)


def did_with_ci(con, spec, metric_sql):
    """Relative DiD: (treat_post/treat_pre) / (ctrl_post/ctrl_pre) - 1, bootstrap over venues."""
    g = spec["group_column"]
    venues = con.execute(f"select venue_id, {g} as grp from dim_venues").df()
    draws = [pd.DataFrame({"rep": 0, "venue_id": venues.venue_id})]          # rep 0 = observed sample
    for grp, sub in venues.groupby("grp"):
        ids = sub.venue_id.values
        pick = rng.choice(ids, size=(N_BOOT, len(ids)), replace=True)
        draws.append(pd.DataFrame({"rep": np.repeat(np.arange(1, N_BOOT + 1), len(ids)), "venue_id": pick.ravel()}))
    con.register("draws", pd.concat(draws, ignore_index=True))
    (pre_s, pre_e), (post_s, post_e) = spec["pre_period"], spec["post_period"]
    df = con.execute(f"""
        select rep, {g} as grp, business_date >= date '{post_s}' as post, {metric_sql} as val
        from draws join fct_venue_day using (venue_id)
        where business_date between date '{pre_s}' and date '{post_e}'
          and not (business_date > date '{pre_e}' and business_date < date '{post_s}')
        group by all
    """).df()
    con.unregister("draws")
    w = df.pivot_table(index="rep", columns=["grp", "post"], values="val")
    effect = (w[(True, True)] / w[(True, False)]) / (w[(False, True)] / w[(False, False)]) - 1
    obs = w.loc[0]
    lo, hi = np.percentile(effect.drop(0), [2.5, 97.5])
    return dict(effect=effect.loc[0], lo=lo, hi=hi,
                t_pre=obs[(True, False)], t_post=obs[(True, True)],
                c_pre=obs[(False, False)], c_post=obs[(False, True)])


def verdict(kind, item, r):
    good_up = item["direction"] in ("increase", "increase_is_good")
    e, lo, hi = (r["effect"], r["lo"], r["hi"]) if good_up else (-r["effect"], -r["hi"], -r["lo"])
    # e, lo, hi are now oriented so that positive = good
    if kind == "success":
        return "IMPROVED" if lo > 0 else ("WORSE" if hi < 0 else "NO CLEAR EFFECT")
    tol = item["tolerance_pct"] / 100
    if e < -tol and hi < 0:
        return "BREACH"
    if lo < -tol:
        return "WATCH"
    return "PASS"


def trend_chart(con, spec, name, label, sql, out):
    g = spec["group_column"]
    df = con.execute(f"""
        select date_trunc('week', business_date) as week, {g} as grp, {sql} as val
        from fct_venue_day join dim_venues using (venue_id, {g})
        where business_date between date '{spec['pre_period'][0]}' and date '{spec['post_period'][1]}'
        group by all order by week
    """).df()
    df = df[df.week > df.week.min()]  # drop partial first week
    fig, ax = plt.subplots(figsize=(6.4, 3.0), dpi=130)
    for grp, color, lab in [(True, "#257de0", "Rollout group"), (False, "#9aa0a6", "Holdout group")]:
        s = df[df.grp == grp]
        ax.plot(s.week, s.val, color=color, lw=2, label=lab)
    ax.axvline(pd.Timestamp(spec["launch_date"]), color="#666666", ls="--", lw=1)
    ax.text(pd.Timestamp(spec["launch_date"]), ax.get_ylim()[1], " launch", color="#666666", va="top", fontsize=8)
    ax.grid(axis="y", color="#e6e6e6", lw=0.6)
    ax.set_axisbelow(True)
    ax.set_title(label, fontsize=10, loc="left")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=8)
    ax.tick_params(labelsize=8)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def fmt(v, unit):
    return f"{v:.2%}" if unit == "ratio" else (f"€{v:,.2f}" if unit == "EUR" else f"{v:,.1f}")


def main(spec_path):
    spec = yaml.safe_load(Path(spec_path).read_text())
    metrics = yaml.safe_load((ROOT / "data_dictionary" / "metrics.yml").read_text())["metrics"]
    slug = Path(spec_path).stem
    con = duckdb.connect(str(ROOT / "data" / "warehouse.duckdb"), read_only=True)
    rows, breaches, figs = [], [], []
    for kind, key in (("success", "success_metrics"), ("guardrail", "guardrails")):
        for item in spec.get(key, []):
            m = metrics[item["metric"]]
            r = did_with_ci(con, spec, m["sql"])
            v = verdict(kind, item, r)
            if v in ("BREACH", "WORSE"):
                breaches.append(m["label"])
            rows.append((kind, m["label"], fmt(r["t_pre"], m["unit"]), fmt(r["t_post"], m["unit"]),
                         fmt(r["c_pre"], m["unit"]), fmt(r["c_post"], m["unit"]),
                         f"{r['effect']:+.1%}", f"[{r['lo']:+.1%}, {r['hi']:+.1%}]",
                         item.get("tolerance_pct", ""), v))
            fig = f"figures/{slug}_{item['metric']}.png"
            trend_chart(con, spec, item["metric"], m["label"], m["sql"], ROOT / "reports" / fig)
            figs.append((m["label"], fig))
    n_t, n_c = con.execute(f"select count(*) filter (where {spec['group_column']}), "
                           f"count(*) filter (where not {spec['group_column']}) from dim_venues").fetchone()
    con.close()

    success_ok = any(r[0] == "success" and r[-1] == "IMPROVED" for r in rows)
    if breaches:
        decision = (f"**HOLD the wider rollout.** The feature works ({', '.join(r[1] for r in rows if r[-1] == 'IMPROVED') or 'no clear gain'}), "
                    f"but these guardrails broke: **{', '.join(breaches)}**. Fix, then re-run this check.")
    elif success_ok:
        decision = "**SAFE TO ROLL OUT.** At least one success metric improved and no guardrail broke."
    else:
        decision = "**NO CLEAR BENEFIT.** No guardrail broke, but no success metric moved either."

    md = [f"# Release check: {spec['release']}", "", f"_{spec['description']}_", "",
          f"Rollout group: {n_t} venues · Holdout: {n_c} venues · Launch: {spec['launch_date']} · "
          f"Pre: {spec['pre_period'][0]} to {spec['pre_period'][1]} · Post: {spec['post_period'][0]} to {spec['post_period'][1]}", "",
          "## Decision", "", decision, "", "## Results", "",
          "Effect = relative difference-in-differences: change in the rollout group beyond the change in the holdout group. "
          f"95% CI from a venue-level bootstrap ({N_BOOT} resamples).", "",
          "| Type | Metric | Rollout pre | Rollout post | Holdout pre | Holdout post | Effect | 95% CI | Tolerance % | Verdict |",
          "|---|---|---:|---:|---:|---:|---:|---|---:|---|"]
    md += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    md += ["", "Verdicts: success metrics are IMPROVED when the whole CI is above zero. Guardrails BREACH when the effect is worse "
           "than tolerance and the CI excludes zero, and WATCH when the CI still allows harm beyond tolerance.", "",
           "## Trends", ""]
    md += [f"![{lab}]({f})" for lab, f in figs]
    out = ROOT / "reports" / f"release_check_{slug}.md"
    out.write_text("\n".join(md) + "\n")
    print(f"  wrote {out.relative_to(ROOT)}")
    for r in rows:
        print(f"    {r[0]:<9} {r[1]:<26} {r[6]:>7} {r[7]:<18} {r[-1]}")


if __name__ == "__main__":
    main(sys.argv[1])
