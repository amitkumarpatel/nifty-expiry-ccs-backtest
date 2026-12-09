#!/usr/bin/env python3
"""
NIFTY expiry-day call credit spread - CHAT HELPER for any AI assistant with a Python tool (Claude, ChatGPT, Gemini ...).
Forward-test helper (the user places every order): it never places orders.

Standalone: Python standard library only, no internet. The rule values are built in (CONFIG below, written by
skills/expiry_ccs_chat/build_chat_skill.py from the backtest repo's ccs/config.py). The user supplies the option chain
(pasted text or a screenshot read by the assistant). Every result ends with a journal line to keep, because a chat keeps no files.

Run it as a command (python3 ccs_chat.py pick --chain chain.csv ...) or, in a notebook-style Python tool, with:
  import runpy, sys; sys.argv = ["ccs_chat.py", "pick", "--chain", "chain.csv", "--spot", "25379"]; runpy.run_path("ccs_chat.py", run_name="__main__")

Commands
  rules                                          the rule and the built-in values
  expiries [--from D] [--n 12] [--holiday D] [--ics FILE]   upcoming weekly expiry days; --ics writes calendar reminders
  pick     --chain FILE|- [--spot S] [--expiry D] [--time HH:MM] [--vix-prev V --vix-week-ago W | --vix-5d-chg PCT] [--call-0920 P]
                                                 strikes, prices, credit, stop, the two shadow lines (shadow stop, capped hedge), orders, journal line
  stop     --fill X                              stop trigger and stop-limit price from the actual sold-call fill (+ the shadow level)
  log      --row "<journal line>" --set field=value [--set ...]   fill in journal fields (09:20 price, VIX change, first 1.5x / 2x times ...)
  close    --row "<journal line>" (--stopped --exit-sold A --exit-hedge B [--exit-time T] [--shadow-hedge-exit P] | --settle NSE_CLOSE)
           [--fill-sold X --fill-hedge Y] [--sold-high H] [--first-15x-time T] [--first-2x-time T] [--hedge-at-shadow P]
                                                 result of a trade (net of approximate costs), its shadows when known, updated journal line
  shadow   --row "<closed journal line>" [--settle NSE_CLOSE] [--sold-high H] [--first-15x-time T] [--first-2x-time T] [--hedge-at-shadow P] [--shadow-hedge-exit P]
                                                 shadow results added later (shadow stop: NSE close / sold-call high / time; capped hedge: its price at the stop)
  account  --rows FILE|-                         closed journal lines -> net, drawdown vs the review line, fill costs, both shadows
Chain: CSV with a header containing strike and any of ce_bid, ce_ask, ce_ltp (or bid, ask, ltp / price). Calls of the
expiry being traded only; from about the money up to ~800 points above.
"""
import argparse
import csv
import datetime as dt
import io
import json
import math
import sys

# ---- BUILT-IN VALUES (generated - do not edit by hand; rebuild with build_chat_skill.py) ----
CONFIG = json.loads(r'''__CONFIG_JSON__''')
# ---- end of generated values ----
C = CONFIG
JOURNAL_COLS = ["date", "expiry", "entry_time", "nifty", "sold_strike", "sold_px", "sold_bid_ask", "hedge_strike", "hedge_px", "hedge_bid_ask",
                "width", "credit_pts", "lot", "stop_trigger", "stop_limit", "max_loss_rs", "fill_sold", "fill_hedge", "exit_reason", "exit_time",
                "exit_sold", "exit_hedge", "settle_close", "net_rs", "notes",
                # shadow-log columns (added 5-Dec-2026; old 25-column lines still read)
                "dist_pct", "vix_5d_chg_pct", "call_0920", "first_15x_time", "first_2x_time", "sold_high", "shadow_stop_net",  # shadow_stop_net = was shadow_2x_net (2x shadow until 8-Dec-2026, 1.5x after)
                # second shadow (added 5-Dec-2026): the same trade with the hedge no more than shadow_hedge_cap points above the sold call
                "shadow_hedge_strike", "shadow_hedge_px", "shadow_hedge_exit", "shadow_hedge_net"]


def d(s):
    return dt.date.fromisoformat(str(s)[:10])


def lot_size(expiry):
    k = expiry.isoformat()
    if k in C["lot_overrides"]:
        return C["lot_overrides"][k]
    return next(q for last, q in C["lot_sizes"] if expiry <= d(last))


def weekday_for(day):
    return next(w for last, w in C["expiry_weekdays"] if day <= d(last))


def is_trading(day, extra=()):
    return day.weekday() < 5 and day.isoformat() not in set(C["holidays"]) | set(C["muhurat_days"]) | set(extra)


def expiries_from(first, n, extra=()):
    out, mon = [], first - dt.timedelta(days=first.weekday())
    while len(out) < n:
        x = mon + dt.timedelta(days=weekday_for(mon + dt.timedelta(days=3)))
        while not is_trading(x, extra) and x >= mon:
            x -= dt.timedelta(days=1)
        if x >= first and x >= mon:
            out.append(x)
        mon += dt.timedelta(days=7)
    return out


