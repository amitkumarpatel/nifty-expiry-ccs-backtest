#!/usr/bin/env python3
"""Explore variants of the expiry-day call credit spread on the downloaded data (offline). Base: 10:15 entry, hold to expiry, no
target; net-credit stops filled at the trigger minute's close (the middle of the level / close / high range).

Families: A stop (net 50-200%, short call 1.5-4x, NIFTY touching the sold strike, no stop); B strikes (sell Rs 6-20 x hedge Rs 1.5-5,
fixed hedge width 50-200); C entry time 09:30-13:30; D day filters on the two base versions (gap, morning move, VIX, weekday, monthly
expiry, credit). Every row also shows 2021-23 and 2024-26 separately.  -> output/CCS_variants.xlsx

  python scripts/explore_variants.py [--from 2021-01-01] [--to 2026-11-30]"""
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
from ccs.pricing import entry_price  # noqa: E402

SM70 = dict(label="SM70 net 70%", strikes="premium", stop_basis="net", stop_mult=0.70)
V3 = dict(label="V3 short 2x", strikes="premium", stop_basis="short", stop_mult=2.0)


def dd(x):
    c = np.cumsum(x)
    return float((c - np.maximum.accumulate(np.maximum(c, 0))).min()) if len(x) else 0.0


def summ(t):
    t = t.sort_values("expiry")
    w, l = t.net_rs[t.net_rs > 0], t.net_rs[t.net_rs <= 0]
    yr = t.groupby(t.expiry.str[:4]).net_rs.sum()
    a, b = t[t.expiry < "2024-01-01"], t[t.expiry >= "2024-01-01"]
    return pd.Series(dict(trades=len(t), net_rs=round(t.net_rs.sum()), max_dd_rs=round(dd(t.net_rs.values)), worst_rs=round(t.net_rs.min()),
                          win_pct=round(100 * len(w) / len(t), 1), avg_win=round(w.mean()) if len(w) else 0, avg_loss=round(l.mean()) if len(l) else 0,
                          pf=round(w.sum() / -l.sum(), 2) if l.sum() < 0 else None, stops=int((t.exit_reason == "STOP").sum()),
                          losing_years=int((yr < 0).sum()), net_2021_23=round(a.net_rs.sum()), dd_2021_23=round(dd(a.net_rs.values)),
                          net_2024_26=round(b.net_rs.sum()), dd_2024_26=round(dd(b.net_rs.values)),
                          avg_credit_pts=round(t.credit_pts.mean(), 2), hedge_off=int(t.pick_note.fillna("").str.contains("HEDGE_OFF").sum()),
                          avg_width=round((t.buy_strike - t.sell_strike).mean()),
                          max_loss_avg_rs=round(((t.buy_strike - t.sell_strike - t.credit_pts) * t.lot).mean()),
                          max_loss_max_rs=round(((t.buy_strike - t.sell_strike - t.credit_pts) * t.lot).max())))


def run_family(days, closes, family, specs):
    """specs: list of (row label, variant dict, entry time)."""
    rows = []
    for d in days:
        D = Day(d, closes.get(d))
        if not D.strikes:
            continue
        for lab, v, t in specs:
            r = D.run(t, dict(v, label=lab), "settle", None)
            if "skip" not in r:
                rows.append(dict(r, family=family, row=lab))
            else:
                rows.append(dict(expiry=d.isoformat(), family=family, row=lab, skip=r["skip"]))
    R = pd.DataFrame(rows)
    T = R[R.skip.isna()] if "skip" in R else R
    S = T.groupby("row", sort=False).apply(summ).reset_index()
    skipped = R[R.skip.notna()].groupby("row").size() if "skip" in R else pd.Series(dtype=int)
    S["skipped"] = S.row.map(skipped).fillna(0).astype(int)
    S.insert(0, "family", family)
    return S, T


