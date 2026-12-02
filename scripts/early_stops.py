#!/usr/bin/env python3
"""First-hour stops of a variant (default R20): when stops happen, whether early-stopped trades would have recovered, other entry times,
and ways to handle the first hour (wider / tighter early stop, enter at 10:15 only after a 15-minute fall else at 11:00, delayed entry
only if NIFTY has not risen since 10:15, one re-entry after an early stop). Offline, lot 65, hold to expiry.
  -> output/CCS_early_stops.xlsx       python scripts/early_stops.py [--variant R20] [--slip 0.25]"""
import argparse
import importlib.util
import sys
from datetime import date, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from ccs import config as C  # noqa: E402
from ccs.calendar import weekly_expiries  # noqa: E402
from ccs.engine import Day, costs  # noqa: E402
from ccs.nse_close import load_closes  # noqa: E402
from ccs.pricing import entry_price  # noqa: E402

_spec = importlib.util.spec_from_file_location("isig", Path(__file__).with_name("intraday_signals.py"))
isig = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(isig)
stats = isig.stats
FIRST, LAST, LOT = date(2019, 2, 14), date(2026, 11, 30), 65
TIMES = ["10:15", "10:30", "10:45", "11:00", "11:15", "11:30", "12:00"]


def sim(D, L, slip, start=0, stop_fn=None, no_stop=False):
    """Hold-to-expiry trade on setup L entered at array index `start` (prices: L's entry prices at 0, else the open of that minute).
    stop_fn(i) -> stop multiple at minute i (default the variant's)."""
    S, B, idx = L["S"], L["B"], L["idx"]
    sm = C.VARIANTS[D.vname]["stop_mult"]
    s0, b0 = (L["s0"], L["b0"]) if start == 0 else (S["o"][start], B["o"][start])
    es, eb = s0 * (1 - C.SLIPPAGE_PCT / 100) - slip, b0 * (1 + C.SLIPPAGE_PCT / 100) + slip
    credit = es - eb
    if credit <= 0:
        return None
    last = len(idx) - 1
    why = "SETTLE"
    if not no_stop:
        for i in range(start + 1, last + 1):
            m = stop_fn(i) if stop_fn else sm
            if S["h"][i] >= m * es:
                xs, xl, why, xt = max(m * es, S["o"][i]), B["c"][i], "STOP", idx[i]
                break
    if why == "SETTLE":
        xs, xl = max(0.0, D.close - L["ks"]), max(0.0, D.close - L["kb"])
        pts, cost, xt = credit - (xs - xl), costs(D.day, [("SELL", es), ("BUY", eb)], D.qty, xl), idx[last]
    else:
        xs_f, xl_f = xs + slip, max(0.0, xl - slip)
        pts = credit - (xs_f - xl_f)
        cost = costs(D.day, [("SELL", es), ("BUY", eb), ("BUY", xs_f), ("SELL", xl_f)], D.qty)
    return dict(expiry=D.day.isoformat(), net_rs=pts * D.qty - cost, exit_reason=why, exit_time=str(xt)[11:16], entry_time=str(idx[start])[11:16],
                sold_strike=L["ks"], credit_pts=round(credit, 2))