def costs(fills, qty, exercised=0.0):
    k = C["costs"]
    sell = sum(p * qty for s, p in fills if s == "SELL")
    buy = sum(p * qty for s, p in fills if s == "BUY")
    brk = k["brokerage_per_order"] * len(fills)
    exch = (sell + buy) * k["exch_txn_pct"] / 100
    sebi = (sell + buy) * k["sebi_per_crore"] / 1e7
    gst = (brk + exch + sebi) * k["gst_pct"] / 100
    return brk + exch + sebi + gst + sell * C["stt_sell_pct"] / 100 + buy * k["stamp_buy_pct"] / 100 + exercised * qty * k["stt_exercise_pct"] / 100


def read_text(arg):
    """'-' = standard input, else a file path; text with a newline is taken as the data itself (pasted CSV)."""
    if arg == "-":
        return sys.stdin.read()
    if "\n" in arg:
        return arg
    try:
        with open(arg) as fh:
            return fh.read()
    except OSError:
        sys.exit(f"cannot read '{arg}' - save the pasted text to a file and pass its path (or pass '-' and pipe it in)")


def num(v):
    try:
        x = float(str(v).replace(",", "").replace("₹", "").strip())
        return x if x > 0 else None
    except (TypeError, ValueError):
        return None


def read_chain(arg):
    rows = list(csv.DictReader(io.StringIO(read_text(arg).strip())))
    out = {}
    for r in rows:
        r = {str(k).strip().lower(): v for k, v in r.items() if k}
        k = num(r.get("strike") or r.get("strike_price"))
        if not k:
            continue
        bid = num(r.get("ce_bid") or r.get("bid"))
        ask = num(r.get("ce_ask") or r.get("ask"))
        ltp = num(r.get("ce_ltp") or r.get("ltp") or r.get("price") or r.get("ce_price"))
        px, flag = None, ""
        if bid and ask and ask >= bid:
            mid = (bid + ask) / 2
            px = mid
            if ask - bid > max(0.5, C["wide_quote_pct"] / 100 * mid):
                flag = "WIDE"
                if ltp and bid <= ltp <= ask:
                    px = ltp
        elif ltp:
            px, flag = ltp, "LTP only"
        if px:
            out[int(k)] = dict(strike=int(k), bid=bid, ask=ask, ltp=ltp, px=round(px, 2), flag=flag)
    return out


def fq(x):
    return "-" if x is None else f"{x:g}"


def capped_hedge(chain, sell, buy, cap):
    """The shadow trade's hedge: the real hedge if it is within `cap` points of the sold strike, else the highest priced strike within the cap
    (the backtest's max_width rule)."""
    if buy - sell <= cap:
        return buy
    within = [k for k in chain if sell < k <= sell + cap]
    return max(within) if within else None


def print_row(t, title):
    print(title)
    print(",".join(JOURNAL_COLS))
    print(",".join(str(t.get(c, "")) for c in JOURNAL_COLS))


def cmd_rules(a):
    v = C["rule"]
    sh = C.get("shadow_stop_mult")
    lines = [
        f"NIFTY weekly expiry day only: {['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'][weekday_for(dt.date.today())]} now "
        f"(Thursday until Aug-2025); a holiday moves it to the previous trading day.",
        f"At {C['entry_time']}: SELL 1 lot of the call priced closest to Rs {v['sell_premium']:g}; BUY 1 lot of the call priced closest to Rs "
        f"{v['buy_premium']:g} above it" + (f", never more than {v['max_width']} points above the sold strike" if v.get("max_width") else "") + ".",
        "Order: buy the hedge first, then sell the call (limit orders near the mid). Never sell without the hedge.",
        f"Stop: buy back both legs when the sold call trades at {v['stop_mult']}x its sale price (stop-limit order, limit "
        f"{C['stop_limit_buffer_pct']}% above the trigger).",
    ]
    if sh:
        lines.append(f"Shadow log only: the same trade with the stop at {sh:g}x (user's decision 9-Dec-2026: live {v['stop_mult']:g}x from the "
                     f"15-Dec-2026 expiry, {sh:g}x logged) - note when the sold call first trades at 1.5x and 2x its fill and its high of the day. "
                     "Never move the real stop; compare after 12-15 expiries.")
    hc = C.get("shadow_hedge_cap")
    if hc:
        lines.append(f"Second shadow (user's decision 5-Dec-2026): the same trade with the hedge no more than {hc} points above the sold call - "
                     "note its price at the pick and, if the stop fills, at that time. Never change the real hedge.")
    lines += [
        "No target. Otherwise hold to expiry (both calls usually expire worthless - no exit orders). No re-entry, no filters, no adjustment.",
        f"1 lot (lot {lot_size(dt.date.today())} now). Capital per lot Rs {C['capital_per_lot']:,} (margin, pledged collateral); pause and review at a "
        f"drawdown of Rs {C['dd_review_rs']:,}." + (f" Forward test from {d(C['forward_start']):%a %d-%b-%Y}." if C.get("forward_start") else ""),
        f"Backtest {C['backtest']}",
    ]
    print(f"Rule {C['rule_name']} (built {C['built']} from the backtest repo)")
    for line in lines:
        print("  " + line)


