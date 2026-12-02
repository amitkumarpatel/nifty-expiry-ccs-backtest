#!/usr/bin/env python3
"""Run the whole grid (variants x entry times x exits x targets) on the downloaded expiry days and write the report.
Offline. Also reconciles SM70 / 10:15 / 15:29 / no target (0.5% slippage, before costs) with StockMock trade by trade.

  python scripts/backtest.py [--from 2021-01-01] [--to 2026-11-30] [--out output/CCS_backtest_report.xlsx]"""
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


def dd(x):
    c = np.cumsum(x)
    return float((c - np.maximum.accumulate(np.maximum(c, 0))).min()) if len(x) else 0.0


def summ(t):
    t = t.sort_values("expiry")
    w, l = t.net_rs[t.net_rs > 0], t.net_rs[t.net_rs <= 0]
    yr = t.groupby(t.expiry.str[:4]).net_rs.sum()
    return pd.Series(dict(trades=len(t), net_rs=round(t.net_rs.sum()), gross_rs=round(t.gross_rs.sum()), costs_rs=round(t.cost_rs.sum()),
                          win_pct=round(100 * len(w) / len(t), 1) if len(t) else None, avg_win=round(w.mean()) if len(w) else 0,
                          avg_loss=round(l.mean()) if len(l) else 0, worst_rs=round(t.net_rs.min()), max_dd_rs=round(dd(t.net_rs.values)),
                          pf=round(w.sum() / -l.sum(), 2) if l.sum() < 0 else None, stops=int((t.exit_reason == "STOP").sum()),
                          targets=int((t.exit_reason == "TARGET").sum()), losing_years=int((yr < 0).sum())))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="first", default="2021-01-01")
    ap.add_argument("--to", dest="last", default="2026-11-30")
    ap.add_argument("--out", default=str(C.OUTPUT_DIR / "CCS_backtest_report.xlsx"))
    a = ap.parse_args()
    closes = load_closes()
    days = [d for d in weekly_expiries(date.fromisoformat(a.first), date.fromisoformat(a.last)) if d < date.today()]
    rows = []
    for d in days:
        D = Day(d, closes.get(d))
        if not D.strikes:
            rows.append(dict(expiry=d.isoformat(), skip="not downloaded"))
            continue
        for t in C.ENTRY_TIMES:
            for v in C.VARIANTS:
                for x in C.EXIT_MODES:
                    for tp in C.TARGET_PCTS:
                        rows.append(D.run(t, v, x, tp))
    R = pd.DataFrame(rows)
    T = R[R.get("skip").isna()].copy() if "skip" in R else R.copy()
    S = R[R.get("skip").notna()] if "skip" in R else pd.DataFrame()
    keys = ["variant", "entry_time", "exit_mode", "target_pct"]
    G = T.groupby(keys).apply(summ).reset_index().sort_values("net_rs", ascending=False)
    # reconciliation with StockMock (gross, 0.5% slippage, before costs)
    ref = pd.read_csv(C.REFERENCE_CSV)
    me = T[(T.variant == "SM70") & (T.entry_time == "10:15") & (T.exit_mode == "15:29") & (T.target_pct == 0)]
    rec = ref.merge(me, on="expiry", how="left", suffixes=("_sm", ""))
    rec["same_strikes"] = (rec.sell_strike_sm == rec.sell_strike) & (rec.buy_strike_sm == rec.buy_strike)
    rec["same_exit"] = rec.exit_type == rec.exit_reason.replace({"TIME": "TIME"})
    rec["diff_rs"] = (rec.gross_rs - rec.pnl_rs).round(2)
    rcols = ["expiry", "lot_sm", "sell_strike_sm", "sell_strike", "buy_strike_sm", "buy_strike", "sell_entry_sm", "sell_entry", "buy_entry_sm",
             "buy_entry", "exit_type", "exit_time_sm", "exit_reason", "exit_time", "pnl_rs", "gross_rs", "diff_rs", "same_strikes", "same_exit"]
    rec = rec.rename(columns={"lot": "lot_x"}).rename(columns={"lot_x": "lot_sm"}) if "lot" in rec else rec
    rec = rec[[c for c in rcols if c in rec.columns]]
    win = T[(T.expiry >= ref.expiry.min()) & (T.expiry <= ref.expiry.max())]
    Gsm = win.groupby(keys).apply(summ).reset_index().sort_values("net_rs", ascending=False)
    key_combos = [("SM70", "10:15", "15:29", 0), ("SM80", "10:15", "15:29", 0), ("SM70", "10:15", "settle", 0), ("SM80", "10:15", "settle", 0),
                  ("SM70", "11:00", "15:29", 0), ("SM80", "11:00", "15:29", 0)]
    Y = []
    for c in key_combos:
        t = T[(T.variant == c[0]) & (T.entry_time == c[1]) & (T.exit_mode == c[2]) & (T.target_pct == c[3])]
        y = t.groupby(t.expiry.str[:4]).net_rs.sum().round().rename("/".join(map(str, c)))
        Y.append(y)
    Y = pd.concat(Y, axis=1)
    # stop-fill sensitivity for the net-stop key combinations
    F = []
    keep = C.STOP_FILL
    for fill in C.STOP_FILLS_REPORTED:
        C.STOP_FILL = fill
        for d in days:
            D = Day(d, closes.get(d))
            if not D.strikes:
                continue
            for v in ("SM70", "SM80", "V2"):
                for t in C.ENTRY_TIMES:
                    for x in ("15:29", "settle"):
                        for tp in (None, 60, 70, 80):
                            r = D.run(t, v, x, tp)
                            if "skip" not in r:
                                F.append(dict(r, stop_fill=fill))
    C.STOP_FILL = keep
    F = pd.DataFrame(F)
    FS = F.groupby(["variant", "entry_time", "exit_mode", "target_pct", "stop_fill"]).apply(summ).reset_index()
    fsm = F[(F.variant == "SM70") & (F.entry_time == "10:15") & (F.exit_mode == "15:29") & (F.stop_fill == "level") & (F.target_pct == 0)]
    recl = ref.merge(fsm[["expiry", "gross_rs"]], on="expiry", how="left")
    print(f"StockMock-style stop fill ('level'): ours Rs {recl.gross_rs.sum():,.0f} vs StockMock Rs {recl.pnl_rs.sum():,.0f} gross; "
          f"|diff| <= Rs 50 on {((recl.gross_rs - recl.pnl_rs).abs() <= 50).sum()} of {len(recl)} days")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    readme = pd.DataFrame({"Read me": [
        f"NIFTY expiry-day call credit spread backtest, {days[0]} .. {days[-1]} ({len(days)} weekly expiries), 1 lot at each expiry's lot size.",
        "Entry price = OPEN of the entry minute (StockMock convention); stops / targets checked on every minute's close from the next minute "
        "(short-leg stops on the minute's high, filled at the stop level or the open if it jumped past); exit at the OPEN of the exit minute, "
        "or settle at NSE's official close (STT on an in-the-money long call).",
        f"Slippage {C.SLIPPAGE_PCT}% of premium per fill (as StockMock), costs approximate (brokerage, STT, exchange, GST, stamp).",
        "Variants: " + "; ".join(f"{k}: {v['note']}" for k, v in C.VARIANTS.items()),
        f"Main grid uses STOP_FILL = {C.STOP_FILL}. Sheets: Summary (all days), Stop fill sensitivity (level = StockMock, close, high), Summary StockMock window (Jan-2022 .. Sep-2026), Reconcile (SM70 10:15 15:29 vs StockMock, gross before costs), "
        "By year (key combinations), Trades (every run), Skipped."]})
    with pd.ExcelWriter(a.out) as w:
        readme.to_excel(w, sheet_name="Read me", index=False)
        G.to_excel(w, sheet_name="Summary", index=False)
        Gsm.to_excel(w, sheet_name="Summary StockMock window", index=False)
        rec.to_excel(w, sheet_name="Reconcile", index=False)
        FS.to_excel(w, sheet_name="Stop fill sensitivity", index=False)
        Y.to_excel(w, sheet_name="By year")
        T.to_excel(w, sheet_name="Trades", index=False)
        S.to_excel(w, sheet_name="Skipped", index=False)
    pd.set_option("display.width", 250)
    print(G.head(15).to_string(index=False))
    m = rec.dropna(subset=["gross_rs"])
    print(f"\nReconcile SM70 10:15 15:29 vs StockMock: {len(m)}/{len(rec)} days; same strikes {m.same_strikes.sum()}; same exit type "
          f"{m.same_exit.sum()}; StockMock Rs {m.pnl_rs.sum():,.0f} vs ours Rs {m.gross_rs.sum():,.0f} (gross); |diff| <= Rs 50 on "
          f"{(m.diff_rs.abs() <= 50).sum()} days")
    print(f"saved {a.out}")


if __name__ == "__main__":
    main()
