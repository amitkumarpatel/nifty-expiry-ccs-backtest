#!/usr/bin/env python3
"""Trade-by-trade workbook for a variant (default R20) over every weekly expiry, plus monthly / yearly sheets and the original
StockMock rule (SM70) for comparison. Offline.  -> output/CCS_<variant>_trade_list.xlsx

  python scripts/trade_list.py [--variant R20] [--slip 0.25] [--capital 85000]"""
import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

from ccs import config as C  # noqa: E402
from ccs.calendar import lot_size, weekly_expiries  # noqa: E402
from ccs.engine import Day  # noqa: E402
from ccs.nse_close import load_closes  # noqa: E402

FIRST, LAST, LOT = date(2019, 2, 14), date(2026, 11, 30), 65


def build(variant, slip, closes, days, shadow_stop=None):
    v = C.VARIANTS[variant]
    rows = []
    for d in days:
        nxt = [x for x in days if x > d]
        base = dict(expiry=d.isoformat(), weekday=d.strftime("%a"), monthly_expiry="yes" if (not nxt or nxt[0].month != d.month) else "")
        D = Day(d, closes.get(d), qty=LOT)
        if not D.strikes:
            rows.append(dict(base, exit_reason="NO DATA"))
            continue
        a = D.run("10:15", variant, "settle", None)
        if "skip" in a:
            rows.append(dict(base, exit_reason="NO TRADE", note=a["skip"]))
            continue
        b = D.run("10:15", variant, "settle", None, slip_pts=slip)
        c = D.run("10:15", variant, "15:29", None)
        act = Day(d, closes.get(d)).run("10:15", variant, "settle", None)
        shadow = {}
        if shadow_stop:
            sh = D.run("10:15", dict(v, stop_mult=shadow_stop, label="shadow"), "settle", None, slip_pts=slip)
            shadow = {f"shadow_stop_{shadow_stop}x_net_rs_{slip}pt": None if "skip" in sh else sh["net_rs"],
                      f"shadow_stop_{shadow_stop}x_exit": None if "skip" in sh else f"{sh['exit_reason']} {sh['exit_time']}"}
        es, eb = a["sell_entry"] * (1 - C.SLIPPAGE_PCT / 100), a["buy_entry"] * (1 + C.SLIPPAGE_PCT / 100)
        width = a["buy_strike"] - a["sell_strike"]
        stop = (f"sold call at {v['stop_mult'] * es:.2f}" if v["stop_basis"] == "short" else f"spread loss {int(v['stop_mult'] * 100)}% of credit")
        rows.append(dict(base,
                         nifty_1015=a["spot_entry"], sold_strike=a["sell_strike"], sold_otm_pts=a["sell_otm_pts"], sold_px_1015=a["sell_entry"], sold_fill=round(es, 2),
                         bought_strike=a["buy_strike"], bought_px_1015=a["buy_entry"], bought_fill=round(eb, 2), width_pts=width, credit_pts=a["credit_pts"],
                         credit_rs=round(a["credit_pts"] * LOT), max_loss_rs=round((width - a["credit_pts"]) * LOT), stop=stop,
                         exit_reason=a["exit_reason"], exit_time=a["exit_time"], sold_exit=a["sell_exit"], bought_exit=a["buy_exit"],
                         nse_close=a.get("settle_close"), pnl_pts=a["pnl_pts"], gross_rs=a["gross_rs"], costs_rs=a["cost_rs"], net_rs=a["net_rs"],
                         **{f"net_rs_{slip}pt": b["net_rs"]}, actual_lot=lot_size(d), net_rs_actual_lot=act["net_rs"],
                         gross_1529_rs=c["gross_rs"], exit_1529=f"{c['exit_reason']} {c['exit_time']}", worst_mark_pts=a["worst_mark_pts"],
                         entry_quality=a["entry_quality"], note=a.get("pick_note", ""), **shadow))
    T = pd.DataFrame(rows)
    T.insert(0, "no", range(1, len(T) + 1))
    for col, cum in (("net_rs", "cumulative_rs"), (f"net_rs_{slip}pt", f"cumulative_rs_{slip}pt")):
        s = T[col].fillna(0)
        T[cum] = s.cumsum().round(2)
        T[cum.replace("cumulative", "drawdown")] = (T[cum] - T[cum].cummax().clip(lower=0)).round(2)
    return T