def cmd_expiries(a):
    first = d(a.from_) if a.from_ else dt.date.today()
    xs = expiries_from(first, a.n, a.holiday)
    last_year = max(h[:4] for h in C["holidays"]) if C["holidays"] else "0"
    print(f"Upcoming weekly expiries from {first} (NSE holiday list built in up to {last_year}):")
    for x in xs:
        warn = f"  <- {x.year} holidays not built in yet: confirm the date" if str(x.year) > last_year else ""
        shifted = "  (moved for a holiday)" if x.weekday() != weekday_for(x) else ""
        print(f"  {x:%a %d-%b-%Y}  lot {lot_size(x)}{shifted}{warn}")
    if a.ics:
        eh, em = map(int, C["entry_time"].split(":"))
        ah, am = map(int, C["alert_time"].split(":"))
        lead = (eh * 60 + em) - (ah * 60 + am)
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//expiry-ccs-chat//EN", "CALSCALE:GREGORIAN"]
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        for x in xs:
            st = dt.datetime(x.year, x.month, x.day, eh, em)
            en = st + dt.timedelta(minutes=15)
            lines += ["BEGIN:VEVENT", f"UID:ccs-{x.isoformat()}@expiry-ccs-chat", f"DTSTAMP:{stamp}",
                      f"DTSTART;TZID=Asia/Kolkata:{st:%Y%m%dT%H%M%S}", f"DTEND;TZID=Asia/Kolkata:{en:%Y%m%dT%H%M%S}",
                      f"SUMMARY:{C['rule_name']} expiry-day entry 10:15 (NIFTY {x:%d-%b})",
                      "DESCRIPTION:Open Claude: paste the NIFTY call chain for today's expiry and ask for the R18C pick. Entry at 10:15.",
                      "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{C['rule_name']} entry at {C['entry_time']} - get the call chain ready",
                      f"TRIGGER:-PT{lead}M", "END:VALARM",
                      "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{C['rule_name']} entry in 1 minute", "TRIGGER:-PT1M", "END:VALARM", "END:VEVENT"]
        lines.append("END:VCALENDAR")
        with open(a.ics, "w", newline="") as fh:
            fh.write("\r\n".join(lines) + "\r\n")
        print(f"calendar file with {len(xs)} expiry days (reminders at {C['alert_time']} and 1 minute before the {C['entry_time']} entry, India time) "
              f"written to {a.ics}")


