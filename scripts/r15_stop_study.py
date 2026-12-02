#!/usr/bin/env python3
"""Sell ~Rs 15 / buy ~Rs 1.5 with a wide stop (2x / 2.5x), recent expiries only (default 2022 onward): what separates the stopped trades,
entry skip rules (by year and a split inside the window), and smarter stops (confirmed by NIFTY's move, time-varying, on 1-minute closes,
losing-trade time exit). Offline, lot 65, 10:15 entry, hold to expiry, 0.25 pt slippage. Benchmark: R18.
  -> output/CCS_R15_stop_study.xlsx       python scripts/r15_stop_study.py [--from 2022-01-01] [--split 2025-01-01]"""
import argparse
import sys
from datetime import date, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from ccs import config as C  # noqa: E402
from ccs.calendar import contract_key, weekly_expiries  # noqa: E402
from ccs.engine import Day, costs  # noqa: E402
from ccs.nse_close import load_closes  # noqa: E402
from ccs.pricing import entry_price  # noqa: E402

LOT, CAP, SLIP = 65, 85000, 0.25
DAY_FEATS = ["open_to_1015_pct", "close_to_1015_pct", "gap_pct", "move_1000_1015_pct", "pos_in_range", "range_pct", "straddle_chg_pct", "ret_1d_pct", "ret_3d_pct",
             "ret_5d_pct", "ret_10d_pct", "ret_20d_pct", "above_ema10_pct", "from_20d_high_pct", "up_days_of_5", "rsi14", "vix_chg_5d_pct", "monthly_expiry", "weekday_tue"]


def dd(x):
    c = np.cumsum(x)
    return float((c - np.maximum.accumulate(np.maximum(c, 0))).min()) if len(x) else 0.0


def pos(idx, hhmm):
    w = np.where(idx.time == time(*map(int, hhmm.split(":"))))[0]
    return int(w[0]) if len(w) else None


def sim(D, L, rule):
    """rule = dict(kind=..., ...). Returns dict(net_rs, exit_reason, exit_time)."""
    S, B, idx, I = L["S"], L["B"], L["idx"], L.get("I")
    es, eb = L["s0"] * (1 - C.SLIPPAGE_PCT / 100) - SLIP, L["b0"] * (1 + C.SLIPPAGE_PCT / 100) + SLIP
    credit = es - eb
    if credit <= 0:
        return None
    spot, last = L["spot"], len(idx) - 1
    k = rule["kind"]
    tpos = {h: pos(idx, h) for h in ("11:15", "12:00", "13:00", "14:00", "15:00")}
    xs = xl = None
    why = "SETTLE"
    for i in range(1, last + 1):
        if k == "plain":
            m = rule["m"]
            if S["h"][i] >= m * es:
                xs, xl, why = max(m * es, S["o"][i]), B["c"][i], "STOP"
        elif k == "close":
            if S["c"][i] >= rule["m"] * es:
                xs, xl, why = S["c"][i], B["c"][i], "STOP"
        elif k == "confirmed":                       # 1.5x only with NIFTY up x% from 10:15; hard stop at the wide multiple
            up = I is not None and spot and I["c"][i] >= spot * (1 + rule["x"] / 100)
            if S["h"][i] >= rule["hard"] * es:
                xs, xl, why = max(rule["hard"] * es, S["o"][i]), B["c"][i], "STOP"
            elif up and S["c"][i] >= rule["soft"] * es:
                xs, xl, why = S["c"][i], B["c"][i], "STOP_CONF"
        elif k == "timevar":                         # multiple m1 before time t, m2 from t
            m = rule["m1"] if i < tpos[rule["t"]] else rule["m2"]
            if S["h"][i] >= m * es:
                xs, xl, why = max(m * es, S["o"][i]), B["c"][i], "STOP"
        elif k == "loss_exit":                       # plain wide stop + close at time t if losing
            m = rule["m"]
            if S["h"][i] >= m * es:
                xs, xl, why = max(m * es, S["o"][i]), B["c"][i], "STOP"
            elif i == tpos[rule["t"]] and (S["c"][i] - B["c"][i]) > credit:
                xs, xl, why = S["c"][i], B["c"][i], "LOSS_EXIT"
        if why != "SETTLE":
            break
    if why == "SETTLE":
        xs, xl = max(0.0, D.close - L["ks"]), max(0.0, D.close - L["kb"])
        pts = credit - (xs - xl)
        cost = costs(D.day, [("SELL", es), ("BUY", eb)], D.qty, xl)
        xt = idx[last]
    else:
        xs_f, xl_f = xs + SLIP, max(0.0, xl - SLIP)
        pts = credit - (xs_f - xl_f)
        cost = costs(D.day, [("SELL", es), ("BUY", eb), ("BUY", xs_f), ("SELL", xl_f)], D.qty)
        xt = idx[i]
    return dict(net_rs=pts * D.qty - cost, exit_reason=why, exit_time=str(xt)[11:16])


