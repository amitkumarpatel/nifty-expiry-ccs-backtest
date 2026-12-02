#!/usr/bin/env python3
"""Skip-filter search against first-hour stops using ONLY recent expiries (default 2022-01-01 onward), on the signals table written by
scripts/early_stop_filter.py (run that first). Checks every rule year by year and with a split inside the window (thresholds from
2022-24 applied to 2025-26 and the reverse). Offline.  -> output/CCS_early_stop_filter_recent.xlsx

  python scripts/early_stop_filter_recent.py [--from 2022-01-01] [--split 2025-01-01]"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from ccs import config as C  # noqa: E402

CAP = 85000
SKIP_COLS = {"expiry", "net_rs", "exit_reason", "exit_time", "entry_time", "sold_strike", "early_stop", "slip"}


def dd(x):
    c = np.cumsum(x)
    return float((c - np.maximum.accumulate(np.maximum(c, 0))).min()) if len(x) else 0.0


def rule_mask(df, col, op, thr):
    return (df[col] > thr) if op == ">" else (df[col] < thr) if op == "<" else (df[col] == thr)


def evaluate(T, m, years, n_months):
    k = T[~m]
    r = dict(skipped=int(m.sum()), early_stops_skipped=int((m & T.early_stop).sum()), winners_skipped=int((m & (T.net_rs > 0)).sum()),
             net_rs=round(k.net_rs.sum()), gain_rs=round(k.net_rs.sum() - T.net_rs.sum()), max_dd_rs=round(dd(k.net_rs.values)),
             dd_pct_cap=round(-dd(k.net_rs.values) / CAP * 100, 1), month_pct_cap=round(k.net_rs.sum() / n_months / CAP * 100, 2))
    g = []
    for y in years:
        x = T.expiry.str[:4] == y
        gy = round(T[x & ~m].net_rs.sum() - T[x].net_rs.sum())
        r[f"gain_{y}"] = gy
        g.append(gy)
    r["years_gain_ge0"] = int(sum(v >= 0 for v in g))
    r["worst_year_gain"] = min(g)
    return r


def candidates(T, feats):
    out = []
    for c in feats:
        q = T[c].dropna()
        if q.nunique() < 2:
            continue
        if q.nunique() == 2:
            for val in sorted(q.unique()):
                out.append((c, "==", float(val), f"skip if {c} == {val:g}"))
            continue
        for p in (10, 20, 25, 33, 67, 75, 80, 90):
            thr = float(np.percentile(q, p))
            out.append((c, ">" if p > 50 else "<", thr, f"skip if {c} {'>' if p > 50 else '<'} {thr:.3f} (p{p})"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="first", default="2022-01-01")
    ap.add_argument("--split", default="2025-01-01")
    a = ap.parse_args()
    src = C.OUTPUT_DIR / "CCS_early_stop_filter.xlsx"
    if not src.exists():
        raise SystemExit("run scripts/early_stop_filter.py first (it writes the signals table)")
    T = pd.read_excel(src, "Trades with signals")
    T = T[T.expiry >= a.first].sort_values("expiry").reset_index(drop=True)
    years = sorted(T.expiry.str[:4].unique())
    first, last = pd.Timestamp(T.expiry.min()), pd.Timestamp(T.expiry.max())
    n_months = (last.year - first.year) * 12 + last.month - first.month + 1
    feats = [c for c in T.columns if c not in SKIP_COLS and T[c].dtype != object]
    # 1 signal strength
    P = pd.DataFrame([dict(signal=c, early_stop_mean=round(T[T.early_stop][c].mean(), 3), others_mean=round(T[~T.early_stop][c].mean(), 3),
                           corr_with_pnl=round(T[[c, "net_rs"]].dropna().corr().iloc[0, 1], 3)) for c in feats if T[c].nunique() > 1])
    P = P.reindex(P.corr_with_pnl.abs().sort_values(ascending=False).index)
    # 2 single rules on the whole recent window (thresholds = window percentiles)
    base = dict(rule="trade every week", **evaluate(T, pd.Series(False, index=T.index), years, n_months))
    rows = [base] + [dict(rule=lab, **evaluate(T, rule_mask(T, c, op, thr), years, n_months)) for c, op, thr, lab in candidates(T, feats)]
    U = pd.DataFrame(rows).sort_values("gain_rs", ascending=False)
    # 3 split test inside the window: thresholds from one half applied to the other
    A, B = T[T.expiry < a.split], T[T.expiry >= a.split]
    S = []
    for fit, test, name in ((A, B, f"fit < {a.split[:4]} -> test >= {a.split[:4]}"), (B, A, f"fit >= {a.split[:4]} -> test < {a.split[:4]}")):
        for c, op, thr, lab in candidates(fit, feats):
            mf, mt = rule_mask(fit, c, op, thr), rule_mask(test, c, op, thr)
            S.append(dict(split=name, rule=lab, fit_gain_rs=round(fit[~mf].net_rs.sum() - fit.net_rs.sum()), fit_skipped=int(mf.sum()),
                          test_gain_rs=round(test[~mt].net_rs.sum() - test.net_rs.sum()), test_skipped=int(mt.sum()),
                          test_dd_rs=round(dd(test[~mt].net_rs.values)), test_base_dd_rs=round(dd(test.net_rs.values))))
    S = pd.DataFrame(S)
    # rules that hold: fit gain > 0 and test gain > 0 in BOTH directions (same feature + side + percentile)
    S["key"] = S.rule.str.replace(r" [-\d.]+ \(p", " (p", regex=True)
    hold = S.groupby("key").apply(lambda g: pd.Series(dict(both_splits_gain=bool(((g.fit_gain_rs > 0) & (g.test_gain_rs > 0)).all() and len(g) == 2),
                                                           test_gain_total=int(g.test_gain_rs.sum()), fit_gain_total=int(g.fit_gain_rs.sum())))).reset_index()
    hold = hold.sort_values(["both_splits_gain", "test_gain_total"], ascending=[False, False])
    # 4 combinations (OR) of the robust single rules
    robust_keys = hold[hold.both_splits_gain].key.tolist()
    robust = [r for r in rows[1:] if r["rule"].replace(r"", "") and any(r["rule"].split(" (p")[0].rsplit(" ", 1)[0] + " (p" + r["rule"].split(" (p")[1] == k
                                                                       if " (p" in r["rule"] else r["rule"] == k for k in robust_keys)]
    combos = []
    cand = [(c, op, thr, lab) for c, op, thr, lab in candidates(T, feats)
            if any((lab.split(" (p")[0].rsplit(" ", 1)[0] + " (p" + lab.split(" (p")[1]) == k if " (p" in lab else lab == k for k in robust_keys)]
    for i in range(len(cand)):
        for j in range(i + 1, len(cand)):
            if cand[i][0] == cand[j][0]:
                continue
            m = rule_mask(T, *cand[i][:3]) | rule_mask(T, *cand[j][:3])
            combos.append(dict(rule=f"{cand[i][3]}  OR  {cand[j][3]}", **evaluate(T, m, years, n_months)))
    Co = pd.DataFrame(combos).sort_values(["years_gain_ge0", "gain_rs"], ascending=False) if combos else pd.DataFrame()
    path = C.OUTPUT_DIR / "CCS_early_stop_filter_recent.xlsx"
    with pd.ExcelWriter(path) as w:
        pd.DataFrame({"Read me": [f"First-hour-stop skip filters for R20 using ONLY {T.expiry.min()} .. {T.expiry.max()} ({len(T)} trades, {int(T.early_stop.sum())} stopped before "
                                  f"11:15 = {T[T.early_stop].net_rs.sum():,.0f} Rs). Lot 65, hold to expiry, 0.25 pt slippage, capital ₹{CAP:,}. Thresholds = percentiles inside the "
                                  f"window. 'Split' = thresholds from one half applied unchanged to the other (split at {a.split}). Older data not used."]}
                     ).to_excel(w, sheet_name="Read me", index=False)
        P.to_excel(w, sheet_name="1 signals", index=False)
        U.to_excel(w, sheet_name="2 single rules", index=False)
        hold.to_excel(w, sheet_name="3 split check", index=False)
        S.drop(columns="key").to_excel(w, sheet_name="3 split detail", index=False)
        if len(Co):
            Co.to_excel(w, sheet_name="4 combinations", index=False)
        T.to_excel(w, sheet_name="trades", index=False)
    pd.set_option("display.width", 320)
    pd.set_option("display.max_colwidth", 95)
    print(f"{len(T)} trades {T.expiry.min()} .. {T.expiry.max()}, net ₹{T.net_rs.sum():,.0f}, max DD ₹{dd(T.net_rs.values):,.0f}; early stops {int(T.early_stop.sum())} "
          f"(₹{T[T.early_stop].net_rs.sum():,.0f}); by year early stops: {T[T.early_stop].groupby(T.expiry.str[:4]).size().to_dict()} of {T.groupby(T.expiry.str[:4]).size().to_dict()}")
    print(P.head(12).to_string(index=False))
    cols = ["rule", "skipped", "early_stops_skipped", "winners_skipped", "net_rs", "gain_rs", "max_dd_rs", "dd_pct_cap", "month_pct_cap"] + [f"gain_{y}" for y in years] + ["years_gain_ge0"]
    print(U[cols].head(20).to_string(index=False))
    print("\nrules that gain in BOTH split directions:")
    print(hold[hold.both_splits_gain].to_string(index=False))
    if len(Co):
        print(Co[cols].head(10).to_string(index=False))
    print(f"saved {path}")


if __name__ == "__main__":
    main()