def cmd_pick(a):
    chain = read_chain(a.chain)
    v = C["rule"]
    sh = C.get("shadow_stop_mult")
    if len(chain) < 3:
        sys.exit("Need at least 3 priced call strikes (header: strike,ce_bid,ce_ask,ce_ltp).")
    exp = d(a.expiry) if a.expiry else dt.date.today()
    qty = lot_size(exp)
    sell = min(chain, key=lambda k: (abs(chain[k]["px"] - v["sell_premium"]), -k))
    above = {k: q for k, q in chain.items() if k > sell}
    if not above:
        sys.exit(f"No priced call above {sell} - paste strikes further out of the money.")
    buy = min(above, key=lambda k: (abs(above[k]["px"] - v["buy_premium"]), k))
    notes = []
    if v.get("max_width") and buy - sell > v["max_width"]:
        within = [k for k in above if k - sell <= v["max_width"]]
        if not within:
            sys.exit(f"No priced call within {v['max_width']} points above {sell}.")
        notes.append(f"hedge capped: closest-to-Rs {v['buy_premium']:g} was {buy} (Rs {chain[buy]['px']}), {buy - sell} pts away -> {max(within)}")
        buy = max(within)
    s, b = chain[sell], chain[buy]
    if b["px"] >= s["px"]:
        sys.exit(f"Hedge {buy} (Rs {b['px']}) is not cheaper than the sold call {sell} (Rs {s['px']}) - stale quote? Check the chain.")
    if abs(s["px"] - v["sell_premium"]) > 0.35 * v["sell_premium"]:
        notes.append(f"nearest call to Rs {v['sell_premium']:g} is Rs {s['px']} - follow the rule, but check the chain has every strike")
    if not any(q["px"] <= v["buy_premium"] * 1.5 for q in above.values()):
        notes.append(f"no strike priced near Rs {v['buy_premium']:g} in the paste - add strikes further out")
    hc = C.get("shadow_hedge_cap")
    hk = capped_hedge(chain, sell, buy, hc) if hc else None
    if hc and hk is None:
        notes.append(f"no priced call within {hc} pts above {sell} - no {hc}-pt shadow today")
    if hk and chain[hk]["px"] >= s["px"]:
        notes.append(f"shadow hedge {hk} (Rs {chain[hk]['px']}) is not cheaper than the sold call - stale quote? no {hc}-pt shadow today")
        hk = None
    for q in (s, b) + ((chain[hk],) if hk and hk != buy else ()):
        if q["flag"]:
            notes.append(f"{q['strike']} CE quote {q['flag']} (bid {fq(q['bid'])} / ask {fq(q['ask'])} / ltp {fq(q['ltp'])})")
    credit = s["px"] - b["px"]
    width = buy - sell
    trig = round(v["stop_mult"] * s["px"], 2)
    lim = round(trig * (1 + C["stop_limit_buffer_pct"] / 100), 1)
    ks = sorted(chain)
    i = ks.index(sell)
    print(f"{C['rule_name']} pick - expiry {exp:%a %d-%b-%Y}, lot {qty}" + (f", NIFTY {a.spot:,.2f}" if a.spot else "") + (f", chain at {a.time}" if a.time else ""))
    print("  nearby calls: " + "  ".join(f"{k}:{chain[k]['px']}" for k in ks[max(0, i - 2):i + 6]))
    print(f"  SELL {sell} CE  ~ Rs {s['px']}  (bid {fq(s['bid'])} / ask {fq(s['ask'])})" + (f"  - {sell - a.spot:+.0f} pts ({100 * (sell - a.spot) / a.spot:+.2f}%) from NIFTY" if a.spot else ""))
    print(f"  BUY  {buy} CE  ~ Rs {b['px']}  (bid {fq(b['bid'])} / ask {fq(b['ask'])})  - {width} pts above the sold call")
    print(f"  credit ~ {credit:.2f} pts = Rs {credit * qty:,.0f}; max loss if the stop fails = Rs {(width - credit) * qty:,.0f}")
    print(f"  STOP on the sold call: trigger Rs {trig} (= {v['stop_mult']}x Rs {s['px']}), stop-limit price Rs {lim}  "
          f"-> recompute with the real fill: `stop --fill <price>`")
    if sh:
        print(f"  SHADOW (log only, NOT an order): {sh:g}x level Rs {round(sh * s['px'], 2)} - note the time the sold call first trades there, if it does")
    if hk == buy:
        print(f"  SHADOW hedge <= {hc} pts (log only): the real hedge is already within {hc} pts - the shadow equals the real trade today")
    elif hk:
        h = chain[hk]
        hcr = s["px"] - h["px"]
        print(f"  SHADOW hedge <= {hc} pts (log only, NOT an order): {hk} CE ~ Rs {h['px']} ({hk - sell} pts above) - credit {hcr:.2f} pts, "
              f"max loss if the stop fails Rs {(hk - sell - hcr) * qty:,.0f} (real trade Rs {(width - credit) * qty:,.0f})")
    print("  ORDERS (you place them; limit orders):")
    print(f"    1. BUY  {qty} x NIFTY {exp:%d%b%y} {buy} CE   limit ~ Rs {b['ask'] or b['px']}")
    print(f"    2. SELL {qty} x NIFTY {exp:%d%b%y} {sell} CE  limit ~ Rs {s['bid'] or s['px']} (or mid)")
    print(f"    3. STOP-LOSS BUY {qty} x {sell} CE: trigger Rs {trig}, limit Rs {lim} (if it fills, sell the {buy} CE too"
          + (f"; shadow: note the {hk} CE's price then" if hk and hk != buy else "") + ")")
    print("  then hold to expiry; nothing else unless the stop fills.")
    for n in notes:
        print(f"  NOTE: {n}")
    if a.vix_5d_chg is not None:
        vchg = round(a.vix_5d_chg, 1)
    elif a.vix_prev and a.vix_week_ago:
        vchg = round(100 * (a.vix_prev / a.vix_week_ago - 1), 1)
    else:
        vchg = ""
    row = dict(date=dt.date.today().isoformat(), expiry=exp.isoformat(), entry_time=a.time or C["entry_time"], nifty=a.spot or "",
               sold_strike=sell, sold_px=s["px"], sold_bid_ask=f"{s['bid'] or ''}/{s['ask'] or ''}", hedge_strike=buy, hedge_px=b["px"],
               hedge_bid_ask=f"{b['bid'] or ''}/{b['ask'] or ''}", width=width, credit_pts=round(credit, 2), lot=qty, stop_trigger=trig, stop_limit=lim,
               max_loss_rs=round((width - credit) * qty), notes="; ".join(notes).replace(",", " "),
               dist_pct=round(100 * (sell - a.spot) / a.spot, 2) if a.spot else "", vix_5d_chg_pct=vchg,
               call_0920=a.call_0920 if a.call_0920 is not None else "",
               shadow_hedge_strike=hk or "", shadow_hedge_px=chain[hk]["px"] if hk else "")
    print_row(row, "JOURNAL LINE (keep it; fill fill_sold / fill_hedge with your real fills):")
    todo = [x for x, val in (("call_0920 = the sold call's price at 09:20 (its chart)", row["call_0920"]),
                             ("vix_5d_chg_pct = India VIX change in % (yesterday's close vs five sessions earlier)", vchg)) if val == ""]
    if todo:
        print("LOG once the orders are in (shadow-log items): " + "; ".join(todo) + ' -> log --row "<journal line>" --set field=value')