def summary(T, slip, n_months, cap, period="all"):
    tr = T[T.net_rs.notna()]
    out = []
    for lab, col in (("no extra slippage", "net_rs"), (f"{slip} pt per leg per fill", f"net_rs_{slip}pt"), ("actual lot of each expiry", "net_rs_actual_lot")):
        x = tr[col]
        c = x.cumsum()
        dd = float((c - c.cummax().clip(lower=0)).min())
        m = tr.groupby(tr.expiry.str[:7])[col].sum()
        out.append({"period": period, "basis": lab, "trades": len(x), "net_rs": round(x.sum()), "avg_per_trade_rs": round(x.mean()), "avg_per_month_rs": round(x.sum() / n_months),
                    "month_pct_of_capital": round(x.sum() / n_months / cap * 100, 2), "win_pct": round(100 * (x > 0).mean(), 1),
                    "avg_win_rs": round(x[x > 0].mean()), "avg_loss_rs": round(x[x <= 0].mean()), "worst_trade_rs": round(x.min()),
                    "max_dd_rs": round(dd), "max_dd_pct_of_capital": round(-dd / cap * 100, 1), "worst_month_rs": round(m.min()),
                    "positive_months_pct": round(100 * (m > 0).sum() / n_months, 1), "stops": int((tr.exit_reason == "STOP").sum()),
                    "expired_worthless": int(((tr.exit_reason == "SETTLE") & (tr.sold_exit == 0)).sum())})
    return pd.DataFrame(out)


