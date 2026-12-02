"""Expiry-day call credit spread engine.

For one expiry day and entry time: pick the strikes (premium rule or ATM + k x straddle), take the entry prices (StockMock
convention: OPEN of the entry minute), then walk the 1-minute candles from the next minute: stop first, then target; exit at
the OPEN of the exit minute (15:15 or 15:29) or hold to expiry and settle at NSE's official close. All variants share the same
strike pick and price arrays, so the whole grid runs from one pass over the data."""
from datetime import date, datetime, time, timedelta

import numpy as np
import pandas as pd

from ccs import config as C
from ccs.calendar import cache_file, contract_key, lot_size
from ccs.pricing import candles, entry_price

OK_QUALITY = ("EXACT", "FFILL")


def call_strikes(day):
    """Strikes of the calls downloaded for this expiry day (cache folders NIFTY_<day>_<k>CE with a file for the day)."""
    pre = f"{C.INDEX}_{day.isoformat()}_"
    out = []
    for p in C.CACHE_DIR.glob(pre + "*CE"):
        if (p / f"{day.isoformat()}.csv").exists():
            out.append(int(p.name[len(pre):-2]))
    return sorted(out)


def nearest_strike(x):
    return int(round(x / C.STRIKE_STEP) * C.STRIKE_STEP)


def pick_premium(day, t, strikes, sell_p=None, buy_p=None, width=None, max_width=None):
    """Sell the call closest to sell_p (default SELL_PREMIUM); buy the call closest to buy_p (BUY_PREMIUM) above it
    (HEDGE_ABOVE_SOLD), or - with `width` - the call exactly `width` points above the sold one.
    Only prices of quality EXACT / FFILL (traded within STALE_WARN_MIN minutes) count."""
    sell_p = C.SELL_PREMIUM if sell_p is None else sell_p
    buy_p = C.BUY_PREMIUM if buy_p is None else buy_p
    px = {}
    for k in strikes:
        p, q, _ = entry_price(contract_key(day, k, "CE"), day, t)
        if p is not None and q in OK_QUALITY and p > 0:
            px[k] = p
    if not px:
        return None, "no priced calls"
    sell = min(px, key=lambda k: (abs(px[k] - sell_p), -k))
    if width:
        if sell + width not in px:
            return None, f"hedge {sell + width} not downloaded / not priced"
        return (sell, sell + width), ""
    above = {k: p for k, p in px.items() if k > sell} if C.HEDGE_ABOVE_SOLD else px
    if not above:
        return None, "no priced call above the sold strike"
    buy = min(above, key=lambda k: (abs(above[k] - buy_p), k))
    note = "same-strike pick moved up" if C.HEDGE_ABOVE_SOLD and min(px, key=lambda k: (abs(px[k] - buy_p), k)) == sell else ""
    if max_width and buy - sell > max_width:            # hedge-distance cap: the farthest priced strike within max_width points
        within = [k for k in above if k - sell <= max_width]
        if within:
            buy = max(within)
            note = (note + "; " if note else "") + f"CAPPED hedge at +{buy - sell} pts"
        else:
            return None, f"no priced hedge within {max_width} pts"
        return (sell, buy), note
    if abs(px[buy] - buy_p) > max(1.0, 0.5 * buy_p):
        note = (note + "; " if note else "") + f"HEDGE_OFF hedge {px[buy]:.2f} vs target {buy_p:g} (strike band)"
    return (sell, buy), note