def cmd_stop(a):
    v = C["rule"]
    trig = round(v["stop_mult"] * a.fill, 2)
    print(f"sold-call fill Rs {a.fill}: stop trigger Rs {trig} ({v['stop_mult']}x), stop-limit price Rs {trig * (1 + C['stop_limit_buffer_pct'] / 100):.1f}. "
          "If the stop-limit does not fill in a fast move, buy back at market at once and sell the hedge.")
    if C.get("shadow_stop_mult"):
        m = C["shadow_stop_mult"]
        print(f"  shadow (log only, not an order): {m:g}x level Rs {round(m * a.fill, 2)}")


def parse_row(line):
    vals = next(csv.reader([line.strip()]))
    if vals and vals[0] == "date":
        sys.exit("paste the data line, not the header")
    return dict(zip(JOURNAL_COLS, vals + [""] * (len(JOURNAL_COLS) - len(vals))))


def cmd_log(a):
    t = parse_row(a.row)
    for kv in a.set:
        if "=" not in kv:
            sys.exit(f"--set needs field=value, got '{kv}'")
        k, val = (x.strip() for x in kv.split("=", 1))
        if k not in JOURNAL_COLS:
            sys.exit(f"unknown field '{k}' - fields: {', '.join(JOURNAL_COLS)}")
        t[k] = val.replace(",", " ")
    print_row(t, "UPDATED JOURNAL LINE:")


def time_col(m):
    """Journal column for the time the sold call first traded at m x its fill."""
    return {1.5: "first_15x_time", 2.0: "first_2x_time"}.get(float(m), "")


def shadow_net(t, fs, fh, qty, settle=None, sold_high=None, first_hit="", hedge_at=None):
    """Net of the shadow trade (same fills, stop at the shadow multiple); (None, reason) when it is not known yet."""
    m, live = C["shadow_stop_mult"], C["rule"]["stop_mult"]
    trig = round(m * fs, 2)
    ks, kb = float(t["sold_strike"]), float(t["hedge_strike"])
    credit = fs - fh
    live_stop = t.get("exit_reason") == "STOP"
    # a tighter shadow is certainly hit when the live stop filled; a wider one only if the sold call got there
    hit = bool(first_hit) or (sold_high is not None and sold_high >= trig) or (m < live and live_stop)
    if hit:
        note = ""
        if hedge_at is not None:
            xh = hedge_at
        elif live_stop and num(t.get("exit_hedge")) is not None:
            xh, note = float(t["exit_hedge"]), f" (ESTIMATED: hedge at its {live:g}x-stop sale price; pass --hedge-at-shadow for its price then)"
        elif m < live:
            xh, note = fh, " (ESTIMATED: hedge at its entry price; pass --hedge-at-shadow for its price then)"
        else:
            xh, note = 0.0, " (hedge price then unknown, taken as 0; pass --hedge-at-shadow)"
        pts = credit - (trig - xh)
        net = pts * qty - costs([("SELL", fs), ("BUY", fh), ("BUY", trig), ("SELL", xh)], qty)
        when = f" at {first_hit}" if first_hit else ""
        return net, f"{m:g}x reached{when}: bought back at {trig} (assumed at the level), hedge {xh}{note}"
    if m < live and sold_high is None and not first_hit:
        return None, f"needs the sold call's high after entry (--sold-high) to know whether it reached {m:g}x ({trig})"
    if settle is None:
        return None, f"the sold call did not reach {m:g}x ({trig}) yet - needs NSE's closing value"
    xs, xb = max(0.0, settle - ks), max(0.0, settle - kb)
    net = (credit - (xs - xb)) * qty - costs([("SELL", fs), ("BUY", fh)], qty, xb)
    return net, f"{m:g}x never reached: held to expiry, NSE close {settle} (sold call {xs:.2f} / hedge {xb:.2f} at settlement)"


def hedge_shadow_net(t, fs, fh, qty, settle=None, exit_px=None):
    """Net of the capped-hedge shadow: the same sold call, fills and exit as the real trade, but the hedge in shadow_hedge_strike.
    Its entry price = its chain price at the pick + the real hedge's fill-minus-chain difference (same execution).
    Returns (net, text, estimated); net None when it cannot be worked out yet."""
    hk, hp = num(t.get("shadow_hedge_strike")), num(t.get("shadow_hedge_px"))
    if not hk or not hp:
        return None, "no shadow hedge in this journal line (`pick` logs it from 5-Dec-2026)", False
    ks, kb = float(t["sold_strike"]), float(t["hedge_strike"])
    same = int(hk) == int(kb)
    real_px = num(t.get("hedge_px"))
    entry = fh if same else max(0.05, round(hp + (fh - real_px if real_px else 0.0), 2))
    credit = fs - entry
    if t.get("exit_reason") == "STOP":
        xs, xh = float(t["exit_sold"]), float(t["exit_hedge"])
        est = False
        if same:
            xb = xh
        elif exit_px is not None:
            xb = exit_px
        else:   # estimate: its rise lies between the sold call's and the real hedge's (log scale, by strike distance)
            rs = xs / fs if xs > 0 and fs > 0 else 1.0
            rh = xh / fh if xh > 0 and fh > 0 else rs
            w = (hk - ks) / (kb - ks) if kb > ks else 1.0
            xb, est = round(entry * math.exp(math.log(rs) + w * (math.log(rh) - math.log(rs))), 2), True
        pts = credit - (xs - xb)
        net = pts * qty - costs([("SELL", fs), ("BUY", entry), ("BUY", xs), ("SELL", xb)], qty)
        return net, (f"stopped with the real trade: sold call bought back {xs:g}; shadow hedge {int(hk)} in {entry:g}, out {xb:g}"
                     + (f" (ESTIMATED - give the {int(hk)} CE's price at the stop time with --shadow-hedge-exit)" if est else "")), est
    if settle is None and num(t.get("settle_close")) is not None:
        settle = float(t["settle_close"])
    if settle is None:
        return None, "the trade is not closed yet", False
    xs, xb = max(0.0, settle - ks), max(0.0, settle - hk)
    net = (credit - (xs - xb)) * qty - costs([("SELL", fs), ("BUY", entry)], qty, xb)
    return net, (f"held to expiry: NSE close {settle:.2f} (sold call {xs:.2f} / shadow hedge {int(hk)} {xb:.2f} at settlement; "
                 f"hedge in at {entry:g})"), False


