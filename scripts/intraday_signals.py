#!/usr/bin/env python3
"""Intraday checks on expiry day for a variant (default R20), offline, every trade at lot 65, hold to expiry:

1. first-hour filters (known at 10:15): position of NIFTY in its 09:15-10:14 range, width of that range, 10:00 -> 10:15 move, NIFTY above
   the previous day's high / below its low, gap-up still holding, sold-strike distance in first-hour ranges and in ATM straddles;
2. wait-for-confirmation entry: keep the 10:15 strikes but sell only once the sold call trades w% below its 10:15 price before a
   deadline (11:30 / 12:30) - no dip, no trade;
3. breakout exit: close both legs at the minute's close when NIFTY closes above the first-hour high (+ buffer) after entry.
  -> output/CCS_intraday_signals.xlsx      python scripts/intraday_signals.py [--variant R20] [--slip 0.25]"""
import argparse
import sys
from datetime import date, datetime, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from ccs import config as C  # noqa: E402
from ccs.calendar import contract_key, weekly_expiries  # noqa: E402
from ccs.engine import Day, costs, nearest_strike  # noqa: E402
from ccs.nse_close import load_closes  # noqa: E402
from ccs.pricing import candles, entry_price  # noqa: E402

FIRST, LAST, LOT, CAP = date(2019, 2, 14), date(2026, 11, 30), 65, 85000


def dd(x):
    c = np.cumsum(x)
    return float((c - np.maximum.accumulate(np.maximum(c, 0))).min()) if len(x) else 0.0


def stats(t, n_months):
    t = t.sort_values("expiry")
    per = lambda a, b: round(t[(t.expiry >= a) & (t.expiry < b)].net_rs.sum())  # noqa: E731
    return dict(trades=len(t), net_rs=round(t.net_rs.sum()), max_dd_rs=round(dd(t.net_rs.values)), dd_pct_cap=round(-dd(t.net_rs.values) / CAP * 100, 1),
                month_pct_cap=round(t.net_rs.sum() / n_months / CAP * 100, 2), win_pct=round(100 * (t.net_rs > 0).mean(), 1) if len(t) else 0,
                net_2019_20=per("2019", "2021"), net_2021_23=per("2021", "2024"), net_2024_26=per("2024", "2027"))


def simulate(D, L, slip, start=0, sell_px=None, exit_rule=None):
    """Hold-to-expiry trade on the setup L entered at array index `start` (sold leg at sell_px if given, else the open; hedge at the
    open of that minute), short-call stop at stop_mult x the filled sold price; optional exit_rule(i) -> True closes at minute i's close."""
    S, B, idx = L["S"], L["B"], L["idx"]
    sm = C.VARIANTS[D.vname]["stop_mult"]
    s0 = sell_px if sell_px is not None else S["o"][start]
    b0 = B["o"][start] if start else L["b0"]
    if start == 0:
        s0 = L["s0"] if sell_px is None else sell_px
    es, eb = s0 * (1 - C.SLIPPAGE_PCT / 100) - slip, b0 * (1 + C.SLIPPAGE_PCT / 100) + slip
    credit = es - eb
    if credit <= 0:
        return None
    last = len(idx) - 1
    for i in range(start + 1, last + 1):
        if S["h"][i] >= sm * es:
            xs, xl, why = max(sm * es, S["o"][i]), B["c"][i], "STOP"
            break
        if exit_rule is not None and exit_rule(i):
            xs, xl, why = S["c"][i], B["c"][i], "RULE"
            break
    else:
        xs, xl, why = max(0.0, D.close - L["ks"]), max(0.0, D.close - L["kb"]), "SETTLE"
    if why == "SETTLE":
        pts = credit - (xs - xl)
        fills = [("SELL", es), ("BUY", eb)]
        cost = costs(D.day, fills, D.qty, xl)
    else:
        xs_f, xl_f = xs + slip, max(0.0, xl - slip)
        pts = credit - (xs_f - xl_f)
        fills = [("SELL", es), ("BUY", eb), ("BUY", xs_f), ("SELL", xl_f)]
        cost = costs(D.day, fills, D.qty)
    return dict(expiry=D.day.isoformat(), net_rs=pts * D.qty - cost, exit_reason=why, credit_pts=credit, entry_min=str(idx[start])[11:16])


