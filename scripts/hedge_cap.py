#!/usr/bin/env python3
"""Hedge-distance cap for a variant (default R18): the hedge is the call closest to the target premium, but never more than N points above the
sold strike (else the farthest priced strike within N). Offline, lot 65, hold to expiry; 2022-26 and the full period; 0 / 0.25 / 0.5 pt slippage.
  -> output/CCS_hedge_cap.xlsx      python scripts/hedge_cap.py [--variant R18]"""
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
CAPS = [None, 500, 400, 300, 250, 200, 150, 100]


def dd(x):
    c = np.cumsum(x)
    return float((c - np.maximum.accumulate(np.maximum(c, 0))).min()) if len(x) else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="R18")
    a = ap.parse_args()
    C.STOP_FILL = "close"
    closes = load_closes()
    days = [d for d in weekly_expiries(date(2019, 2, 14), date(2026, 11, 30)) if d < date.today()]
    v = C.VARIANTS[a.variant]
    rows = []
    for d in days:
        D = Day(d, closes.get(d), qty=LOT)
        if not D.strikes:
            continue
        for cap in CAPS:
            vv = dict(v, max_width=cap, label=f"cap {cap}")
            for sl in (0.0, 0.25, 0.5):
                r = D.run("10:15", vv, "settle", None, slip_pts=sl)
                if "skip" not in r:
                    rows.append(dict(expiry=r["expiry"], cap="no cap" if cap is None else f"{cap} pts", slip=sl, net_rs=r["net_rs"], exit_reason=r["exit_reason"],
                                     credit_pts=r["credit_pts"], width=r["buy_strike"] - r["sell_strike"], capped="CAPPED" in (r.get("pick_note") or "")))
    T = pd.DataFrame(rows)
    out = []
    for per, frm in (("2022 - Nov 2026", "2022"), ("2019 - Nov 2026", "2019")):
        for (cap, sl), t in T[T.expiry >= frm].groupby(["cap", "slip"], sort=False):
            t = t.sort_values("expiry")
            nm = len(t.expiry.str[:7].unique())
            ml = (t.width - t.credit_pts) * LOT
            yr = t.groupby(t.expiry.str[:4]).net_rs.sum()
            out.append(dict(period=per, cap=cap, slip=sl, trades=len(t), capped_days=int(t.capped.sum()), net_rs=round(t.net_rs.sum()),
                            month_pct_cap=round(t.net_rs.sum() / nm / CAP * 100, 2), max_dd_rs=round(dd(t.net_rs.values)), dd_pct_cap=round(-dd(t.net_rs.values) / CAP * 100, 1),
                            worst_trade_rs=round(t.net_rs.min()), worst_month_rs=round(t.groupby(t.expiry.str[:7]).net_rs.sum().min()), stops=int((t.exit_reason == "STOP").sum()),
                            avg_credit_pts=round(t.credit_pts.mean(), 2), avg_width=round(t.width.mean()), max_width=int(t.width.max()),
                            max_loss_avg_rs=round(ml.mean()), max_loss_max_rs=round(ml.max()), years_positive=int((yr > 0).sum()),
                            **{f"net_{y}": round(yr.get(y, 0)) for y in sorted(T.expiry.str[:4].unique()) if y >= frm}))
    R = pd.DataFrame(out)
    path = C.OUTPUT_DIR / "CCS_hedge_cap.xlsx"
    with pd.ExcelWriter(path) as w:
        pd.DataFrame({"Read me": [f"Hedge-distance cap for {a.variant}: the hedge = the call closest to ₹{v['buy_premium']:g}, but never more than N points above the sold strike "
                                  f"(else the farthest priced strike within N). Lot {LOT}, 10:15 entry, hold to expiry, {v['stop_mult']}x stop on the sold call, costs; capital ₹{CAP:,}. "
                                  "max_loss = (width - credit) x lot = the loss if NIFTY settles above the hedge with no stop."]}).to_excel(w, sheet_name="Read me", index=False)
        R.to_excel(w, sheet_name="Summary", index=False)
        T.to_excel(w, sheet_name="Trades", index=False)
    pd.set_option("display.width", 320)
    for per in ("2022 - Nov 2026", "2019 - Nov 2026"):
        x = R[(R.period == per) & (R.slip == 0.25)]
        print(f"== {per}, 0.25 pt")
        print(x.drop(columns=["period", "slip"]).dropna(axis=1, how="all").to_string(index=False))
    print(R[R.slip != 0.25].pivot_table(index=["period", "cap"], columns="slip", values="net_rs", aggfunc="first", sort=False).to_string())
    print(f"saved {path}")


if __name__ == "__main__":
    main()