def cmd_close(a):
    t = parse_row(a.row)
    qty = int(float(t["lot"] or lot_size(d(t["expiry"]))))
    fs = a.fill_sold if a.fill_sold is not None else float(t["fill_sold"] or t["sold_px"])
    fh = a.fill_hedge if a.fill_hedge is not None else float(t["fill_hedge"] or t["hedge_px"])
    ks, kb = float(t["sold_strike"]), float(t["hedge_strike"])
    credit = fs - fh
    if a.stopped:
        if a.exit_sold is None or a.exit_hedge is None:
            sys.exit("--stopped needs --exit-sold and --exit-hedge (the buy-back price of the sold call, the sale price of the hedge)")
        xs, xh, why, exe = a.exit_sold, a.exit_hedge, "STOP", 0.0
        fills = [("SELL", fs), ("BUY", fh), ("BUY", xs), ("SELL", xh)]
    elif a.settle is not None:
        xs, xh, why = max(0.0, a.settle - ks), max(0.0, a.settle - kb), "SETTLE"
        exe = xh
        fills = [("SELL", fs), ("BUY", fh)]
    else:
        sys.exit("give --stopped with exit prices, or --settle <NSE closing value>")
    pts = credit - (xs - xh)
    cost = costs(fills, qty, exe)
    net = pts * qty - cost
    print(f"{t['expiry']}: sold {int(ks)} @ {fs}, bought {int(kb)} @ {fh} (credit {credit:.2f}); exit {why} {xs:.2f} / {xh:.2f}")
    print(f"  P&L {pts:+.2f} pts = Rs {pts * qty:+,.0f} gross, costs ~ Rs {cost:,.0f}, NET Rs {net:+,.0f}")
    t.update(fill_sold=fs, fill_hedge=fh, exit_reason=why, exit_time=a.exit_time or ("15:30" if why == "SETTLE" else ""), exit_sold=round(xs, 2),
             exit_hedge=round(xh, 2), settle_close=a.settle if a.settle is not None else "", net_rs=round(net))
    if a.sold_high is not None:
        t["sold_high"] = a.sold_high
    if a.first_2x_time:
        t["first_2x_time"] = a.first_2x_time
    if a.first_15x_time:
        t["first_15x_time"] = a.first_15x_time
    lc = time_col(C["rule"]["stop_mult"])
    if why == "STOP" and lc and not str(t.get(lc, "")).strip():
        t[lc] = t["exit_time"]
    if C.get("shadow_stop_mult"):
        m = C["shadow_stop_mult"]
        sc = time_col(m)
        sn, txt = shadow_net(t, fs, fh, qty, a.settle, num(t.get("sold_high")), t.get(sc, "") if sc else "", a.hedge_at_shadow)
        if sn is None:
            print(f"  SHADOW {m:g}x: {txt}. Then run: shadow --row \"<updated line>\" --settle <NSE close> --sold-high <the sold call's high after entry>")
        else:
            t["shadow_stop_net"] = round(sn)
            print(f"  SHADOW {m:g}x (log only): {txt} -> NET Rs {sn:+,.0f}")
    hc = C.get("shadow_hedge_cap")
    if hc:
        if a.shadow_hedge_exit is not None:
            t["shadow_hedge_exit"] = a.shadow_hedge_exit
        xe = a.shadow_hedge_exit if a.shadow_hedge_exit is not None else num(t.get("shadow_hedge_exit"))
        hn, txt, est = hedge_shadow_net(t, fs, fh, qty, a.settle, xe)
        if hn is None:
            print(f"  SHADOW hedge <= {hc} pts: {txt}")
        else:
            t["shadow_hedge_net"] = round(hn)
            print(f"  SHADOW hedge <= {hc} pts (log only): {txt} -> NET Rs {hn:+,.0f}")
    print_row(t, "UPDATED JOURNAL LINE:")