def first_hour(d, nd):
    I = candles(C.SPOT_KEY, d)
    if I is None or not len(I):
        return None
    fh = I.between_time("09:15", "10:14")
    if not len(fh):
        return None
    s = entry_price(C.SPOT_KEY, d, "10:15")[0]
    p1000 = entry_price(C.SPOT_KEY, d, "10:00")[0]
    prev = nd[nd.date < d.isoformat()].iloc[-1]
    hi, lo, op = fh.high.max(), fh.low.min(), fh.open.iloc[0]
    return dict(fh_high=hi, fh_low=lo, spot_1015=s, pos_in_range=(s - lo) / (hi - lo) if hi > lo else 0.5, range_pct=100 * (hi - lo) / op,
                move_1000_1015_pct=100 * (s / p1000 - 1) if p1000 else np.nan, above_pdh=float(s > prev.high), below_pdl=float(s < prev.low),
                gap_up_holding=float(op > prev.close * 1.003 and s >= op), gap_pct=100 * (op / prev.close - 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="R20")
    ap.add_argument("--slip", type=float, default=0.25)
    a = ap.parse_args()
    closes = load_closes()
    nd = pd.read_csv(C.NSE_DAILY_CSV).sort_values("date")
    days = [d for d in weekly_expiries(FIRST, LAST) if d < date.today()]
    n_months = (days[-1].year - days[0].year) * 12 + days[-1].month - days[0].month + 1
    v = C.VARIANTS[a.variant]
    base, feats, waits, brk = [], {}, [], []
    for d in days:
        D = Day(d, closes.get(d), qty=LOT)
        D.vname = a.variant
        if not D.strikes or D.close is None:
            continue
        L = D.setup("10:15", v)
        if not isinstance(L, dict):
            continue
        r = simulate(D, L, a.slip)
        if r is None:
            continue
        base.append(r)
        f = first_hour(d, nd)
        if f:
            a_k = nearest_strike(f["spot_1015"])
            ce, pe = (entry_price(contract_key(d, a_k, o), d, "10:15")[0] for o in ("CE", "PE"))
            f["dist_in_ranges"] = (L["ks"] - f["spot_1015"]) / max(f["fh_high"] - f["fh_low"], 1)
            f["dist_in_straddles"] = (L["ks"] - f["spot_1015"]) / (ce + pe) if ce and pe else np.nan
            feats[d.isoformat()] = f
        # 2. wait for confirmation
        idx = L["idx"]
        for w in (0.05, 0.10, 0.15, 0.20, 0.30):
            for dl in ("11:30", "12:30"):
                stop_i = int(np.where(idx.time == datetime.strptime(dl, "%H:%M").time())[0][0])
                tgt = L["s0"] * (1 - w)
                hit = next((i for i in range(1, stop_i + 1) if L["S"]["l"][i] <= tgt), None)
                if hit is None:
                    waits.append(dict(rule=f"wait: sold call -{int(w * 100)}% by {dl}", expiry=d.isoformat(), traded=False))
                    continue
                rr = simulate(D, L, a.slip, start=hit, sell_px=min(tgt, L["S"]["o"][hit]))
                waits.append(dict(rr or {}, rule=f"wait: sold call -{int(w * 100)}% by {dl}", expiry=d.isoformat(), traded=rr is not None))
        # 3. breakout exit
        if f and L.get("I") is not None:
            for b in (0.0, 0.1, 0.2, 0.3, 0.5):
                lvl = f["fh_high"] * (1 + b / 100)
                rr = simulate(D, L, a.slip, exit_rule=lambda i, lvl=lvl: L["I"]["c"][i] > lvl)
                if rr:
                    brk.append(dict(rr, rule=f"breakout exit: NIFTY closes > first-hour high +{b}%"))
    B = pd.DataFrame(base)
    F = pd.DataFrame.from_dict(feats, orient="index")
    T = B.set_index("expiry").join(F, how="left").reset_index().rename(columns={"index": "expiry"})
    out = [dict(stats(B, n_months), rule="trade every week (base)", skipped=0, skipped_net_rs=0)]
    for col in ("pos_in_range", "range_pct", "move_1000_1015_pct", "gap_pct", "dist_in_ranges", "dist_in_straddles"):
        q = F[col].dropna()
        for side, ps in ((">", (60, 70, 80, 90)), ("<", (10, 20, 30, 40))):
            for p in ps:
                thr = round(float(np.percentile(q, p)), 3)
                m = (T[col] > thr) if side == ">" else (T[col] < thr)
                out.append(dict(stats(T[~m], n_months), rule=f"skip if {col} {side} {thr} (p{p})", skipped=int(m.sum()), skipped_net_rs=round(T[m].net_rs.sum())))
    for col in ("above_pdh", "below_pdl", "gap_up_holding"):
        m = T[col] == 1
        out.append(dict(stats(T[~m], n_months), rule=f"skip if {col}", skipped=int(m.sum()), skipped_net_rs=round(T[m].net_rs.sum())))
    W = pd.DataFrame(waits)
    for rule, g in W.groupby("rule", sort=False):
        t = g[g.traded]
        out.append(dict(stats(t, n_months), rule=rule, skipped=int((~g.traded).sum()), skipped_net_rs=None))
    K = pd.DataFrame(brk)
    for rule, g in K.groupby("rule", sort=False):
        out.append(dict(stats(g, n_months), rule=rule, skipped=0, skipped_net_rs=None, rule_exits=int((g.exit_reason == "RULE").sum())))
    R = pd.DataFrame(out)
    b0 = R.iloc[0]
    R["net_vs_base"] = R.net_rs - b0.net_rs
    R["dd_vs_base"] = R.max_dd_rs - b0.max_dd_rs
    R["better_all_periods"] = (R.net_2019_20 >= b0.net_2019_20) & (R.net_2021_23 >= b0.net_2021_23) & (R.net_2024_26 >= b0.net_2024_26)
    cols = ["rule", "trades", "skipped", "skipped_net_rs", "net_rs", "net_vs_base", "max_dd_rs", "dd_vs_base", "dd_pct_cap", "month_pct_cap", "win_pct",
            "net_2019_20", "net_2021_23", "net_2024_26", "better_all_periods"]
    R = R[cols + [c for c in R.columns if c not in cols]]
    path = C.OUTPUT_DIR / "CCS_intraday_signals.xlsx"
    with pd.ExcelWriter(path) as w:
        pd.DataFrame({"Read me": [f"Intraday checks for {a.variant}, {days[0]} .. {days[-1]}, lot {LOT}, hold to expiry, {a.slip} pt slippage per fill, capital "
                                  f"₹{CAP:,} (margin) per lot. See the script docstring for the rules. Chosen on the same data - only rules better in all three "
                                  "periods and at neighbouring settings deserve a forward test."]}).to_excel(w, sheet_name="Read me", index=False)
        R.to_excel(w, sheet_name="Rules", index=False)
        T.to_excel(w, sheet_name="Trades with features", index=False)
    pd.set_option("display.width", 300)
    pd.set_option("display.max_colwidth", 60)
    print(R.to_string(index=False))
    print(f"saved {path}")


if __name__ == "__main__":
    main()