def features(days):
    """Day features known at 10:15: gap, move to entry, VIX, weekday, monthly expiry, previous-day and 5-day moves."""
    nd = pd.read_csv(C.NSE_DAILY_CSV).set_index("date").sort_index()
    out = {}
    for d in days:
        prev = nd[nd.index < d.isoformat()]
        if len(prev) < 6:
            continue
        pc, vix = prev.close.iloc[-1], prev.vix.iloc[-1]
        o = entry_price(C.SPOT_KEY, d, "09:15")[0] or (nd.loc[d.isoformat(), "open"] if d.isoformat() in nd.index else None)
        s = entry_price(C.SPOT_KEY, d, "10:15")[0]
        nxt = [x for x in days if x > d]
        monthly = not nxt or nxt[0].month != d.month
        out[d.isoformat()] = dict(gap_pct=None if o is None else 100 * (o / pc - 1), move_to_entry_pct=None if s is None else 100 * (s / pc - 1),
                                  open_to_entry_pct=None if (o is None or s is None) else 100 * (s / o - 1), vix_prev=vix,
                                  vix_chg_pct=100 * (vix / prev.vix.iloc[-2] - 1), prev_day_pct=100 * (pc / prev.close.iloc[-2] - 1),
                                  move_5d_pct=100 * (pc / prev.close.iloc[-6] - 1), weekday=d.strftime("%a"), monthly_expiry=monthly)
    return pd.DataFrame.from_dict(out, orient="index")