def cmd_shadow(a):
    m, hc = C.get("shadow_stop_mult"), C.get("shadow_hedge_cap")
    if not (m or hc):
        sys.exit("no shadow is built in")
    t = parse_row(a.row)
    if not str(t.get("net_rs", "")).strip():
        sys.exit("close the trade first with `close`, then add the shadow")
    qty = int(float(t["lot"] or lot_size(d(t["expiry"]))))
    fs = float(t["fill_sold"] or t["sold_px"])
    fh = float(t["fill_hedge"] or t["hedge_px"])
    settle = a.settle if a.settle is not None else num(t.get("settle_close"))
    if settle is not None:
        t["settle_close"] = settle
    done, todo = [], []
    if m:
        high = a.sold_high if a.sold_high is not None else num(t.get("sold_high"))
        for col, val in (("first_15x_time", a.first_15x_time), ("first_2x_time", a.first_2x_time)):
            if val:
                t[col] = val
        sc = time_col(m)
        first = t.get(sc, "") if sc else ""
        sn, txt = shadow_net(t, fs, fh, qty, settle, high, first, a.hedge_at_shadow)
        if sn is None:
            todo.append(f"{m:g}x stop: {txt} - add --settle <NSE close> and --sold-high <the sold call's high after entry>")
        else:
            t["shadow_stop_net"] = round(sn)
            if high is not None:
                t["sold_high"] = high
            done.append(f"  SHADOW {m:g}x stop: {txt} -> NET Rs {sn:+,.0f}")
    if hc:
        if a.shadow_hedge_exit is not None:
            t["shadow_hedge_exit"] = a.shadow_hedge_exit
        xe = a.shadow_hedge_exit if a.shadow_hedge_exit is not None else num(t.get("shadow_hedge_exit"))
        hn, txt, est = hedge_shadow_net(t, fs, fh, qty, settle, xe)
        if hn is None:
            todo.append(f"hedge <= {hc} pts: {txt}")
        else:
            t["shadow_hedge_net"] = round(hn)
            done.append(f"  SHADOW hedge <= {hc} pts: {txt} -> NET Rs {hn:+,.0f}")
    if not done:
        sys.exit("shadow: " + "; ".join(todo))
    print(f"{t['expiry']}: shadows (log only) vs the real trade NET Rs {float(t['net_rs']):+,.0f}")
    for x in done:
        print(x)
    for x in todo:
        print(f"  still open - {x}")
    print_row(t, "UPDATED JOURNAL LINE:")


