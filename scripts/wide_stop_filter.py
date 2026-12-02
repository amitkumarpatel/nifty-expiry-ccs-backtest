#!/usr/bin/env python3
"""Wide stop (2x / 2.5x) + a 'trending day' skip filter, recent expiries only (default 2022 onward). Offline, lot 65, 10:15 entry, hold to
expiry, 0.25 pt slippage. Uses the day-level signals written by scripts/early_stop_filter.py (run that first).
1 how predictable is the after-10:15 move (NIFTY's highest point after 10:15 vs its 10:15 level; close vs 10:15); 2 univariate skip rules on
each wide-stop variant, judged by year and by a split inside the window; 3 best two-rule ORs; all compared with sell 18 / hedge 1.5 / stop 1.5x.
  -> output/CCS_wide_stop_filter.xlsx       python scripts/wide_stop_filter.py [--from 2022-01-01] [--split 2025-01-01]"""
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
from ccs.pricing import candles, entry_price  # noqa: E402

LOT, CAP, SLIP = 65, 85000, 0.25
DAY_FEATS = ["open_to_1015_pct", "close_to_1015_pct", "gap_pct", "move_1000_1015_pct", "pos_in_range", "range_pct", "straddle_chg_pct", "ret_1d_pct", "ret_3d_pct",
             "ret_5d_pct", "ret_10d_pct", "ret_20d_pct", "above_ema5_pct", "above_ema10_pct", "above_ema20_pct", "from_20d_high_pct", "up_days_of_5", "rsi14",
             "vix_chg_5d_pct", "monthly_expiry", "weekday_tue", "dist_in_straddles"]


def dd(x):
    c = np.cumsum(x)
    return float((c - np.maximum.accumulate(np.maximum(c, 0))).min()) if len(x) else 0.0


def mask(df, col, op, thr):
    return (df[col] > thr) if op == ">" else (df[col] < thr) if op == "<" else (df[col] == thr)


def cands(df, feats):
    out = []
    for c in feats:
        q = df[c].dropna()
        if q.nunique() < 2:
            continue
        if q.nunique() == 2:
            out += [(c, "==", float(v), f"skip if {c} == {v:g}") for v in sorted(q.unique())]
            continue
        for p in (10, 20, 25, 33, 67, 75, 80, 90):
            thr = float(np.percentile(q, p))
            out.append((c, ">" if p > 50 else "<", thr, f"skip if {c} {'>' if p > 50 else '<'} {thr:.3f} (p{p})"))
    return out