def style(ws, money_cols=(), pct_cols=()):
    hdr = PatternFill("solid", fgColor="1F3864")
    for c in ws[1]:
        c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF"), hdr, Alignment(wrap_text=True, vertical="center")
    ws.freeze_panes = "C2"
    for i, col in enumerate(ws.iter_cols(min_row=1, max_row=1), 1):
        name = str(col[0].value or "")
        width = max(9, min(28, len(name) + 2))
        ws.column_dimensions[get_column_letter(i)].width = width
        if name in money_cols:
            for cell in ws[get_column_letter(i)][1:]:
                cell.number_format = "#,##0;[Red]-#,##0"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="R20")
    ap.add_argument("--slip", type=float, default=0.25)
    ap.add_argument("--capital", type=float, default=85000)
    ap.add_argument("--shadow-stop", type=float, help="also show each week's result with this stop multiple (e.g. 2.0)")
    ap.add_argument("--recent-from", default="2022-01-01", help="extra summary from this date")
    a = ap.parse_args()
    C.STOP_FILL = "close"
    closes = load_closes()
    days = [d for d in weekly_expiries(FIRST, LAST) if d < date.today()]
    n_months = (days[-1].year - days[0].year) * 12 + days[-1].month - days[0].month + 1
    T = build(a.variant, a.slip, closes, days, a.shadow_stop)
    O = build("SM70", a.slip, closes, days)
    S = summary(T, a.slip, n_months, a.capital, f"{days[0]} .. {days[-1]}")
    rd = [d for d in days if d.isoformat() >= a.recent_from]
    nm_r = (rd[-1].year - rd[0].year) * 12 + rd[-1].month - rd[0].month + 1
    S = pd.concat([S, summary(T[T.expiry >= a.recent_from], a.slip, nm_r, a.capital, f"{rd[0]} .. {rd[-1]}")], ignore_index=True)
    if a.shadow_stop:
        col = f"shadow_stop_{a.shadow_stop}x_net_rs_{a.slip}pt"
        for per, sub, nm in (("all", T, n_months), ("recent", T[T.expiry >= a.recent_from], nm_r)):
            x = sub[col].dropna()
            c = x.cumsum()
            S = pd.concat([S, pd.DataFrame([{"period": per, "basis": f"SHADOW stop {a.shadow_stop}x ({a.slip} pt)", "trades": len(x), "net_rs": round(x.sum()),
                                             "avg_per_month_rs": round(x.sum() / nm), "month_pct_of_capital": round(x.sum() / nm / a.capital * 100, 2),
                                             "max_dd_rs": round(float((c - c.cummax().clip(lower=0)).min()))}])], ignore_index=True)
            y = sub[sub.monthly_expiry != "yes"][col].dropna()
            c = y.cumsum()
            S = pd.concat([S, pd.DataFrame([{"period": per, "basis": f"SHADOW stop {a.shadow_stop}x, skip monthly expiry ({a.slip} pt)", "trades": len(y),
                                             "net_rs": round(y.sum()), "avg_per_month_rs": round(y.sum() / nm), "month_pct_of_capital": round(y.sum() / nm / a.capital * 100, 2),
                                             "max_dd_rs": round(float((c - c.cummax().clip(lower=0)).min()))}])], ignore_index=True)
    S0 = summary(O, a.slip, n_months, a.capital)
    tr = T[T.net_rs.notna()]
    M = tr.groupby(tr.expiry.str[:7]).agg(trades=("net_rs", "size"), net_rs=("net_rs", "sum"), **{f"net_rs_{a.slip}pt": (f"net_rs_{a.slip}pt", "sum")},
                                          stops=("exit_reason", lambda s: int((s == "STOP").sum()))).round(0).reset_index().rename(columns={"expiry": "month"})
    M["month_pct_of_capital"] = (M.net_rs / a.capital * 100).round(2)
    Y = tr.groupby(tr.expiry.str[:4]).agg(trades=("net_rs", "size"), net_rs=("net_rs", "sum"), **{f"net_rs_{a.slip}pt": (f"net_rs_{a.slip}pt", "sum")},
                                          net_rs_actual_lot=("net_rs_actual_lot", "sum"), stops=("exit_reason", lambda s: int((s == "STOP").sum())),
                                          worst_trade_rs=("net_rs", "min")).round(0).reset_index().rename(columns={"expiry": "year"})
    Y["year_pct_of_capital"] = (Y.net_rs / a.capital * 100).round(1)
    v = C.VARIANTS[a.variant]
    rules = pd.DataFrame({f"{a.variant} - rules and assumptions": [
        f"Strategy: NIFTY weekly expiry day only. At 10:15 sell the expiry's call whose price is closest to ₹{v['sell_premium']:g}, buy the call closest to "
        f"₹{v['buy_premium']:g} above it" + (f", but never more than {v['max_width']} points above the sold strike (else the farthest priced strike within {v['max_width']})"
                                              if v.get("max_width") else "") +
        f". Stop: buy back both legs when the sold call reaches {v['stop_mult']}x its filled price. No target. Otherwise hold to expiry.",
        f"Period {days[0]} .. {days[-1]}: {len(days)} weekly expiries, {n_months} months. 1 lot at {LOT} for every trade (today's lot); the actual lot of each expiry is "
        "in its own column.",
        "Prices: entry = OPEN of the 10:15 minute (Breeze 1-minute data), filled 0.5% worse (sell x 0.995, buy x 1.005, as StockMock). Stop triggers on the sold "
        "call's minute HIGH and fills at the stop level (or the minute's open if it jumped past); the bought call is sold at that minute's close. Held trades "
        "settle at NSE's official closing value (no exit orders when both expire worthless; STT on an in-the-money bought call).",
        f"Costs: brokerage ₹{C.COSTS['brokerage_per_order']:g} an order, STT, exchange, SEBI, GST, stamp (approximate). net_rs_{a.slip}pt adds {a.slip} point against us on every "
        "fill. gross_1529_rs = the same trade closed at 15:29, before costs (what StockMock reports).",
        f"Capital per lot ₹{a.capital:,.0f} (the broker margin, met with pledged collateral) - % columns use it. Backtest, not a forecast; variant chosen on this data."]})
    path = C.OUTPUT_DIR / f"CCS_{a.variant}_trade_list.xlsx"
    money = {"credit_rs", "max_loss_rs", "gross_rs", "costs_rs", "net_rs", f"net_rs_{a.slip}pt", "net_rs_actual_lot", "gross_1529_rs", "cumulative_rs",
             "drawdown_rs", f"cumulative_rs_{a.slip}pt", f"drawdown_rs_{a.slip}pt", "worst_trade_rs", "avg_per_trade_rs", "avg_per_month_rs",
             "avg_win_rs", "avg_loss_rs", "max_dd_rs", "worst_month_rs"}
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        rules.to_excel(w, sheet_name="Rules", index=False)
        S.to_excel(w, sheet_name="Summary", index=False)
        T.to_excel(w, sheet_name=f"{a.variant} trades", index=False)
        M.to_excel(w, sheet_name="By month", index=False)
        Y.to_excel(w, sheet_name="By year", index=False)
        S0.to_excel(w, sheet_name="SM70 summary", index=False)
        O.to_excel(w, sheet_name="SM70 trades (10-3)", index=False)
        w.sheets["Rules"].column_dimensions["A"].width = 160
        for name in ("Summary", f"{a.variant} trades", "By month", "By year", "SM70 summary", "SM70 trades (10-3)"):
            style(w.sheets[name], money_cols=money)
    pd.set_option("display.width", 250)
    print(S.to_string(index=False))
    print(Y.to_string(index=False))
    print(f"saved {path}  ({len(T)} rows)")


if __name__ == "__main__":
    main()