def ev(t, years, n_months, m=None):
    k = t if m is None else t[~m]
    k = k.sort_values("expiry")
    yr = k.groupby(k.expiry.str[:4]).net_rs.sum()
    r = dict(trades=len(k), net_rs=round(k.net_rs.sum()), max_dd_rs=round(dd(k.net_rs.values)), dd_pct_cap=round(-dd(k.net_rs.values) / CAP * 100, 1),
             month_pct_cap=round(k.net_rs.sum() / n_months / CAP * 100, 2), worst_month_rs=round(k.groupby(k.expiry.str[:7]).net_rs.sum().min()),
             stops=int(k.exit_reason.str.startswith("STOP").sum()), years_positive=int((yr > 0).sum()))
    for y in years:
        r[f"net_{y}"] = round(yr.get(y, 0))
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="first", default="2022-01-01")
    ap.add_argument("--split", default="2025-01-01")
    a = ap.parse_args()
    C.STOP_FILL = "close"
    closes = load_closes()
    days = [d for d in weekly_expiries(date.fromisoformat(a.first), date(2026, 11, 30)) if d < date.today()]
    n_months = (days[-1].year - days[0].year) * 12 + days[-1].month - days[0].month + 1
    years = sorted({d.strftime("%Y") for d in days})
    src = C.OUTPUT_DIR / "CCS_early_stop_filter.xlsx"
    F = pd.read_excel(src, "Trades with signals").set_index("expiry")[DAY_FEATS] if src.exists() else pd.DataFrame()
    v15 = dict(strikes="premium", sell_premium=15.0, buy_premium=1.5, stop_basis="short", stop_mult=2.0)
    rules = {"R15 stop 2x": dict(kind="plain", m=2.0), "R15 stop 2.5x": dict(kind="plain", m=2.5), "R15 stop 1.5x": dict(kind="plain", m=1.5)}
    for hard in (2.0, 2.5):
        for x in (0.1, 0.2, 0.3):
            rules[f"confirmed: 1.5x if NIFTY +{x}% from 10:15, else {hard}x"] = dict(kind="confirmed", soft=1.5, hard=hard, x=x)
        for t in ("11:15", "12:00", "13:00"):
            rules[f"{hard}x until {t}, then 1.5x"] = dict(kind="timevar", m1=hard, m2=1.5, t=t)
            rules[f"1.5x until {t}, then {hard}x"] = dict(kind="timevar", m1=1.5, m2=hard, t=t)
        for t in ("14:00", "15:00"):
            rules[f"{hard}x + close at {t} if losing"] = dict(kind="loss_exit", m=hard, t=t)
    for m in (1.5, 2.0, 2.5):
        rules[f"stop on 1-min CLOSE >= {m}x"] = dict(kind="close", m=m)
    rows, feats = [], {}
    bench = []
    for d in days:
        D = Day(d, closes.get(d), qty=LOT)
        if not D.strikes or D.close is None:
            continue
        rb = D.run("10:15", "R18", "settle", None, slip_pts=SLIP)
        if "skip" not in rb:
            bench.append(dict(expiry=d.isoformat(), net_rs=rb["net_rs"], exit_reason=rb["exit_reason"]))
        L = D.setup("10:15", v15)
        if not isinstance(L, dict):
            continue
        spot = L["spot"]
        kk = contract_key(d, L["ks"], "CE")
        p920 = entry_price(kk, d, "09:20")[0]
        feats[d.isoformat()] = dict(r15_dist_pts=(L["ks"] - spot) if spot else np.nan, r15_dist_pct=100 * (L["ks"] - spot) / spot if spot else np.nan,
                                    r15_credit=L["s0"] - L["b0"], r15_call_chg_920_pct=100 * (L["s0"] / p920 - 1) if p920 else np.nan)
        for lab, rl in rules.items():
            r = sim(D, L, rl)
            if r:
                rows.append(dict(r, expiry=d.isoformat(), rule=lab))
    T = pd.DataFrame(rows)
    Bm = pd.DataFrame(bench)
    bench_s = ev(Bm, years, n_months)
    # B smarter stops
    out = [dict(rule="BENCHMARK R18 (18 / 1.5 / 1.5x)", **bench_s)]
    for lab in rules:
        t = T[T.rule == lab]
        s = ev(t, years, n_months)
        a1, a2 = t[t.expiry < a.split], t[t.expiry >= a.split]
        s.update(net_fit_half=round(a1.net_rs.sum()), net_test_half=round(a2.net_rs.sum()))
        out.append(dict(rule=lab, **s))
    R = pd.DataFrame(out)
    R["vs_R18_net"] = R.net_rs - bench_s["net_rs"]
    R["vs_R18_dd"] = R.max_dd_rs - bench_s["max_dd_rs"]
    R["beats_R18_both"] = (R.net_rs >= bench_s["net_rs"]) & (R.max_dd_rs >= bench_s["max_dd_rs"])
    # A stopped trades of the plain wide stops: features and skip rules
    Fx = F.join(pd.DataFrame.from_dict(feats, orient="index"), how="outer")
    fcols = list(Fx.columns)
    prof, skip_rows = [], []
    for lab in ("R15 stop 2x", "R15 stop 2.5x"):
        t = T[T.rule == lab].join(Fx, on="expiry", how="left").sort_values("expiry")
        st = t.exit_reason == "STOP"
        for c in fcols:
            if t[c].nunique() > 1:
                prof.append(dict(variant=lab, signal=c, stopped_mean=round(t[st][c].mean(), 3), others_mean=round(t[~st][c].mean(), 3),
                                 corr_with_pnl=round(t[[c, "net_rs"]].dropna().corr().iloc[0, 1], 3)))
        base = ev(t, years, n_months)
        A_, B_ = t[t.expiry < a.split], t[t.expiry >= a.split]
        for c in fcols:
            q = t[c].dropna()
            if q.nunique() < 2:
                continue
            grid = [(">" if p > 50 else "<", p) for p in (10, 20, 25, 33, 67, 75, 80, 90)] if q.nunique() > 2 else [("==", None)]
            for op, p in grid:
                vals = sorted(q.unique()) if op == "==" else [float(np.percentile(q, p))]
                for thr in vals:
                    msk = (t[c] > thr) if op == ">" else (t[c] < thr) if op == "<" else (t[c] == thr)
                    s = ev(t, years, n_months, msk)
                    # split: threshold from each half applied to the other
                    ok = []
                    for fit, test in ((A_, B_), (B_, A_)):
                        qq = fit[c].dropna()
                        th2 = thr if op == "==" else float(np.percentile(qq, p))
                        mf = (fit[c] > th2) if op == ">" else (fit[c] < th2) if op == "<" else (fit[c] == th2)
                        mt = (test[c] > th2) if op == ">" else (test[c] < th2) if op == "<" else (test[c] == th2)
                        ok.append((fit[~mf].net_rs.sum() - fit.net_rs.sum() > 0) and (test[~mt].net_rs.sum() - test.net_rs.sum() > 0))
                    skip_rows.append(dict(variant=lab, rule=f"skip if {c} {op} {thr:.3f}" + (f" (p{p})" if p else ""), skipped=int(msk.sum()),
                                          stopped_skipped=int((msk & st).sum()), gain_vs_variant=s["net_rs"] - base["net_rs"],
                                          both_splits_gain=all(ok), **s))
    P = pd.DataFrame(prof).sort_values("corr_with_pnl", key=abs, ascending=False)
    Sk = pd.DataFrame(skip_rows)
    Sk["vs_R18_net"] = Sk.net_rs - bench_s["net_rs"]
    Sk["vs_R18_dd"] = Sk.max_dd_rs - bench_s["max_dd_rs"]
    Sk["beats_R18_both"] = (Sk.net_rs >= bench_s["net_rs"]) & (Sk.max_dd_rs >= bench_s["max_dd_rs"])
    path = C.OUTPUT_DIR / "CCS_R15_stop_study.xlsx"
    with pd.ExcelWriter(path) as w:
        pd.DataFrame({"Read me": [f"R15 = sell ~₹15 / buy ~₹1.5, {days[0]} .. {days[-1]} only, lot {LOT}, {SLIP} pt slippage, capital ₹{CAP:,}. Benchmark R18 = ₹{bench_s['net_rs']:,} / "
                                  f"DD ₹{bench_s['max_dd_rs']:,}. Split at {a.split}: a skip rule counts as robust only if a threshold set on either half also gains on the other."]}
                     ).to_excel(w, sheet_name="Read me", index=False)
        R.to_excel(w, sheet_name="B smarter stops", index=False)
        P.to_excel(w, sheet_name="A stopped vs others", index=False)
        Sk.sort_values(["both_splits_gain", "gain_vs_variant"], ascending=False).to_excel(w, sheet_name="A skip rules", index=False)
        T.to_excel(w, sheet_name="trades", index=False)
    pd.set_option("display.width", 330)
    pd.set_option("display.max_colwidth", 60)
    cols = ["rule", "trades", "net_rs", "max_dd_rs", "dd_pct_cap", "month_pct_cap", "worst_month_rs", "stops"] + [f"net_{y}" for y in years] + \
           ["years_positive", "net_fit_half", "net_test_half", "vs_R18_net", "vs_R18_dd", "beats_R18_both"]
    print(R[cols].to_string(index=False))
    print(P.head(12).to_string(index=False))
    c2 = ["variant", "rule", "skipped", "stopped_skipped", "gain_vs_variant", "both_splits_gain", "net_rs", "max_dd_rs", "month_pct_cap"] + [f"net_{y}" for y in years] + \
         ["vs_R18_net", "vs_R18_dd", "beats_R18_both"]
    print("\nrobust skip rules (gain in both split directions):")
    print(Sk[Sk.both_splits_gain].sort_values("gain_vs_variant", ascending=False)[c2].head(15).to_string(index=False))
    print("\nskip rules beating R18 on both profit and drawdown:")
    x = Sk[Sk.beats_R18_both]
    print(x.sort_values("net_rs", ascending=False)[c2].head(15).to_string(index=False) if len(x) else "none")
    print(f"saved {path}")


if __name__ == "__main__":
    main()
