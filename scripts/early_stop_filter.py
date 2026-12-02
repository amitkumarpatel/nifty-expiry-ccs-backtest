#!/usr/bin/env python3
"""Search for a skip filter against first-hour stops of a variant (default R20) on a FIT period (default 2023 - Nov 2026), then apply every
rule unchanged to the TEST period (2019 - 2022) the search never saw. Signals known at 10:15 (NIFTY, previous days, VIX, the trade itself,
option prices 09:20 / 10:00 -> 10:15). Offline, lot 65, hold to expiry, 0.25 pt slippage.
  -> output/CCS_early_stop_filter.xlsx     python scripts/early_stop_filter.py [--variant R20] [--fit-from 2023-01-01]"""
import argparse
import importlib.util
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from ccs import config as C  # noqa: E402
from ccs.calendar import contract_key, weekly_expiries  # noqa: E402
from ccs.engine import Day, nearest_strike  # noqa: E402
from ccs.nse_close import load_closes  # noqa: E402
from ccs.pricing import candles, entry_price  # noqa: E402


def _load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{name}.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


es = _load("early_stops")
tf = _load("trend_filter")
FIRST, LAST, LOT = date(2019, 2, 14), date(2026, 11, 30), 65


def dd(x):
    c = np.cumsum(x)
    return float((c - np.maximum.accumulate(np.maximum(c, 0))).min()) if len(x) else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="R20")
    ap.add_argument("--slip", type=float, default=0.25)
    ap.add_argument("--fit-from", default="2023-01-01")
    a = ap.parse_args()
    C.STOP_FILL = "close"
    closes = load_closes()
    nd = pd.read_csv(C.NSE_DAILY_CSV).sort_values("date")
    days = [d for d in weekly_expiries(FIRST, LAST) if d < date.today()]
    v = C.VARIANTS[a.variant]
    rows = []
    for d in days:
        D = Day(d, closes.get(d), qty=LOT)
        D.vname = a.variant
        if not D.strikes or D.close is None:
            continue
        L = D.setup("10:15", v)
        if not isinstance(L, dict):
            continue
        r = es.sim(D, L, a.slip)
        if r is None:
            continue
        spot = L["spot"]
        I = candles(C.SPOT_KEY, d)
        f = {}
        if spot is not None and I is not None and len(I):
            fh = I.between_time("09:15", "10:14")
            o915 = fh.open.iloc[0]
            hi, lo = fh.high.max(), fh.low.min()
            s1000 = entry_price(C.SPOT_KEY, d, "10:00")[0]
            prev = nd[nd.date < d.isoformat()].iloc[-1]
            f.update(open_to_1015_pct=100 * (spot / o915 - 1), close_to_1015_pct=100 * (spot / prev.close - 1), gap_pct=100 * (o915 / prev.close - 1),
                     move_1000_1015_pct=100 * (spot / s1000 - 1) if s1000 else np.nan, pos_in_range=(spot - lo) / (hi - lo) if hi > lo else 0.5,
                     range_pct=100 * (hi - lo) / o915, dist_pts=L["ks"] - spot, dist_pct=100 * (L["ks"] - spot) / spot)
            a_k = nearest_strike(spot)
            st = [entry_price(contract_key(d, a_k, o), d, "10:15")[0] for o in ("CE", "PE")]
            st920 = [entry_price(contract_key(d, nearest_strike(o915), o), d, "09:20")[0] for o in ("CE", "PE")]
            if all(st) and all(st920):
                f["straddle_chg_pct"] = 100 * (sum(st) / sum(st920) - 1)
                f["dist_in_straddles"] = (L["ks"] - spot) / sum(st)
        kk = contract_key(d, L["ks"], "CE")
        p920, p1000 = entry_price(kk, d, "09:20")[0], entry_price(kk, d, "10:00")[0]
        f["sold_call_chg_920_pct"] = 100 * (L["s0"] / p920 - 1) if p920 else np.nan
        f["sold_call_chg_1000_pct"] = 100 * (L["s0"] / p1000 - 1) if p1000 else np.nan
        f["credit_pts"] = r["credit_pts"]
        f["weekday_tue"] = float(d.weekday() == 1)
        nxt = [x for x in days if x > d]
        f["monthly_expiry"] = float(not nxt or nxt[0].month != d.month)
        rows.append(dict(r, **f))
    T = pd.DataFrame(rows).set_index("expiry")
    F2 = tf.features([date.fromisoformat(x) for x in T.index])
    T = T.join(F2[[c for c in F2.columns if c not in T.columns]], how="left").reset_index().rename(columns={"index": "expiry"})
    T["early_stop"] = (T.exit_reason == "STOP") & (T.exit_time < "11:15")
    fit, test = T[T.expiry >= a.fit_from], T[T.expiry < a.fit_from]
    feats = [c for c in T.columns if c not in ("expiry", "net_rs", "exit_reason", "exit_time", "entry_time", "sold_strike", "early_stop") and T[c].dtype != object]
    # signal strength on the fit period
    P = []
    for c in feats:
        x = fit[[c, "early_stop", "net_rs"]].dropna()
        if x[c].nunique() < 2:
            continue
        P.append(dict(signal=c, early_stop_mean=round(x[x.early_stop][c].mean(), 3), others_mean=round(x[~x.early_stop][c].mean(), 3),
                      corr_with_pnl_fit=round(x[c].corr(x.net_rs), 3), corr_with_pnl_test=round(test[[c, "net_rs"]].dropna().corr().iloc[0, 1], 3)))
    P = pd.DataFrame(P).sort_values("corr_with_pnl_fit", key=abs, ascending=False)
    # univariate skip rules: thresholds at fit-period percentiles, both directions
    out = []

    def evaluate(mask_fit, mask_test, lab):
        k, kt = fit[~mask_fit], test[~mask_test]
        return dict(rule=lab, fit_skipped=int(mask_fit.sum()), fit_early_stops_skipped=int((mask_fit & fit.early_stop).sum()),
                    fit_net_rs=round(k.net_rs.sum()), fit_gain_rs=round(k.net_rs.sum() - fit.net_rs.sum()), fit_dd_rs=round(dd(k.sort_values("expiry").net_rs.values)),
                    test_skipped=int(mask_test.sum()), test_net_rs=round(kt.net_rs.sum()), test_gain_rs=round(kt.net_rs.sum() - test.net_rs.sum()),
                    test_dd_rs=round(dd(kt.sort_values("expiry").net_rs.values)))
    out.append(evaluate(pd.Series(False, index=fit.index), pd.Series(False, index=test.index), "trade every week"))
    for c in feats:
        q = fit[c].dropna()
        if q.nunique() < 3:
            if q.nunique() == 2:
                for val in sorted(q.unique()):
                    out.append(evaluate(fit[c] == val, test[c] == val, f"skip if {c} == {val:g}"))
            continue
        for p in (10, 20, 25, 33, 67, 75, 80, 90):
            thr = float(np.percentile(q, p))
            if p > 50:
                out.append(evaluate(fit[c] > thr, test[c] > thr, f"skip if {c} > {thr:.3f} (fit p{p})"))
            else:
                out.append(evaluate(fit[c] < thr, test[c] < thr, f"skip if {c} < {thr:.3f} (fit p{p})"))
    U = pd.DataFrame(out).sort_values("fit_gain_rs", ascending=False)
    # best pairs: top 12 univariate rules (by fit gain) combined with OR
    top = U[U.rule != "trade every week"].head(12).rule.tolist()

    def mask(df, rule):
        body = rule.replace("skip if ", "").split(" (fit")[0]
        if " == " in body:
            c, val = body.split(" == ")
            return df[c] == float(val)
        op = " > " if " > " in body else " < "
        c, thr = body.split(op)
        return (df[c] > float(thr)) if op == " > " else (df[c] < float(thr))
    pairs = []
    for i, r1 in enumerate(top):
        for r2 in top[i + 1:]:
            if r1.split(" ")[2] == r2.split(" ")[2]:
                continue
            pairs.append(evaluate(mask(fit, r1) | mask(fit, r2), mask(test, r1) | mask(test, r2), f"{r1}  OR  {r2}"))
    Pr = pd.DataFrame(pairs).sort_values("fit_gain_rs", ascending=False)
    path = C.OUTPUT_DIR / "CCS_early_stop_filter.xlsx"
    with pd.ExcelWriter(path) as w:
        pd.DataFrame({"Read me": [f"Skip-filter search for {a.variant} against stops before 11:15. FIT = {a.fit_from} .. {T.expiry.max()} ({len(fit)} trades, "
                                  f"{int(fit.early_stop.sum())} early stops); TEST = {T.expiry.min()} .. {a.fit_from} ({len(test)} trades, {int(test.early_stop.sum())} early "
                                  f"stops) - thresholds come from the fit period only. Lot {LOT}, hold to expiry, {a.slip} pt slippage. A rule is only interesting if it "
                                  "also gains (or at least does not lose) in the test period."]}).to_excel(w, sheet_name="Read me", index=False)
        P.to_excel(w, sheet_name="Signals (fit)", index=False)
        U.to_excel(w, sheet_name="Single rules", index=False)
        Pr.to_excel(w, sheet_name="Two-rule OR", index=False)
        T.to_excel(w, sheet_name="Trades with signals", index=False)
    pd.set_option("display.width", 300)
    pd.set_option("display.max_colwidth", 90)
    print(f"fit {len(fit)} trades, net ₹{fit.net_rs.sum():,.0f}, early stops {int(fit.early_stop.sum())} (₹{fit[fit.early_stop].net_rs.sum():,.0f}); "
          f"test {len(test)} trades, net ₹{test.net_rs.sum():,.0f}, early stops {int(test.early_stop.sum())}")
    print(P.head(15).to_string(index=False))
    print(U.head(20).to_string(index=False))
    print("rules that gain in BOTH periods (top 15 by fit gain):")
    print(U[(U.fit_gain_rs > 0) & (U.test_gain_rs > 0)].head(15).to_string(index=False))
    print(Pr.head(10).to_string(index=False))
    print(f"saved {path}")


if __name__ == "__main__":
    main()
