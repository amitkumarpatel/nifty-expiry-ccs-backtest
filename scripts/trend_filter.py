#!/usr/bin/env python3
"""Uptrend filters for a variant (default R20): skip the expiry day when NIFTY is trending up, using only information known before
the 10:15 entry (NSE daily closes up to the previous day, India VIX, the index's 1-minute candles up to 10:15). Offline.
Every trade at lot 65, hold to expiry. Reports each rule / threshold at 0, 0.25 and 0.5 point slippage, by period, drawdown as % of
the margin capital, and which of the last expiries it would have skipped.  -> output/CCS_trend_filters.xlsx

  python scripts/trend_filter.py [--variant R20] [--capital 85000]"""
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

FIRST, LAST, LOT = date(2019, 2, 14), date(2026, 11, 30), 65
SLIPS = (0.0, 0.25, 0.5)


def dd(x):
    c = np.cumsum(x)
    return float((c - np.maximum.accumulate(np.maximum(c, 0))).min()) if len(x) else 0.0


def features(days):
    nd = pd.read_csv(C.NSE_DAILY_CSV).sort_values("date").reset_index(drop=True)
    cl = nd.close
    ema = {n: cl.ewm(span=n, adjust=False).mean() for n in (5, 10, 20)}
    delta = cl.diff()
    up, dn = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean(), (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rsi = 100 - 100 / (1 + up / dn)
    out = {}
    for d in days:
        i = nd.index[nd.date < d.isoformat()]
        if len(i) < 21:
            continue
        j = i[-1]                                   # previous trading day
        pc = cl[j]
        o = entry_price(C.SPOT_KEY, d, "09:15")[0]
        s = entry_price(C.SPOT_KEY, d, "10:15")[0]
        f = {f"ret_{n}d_pct": 100 * (pc / cl[j - n] - 1) for n in (1, 3, 5, 10, 20)}
        f.update({f"above_ema{n}_pct": 100 * (pc / ema[n][j] - 1) for n in (5, 10, 20)})
        f["from_20d_high_pct"] = 100 * (pc / cl[j - 19:j + 1].max() - 1)
        f["up_days_of_5"] = int((delta[j - 4:j + 1] > 0).sum())
        f["rsi14"] = rsi[j]
        f["vix_chg_5d_pct"] = 100 * (nd.vix[j] / nd.vix[j - 5] - 1) if nd.vix[j - 5] else np.nan
        f["gap_pct"] = np.nan if o is None else 100 * (o / pc - 1)
        f["move_to_1015_pct"] = np.nan if s is None else 100 * (s / pc - 1)
        f["open_to_1015_pct"] = np.nan if (o is None or s is None) else 100 * (s / o - 1)
        out[d.isoformat()] = f
    return pd.DataFrame.from_dict(out, orient="index")


def stats(t, n_months, cap):
    t = t.sort_values("expiry")
    per = lambda a, b: round(t[(t.expiry >= a) & (t.expiry < b)].net_rs.sum())  # noqa: E731
    m = t.groupby(t.expiry.str[:7]).net_rs.sum()
    return dict(trades=len(t), net_rs=round(t.net_rs.sum()), avg_month_rs=round(t.net_rs.sum() / n_months), max_dd_rs=round(dd(t.net_rs.values)),
                dd_pct_cap=round(-dd(t.net_rs.values) / cap * 100, 1), month_pct_cap=round(t.net_rs.sum() / n_months / cap * 100, 2),
                worst_month_rs=round(m.min()) if len(m) else 0, net_2019_20=per("2019", "2021"), net_2021_23=per("2021", "2024"),
                net_2024_26=per("2024", "2027"), dd_2019_20=round(dd(t[t.expiry < "2021"].sort_values("expiry").net_rs.values)),
                dd_2021_23=round(dd(t[(t.expiry >= "2021") & (t.expiry < "2024")].sort_values("expiry").net_rs.values)),
                dd_2024_26=round(dd(t[t.expiry >= "2024"].sort_values("expiry").net_rs.values)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="R20")
    ap.add_argument("--capital", type=float, default=85000)
    a = ap.parse_args()
    C.STOP_FILL = "close"
    closes = load_closes()
    days = [d for d in weekly_expiries(FIRST, LAST) if d < date.today()]
    n_months = (days[-1].year - days[0].year) * 12 + days[-1].month - days[0].month + 1
    rows = []
    for d in days:
        D = Day(d, closes.get(d), qty=LOT)
        if not D.strikes:
            continue
        for sl in SLIPS:
            r = D.run("10:15", a.variant, "settle", None, slip_pts=sl)
            if "skip" not in r:
                rows.append(dict(r, slip=sl))
    T = pd.DataFrame(rows).set_index("expiry")
    F = features(days)
    T = T.join(F, how="left").reset_index().rename(columns={"index": "expiry"})
    last5 = sorted(T.expiry.unique())[-5:]
    rules = [("none", None, None)]
    for col in ("ret_1d_pct", "ret_3d_pct", "ret_5d_pct", "ret_10d_pct", "ret_20d_pct", "above_ema5_pct", "above_ema10_pct", "above_ema20_pct",
                "from_20d_high_pct", "rsi14", "gap_pct", "move_to_1015_pct", "open_to_1015_pct", "vix_chg_5d_pct"):
        q = F[col].dropna()
        for p in (50, 60, 70, 80, 90):
            rules.append((col, ">", round(float(np.percentile(q, p)), 2)))
    for k in (3, 4, 5):
        rules.append(("up_days_of_5", ">=", k))
    out = []
    for col, op, thr in rules:
        for sl in SLIPS:
            t = T[T.slip == sl]
            if col == "none":
                keep = pd.Series(True, index=t.index)
            elif op == ">":
                keep = ~(t[col] > thr)                       # skip when the feature is above the threshold (NaN -> trade)
            else:
                keep = ~(t[col] >= thr)
            k = t[keep]
            skipped = t[~keep]
            s = stats(k, n_months, a.capital)
            s.update(rule="trade every week" if col == "none" else f"skip if {col} {op} {thr}", feature=col, slip_pts=sl,
                     skipped=int((~keep).sum()), skipped_net_rs=round(skipped.net_rs.sum()),
                     last5_skipped=", ".join(x[5:] for x in last5 if x in set(skipped.expiry)))
            out.append(s)
    R = pd.DataFrame(out)
    base = R[R.rule == "trade every week"].set_index("slip_pts")
    R["net_vs_base"] = R.apply(lambda r: r.net_rs - base.loc[r.slip_pts, "net_rs"], axis=1)
    R["dd_vs_base"] = R.apply(lambda r: r.max_dd_rs - base.loc[r.slip_pts, "max_dd_rs"], axis=1)
    R["better_all_periods"] = R.apply(lambda r: all(r[f"net_{p}"] >= base.loc[r.slip_pts, f"net_{p}"] for p in ("2019_20", "2021_23", "2024_26")), axis=1)
    cols = ["rule", "slip_pts", "trades", "skipped", "skipped_net_rs", "net_rs", "net_vs_base", "max_dd_rs", "dd_vs_base", "dd_pct_cap", "month_pct_cap",
            "worst_month_rs", "net_2019_20", "net_2021_23", "net_2024_26", "better_all_periods", "last5_skipped"]
    R = R[cols + [c for c in R.columns if c not in cols]]
    path = C.OUTPUT_DIR / "CCS_trend_filters.xlsx"
    readme = pd.DataFrame({"Read me": [
        f"Uptrend filters for {a.variant} ({C.VARIANTS[a.variant]['note']}), {days[0]} .. {days[-1]} ({len(days)} expiries, {n_months} months), every trade at lot {LOT}, "
        f"10:15 entry, hold to expiry. Features known before entry: NSE daily closes up to the previous day (returns, distance from EMAs and the 20-day high, RSI 14, "
        "up days of the last 5, India VIX 5-day change) and the index's 1-minute candles (gap at 09:15, move to 10:15). Thresholds = the 50/60/70/80/90th percentile "
        "of each feature. 'skip if X > t' = no trade that week. dd_pct_cap / month_pct_cap: % of the capital (margin) per lot.",
        f"last5_skipped: which of the last five expiries ({', '.join(last5)}) the rule would have skipped. Rules are chosen on the same data - only a rule that "
        "helps in all three periods and at neighbouring thresholds is worth a forward test."]})
    with pd.ExcelWriter(path) as w:
        readme.to_excel(w, sheet_name="Read me", index=False)
        R.to_excel(w, sheet_name="Rules", index=False)
        T.to_excel(w, sheet_name="Trades with features", index=False)
    pd.set_option("display.width", 300)
    pd.set_option("display.max_colwidth", 45)
    v = R[R.slip_pts == 0.25].sort_values("net_vs_base", ascending=False)
    print("== 0.25 pt slippage, sorted by profit vs trading every week")
    print(v.head(30).to_string(index=False))
    print("\n== every rule that is at least as good in all three periods (0.25 pt)")
    print(v[v.better_all_periods].to_string(index=False))
    print("\nlast five expiry features:")
    print(T[(T.slip == 0) & T.expiry.isin(last5)][["expiry", "net_rs", "ret_1d_pct", "ret_3d_pct", "ret_5d_pct", "ret_10d_pct", "ret_20d_pct", "above_ema10_pct",
                                                   "from_20d_high_pct", "up_days_of_5", "rsi14", "gap_pct", "move_to_1015_pct"]].round(2).to_string(index=False))
    print(f"saved {path}")


if __name__ == "__main__":
    main()
