#!/usr/bin/env python3
"""Compare alternative sold / bought premiums with similar credit against R18 / R18C. Offline, lot 65, 10:15 entry, hold to expiry;
short-call 1.5x stop and net-credit stops (filled at the trigger minute's close); 2022-26 and the full period; 0 / 0.25 / 0.5 pt slippage.
  -> output/CCS_alt_spreads.xlsx       python scripts/alt_spreads.py"""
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


def dd(x):
    c = np.cumsum(x)
    return float((c - np.maximum.accumulate(np.maximum(c, 0))).min()) if len(x) else 0.0


def main():
    C.STOP_FILL = "close"
    closes = load_closes()
    days = [d for d in weekly_expiries(date(2019, 2, 14), date(2026, 11, 30)) if d < date.today()]
    V = {"R18 (sell 18 / buy 1.5, short 1.5x)": C.VARIANTS["R18"], "R18C (R18 + 300-pt hedge cap)": C.VARIANTS["R18C"]}
    for sp, bp in ((20, 4), (25, 9), (25, 10)):
        V[f"sell {sp} / buy {bp}, short 1.5x"] = dict(strikes="premium", sell_premium=sp, buy_premium=bp, stop_basis="short", stop_mult=1.5)
        V[f"sell {sp} / buy {bp}, short 2x"] = dict(strikes="premium", sell_premium=sp, buy_premium=bp, stop_basis="short", stop_mult=2.0)
        V[f"sell {sp} / buy {bp}, net 70%"] = dict(strikes="premium", sell_premium=sp, buy_premium=bp, stop_basis="net", stop_mult=0.7)
        V[f"sell {sp} / buy {bp}, net 100%"] = dict(strikes="premium", sell_premium=sp, buy_premium=bp, stop_basis="net", stop_mult=1.0)
    rows = []
    for d in days:
        D = Day(d, closes.get(d), qty=LOT)
        if not D.strikes:
            continue
        for lab, v in V.items():
            for sl in (0.0, 0.25, 0.5):
                r = D.run("10:15", dict(v, label=lab), "settle", None, slip_pts=sl)
                if "skip" not in r:
                    rows.append(dict(expiry=r["expiry"], variant=lab, slip=sl, net_rs=r["net_rs"], exit_reason=r["exit_reason"], exit_time=r["exit_time"],
                                     credit_pts=r["credit_pts"], sold_px=r["sell_entry"], bought_px=r["buy_entry"], width=r["buy_strike"] - r["sell_strike"],
                                     hedge_off="HEDGE_OFF" in (r.get("pick_note") or "")))
    T = pd.DataFrame(rows)
    out = []
    for per, frm in (("2022 - Nov 2026", "2022"), ("2019 - Nov 2026", "2019")):
        for (lab, sl), t in T[T.expiry >= frm].groupby(["variant", "slip"], sort=False):
            t = t.sort_values("expiry")
            nm = len(t.expiry.str[:7].unique())
            yr = t.groupby(t.expiry.str[:4]).net_rs.sum()
            ml = (t.width - t.credit_pts) * LOT
            w, l = t.net_rs[t.net_rs > 0], t.net_rs[t.net_rs <= 0]
            out.append(dict(period=per, variant=lab, slip=sl, trades=len(t), net_rs=round(t.net_rs.sum()), month_pct_cap=round(t.net_rs.sum() / nm / CAP * 100, 2),
                            max_dd_rs=round(dd(t.net_rs.values)), dd_pct_cap=round(-dd(t.net_rs.values) / CAP * 100, 1), worst_trade_rs=round(t.net_rs.min()),
                            worst_month_rs=round(t.groupby(t.expiry.str[:7]).net_rs.sum().min()), win_pct=round(100 * len(w) / len(t), 1),
                            avg_win_rs=round(w.mean()), avg_loss_rs=round(l.mean()), stops=int((t.exit_reason == "STOP").sum()),
                            stops_before_1115=int(((t.exit_reason == "STOP") & (t.exit_time < "11:15")).sum()), years_positive=int((yr > 0).sum()),
                            avg_sold_px=round(t.sold_px.mean(), 2), avg_bought_px=round(t.bought_px.mean(), 2), avg_credit_pts=round(t.credit_pts.mean(), 2),
                            avg_width=round(t.width.mean()), max_loss_avg_rs=round(ml.mean()), max_loss_max_rs=round(ml.max()), hedge_off=int(t.hedge_off.sum()),
                            **{f"net_{y}": round(yr.get(y, 0)) for y in sorted(t.expiry.str[:4].unique())}))
    R = pd.DataFrame(out)
    path = C.OUTPUT_DIR / "CCS_alt_spreads.xlsx"
    with pd.ExcelWriter(path) as w:
        pd.DataFrame({"Read me": [f"Alternative sold / bought premiums vs R18 and R18C, lot {LOT}, 10:15 entry, hold to expiry, costs, capital ₹{CAP:,}. 'short 1.5x' = buy back both "
                                  "legs when the sold call reaches 1.5x its fill; 'net 70% / 100%' = when the spread has lost 70% / 100% of the credit (filled at that minute's close). "
                                  "max_loss = (width - credit) x lot (no stop)."]}).to_excel(w, sheet_name="Read me", index=False)
        R.to_excel(w, sheet_name="Summary", index=False)
        T.to_excel(w, sheet_name="Trades", index=False)
    pd.set_option("display.width", 330)
    pd.set_option("display.max_colwidth", 40)
    for per in ("2022 - Nov 2026", "2019 - Nov 2026"):
        x = R[(R.period == per) & (R.slip == 0.25)].drop(columns=["period", "slip"]).dropna(axis=1, how="all")
        print(f"== {per}, 0.25 pt")
        print(x.to_string(index=False))
    print(R.pivot_table(index=["period", "variant"], columns="slip", values="net_rs", aggfunc="first", sort=False).to_string())
    print(f"saved {path}")


if __name__ == "__main__":
    main()
