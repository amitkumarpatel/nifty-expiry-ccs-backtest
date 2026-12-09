#!/usr/bin/env python3
"""User request (9-Dec-2026): can the R18C stop hits be reduced - filter, early exit, or another approach? And is 2x really better than 1.5x lately?
Everything that changes WHEN a stop fires was already tested (CLAUDE.md: stop-day filters, morning-high / NIFTY-rise exits, trailing, stop schedule, combined-premium stop,
re-entry); this script adds what was not:
  1. 1.5x vs 2x by year and for the last 12 / 24 months (stop counts, net, drawdown) - the 'recent' claim behind the 9-Dec switch.
  2. Close-based stops: the sold call must CLOSE at / above the level (1-minute close), or close above it twice in a row, instead of touching it (high). Exit at that minute's close.
  3. Anatomy of the 2x stops: how many were false alarms (holding to expiry would have won), what they cost, when they came, and the days 1.5x stops but 2x does not.
Same strikes / fills / costs as r18c_intraday_rules.py (0.25 pt per fill, lot 65). -> output/CCS_R18C_stop_reduction.xlsx      python scripts/r18c_stop_reduction.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from ccs.engine import costs  # noqa: E402
from r18c_intraday_rules import LOT, dd, hhmm, load_days, simulate  # noqa: E402

SPP = 0.25


def sim_close(P, base, consec=1, spp=SPP):
    """Stop when the sold call's 1-minute CLOSE is >= base x the entry fill for `consec` minutes in a row; exit at that minute's close."""
    es, eb = P["s0"] * 0.995 - spp, P["b0"] * 1.005 + spp
    credit = es - eb
    S, B, tm = P["S"], P["B"], P["tmin"]
    above = S["c"][1:] >= base * es
    ok = above.copy()
    for k in range(1, consec):
        ok[k:] &= above[:-k] if k else above
        ok[:k] = False
    if ok.any():
        m = int(np.argmax(ok)) + 1
        xs, xl = S["c"][m], B["c"][m]
        xs_f, xl_f = xs + spp, max(0.0, xl - spp)
        fills, ex, reason, xt = [("SELL", es), ("BUY", eb), ("BUY", xs_f), ("SELL", xl_f)], 0.0, "STOP", tm[m]
    else:
        xs_f, xl_f = max(0.0, P["close"] - P["ks"]), max(0.0, P["close"] - P["kb"])
        fills, ex, reason, xt = [("SELL", es), ("BUY", eb)], xl_f, "SETTLE", tm[-1]
    pts = credit - (xs_f - xl_f)
    return pts * LOT - costs(P["d"], fills, LOT, ex), reason, xt


def hold_net(P, spp=SPP):
    """No stop at all: held to the NSE close."""
    es, eb = P["s0"] * 0.995 - spp, P["b0"] * 1.005 + spp
    xs, xl = max(0.0, P["close"] - P["ks"]), max(0.0, P["close"] - P["kb"])
    return ((es - eb) - (xs - xl)) * LOT - costs(P["d"], [("SELL", es), ("BUY", eb)], LOT, xl)


def stats(x, dates, lab, mask):
    x = x[mask]
    m = pd.Series(x).groupby(pd.Series(dates[mask]).str[:7]).sum()
    return dict(rule=lab, days=len(x), net=round(x.sum()), max_dd=round(dd(x)), worst_day=round(x.min()), losing_months=int((m < 0).sum()), months=len(m))


def main():
    packs = load_days()
    dates = np.array([P["d"].isoformat() for P in packs])
    print(f"{len(packs)} expiry days {dates[0]} .. {dates[-1]}")
    res = {}
    for nm, v in (("1.5x touch", dict(base=1.5, kind="none")), ("2x touch", dict(base=2.0, kind="none")), ("2.5x touch", dict(base=2.5, kind="none"))):
        out = [simulate(P, v, SPP) for P in packs]
        res[nm] = (np.array([o[0] for o in out]), np.array([o[1] == "STOP" for o in out]), np.array([o[2] for o in out]))
    for base in (1.5, 2.0, 2.5):
        for consec in (1, 2):
            nm = f"{base:g}x close{'' if consec == 1 else f' x{consec}'}"
            out = [sim_close(P, base, consec) for P in packs]
            res[nm] = (np.array([o[0] for o in out]), np.array([o[1] == "STOP" for o in out]), np.array([o[2] for o in out]))
    hold = np.array([hold_net(P) for P in packs])

    periods = [("2019 - Nov 2026", dates >= "2019"), ("2019-22", (dates >= "2019") & (dates < "2023")), ("2023 - Nov 2026", dates >= "2023")]
    for y in range(2019, 2027):
        periods.append((str(y), (dates >= str(y)) & (dates < str(y + 1))))
    last = pd.Timestamp(dates[-1])
    for mths in (6, 12, 24):
        periods.append((f"last {mths} months", dates >= (last - pd.DateOffset(months=mths)).strftime("%Y-%m-%d")))
    rows = []
    for per, mk in periods:
        for nm, (x, st, _) in res.items():
            r = stats(x, dates, nm, mk)
            r.update(period=per, stops=int(st[mk].sum()), stop_pct=round(100 * st[mk].mean(), 1))
            rows.append(r)
    T = pd.DataFrame(rows)[["period", "rule", "days", "net", "max_dd", "worst_day", "stops", "stop_pct", "losing_months", "months"]]

    # anatomy of the stops at 1.5x and 2x
    A = []
    for nm in ("1.5x touch", "2x touch"):
        x, st, xt = res[nm]
        for per, mk in periods[:3] + periods[-3:]:
            s = st & mk
            if not s.any():
                continue
            false_alarm = s & (hold > 0)               # holding to the close would have been a win
            A.append(dict(rule=nm, period=per, stops=int(s.sum()), stop_loss_total=round(x[s].sum()), avg_stop_loss=round(x[s].mean()),
                          false_alarms=int(false_alarm.sum()), false_alarm_pct=round(100 * false_alarm.sum() / s.sum()),
                          cost_of_false_alarms_vs_holding=round((x[false_alarm] - hold[false_alarm]).sum()),
                          real_losers=int((s & (hold <= 0)).sum()), saved_vs_holding_on_real_losers=round((x[s & (hold <= 0)] - hold[s & (hold <= 0)]).sum()),
                          stops_before_11_15=int((s & (xt < 675)).sum()), stops_before_10_45=int((s & (xt < 645)).sum()),
                          median_stop_time=hhmm(int(np.median(xt[s])))))
    A = pd.DataFrame(A)
    x15, s15, _ = res["1.5x touch"]
    x2, s2, _ = res["2x touch"]
    only15 = s15 & ~s2
    D = pd.DataFrame(dict(
        what=["days only 1.5x stops (2x survives)", "  of them 2x ends a winner", "  net at 1.5x", "  net at 2x", "days both stop", "  net at 1.5x", "  net at 2x"],
        value=[int(only15.sum()), int((only15 & (x2 > 0)).sum()), round(x15[only15].sum()), round(x2[only15].sum()), int((s15 & s2).sum()),
               round(x15[s15 & s2].sum()), round(x2[s15 & s2].sum())]))
    with pd.ExcelWriter(Path(__file__).resolve().parents[1] / "output" / "CCS_R18C_stop_reduction.xlsx") as w:
        T.to_excel(w, sheet_name="Stops by period", index=False)
        A.to_excel(w, sheet_name="Stop anatomy", index=False)
        D.to_excel(w, sheet_name="1.5x vs 2x days", index=False)
    pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_rows", 200)
    for per in ("2019 - Nov 2026", "2019-22", "2023 - Nov 2026", "last 12 months", "last 24 months", "2026"):
        print("\n" + per)
        print(T[T.period == per].drop(columns="period").to_string(index=False))
    print("\nANATOMY\n", A.to_string(index=False))
    print("\n", D.to_string(index=False))


if __name__ == "__main__":
    main()