def pos(idx, hhmm):
    w = np.where(idx.time == time(*map(int, hhmm.split(":"))))[0]
    return int(w[0]) if len(w) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="R20")
    ap.add_argument("--slip", type=float, default=0.25)
    a = ap.parse_args()
    C.STOP_FILL = "close"
    closes = load_closes()
    days = [d for d in weekly_expiries(FIRST, LAST) if d < date.today()]
    n_months = (days[-1].year - days[0].year) * 12 + days[-1].month - days[0].month + 1
    v = C.VARIANTS[a.variant]
    rows = {k: [] for k in ["base", "nostop"] + [f"entry {t}" for t in TIMES[1:]] +
            ["early stop 2x until 11:15", "early stop 2.5x until 11:15", "early stop 1.25x until 11:15", "no stop until 10:45",
             "10:15 only after a 15-min fall, else 11:00", "delayed 10:30 if NIFTY not up since 10:15", "delayed 10:45 if NIFTY not up since 10:15",
             "delayed 11:00 if NIFTY not up since 10:15", "re-enter at 11:15 after a stop before 11:15", "re-enter at 11:30 after a stop before 11:15"]}
    hedge_off = {t: 0 for t in TIMES}
    for d in days:
        D = Day(d, closes.get(d), qty=LOT)
        D.vname = a.variant
        if not D.strikes or D.close is None:
            continue
        Ls = {}
        for t in TIMES:
            L = D.setup(t, v)
            if isinstance(L, dict):
                Ls[t] = L
                hedge_off[t] += "HEDGE_OFF" in (L.get("note") or "")
        L = Ls.get("10:15")
        if L is None:
            continue
        idx = L["idx"]
        p1115 = pos(idx, "11:15")
        b = sim(D, L, a.slip)
        if b is None:
            continue
        rows["base"].append(b)
        rows["nostop"].append(sim(D, L, a.slip, no_stop=True))
        for t in TIMES[1:]:
            if t in Ls:
                r = sim(D, Ls[t], a.slip)
                if r:
                    rows[f"entry {t}"].append(r)
        for lab, m in (("early stop 2x until 11:15", 2.0), ("early stop 2.5x until 11:15", 2.5), ("early stop 1.25x until 11:15", 1.25)):
            r = sim(D, L, a.slip, stop_fn=lambda i, m=m: m if i < p1115 else v["stop_mult"])
            if r:
                rows[lab].append(r)
        p1045 = pos(idx, "10:45")
        r = sim(D, L, a.slip, stop_fn=lambda i: 99.0 if i < p1045 else v["stop_mult"])
        if r:
            rows["no stop until 10:45"].append(r)
        # 10:15 only after a 15-minute fall of NIFTY (10:00 -> 10:15), else a fresh trade at 11:00
        s1000, s1015 = entry_price(C.SPOT_KEY, d, "10:00")[0], L["spot"]
        if s1000 is not None and s1015 is not None:
            if s1015 < s1000:
                rows["10:15 only after a 15-min fall, else 11:00"].append(b)
            elif "11:00" in Ls:
                r = sim(D, Ls["11:00"], a.slip)
                if r:
                    rows["10:15 only after a 15-min fall, else 11:00"].append(r)
        # delayed entry on the 10:15 strikes only if NIFTY is not above its 10:15 level
        I = L.get("I")
        if I is not None:
            for tt in ("10:30", "10:45", "11:00"):
                j = pos(idx, tt)
                if j is not None and I["o"][j] <= s1015:
                    r = sim(D, L, a.slip, start=j)
                    if r:
                        rows[f"delayed {tt} if NIFTY not up since 10:15"].append(r)
        # one re-entry after an early stop
        for tt in ("11:15", "11:30"):
            tot = dict(b)
            if b["exit_reason"] == "STOP" and b["exit_time"] < "11:15" and tt in Ls:
                r2 = sim(D, Ls[tt], a.slip)
                if r2:
                    tot["net_rs"] = b["net_rs"] + r2["net_rs"]
            rows[f"re-enter at {tt} after a stop before 11:15"].append(tot)
    B = pd.DataFrame(rows["base"])
    N = pd.DataFrame(rows["nostop"])
    # 1 stop timing
    st = B[B.exit_reason == "STOP"].copy()
    st["window"] = pd.cut(st.exit_time.map(lambda x: int(x[:2]) * 60 + int(x[3:])), [0, 630, 675, 735, 795, 1000],
                          labels=["10:16-10:30", "10:31-11:15", "11:16-12:15", "12:16-13:15", "13:16-15:29"])
    st = st.merge(N[["expiry", "net_rs"]].rename(columns={"net_rs": "no_stop_net_rs"}), on="expiry")
    TW = st.groupby("window", observed=True).agg(stops=("net_rs", "size"), loss_rs=("net_rs", "sum"), avg_loss_rs=("net_rs", "mean"),
                                                no_stop_would_make_rs=("no_stop_net_rs", "sum"),
                                                would_expire_profitably=("no_stop_net_rs", lambda s: int((s > 0).sum()))).round(0).reset_index()
    # 2-3 rules
    out = []
    for k, r in rows.items():
        if k == "nostop":
            lab = "no stop at all (hold everything to expiry)"
        elif k == "base":
            lab = f"{a.variant} at 10:15 (base)"
        else:
            lab = k
        t = pd.DataFrame(r)
        if not len(t):
            continue
        s = stats(t, n_months)
        s.update(rule=lab, stops=int((t.exit_reason == "STOP").sum()),
                 stops_before_1115=int(((t.exit_reason == "STOP") & (t.exit_time < "11:15")).sum()))
        out.append(s)
    R = pd.DataFrame(out)
    b0 = R[R.rule.str.endswith("(base)")].iloc[0]
    R["net_vs_base"] = R.net_rs - b0.net_rs
    R["dd_vs_base"] = R.max_dd_rs - b0.max_dd_rs
    R["better_all_periods"] = (R.net_2019_20 >= b0.net_2019_20) & (R.net_2021_23 >= b0.net_2021_23) & (R.net_2024_26 >= b0.net_2024_26)
    cols = ["rule", "trades", "net_rs", "net_vs_base", "max_dd_rs", "dd_vs_base", "dd_pct_cap", "month_pct_cap", "win_pct", "stops", "stops_before_1115",
            "net_2019_20", "net_2021_23", "net_2024_26", "better_all_periods"]
    R = R[cols]
    # days the 10:15 trade was stopped before 11:15: what other entries made
    early = set(st[st.exit_time < "11:15"].expiry)
    E = [dict(rule="10:15 (base)", days=len(early), net_rs=round(B[B.expiry.isin(early)].net_rs.sum()))]
    for t in TIMES[1:]:
        x = pd.DataFrame(rows[f"entry {t}"])
        x = x[x.expiry.isin(early)]
        E.append(dict(rule=f"entry {t}", days=len(x), net_rs=round(x.net_rs.sum()), stops=int((x.exit_reason == "STOP").sum())))
    E = pd.DataFrame(E)
    path = C.OUTPUT_DIR / "CCS_early_stops.xlsx"
    with pd.ExcelWriter(path) as w:
        pd.DataFrame({"Read me": [f"First-hour stops of {a.variant}, {days[0]} .. {days[-1]}, lot {LOT}, hold to expiry, {a.slip} pt slippage, ₹85,000 capital per lot. "
                                  "Entry at another time = fresh strikes picked at that time (sell ~₹20 / buy ~₹1.5). Hedge-off counts (no strike near ₹1.5 in the "
                                  f"downloaded band): {hedge_off}. Rules chosen on the same data."]}).to_excel(w, sheet_name="Read me", index=False)
        TW.to_excel(w, sheet_name="1 stop timing", index=False)
        R.to_excel(w, sheet_name="2-3 entry times and rules", index=False)
        E.to_excel(w, sheet_name="early-stop days", index=False)
        st.to_excel(w, sheet_name="stopped trades", index=False)
    pd.set_option("display.width", 300)
    pd.set_option("display.max_colwidth", 50)
    print(TW.to_string(index=False))
    print(R.to_string(index=False))
    print(E.to_string(index=False))
    print("hedge_off by entry time:", hedge_off)
    print(f"saved {path}")


if __name__ == "__main__":
    main()
