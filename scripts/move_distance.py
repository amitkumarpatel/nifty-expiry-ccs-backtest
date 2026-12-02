#!/usr/bin/env python3
"""Deep dive on two signals for a variant (default R20), offline, lot 65, hold to expiry, 0.25 pt slippage:
  - NIFTY's intraday move 09:15 -> 10:15 (open of the 09:15 candle to the open of the 10:15 candle; also previous close -> 10:15)
  - the sold call's distance from spot at 10:15 (points and % of spot)
1 buckets of each; 2 grid of both; 3 entry rules (skip on the combination; minimum-distance rule = move the sold call out to >= X% above
spot, always or only on rising mornings); 4 exits after entry (NIFTY within N points of the sold strike; NIFTY up X% from 10:15).
  -> output/CCS_move_distance.xlsx       python scripts/move_distance.py [--variant R20] [--slip 0.25]"""
import argparse
import importlib.util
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

_spec = importlib.util.spec_from_file_location("isig", Path(__file__).with_name("intraday_signals.py"))
isig = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(isig)
simulate, stats = isig.simulate, isig.stats
FIRST, LAST, LOT = date(2019, 2, 14), date(2026, 11, 30), 65
PERIODS = (("2019_20", "2019", "2021"), ("2021_23", "2021", "2024"), ("2024_26", "2024", "2027"))