def filter_table(T, F, base_label):
    t = T[T.row == base_label].set_index("expiry").join(F, how="inner")
    rows = []
    for col in ("gap_pct", "move_to_entry_pct", "open_to_entry_pct", "vix_prev", "vix_chg_pct", "prev_day_pct", "move_5d_pct", "credit_pts"):
        q = t[col].dropna()
        for lo, hi, name in ((None, q.quantile(1 / 3), "low third"), (q.quantile(1 / 3), q.quantile(2 / 3), "middle third"), (q.quantile(2 / 3), None, "high third")):
            m = t[col].notna() & ((t[col] >= lo) if lo is not None else True) & ((t[col] < hi) if hi is not None else True)
            x = t[m]
            rows.append(dict(base=base_label, feature=col, bucket=f"{name} ({'' if lo is None else f'{lo:.2f}'} .. {'' if hi is None else f'{hi:.2f}'})",
                             trades=len(x), net_rs=round(x.net_rs.sum()), avg_rs=round(x.net_rs.mean()), win_pct=round(100 * (x.net_rs > 0).mean(), 1),
                             stops=int((x.exit_reason == "STOP").sum()), worst_rs=round(x.net_rs.min())))
    for col in ("weekday", "monthly_expiry"):
        for k, x in t.groupby(col):
            rows.append(dict(base=base_label, feature=col, bucket=str(k), trades=len(x), net_rs=round(x.net_rs.sum()), avg_rs=round(x.net_rs.mean()),
                             win_pct=round(100 * (x.net_rs > 0).mean(), 1), stops=int((x.exit_reason == "STOP").sum()), worst_rs=round(x.net_rs.min())))
    return pd.DataFrame(rows), t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="first", default="2021-01-01")
    ap.add_argument("--to", dest="last", default="2026-11-30")
    a = ap.parse_args()
    C.STOP_FILL = "close"
    closes = load_closes()
    days = [d for d in weekly_expiries(date.fromisoformat(a.first), date.fromisoformat(a.last)) if d < date.today()]
    out, trades = [], {}
    # A: stop
    A = [(f"net {int(m * 100)}%", dict(SM70, stop_mult=m), "10:15") for m in (0.5, 0.6, 0.7, 0.8, 1.0, 1.5, 2.0)]
    A += [(f"short {m}x", dict(V3, stop_mult=m), "10:15") for m in (1.5, 2.0, 2.5, 3.0, 4.0)]
    A += [(f"index at sold strike {'-' if b > 0 else '+'}{abs(b)}", dict(SM70, stop_basis="index", index_buffer=b), "10:15") for b in (50, 25, 0, -25)]
    A += [("no stop (hedge caps the loss)", dict(SM70, stop_basis="none"), "10:15")]
    # B: strikes
    B = []
    for base, nm in ((SM70, "net70"), (V3, "short2x")):
        for sp in (6, 8, 10, 12, 15, 20):
            for bp in (1.5, 2, 3, 5):
                if bp < sp / 1.5:
                    B.append((f"{nm} sell {sp} / hedge {bp}", dict(base, sell_premium=sp, buy_premium=bp), "10:15"))
        for w in (50, 100, 150, 200):
            B.append((f"{nm} sell 10 / hedge +{w} pts", dict(base, width=w), "10:15"))
    # C: entry time
    Ct = ["09:30", "09:45", "10:00", "10:15", "10:30", "10:45", "11:00", "11:30", "12:00", "12:30", "13:00", "13:30"]
    Cs = [(f"net70 {t}", SM70, t) for t in Ct] + [(f"short2x {t}", V3, t) for t in Ct]
    # E: richer premiums x small hedges x the best stops (net stops at close AND high fill)
    E = []
    for sp in (12, 15, 20, 25, 30, 40):
        for bp in (1.5, 2):
            E.append((f"sell {sp} / hedge {bp} | short 1.5x", dict(V3, stop_mult=1.5, sell_premium=sp, buy_premium=bp), "10:15"))
            E.append((f"sell {sp} / hedge {bp} | short 2x", dict(V3, sell_premium=sp, buy_premium=bp), "10:15"))
            E.append((f"sell {sp} / hedge {bp} | net 70%", dict(SM70, sell_premium=sp, buy_premium=bp), "10:15"))
    for fam, specs in (("A stop", A), ("B strikes", B), ("C entry time", Cs), ("E rich premiums", E)):
        S, T = run_family(days, closes, fam, specs)
        out.append(S)
        trades[fam] = T
        print(f"{fam}: {len(specs)} versions done", flush=True)
    C.STOP_FILL = "high"
    Eh = [(lab + " [high fill]", v, t) for lab, v, t in E if v["stop_basis"] == "net"]
    S, T = run_family(days, closes, "E rich premiums", Eh)
    out.append(S)
    C.STOP_FILL = "close"
    G = pd.concat(out)
    base_T = trades["A stop"]
    if Path(C.NSE_DAILY_CSV).exists():
        F = features(days)
        D1, t1 = filter_table(base_T, F, "net 70%")
        D2, t2 = filter_table(base_T, F, "short 1.5x")
        D3, t3 = filter_table(trades["E rich premiums"], F, "sell 30 / hedge 1.5 | short 1.5x")
        D2 = pd.concat([D2, D3])
    else:
        print("data/nse_daily.csv missing - day filters skipped")
        F, D1, D2 = pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    readme = pd.DataFrame({"Read me": [
        f"Variant exploration {days[0]} .. {days[-1]} ({len(days)} weekly expiries), 1 lot, after costs, 0.5% entry slippage, hold to expiry, no target.",
        "Net-credit stops filled at the trigger minute's close (the StockMock-style 'level' fill would add roughly Rs 2k to each; 'high' would take off "
        "about Rs 7k). Short-call stops fill at the stop level or the open if it jumped past. Index stop: NIFTY's minute high reaches the sold strike "
        "(minus the buffer); both legs closed at that minute's close. 'No stop': the bought call caps the loss.",
        "hedge_off = trades where no downloaded strike was within Rs 1 (or 50%) of the target hedge premium (the download band ends two strikes below "
        "Rs 3 at 10:15 / 11:00, so very small hedges and early entries are not fully covered). Thresholds chosen on this data - check 2019-20 before using."]})
    path = C.OUTPUT_DIR / "CCS_variants.xlsx"
    with pd.ExcelWriter(path) as w:
        readme.to_excel(w, sheet_name="Read me", index=False)
        for fam in ("A stop", "B strikes", "C entry time", "E rich premiums"):
            G[G.family == fam].to_excel(w, sheet_name=fam, index=False)
        pd.concat([D1, D2]).to_excel(w, sheet_name="D filters (buckets)", index=False)
        F.to_excel(w, sheet_name="Day features")
        pd.concat(trades.values()).to_excel(w, sheet_name="Trades", index=False)
    pd.set_option("display.width", 260)
    cols = ["row", "trades", "net_rs", "max_dd_rs", "worst_rs", "win_pct", "pf", "stops", "losing_years", "net_2021_23", "net_2024_26", "dd_2024_26", "avg_credit_pts", "hedge_off", "skipped"]
    for fam in ("E rich premiums",):
        print(f"\n== {fam}")
        print(G[G.family == fam][cols + ["avg_width", "max_loss_avg_rs", "max_loss_max_rs"]].to_string(index=False))
    print("\n== D filters"); print(pd.concat([D1, D2]).to_string(index=False))
    print(f"saved {path}")


if __name__ == "__main__":
    main()