def pick_otm(day, t, strikes, otm_pct, buy_p=None, width=None):
    """Sell the first downloaded, priced call at or above spot x (1 + otm_pct/100); hedge as in pick_premium."""
    spot = entry_price(C.SPOT_KEY, day, t)[0]
    if spot is None:
        return None, "no index price"
    target = spot * (1 + otm_pct / 100)
    px = {}
    for k in strikes:
        p, q, _ = entry_price(contract_key(day, k, "CE"), day, t)
        if p is not None and q in OK_QUALITY and p > 0:
            px[k] = p
    cand = [k for k in px if k >= target]
    if not cand:
        return None, "no priced call above the target distance"
    sell = min(cand)
    if width:
        return ((sell, sell + width), "") if sell + width in px else (None, f"hedge {sell + width} not downloaded / not priced")
    buy_p = C.BUY_PREMIUM if buy_p is None else buy_p
    above = {k: p for k, p in px.items() if k > sell}
    if not above:
        return None, "no priced call above the sold strike"
    buy = min(above, key=lambda k: (abs(above[k] - buy_p), k))
    note = f"HEDGE_OFF hedge {px[buy]:.2f} vs target {buy_p:g} (strike band)" if abs(px[buy] - buy_p) > max(1.0, 0.5 * buy_p) else ""
    return (sell, buy), note


def pick_sp(day, t, v):
    spot, q, _ = entry_price(C.SPOT_KEY, day, t)
    if spot is None:
        return None, "no index price"
    a = nearest_strike(spot)
    ce = entry_price(contract_key(day, a, "CE"), day, t)[0]
    pe = entry_price(contract_key(day, a, "PE"), day, t)[0]
    if ce is None or pe is None:
        return None, "no ATM straddle price"
    sp = ce + pe
    ks = nearest_strike(a + v["sell_sp_mult"] * sp)
    kb = max(nearest_strike(a + v["buy_sp_mult"] * sp), ks + C.STRIKE_STEP)
    return (ks, kb), f"SP {sp:.2f}"


def leg_arrays(day, k, t, key=None):
    """open, high, low, close per minute from the entry minute to 15:29 (no trade in a minute = last close carried)."""
    df = candles(key or contract_key(day, k, "CE"), day)
    start = datetime.combine(day, datetime.strptime(t, "%H:%M").time())
    idx = pd.date_range(start, datetime.combine(day, time(15, 29)), freq="1min")
    if df is None or not len(df):
        return idx, None
    d = df.reindex(idx)
    prev = df[df.index < start]
    close = d.close.copy()
    if pd.isna(close.iloc[0]) and len(prev):
        close.iloc[0] = prev.close.iloc[-1]
    close = close.ffill().bfill()
    return idx, dict(o=d.open.fillna(close).values, h=d.high.fillna(close).values, l=d.low.fillna(close).values, c=close.values)


def stt_sell_pct(day):
    return next(p for last, p in C.STT_SELL_HISTORY if day <= date.fromisoformat(last))


def costs(day, fills, qty, exercised_value=0.0):
    k = C.COSTS
    sell = sum(p * qty for s, p in fills if s == "SELL")
    buy = sum(p * qty for s, p in fills if s == "BUY")
    brk = k["brokerage_per_order"] * len(fills)
    exch = (sell + buy) * k["exch_txn_pct"] / 100
    sebi = (sell + buy) * k["sebi_per_crore"] / 1e7
    gst = (brk + exch + sebi) * k["gst_pct"] / 100
    return (brk + exch + sebi + gst + sell * stt_sell_pct(day) / 100 + buy * k["stamp_buy_pct"] / 100
            + exercised_value * qty * k["stt_exercise_pct"] / 100)