def ev(t, m, years, n_months):
    k = t[~m]
    r = dict(trades=len(k), skipped=int(m.sum()), net_rs=round(k.net_rs.sum()), max_dd_rs=round(dd(k.net_rs.values)), dd_pct_cap=round(-dd(k.net_rs.values) / CAP * 100, 1),
             month_pct_cap=round(k.net_rs.sum() / n_months / CAP * 100, 2), worst_month_rs=round(k.groupby(k.expiry.str[:7]).net_rs.sum().min()))
    yr = k.groupby(k.expiry.str[:4]).net_rs.sum()
    for y in years:
        r[f"net_{y}"] = round(yr.get(y, 0))
    r["years_positive"] = int((yr > 0).sum())
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="first", default="2022-01-01")
    ap.add_argument("--split", default="2025-01-01")
    a = ap.parse_args()
    C.STOP_FILL = "close"
    closes = load_closes()
    src = C.OUTPUT_DIR / "CCS_early_stop_filter.xlsx"
    if not src.exists():
        raise SystemExit("run scripts/early_stop_filter.py first")
    F = pd.read_excel(src, "Trades with signals").set_index("expiry")[DAY_FEATS]
    days = [d for d in weekly_expiries(date.fromisoformat(a.first), date(2026, 11, 30)) if d < date.today()]
    n_months = (days[-1].year - days[0].year) * 12 + days[-1].month - days[0].month + 1
    years = sorted({d.strftime("%Y") for d in days})
    # after-10:15 move of NIFTY
    mv = {}
    for d in days:
        I = candles(C.SPOT_KEY, d)
        s = entry_price(C.SPOT_KEY, d, "10:15")[0]
        if I is None or not len(I) or s is None:
            continue
        aft = I.between_time("10:16", "15:29")
        cl = closes.get(d)
        mv[d.isoformat()] = dict(up_after_pct=100 * (aft.high.max() / s - 1), down_after_pct=100 * (aft.low.min() / s - 1),
                                 close_vs_1015_pct=100 * (cl / s - 1) if cl else np.nan)
    M = pd.DataFrame.from_dict(mv, orient="index")
    F = F.join(M, how="inner")
    F = F[F.index >= a.first]
    # 1 predictability
    Pr = pd.DataFrame([dict(signal=c, corr_up_after=round(F[[c, "up_after_pct"]].dropna().corr().iloc[0, 1], 3),
                            corr_abs_close_move=round(F[[c]].join(F.close_vs_1015_pct.abs()).dropna().corr().iloc[0, 1], 3)) for c in DAY_FEATS if F[c].nunique() > 1])
    Pr = Pr.reindex(Pr.corr_up_after.abs().sort_values(ascending=False).index)
    big_up = F.up_after_pct > F.up_after_pct.quantile(0.8)
    # variants
    V = {f"sell {sp} / hedge 1.5 / stop {sm}x": dict(strikes="premium", sell_premium=sp, buy_premium=1.5, stop_basis="short", stop_mult=sm)
         for sp in (15, 18, 20) for sm in (1.5, 2.0, 2.5)}
    rows = []
    for d in days:
        D = Day(d, closes.get(d), qty=LOT)
        if not D.strikes:
            continue
        for lab, v in V.items():
            r = D.run("10:15", dict(v, label=lab), "settle", None, slip_pts=SLIP)
            if "skip" not in r:
                rows.append(dict(expiry=r["expiry"], net_rs=r["net_rs"], exit_reason=r["exit_reason"], exit_time=r["exit_time"], variant=lab))
    T = pd.DataFrame(rows).join(F, on="expiry", how="inner").sort_values("expiry")
    feats = [c for c in DAY_FEATS if c in T.columns]
    bench_lab = "sell 18 / hedge 1.5 / stop 1.5x"
    bench = ev(T[T.variant == bench_lab], pd.Series(False, index=T[T.variant == bench_lab].index), years, n_months)
    out, splits, combos = [], [], []
    for lab in V:
        t = T[T.variant == lab]
        base = ev(t, pd.Series(False, index=t.index), years, n_months)
        out.append(dict(variant=lab, rule="no filter", **base))
        if lab.endswith("1.5x"):
            continue
        for c, op, thr, rl in cands(t, feats):
            out.append(dict(variant=lab, rule=rl, **ev(t, mask(t, c, op, thr), years, n_months)))
        A, B = t[t.expiry < a.split], t[t.expiry >= a.split]
        for fit, test, nm in ((A, B, "fit<split"), (B, A, "fit>=split")):
            for c, op, thr, rl in cands(fit, feats):
                mf, mt = mask(fit, c, op, thr), mask(test, c, op, thr)
                splits.append(dict(variant=lab, split=nm, key=rl.split(" ")[2] + " " + rl.split(" ")[3] + " " + rl.split("(")[-1].rstrip(")") if "(" in rl else rl,
                                   fit_gain=round(fit[~mf].net_rs.sum() - fit.net_rs.sum()), test_gain=round(test[~mt].net_rs.sum() - test.net_rs.sum())))
    U = pd.DataFrame(out)
    U = U.merge(U[U.rule == "no filter"][["variant", "net_rs", "max_dd_rs"]].rename(columns={"net_rs": "base_net", "max_dd_rs": "base_dd"}), on="variant")
    U["gain_vs_no_filter"] = U.net_rs - U.base_net
    U["vs_bench_net"] = U.net_rs - bench["net_rs"]
    U["vs_bench_dd"] = U.max_dd_rs - bench["max_dd_rs"]
    U["beats_bench_both"] = (U.net_rs >= bench["net_rs"]) & (U.max_dd_rs >= bench["max_dd_rs"])
    S = pd.DataFrame(splits)
    H = S.groupby(["variant", "key"]).apply(lambda g: pd.Series(dict(both_splits=bool(len(g) == 2 and ((g.fit_gain > 0) & (g.test_gain > 0)).all()),
                                                                   test_gain_total=int(g.test_gain.sum())))).reset_index()
    robust = H[H.both_splits]
    # 3 combos of robust rules per variant
    for lab in V:
        if lab.endswith("1.5x"):
            continue
        t = T[T.variant == lab]
        keys = set(robust[robust.variant == lab].key)
        cs = [x for x in cands(t, feats) if (x[3].split(" ")[2] + " " + x[3].split(" ")[3] + " " + x[3].split("(")[-1].rstrip(")") if "(" in x[3] else x[3]) in keys]
        for i in range(len(cs)):
            for j in range(i + 1, len(cs)):
                if cs[i][0] != cs[j][0]:
                    m = mask(t, *cs[i][:3]) | mask(t, *cs[j][:3])
                    combos.append(dict(variant=lab, rule=f"{cs[i][3]} OR {cs[j][3]}", **ev(t, m, years, n_months)))
    Co = pd.DataFrame(combos)
    if len(Co):
        Co["vs_bench_net"] = Co.net_rs - bench["net_rs"]
        Co["vs_bench_dd"] = Co.max_dd_rs - bench["max_dd_rs"]
        Co["beats_bench_both"] = (Co.net_rs >= bench["net_rs"]) & (Co.max_dd_rs >= bench["max_dd_rs"])
    path = C.OUTPUT_DIR / "CCS_wide_stop_filter.xlsx"
    with pd.ExcelWriter(path) as w:
        pd.DataFrame({"Read me": [f"Wide stops + trending-day skip filters, {days[0]} .. {days[-1]} only, lot {LOT}, {SLIP} pt slippage, capital ₹{CAP:,}. Benchmark: {bench_lab} "
                                  f"(net ₹{bench['net_rs']:,}, DD ₹{bench['max_dd_rs']:,}). Split at {a.split}: thresholds fitted on one half and applied to the other."]}
                     ).to_excel(w, sheet_name="Read me", index=False)
        Pr.to_excel(w, sheet_name="1 predictability", index=False)
        U.sort_values(["variant", "gain_vs_no_filter"], ascending=[True, False]).to_excel(w, sheet_name="2 single rules", index=False)
        H.sort_values(["both_splits", "test_gain_total"], ascending=False).to_excel(w, sheet_name="2 split check", index=False)
        if len(Co):
            Co.sort_values("net_rs", ascending=False).to_excel(w, sheet_name="3 combinations", index=False)
    pd.set_option("display.width", 320)
    pd.set_option("display.max_colwidth", 80)
    print(f"after-10:15 up-move: median {F.up_after_pct.median():.2f}%, top fifth > {F.up_after_pct.quantile(0.8):.2f}%; benchmark {bench_lab}: {bench}")
    print(Pr.head(10).to_string(index=False))
    cols = ["variant", "rule", "trades", "skipped", "net_rs", "max_dd_rs", "dd_pct_cap", "month_pct_cap", "worst_month_rs"] + [f"net_{y}" for y in years] + \
           ["years_positive", "gain_vs_no_filter", "vs_bench_net", "vs_bench_dd", "beats_bench_both"]
    print(U[U.rule == "no filter"][cols].to_string(index=False))
    for lab in V:
        if not lab.endswith("1.5x"):
            print(f"\n== {lab}: top 6 rules")
            print(U[U.variant == lab].sort_values("gain_vs_no_filter", ascending=False)[cols].head(6).to_string(index=False))
    print("\nrules that gain in both split directions:")
    print(robust.to_string(index=False))
    if len(Co):
        print(Co.sort_values("net_rs", ascending=False)[[c for c in cols if c in Co.columns]].head(10).to_string(index=False))
    print("\nany rule beating the benchmark on BOTH profit and drawdown:")
    b = U[U.beats_bench_both & (U.rule != "no filter")]
    print(b[cols].sort_values("net_rs", ascending=False).head(15).to_string(index=False) if len(b) else "none")
    print(f"saved {path}")


if __name__ == "__main__":
    main()
