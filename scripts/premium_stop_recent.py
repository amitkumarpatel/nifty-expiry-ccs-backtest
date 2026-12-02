#!/usr/bin/env python3
"""Sold premium x hedge x stop grid on recent expiries only (default 2022-01-01 onward), offline, lot 65, 10:15 entry, hold to expiry.
Ranked at 0.25 point slippage per fill (0 and 0.5 shown); per-year results; split check (rank on 2022-24, see 2025-26).
  -> output/CCS_premium_stop_recent.xlsx    python scripts/premium_stop_recent.py [--from 2022-01-01] [--split 2025-01-01]"""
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

LOT, CAP = 65, 85000
SLIPS = (0.0, 0.25, 0.5)


def dd(x):
    c = np.cumsum(x)
    return float((c - np.maximum.accumulate(np.maximum(c, 0))).min()) if len(x) else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="first", default="2022-01-01")
    ap.add_argument("--to", dest="last", default="2026-11-30")
    ap.add_argument("--split", default="2025-01-01")
    a = ap.parse_args()
    C.STOP_FILL = "close"
    closes = load_closes()
    days = [d for d in weekly_expiries(date.fromisoformat(a.first), date.fromisoformat(a.last)) if d < date.today()]
    n_months = (days[-1].year - days[0].year) * 12 + days[-1].month - days[0].month + 1
    years = sorted({d.strftime("%Y") for d in days})
    specs = []
    for sp in (10, 12, 15, 18, 20, 22, 25, 30, 35, 40):
        for bp in (1.5, 2, 3):
            if bp >= sp / 2:
                continue
            for sm in (1.25, 1.5, 1.75, 2.0, 2.5, 3.0):
                specs.append((f"sell {sp} / hedge {bp} / stop short {sm}x", dict(strikes="premium", sell_premium=sp, buy_premium=bp, stop_basis="short", stop_mult=sm), sp, bp, f"short {sm}x"))
            for nm in (0.5, 0.7, 1.0):
                specs.append((f"sell {sp} / hedge {bp} / stop net {int(nm * 100)}%", dict(strikes="premium", sell_premium=sp, buy_premium=bp, stop_basis="net", stop_mult=nm), sp, bp, f"net {int(nm * 100)}%"))
    rows = []
    for d in days:
        D = Day(d, closes.get(d), qty=LOT)
        if not D.strikes:
            continue
        for lab, v, sp, bp, st in specs:
            for sl in SLIPS:
                r = D.run("10:15", dict(v, label=lab), "settle", None, slip_pts=sl)
                if "skip" not in r:
                    rows.append(dict(expiry=r["expiry"], net_rs=r["net_rs"], exit_reason=r["exit_reason"], exit_time=r["exit_time"], credit_pts=r["credit_pts"],
                                     width=r["buy_strike"] - r["sell_strike"], row=lab, sell=sp, hedge=bp, stop=st, slip=sl))
    T = pd.DataFrame(rows)
    out = []
    for (lab, sl), t in T.groupby(["row", "slip"], sort=False):
        t = t.sort_values("expiry")
        m = t.groupby(t.expiry.str[:7]).net_rs.sum()
        yr = t.groupby(t.expiry.str[:4]).net_rs.sum()
        a1, a2 = t[t.expiry < a.split], t[t.expiry >= a.split]
        r = dict(row=lab, sell=t.sell.iloc[0], hedge=t.hedge.iloc[0], stop=t.stop.iloc[0], slip=sl, trades=len(t), net_rs=round(t.net_rs.sum()),
                 month_pct_cap=round(t.net_rs.sum() / n_months / CAP * 100, 2), max_dd_rs=round(dd(t.net_rs.values)), dd_pct_cap=round(-dd(t.net_rs.values) / CAP * 100, 1),
                 worst_month_rs=round(m.min()), win_pct=round(100 * (t.net_rs > 0).mean(), 1), stops=int((t.exit_reason == "STOP").sum()),
                 stops_before_1115=int(((t.exit_reason == "STOP") & (t.exit_time < "11:15")).sum()), years_positive=int((yr > 0).sum()),
                 worst_year_rs=round(yr.min()), net_fit=round(a1.net_rs.sum()), net_test=round(a2.net_rs.sum()),
                 avg_credit_pts=round(t.credit_pts.mean(), 2), avg_width=round(t.width.mean()),
                 max_loss_avg_rs=round(((t.width - t.credit_pts) * LOT).mean()))
        r["return_to_dd"] = round(r["net_rs"] / -r["max_dd_rs"], 2) if r["max_dd_rs"] < 0 else None
        for y in years:
            r[f"net_{y}"] = round(yr.get(y, 0))
        out.append(r)
    G = pd.DataFrame(out)
    R = G[G.slip == 0.25].copy()
    R["rank_fit"] = R.net_fit.rank(ascending=False)
    R["rank_test"] = R.net_test.rank(ascending=False)
    for sl in (0.0, 0.5):
        z = G[G.slip == sl].set_index("row")
        R[f"net_rs_slip{sl}"] = R.row.map(z.net_rs)
        R[f"dd_slip{sl}"] = R.row.map(z.max_dd_rs)
    R = R.sort_values(["years_positive", "return_to_dd"], ascending=[False, False])
    path = C.OUTPUT_DIR / "CCS_premium_stop_recent.xlsx"
    cols = ["row", "net_rs", "month_pct_cap", "max_dd_rs", "dd_pct_cap", "return_to_dd", "worst_month_rs", "win_pct", "stops", "stops_before_1115", "years_positive",
            "worst_year_rs"] + [f"net_{y}" for y in years] + ["net_fit", "net_test", "rank_fit", "rank_test", "net_rs_slip0.0", "net_rs_slip0.5", "avg_credit_pts",
                                                               "avg_width", "max_loss_avg_rs"]
    with pd.ExcelWriter(path) as w:
        pd.DataFrame({"Read me": [f"Sold premium x hedge x stop on {days[0]} .. {days[-1]} only ({len(days)} expiries, {n_months} months), lot {LOT}, 10:15 entry, hold to expiry, "
                                  f"ranked at 0.25 pt slippage (0 and 0.5 pt columns too). Capital ₹{CAP:,} a lot for the % columns (the R20 margin; wider spreads / richer "
                                  "premiums may need more). Net-credit stops fill at the trigger minute's close; short-call stops at the level or the minute's open. "
                                  f"Split: fit = before {a.split}, test = from {a.split}. Sorted by years positive, then return / drawdown."]}).to_excel(w, sheet_name="Read me", index=False)
        R[cols + [c for c in R.columns if c not in cols]].to_excel(w, sheet_name="Ranking (0.25 pt)", index=False)
        for stop_kind in ("short", "net"):
            P = R[R.stop.str.startswith(stop_kind)].pivot_table(index=["sell", "hedge"], columns="stop", values="net_rs", aggfunc="first")
            P.to_excel(w, sheet_name=f"grid net {stop_kind}")
            P2 = R[R.stop.str.startswith(stop_kind)].pivot_table(index=["sell", "hedge"], columns="stop", values="max_dd_rs", aggfunc="first")
            P2.to_excel(w, sheet_name=f"grid DD {stop_kind}")
        G.to_excel(w, sheet_name="All", index=False)
    pd.set_option("display.width", 330)
    pd.set_option("display.max_colwidth", 42)
    print(R[cols].head(30).to_string(index=False))
    print("\nR20 and the original rule:")
    print(R[R.row.isin(["sell 20 / hedge 1.5 / stop short 1.5x", "sell 10 / hedge 3 / stop net 70%"])][cols].to_string(index=False))
    print("\nnet (₹) grid, short-call stops, 0.25 pt:")
    print(R[R.stop.str.startswith("short")].pivot_table(index=["sell", "hedge"], columns="stop", values="net_rs", aggfunc="first").to_string())
    print("\nmax DD grid, short-call stops:")
    print(R[R.stop.str.startswith("short")].pivot_table(index=["sell", "hedge"], columns="stop", values="max_dd_rs", aggfunc="first").to_string())
    print(f"saved {path}")


if __name__ == "__main__":
    main()
