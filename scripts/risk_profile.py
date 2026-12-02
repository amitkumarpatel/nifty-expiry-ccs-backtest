#!/usr/bin/env python3
"""Rank variants for a 'about 2% a month with limited drawdown' profile (offline). Every trade at lot 65 (today's lot), 10:15
entry, hold to expiry, no target, short-call stop; ranked at 0.5 point slippage per leg per fill.

For each variant: average monthly profit per lot; CAPITAL FOR 2% = average monthly profit / 2%; DRAWDOWN AS % OF THAT CAPITAL
(= max drawdown / capital for 2%) - lower is better; worst month; share of positive months; results by period.
  python scripts/risk_profile.py [--slip 0.5]   -> output/CCS_risk_profile.xlsx"""
import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from ccs import config as C  # noqa: E402
from ccs.calendar import weekly_expiries  # noqa: E402
from ccs.engine import Day  # noqa: E402
from ccs.nse_close import load_closes  # noqa: E402

LOT = 65
FIRST, LAST = date(2019, 2, 14), date(2026, 11, 30)


def months_between(a, b):
    return (b.year - a.year) * 12 + b.month - a.month + 1


def metrics(t, n_months):
    t = t.sort_values("expiry")
    c = np.cumsum(t.net_rs.values)
    dd = float((c - np.maximum.accumulate(np.maximum(c, 0))).min()) if len(t) else 0.0
    m = t.groupby(t.expiry.str[:7]).net_rs.sum()
    per = {p: t[(t.expiry >= a) & (t.expiry < b)] for p, a, b in (("2019_20", "2019", "2021"), ("2021_23", "2021", "2024"), ("2024_26", "2024", "2027"))}
    avg_m = t.net_rs.sum() / n_months
    cap = avg_m / 0.02 if avg_m > 0 else np.nan
    return pd.Series(dict(
        trades=len(t), net_rs=round(t.net_rs.sum()), avg_month_rs=round(avg_m), max_dd_rs=round(dd), worst_month_rs=round(m.min()),
        pos_months_pct=round(100 * (m > 0).sum() / n_months, 1), worst_trade_rs=round(t.net_rs.min()), stops=int((t.exit_reason == "STOP").sum()),
        capital_for_2pct=round(cap) if cap == cap else None, dd_pct_of_capital=round(-dd / cap * 100, 1) if cap == cap else None,
        worst_month_pct=round(-m.min() / cap * 100, 1) if cap == cap else None,
        net_2019_20=round(per["2019_20"].net_rs.sum()), net_2021_23=round(per["2021_23"].net_rs.sum()), net_2024_26=round(per["2024_26"].net_rs.sum()),
        losing_years=int((t.groupby(t.expiry.str[:4]).net_rs.sum() < 0).sum()),
        avg_credit_pts=round(t.credit_pts.mean(), 2), avg_width=round((t.buy_strike - t.sell_strike).mean()),
        max_loss_avg_rs=round(((t.buy_strike - t.sell_strike - t.credit_pts) * LOT).mean()),
        max_loss_max_rs=round(((t.buy_strike - t.sell_strike - t.credit_pts) * LOT).max()),
        hedge_off=int(t.pick_note.fillna("").str.contains("HEDGE_OFF").sum())))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slip", type=float, default=0.5)
    a = ap.parse_args()
    closes = load_closes()
    days = [d for d in weekly_expiries(FIRST, LAST) if d < date.today()]
    n_months = months_between(days[0], days[-1])
    specs = []
    for sp in (12, 15, 18, 20, 22, 25):
        for bp in (1.5, 2, 3):
            for sm in (1.25, 1.5, 1.75, 2.0):
                specs.append((f"premium {sp} / hedge {bp} / stop {sm}x", dict(strikes="premium", sell_premium=sp, buy_premium=bp, stop_basis="short", stop_mult=sm)))
    for op in (0.15, 0.2, 0.25, 0.3, 0.4, 0.5):
        for bp in (1.5, 2, 3):
            for sm in (1.25, 1.5, 1.75, 2.0):
                specs.append((f"otm {op}% / hedge {bp} / stop {sm}x", dict(strikes="otm", otm_pct=op, buy_premium=bp, stop_basis="short", stop_mult=sm)))
    specs.append(("CURRENT premium 10 / hedge 3 / net 70%", dict(strikes="premium", stop_basis="net", stop_mult=0.70)))
    C.STOP_FILL = "close"
    rows = []
    for i, d in enumerate(days):
        D = Day(d, closes.get(d), qty=LOT)
        if not D.strikes:
            continue
        for lab, v in specs:
            for sl in sorted({0.0, a.slip}):
                r = D.run("10:15", dict(v, label=lab), "settle", None, slip_pts=sl)
                if "skip" not in r:
                    rows.append(dict(r, row=lab, slip_pts=sl))
        if i % 50 == 0:
            print(f"  {i}/{len(days)} days", flush=True)
    T = pd.DataFrame(rows)
    G = T.groupby(["row", "slip_pts"], sort=False).apply(lambda t: metrics(t, n_months)).reset_index()
    R = G[G.slip_pts == a.slip].copy()
    R["all_periods_positive"] = (R.net_2019_20 > 0) & (R.net_2021_23 > 0) & (R.net_2024_26 > 0)
    R = R.sort_values(["all_periods_positive", "dd_pct_of_capital"], ascending=[False, True])
    Z = G[G.slip_pts == 0][["row", "net_rs", "avg_month_rs", "max_dd_rs", "dd_pct_of_capital"]].rename(columns=lambda c: c if c == "row" else c + "_noslip")
    R = R.merge(Z, on="row", how="left")
    readme = pd.DataFrame({"Read me": [
        f"Risk-profile ranking, {days[0]} .. {days[-1]} ({len(days)} weekly expiries, {n_months} months), every trade at lot {LOT}, 10:15 entry, hold to "
        f"expiry, no target, short-call stop (fills at the stop level or the open if it jumped past), 0.5% entry slippage plus {a.slip} point per leg per fill, costs.",
        "capital_for_2pct = average monthly profit / 2%; dd_pct_of_capital = max drawdown (closed trades, in order) as % of that capital - the lower, the better "
        "the fit for '2% a month with limited drawdown'. The real capital must also cover the broker margin (not modelled).",
        "otm x% = sell the first call at or above spot x (1 + x/100) at 10:15 (the distance-based alternative to the rupee-premium rule).",
        "Chosen on the same data (2019-26 incl. the 2019-20 out-of-sample years) - treat the top rows as candidates for paper trading, not as proven."]})
    path = C.OUTPUT_DIR / "CCS_risk_profile.xlsx"
    with pd.ExcelWriter(path) as w:
        readme.to_excel(w, sheet_name="Read me", index=False)
        R.to_excel(w, sheet_name=f"Ranking ({a.slip} pt)", index=False)
        G.to_excel(w, sheet_name="All", index=False)
    pd.set_option("display.width", 280)
    cols = ["row", "net_rs", "avg_month_rs", "max_dd_rs", "capital_for_2pct", "dd_pct_of_capital", "worst_month_rs", "pos_months_pct", "losing_years",
            "net_2019_20", "net_2021_23", "net_2024_26", "max_loss_avg_rs", "net_rs_noslip", "dd_pct_of_capital_noslip", "all_periods_positive"]
    print(R[cols].head(25).to_string(index=False))
    print(R[R.row.str.startswith("CURRENT")][cols].to_string(index=False))
    print(f"saved {path}")


if __name__ == "__main__":
    main()