def cmd_account(a):
    rows = [parse_row(x) for x in read_text(a.rows).strip().splitlines() if x.strip() and not x.startswith("date,")]
    closed = [r for r in rows if str(r.get("net_rs", "")).strip()]
    if not closed:
        sys.exit("no closed journal lines (net_rs empty) - close trades first with `close`")
    closed.sort(key=lambda r: r["expiry"])
    eq = peak = dd = 0.0
    for r in closed:
        eq += float(r["net_rs"])
        peak = max(peak, eq)
        dd = min(dd, eq - peak)
    cur = min(0.0, eq - peak)
    wins = sum(float(r["net_rs"]) > 0 for r in closed)
    stops = sum(r["exit_reason"] == "STOP" for r in closed)
    print(f"{len(closed)} closed trades: net Rs {eq:+,.0f}, {wins} wins / {len(closed) - wins} losses, {stops} stops; "
          f"drawdown now Rs {cur:,.0f}, worst Rs {dd:,.0f} = {dd / C['capital_per_lot'] * 100:.1f}% of Rs {C['capital_per_lot']:,} (review line Rs -{C['dd_review_rs']:,})")
    if cur <= -C["dd_review_rs"]:
        print("  -> REVIEW LINE REACHED: pause and review before the next expiry")
    es, eh, sx = [], [], []
    for r in closed:
        try:
            bs, as_ = map(float, r["sold_bid_ask"].split("/"))
            es.append((bs + as_) / 2 - float(r["fill_sold"]))
        except (ValueError, KeyError):
            pass
        try:
            bh, ah = map(float, r["hedge_bid_ask"].split("/"))
            eh.append(float(r["fill_hedge"]) - (bh + ah) / 2)
        except (ValueError, KeyError):
            pass
        if r["exit_reason"] == "STOP":
            try:
                sx.append(float(r["exit_sold"]) - (num(r.get("stop_trigger")) or C["rule"]["stop_mult"] * float(r["fill_sold"])))
            except (ValueError, KeyError):
                pass
    parts = []
    if es:
        parts.append(f"sold call {sum(es) / len(es):+.2f} pts ({len(es)})")
    if eh:
        parts.append(f"hedge {sum(eh) / len(eh):+.2f} pts ({len(eh)})")
    if parts:
        print("  entry fills vs mid (positive = paid away): " + ", ".join(parts) + "; the backtest assumed 0.25 pt a fill")
    if sx:
        print(f"  stop buy-backs: {sum(sx) / len(sx):+.2f} pts above the trigger on average ({len(sx)} stops)")
    m = C.get("shadow_stop_mult")
    if m:
        sh = [r for r in closed if str(r.get("shadow_stop_net", "")).strip()]
        if sh:
            e2 = p2 = d2 = real = 0.0
            for r in sh:
                e2 += float(r["shadow_stop_net"])
                p2 = max(p2, e2)
                d2 = min(d2, e2 - p2)
                real += float(r["net_rs"])
            print(f"  SHADOW {m:g}x stop on {len(sh)} of {len(closed)} trades: net Rs {e2:+,.0f} vs Rs {real:+,.0f} for the real "
                  f"{C['rule']['stop_mult']}x on the same trades; shadow worst drawdown Rs {d2:,.0f}")
        if len(sh) < len(closed):
            print(f"  {len(closed) - len(sh)} closed trade(s) have no shadow-stop result yet - add the sold call's high / 1.5x time with `shadow`")
    hc = C.get("shadow_hedge_cap")
    if hc:
        hs = [r for r in closed if str(r.get("shadow_hedge_net", "")).strip()]
        if hs:
            e3 = p3 = d3 = real3 = 0.0
            mls, mlr = [], []
            for r in hs:
                e3 += float(r["shadow_hedge_net"])
                p3 = max(p3, e3)
                d3 = min(d3, e3 - p3)
                real3 += float(r["net_rs"])
                try:
                    q, ks, fs = float(r["lot"]), float(r["sold_strike"]), float(r["fill_sold"] or r["sold_px"])
                    mlr.append((float(r["hedge_strike"]) - ks - fs + float(r["fill_hedge"] or r["hedge_px"])) * q)
                    mls.append((float(r["shadow_hedge_strike"]) - ks - fs + float(r["shadow_hedge_px"])) * q)
                except (ValueError, KeyError):
                    pass
            print(f"  SHADOW hedge <= {hc} pts on {len(hs)} of {len(closed)} trades: net Rs {e3:+,.0f} vs Rs {real3:+,.0f} for the real trade on the same "
                  f"trades; shadow worst drawdown Rs {d3:,.0f}"
                  + (f"; loss if a stop fails avg Rs {sum(mls) / len(mls):,.0f} vs Rs {sum(mlr) / len(mlr):,.0f}" if mls else ""))
            est = sum(1 for r in hs if r["exit_reason"] == "STOP" and str(r.get("shadow_hedge_strike")) != str(r.get("hedge_strike"))
                      and not str(r.get("shadow_hedge_exit", "")).strip())
            if est:
                print(f"  {est} stopped day(s) use an ESTIMATED shadow-hedge exit price - add the real one: shadow --row \"<line>\" --shadow-hedge-exit P")
        if len(hs) < len(closed):
            print(f"  {len(closed) - len(hs)} closed trade(s) have no {hc}-pt shadow (no shadow hedge in the line, or closed before 5-Dec-2026)")
    if m or hc:
        print("  Compare the shadows only after 12-15 expiries, with real fills; the choice is the user's (live stop 2x from 15-Dec-2026, 1.5x before).")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest="cmd", required=True)
    s.add_parser("rules")
    x = s.add_parser("expiries")
    x.add_argument("--from", dest="from_")
    x.add_argument("--n", type=int, default=12)
    x.add_argument("--holiday", action="append", default=[])
    x.add_argument("--ics")
    x = s.add_parser("pick")
    x.add_argument("--chain", required=True)
    x.add_argument("--spot", type=float)
    x.add_argument("--expiry")
    x.add_argument("--time")
    x.add_argument("--vix-prev", type=float, help="India VIX: yesterday's close")
    x.add_argument("--vix-week-ago", type=float, help="India VIX: the close five sessions before yesterday's")
    x.add_argument("--vix-5d-chg", type=float, help="India VIX 5-day change in percent (instead of the two closes)")
    x.add_argument("--call-0920", type=float, help="the sold call's price at 09:20")
    x = s.add_parser("stop")
    x.add_argument("--fill", type=float, required=True)
    x = s.add_parser("log")
    x.add_argument("--row", required=True)
    x.add_argument("--set", action="append", required=True)
    for name in ("close", "shadow"):
        x = s.add_parser(name)
        x.add_argument("--row", required=True)
        x.add_argument("--settle", type=float)
        x.add_argument("--sold-high", type=float, help="the sold call's highest price after entry")
        x.add_argument("--first-2x-time", help="time the sold call first traded at 2x its fill")
        x.add_argument("--first-15x-time", help="time the sold call first traded at 1.5x its fill")
        x.add_argument("--hedge-at-shadow", "--hedge-at-2x", dest="hedge_at_shadow", type=float,
                       help="the hedge's price when the sold call reached the shadow stop")
        x.add_argument("--shadow-hedge-exit", type=float, help="the capped shadow hedge's price when the stop filled (its chart)")
        if name == "close":
            x.add_argument("--stopped", action="store_true")
            x.add_argument("--exit-sold", type=float)
            x.add_argument("--exit-hedge", type=float)
            x.add_argument("--exit-time")
            x.add_argument("--fill-sold", type=float)
            x.add_argument("--fill-hedge", type=float)
    x = s.add_parser("account")
    x.add_argument("--rows", required=True)
    a = ap.parse_args()
    {"rules": cmd_rules, "expiries": cmd_expiries, "pick": cmd_pick, "stop": cmd_stop, "log": cmd_log, "close": cmd_close,
     "shadow": cmd_shadow, "account": cmd_account}[a.cmd](a)


if __name__ == "__main__":
    main()