class Day:
    """Everything one expiry day needs, loaded once."""

    def __init__(self, day, settle_close=None, qty=None):
        self.day, self.qty, self.close = day, (qty or lot_size(day)), settle_close
        self.strikes = call_strikes(day)
        self.legs = {}          # (t, rule) -> dict or None

    def setup(self, t, v):
        key = (t, v["strikes"], v.get("sell_premium"), v.get("buy_premium"), v.get("width"), v.get("sell_sp_mult"), v.get("buy_sp_mult"),
               v.get("otm_pct"), v.get("min_otm_pct"), v.get("min_otm_if_up"), v.get("max_width"))
        if key in self.legs:
            return self.legs[key]
        if v["strikes"] == "premium":
            pick, note = pick_premium(self.day, t, self.strikes, v.get("sell_premium"), v.get("buy_premium"), v.get("width"), v.get("max_width"))
            mo = v.get("min_otm_pct")
            if pick and mo:                                   # minimum distance: move the sold call out if it is too close to spot
                spot = entry_price(C.SPOT_KEY, self.day, t)[0]
                o915 = entry_price(C.SPOT_KEY, self.day, "09:15")[0]
                applies = spot is not None and (not v.get("min_otm_if_up") or (o915 is not None and spot > o915))
                if applies and pick[0] < spot * (1 + mo / 100):
                    pick2, note2 = pick_otm(self.day, t, self.strikes, mo, v.get("buy_premium"), v.get("width"))
                    if pick2:
                        pick, note = pick2, (note2 + "; " if note2 else "") + f"MOVED_OUT to >= {mo}% above spot"
        elif v["strikes"] == "otm":
            pick, note = pick_otm(self.day, t, self.strikes, v["otm_pct"], v.get("buy_premium"), v.get("width"))
        else:
            pick, note = pick_sp(self.day, t, v)
        out = None
        if pick:
            ks, kb = pick
            (s0, qs, ms), (b0, qb, mb) = (entry_price(contract_key(self.day, k, "CE"), self.day, t) for k in pick)
            idx, S = leg_arrays(self.day, ks, t)
            _, B = leg_arrays(self.day, kb, t)
            if None in (s0, b0) or S is None or B is None:
                note = (note + "; " if note else "") + "a leg has no price"
            elif s0 - b0 <= 0:
                note = (note + "; " if note else "") + f"no credit ({s0:.2f} - {b0:.2f})"
            else:
                spot = entry_price(C.SPOT_KEY, self.day, t)[0]
                _, I = leg_arrays(self.day, 0, t, key=C.SPOT_KEY)
                out = dict(ks=ks, kb=kb, s0=s0, b0=b0, qs=qs, qb=qb, idx=idx, S=S, B=B, I=I, spot=spot, note=note)
        self.legs[key] = out if out else (note or "no trade")
        return self.legs[key]

    def run(self, t, vname, exit_mode, target_pct, slip_pct=None, slip_pts=None):
        """One trade. vname = a name in VARIANTS or a variant dict (with 'label'). Returns a dict (or a dict with skip=reason).
        Stop bases: net (spread loss vs the filled credit), short (short call vs its filled price), index (NIFTY's minute high reaches
        the sold strike - index_buffer; exit at the minute's closes), none (no stop: the hedge caps the loss)."""
        v = C.VARIANTS[vname] if isinstance(vname, str) else vname
        vname = vname if isinstance(vname, str) else v.get("label", "custom")
        L = self.setup(t, v)
        base = dict(expiry=self.day.isoformat(), entry_time=t, variant=vname, exit_mode=exit_mode,
                    target_pct=target_pct if target_pct else 0, lot=self.qty)
        if not isinstance(L, dict):
            return dict(base, skip=L)
        sp = C.SLIPPAGE_PCT if slip_pct is None else slip_pct
        s0, b0, S, B, idx = L["s0"], L["b0"], L["S"], L["B"], L["idx"]
        spp = C.SLIPPAGE_PTS if slip_pts is None else slip_pts     # extra points against us on every fill (sensitivity)
        es, eb = s0 * (1 - sp / 100) - spp, b0 * (1 + sp / 100) + spp   # entry fills after slippage
        credit = es - eb                                        # stops / targets are measured on the filled credit (StockMock)
        last = len(idx) - 1                                     # 15:29
        xpos = {"15:15": int(np.where(idx.time == time(15, 15))[0][0]), "15:29": last, "settle": last + 1}[exit_mode]
        rng = slice(1, xpos)                                    # checks on minutes after entry, before the exit minute
        hi = C.STOP_CHECK == "high"
        sv, bv = (S["h"][rng], B["h"][rng]) if hi else (S["c"][rng], B["c"][rng])
        hit = np.zeros(len(sv), dtype=int)                      # 0 none, 1 stop, 2 target
        if v["stop_basis"] == "net":
            stop = (credit - (sv - bv)) <= -v["stop_mult"] * credit
        elif v["stop_basis"] == "short":
            stop = S["h"][rng] >= v["stop_mult"] * es
        elif v["stop_basis"] == "index":
            if L["I"] is None:
                return dict(base, skip="no index candles for the index stop")
            stop = L["I"]["h"][rng] >= L["ks"] - v.get("index_buffer", 0)
        else:
            stop = np.zeros(len(sv), bool)
        tgt = (credit - (S["c"][rng] - B["c"][rng])) >= (target_pct / 100) * credit if target_pct else np.zeros(len(sv), bool)
        hit[tgt] = 2
        hit[stop] = 1
        first = int(np.argmax(hit > 0)) if (hit > 0).any() else None
        exercised = 0.0
        if first is not None:
            i = first + 1
            reason = "STOP" if hit[first] == 1 else "TARGET"
            if reason == "STOP" and v["stop_basis"] == "short":
                xs, xl = max(v["stop_mult"] * es, S["o"][i]), B["c"][i]   # stop order: at the level, or the open if it jumped past
            elif reason == "STOP" and v["stop_basis"] == "index":
                xs, xl = S["c"][i], B["c"][i]                   # exit both legs at the trigger minute's close
            elif reason == "STOP" and C.STOP_FILL == "level":
                xs = S["h"][i] if hi else S["c"][i]             # StockMock books the stop exactly at its level:
                xl = xs - credit * (1 + v["stop_mult"])         # spread value = credit x (1 + stop) (long leg implied)
            elif reason == "STOP" and C.STOP_FILL == "high":
                xs, xl = S["h"][i], B["h"][i]                   # both legs at the minute's high (pessimistic)
            else:
                xs, xl = S["c"][i], B["c"][i]                   # the trigger minute's close
            xtime, fills_exit = idx[i], True
        elif exit_mode == "settle":
            if self.close is None:
                return dict(base, skip="no NSE close for settlement")
            reason, xtime = "SETTLE", idx[last]
            xs, xl = max(0.0, self.close - L["ks"]), max(0.0, self.close - L["kb"])
            exercised, fills_exit = xl, False
        else:
            reason, xtime = "TIME", idx[xpos]
            xs, xl = S["o"][xpos], B["o"][xpos]
            fills_exit = True
        xsp = sp if (fills_exit and C.EXIT_SLIPPAGE) else 0.0
        xs_f, xl_f = xs * (1 + xsp / 100), xl * (1 - xsp / 100)
        if fills_exit and spp:
            xs_f, xl_f = xs_f + spp, max(0.0, xl_f - spp)
        pts = credit - (xs_f - xl_f)
        fills = [("SELL", es), ("BUY", eb)] + ([("BUY", xs_f), ("SELL", xl_f)] if fills_exit else [])
        cost = costs(self.day, fills, self.qty, exercised)
        upto = (first + 2) if first is not None else min(xpos, last) + 1
        worst = float((credit - (S["c"][1:upto] - B["c"][1:upto])).min()) if upto > 1 else 0.0
        return dict(base, sell_strike=L["ks"], buy_strike=L["kb"], spot_entry=L["spot"], sell_entry=s0, buy_entry=b0,
                    credit_pts=round(credit, 2), sell_otm_pts=None if L["spot"] is None else round(L["ks"] - L["spot"], 1),
                    entry_quality=f"{L['qs']}/{L['qb']}", exit_time=str(xtime)[11:16], exit_reason=reason,
                    sell_exit=round(xs, 2), buy_exit=round(xl, 2), pnl_pts=round(pts, 2), gross_rs=round(pts * self.qty, 2),
                    cost_rs=round(cost, 2), net_rs=round(pts * self.qty - cost, 2), worst_mark_pts=round(worst, 2),
                    settle_close=self.close if exit_mode == "settle" else None, pick_note=L.get("note", ""))