def bucket_table(T, col, bins, label):
    T = T.copy()
    T["bucket"] = pd.cut(T[col], bins=bins, right=False)
    rows = []
    for b, x in T.groupby("bucket", observed=True):
        r = dict(signal=label, bucket=str(b), trades=len(x), net_rs=round(x.net_rs.sum()), avg_rs=round(x.net_rs.mean()) if len(x) else 0,
                 win_pct=round(100 * (x.net_rs > 0).mean(), 1), stop_pct=round(100 * (x.exit_reason == "STOP").mean(), 1))
        for p, a, z in PERIODS:
            y = x[(x.expiry >= a) & (x.expiry < z)]
            r[f"avg_{p}"] = round(y.net_rs.mean()) if len(y) else None
            r[f"n_{p}"] = len(y)
        rows.append(r)
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="R20")
    ap.add_argument("--slip", type=float, default=0.25)
    a = ap.parse_args()
    C.STOP_FILL = "close"
    closes = load_closes()
    nd = pd.read_csv(C.NSE_DAILY_CSV).sort_values("date")
    days = [d for d in weekly_expiries(FIRST, LAST) if d < date.today()]
    n_months = (days[-1].year - days[0].year) * 12 + days[-1].month - days[0].month + 1
    v = C.VARIANTS[a.variant]
    base, exits, feats = [], [], {}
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
        o915, spot = entry_price(C.SPOT_KEY, d, "09:15")[0], L["spot"]
        prev = nd[nd.date < d.isoformat()]
        if spot is None or o915 is None or not len(prev):
            continue
        pc = prev.close.iloc[-1]
        f = dict(open_to_1015_pct=100 * (spot / o915 - 1), close_to_1015_pct=100 * (spot / pc - 1), dist_pts=L["ks"] - spot,
                 dist_pct=100 * (L["ks"] - spot) / spot, sold_strike=L["ks"], spot_1015=spot)
        feats[d.isoformat()] = f
        base.append(dict(r, **f))
        I = L.get("I")
        if I is None:
            continue
        for n in (0, 10, 20, 30, 50):
            rr = simulate(D, L, a.slip, exit_rule=lambda i, lvl=L["ks"] - n: I["c"][i] >= lvl)
            if rr:
                exits.append(dict(rr, rule=f"exit when NIFTY closes within {n} pts of the sold strike" if n else "exit when NIFTY closes at/above the sold strike"))
        for x in (0.2, 0.3, 0.4, 0.5, 0.75, 1.0):
            rr = simulate(D, L, a.slip, exit_rule=lambda i, lvl=spot * (1 + x / 100): I["c"][i] >= lvl)
            if rr:
                exits.append(dict(rr, rule=f"exit when NIFTY closes {x}% above its 10:15 level"))
    T = pd.DataFrame(base)
    out_rules = [dict(stats(T, n_months), rule="R20 every week (base)", skipped=0)]
    # 1 buckets
    B = pd.concat([
        bucket_table(T, "open_to_1015_pct", [-99, -0.5, -0.25, -0.1, 0, 0.1, 0.25, 0.5, 99], "NIFTY move 09:15 -> 10:15 (%)"),
        bucket_table(T, "close_to_1015_pct", [-99, -0.75, -0.4, -0.15, 0, 0.15, 0.4, 0.75, 99], "NIFTY move prev close -> 10:15 (%)"),
        bucket_table(T, "dist_pts", [-999, 25, 50, 75, 100, 150, 9999], "sold strike above spot (points)"),
        bucket_table(T, "dist_pct", [-9, 0.1, 0.2, 0.3, 0.4, 0.6, 99], "sold strike above spot (% of spot)")])
    # 2 grid
    T["move_t"] = pd.qcut(T.open_to_1015_pct, 3, labels=["falling morning", "flat morning", "rising morning"])
    T["dist_t"] = pd.qcut(T.dist_pct, 3, labels=["close (low third)", "middle", "far (high third)"])
    G = T.pivot_table(index="move_t", columns="dist_t", values="net_rs", aggfunc=["count", "sum", "mean"], observed=True).round(0)
    qm, qd = T.open_to_1015_pct.quantile([1 / 3, 2 / 3]).round(3).tolist(), T.dist_pct.quantile([1 / 3, 2 / 3]).round(3).tolist()
    # 3a skip rules
    for m in (0.0, 0.1, 0.2, 0.3):
        for p in (0.1, 0.15, 0.2, 0.3):
            k = (T.open_to_1015_pct > m) & (T.dist_pct < p)
            out_rules.append(dict(stats(T[~k], n_months), rule=f"skip if 09:15->10:15 > +{m}% AND sold strike < {p}% above spot", skipped=int(k.sum()),
                                  skipped_net_rs=round(T[k].net_rs.sum())))
    for p in (0.05, 0.1, 0.15, 0.2, 0.3):
        k = T.dist_pct < p
        out_rules.append(dict(stats(T[~k], n_months), rule=f"skip if sold strike < {p}% above spot", skipped=int(k.sum()), skipped_net_rs=round(T[k].net_rs.sum())))
    for m in (0.1, 0.2, 0.3, 0.5):
        k = T.open_to_1015_pct > m
        out_rules.append(dict(stats(T[~k], n_months), rule=f"skip if 09:15->10:15 > +{m}%", skipped=int(k.sum()), skipped_net_rs=round(T[k].net_rs.sum())))
    # 3b minimum-distance rule (engine)
    for up in (False, True):
        for p in (0.1, 0.15, 0.2, 0.25, 0.3, 0.4):
            vv = dict(v, min_otm_pct=p, min_otm_if_up=up, label=f"min{p}{'up' if up else ''}")
            rows = []
            for d in days:
                D = Day(d, closes.get(d), qty=LOT)
                if not D.strikes:
                    continue
                r = D.run("10:15", vv, "settle", None, slip_pts=a.slip)
                if "skip" not in r:
                    rows.append(r)
            x = pd.DataFrame(rows)
            moved = int(x.pick_note.fillna("").str.contains("MOVED_OUT").sum())
            out_rules.append(dict(stats(x, n_months), rule=f"min distance {p}% above spot{' (rising mornings only)' if up else ''} - move the sold call out",
                                  skipped=0, moved_out=moved))
    # 4 exits after entry
    E = pd.DataFrame(exits)
    for rule, g in E.groupby("rule", sort=False):
        out_rules.append(dict(stats(g, n_months), rule=rule, skipped=0, rule_exits=int((g.exit_reason == "RULE").sum())))
    R = pd.DataFrame(out_rules)
    b0 = R.iloc[0]
    R["net_vs_base"] = R.net_rs - b0.net_rs
    R["dd_vs_base"] = R.max_dd_rs - b0.max_dd_rs
    R["better_all_periods"] = (R.net_2019_20 >= b0.net_2019_20) & (R.net_2021_23 >= b0.net_2021_23) & (R.net_2024_26 >= b0.net_2024_26)
    cols = ["rule", "trades", "skipped", "net_rs", "net_vs_base", "max_dd_rs", "dd_vs_base", "dd_pct_cap", "month_pct_cap", "win_pct", "net_2019_20", "net_2021_23",
            "net_2024_26", "better_all_periods"]
    R = R[cols + [c for c in R.columns if c not in cols]]
    path = C.OUTPUT_DIR / "CCS_move_distance.xlsx"
    with pd.ExcelWriter(path) as w:
        pd.DataFrame({"Read me": [f"Deep dive on the 09:15->10:15 move and the sold-strike distance for {a.variant}, {days[0]} .. {days[-1]}, lot {LOT}, hold to expiry, "
                                  f"{a.slip} pt slippage, ₹85,000 capital per lot. Grid terciles: move {qm} %, distance {qd} % of spot.",
                                  "Rules chosen on the same data - only rules better in all three periods and at neighbouring settings deserve a forward test."]}
                     ).to_excel(w, sheet_name="Read me", index=False)
        B.to_excel(w, sheet_name="1 buckets", index=False)
        G.to_excel(w, sheet_name="2 grid move x distance")
        R.to_excel(w, sheet_name="3-4 rules", index=False)
        T.drop(columns=["move_t", "dist_t"]).to_excel(w, sheet_name="Trades with signals", index=False)
    pd.set_option("display.width", 300)
    pd.set_option("display.max_colwidth", 75)
    print(B.to_string(index=False))
    print(f"\ngrid (terciles: move {qm} %, distance {qd} %):\n{G.to_string()}")
    print(R.to_string(index=False))
    print(f"saved {path}")


if __name__ == "__main__":
    main()
