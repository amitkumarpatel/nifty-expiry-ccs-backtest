#!/usr/bin/env python3
"""
NIFTY expiry-day call credit spread - CHAT HELPER for any AI assistant with a Python tool (Claude, ChatGPT, Gemini ...).
Paper-trading helper: it never places orders.

Standalone: Python standard library only, no internet. The rule values are built in (CONFIG below, written by
skills/expiry_ccs_chat/build_chat_skill.py from the backtest repo's ccs/config.py). The user supplies the option chain
(pasted text or a screenshot read by the assistant). Every result ends with a journal line to keep, because a chat keeps no files.

Run it as a command (python3 ccs_chat.py pick --chain chain.csv ...) or, in a notebook-style Python tool, with:
  import runpy, sys; sys.argv = ["ccs_chat.py", "pick", "--chain", "chain.csv", "--spot", "25379"]; runpy.run_path("ccs_chat.py", run_name="__main__")

Commands
  rules                                          the rule and the built-in values
  expiries [--from D] [--n 12] [--holiday D] [--ics FILE]   upcoming weekly expiry days; --ics writes calendar reminders
  pick     --chain FILE|- [--spot S] [--expiry D] [--time HH:MM]   strikes, prices, credit, stop, orders, journal line
  stop     --fill X                              stop trigger and stop-limit price from the actual sold-call fill
  close    --row "<journal line>" (--stopped --exit-sold A --exit-hedge B [--exit-time T] | --settle NSE_CLOSE)
           [--fill-sold X --fill-hedge Y]        result of a trade (net of approximate costs), updated journal line
  account  --rows FILE|-                         closed journal lines -> trades, net, drawdown vs the review line
Chain: CSV with a header containing strike and any of ce_bid, ce_ask, ce_ltp (or bid, ask, ltp / price). Calls of the
expiry being traded only; from about the money up to ~800 points above.
"""
import argparse
import csv
import datetime as dt
import io
import json
import sys

# ---- BUILT-IN VALUES (generated - do not edit by hand; rebuild with build_chat_skill.py) ----
CONFIG = json.loads(r'''__CONFIG_JSON__''')
# ---- end of generated values ----
C = CONFIG
JOURNAL_COLS = ["date", "expiry", "entry_time", "nifty", "sold_strike", "sold_px", "sold_bid_ask", "hedge_strike", "hedge_px", "hedge_bid_ask",
                "width", "credit_pts", "lot", "stop_trigger", "stop_limit", "max_loss_rs", "fill_sold", "fill_hedge", "exit_reason", "exit_time",
                "exit_sold", "exit_hedge", "settle_close", "net_rs", "notes"]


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


def cmd_rules(a):
    v = C["rule"]
    print(f"Rule {C['rule_name']} (built {C['built']} from the backtest repo)")
    for line in [
        f"NIFTY weekly expiry day only: {['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'][weekday_for(dt.date.today())]} now "
        f"(Thursday until Aug-2025); a holiday moves it to the previous trading day.",
        f"At {C['entry_time']}: SELL 1 lot of the call priced closest to Rs {v['sell_premium']:g}; BUY 1 lot of the call priced closest to Rs "
        f"{v['buy_premium']:g} above it" + (f", never more than {v['max_width']} points above the sold strike" if v.get("max_width") else "") + ".",
        "Order: buy the hedge first, then sell the call (limit orders near the mid). Never sell without the hedge.",
        f"Stop: buy back both legs when the sold call trades at {v['stop_mult']}x its sale price (stop-limit order, limit "
        f"{C['stop_limit_buffer_pct']}% above the trigger).",
        "No target. Otherwise hold to expiry (both calls usually expire worthless - no exit orders). No re-entry, no filters, no adjustment.",
        f"1 lot (lot {lot_size(dt.date.today())} now). Capital per lot Rs {C['capital_per_lot']:,} (margin, pledged collateral); pause and review at a "
        f"drawdown of Rs {C['dd_review_rs']:,}.",
        f"Backtest {C['backtest']}",
    ]:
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
    for q in (s, b):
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
    print("  ORDERS (you place them; limit orders):")
    print(f"    1. BUY  {qty} x NIFTY {exp:%d%b%y} {buy} CE   limit ~ Rs {b['ask'] or b['px']}")
    print(f"    2. SELL {qty} x NIFTY {exp:%d%b%y} {sell} CE  limit ~ Rs {s['bid'] or s['px']} (or mid)")
    print(f"    3. STOP-LOSS BUY {qty} x {sell} CE: trigger Rs {trig}, limit Rs {lim} (if it fills, sell the {buy} CE too)")
    print("  then hold to expiry; nothing else unless the stop fills.")
    for n in notes:
        print(f"  NOTE: {n}")
    row = dict(date=dt.date.today().isoformat(), expiry=exp.isoformat(), entry_time=a.time or C["entry_time"], nifty=a.spot or "",
               sold_strike=sell, sold_px=s["px"], sold_bid_ask=f"{s['bid'] or ''}/{s['ask'] or ''}", hedge_strike=buy, hedge_px=b["px"],
               hedge_bid_ask=f"{b['bid'] or ''}/{b['ask'] or ''}", width=width, credit_pts=round(credit, 2), lot=qty, stop_trigger=trig, stop_limit=lim,
               max_loss_rs=round((width - credit) * qty), notes="; ".join(notes).replace(",", " "))
    print("JOURNAL LINE (keep it; fill fill_sold / fill_hedge with your real fills):")
    print(",".join(JOURNAL_COLS))
    print(",".join(str(row.get(c, "")) for c in JOURNAL_COLS))


def cmd_stop(a):
    v = C["rule"]
    trig = round(v["stop_mult"] * a.fill, 2)
    print(f"sold-call fill Rs {a.fill}: stop trigger Rs {trig} ({v['stop_mult']}x), stop-limit price Rs {trig * (1 + C['stop_limit_buffer_pct'] / 100):.1f}. "
          "If the stop-limit does not fill in a fast move, buy back at market at once and sell the hedge.")


def parse_row(line):
    vals = next(csv.reader([line.strip()]))
    if vals and vals[0] == "date":
        sys.exit("paste the data line, not the header")
    return dict(zip(JOURNAL_COLS, vals + [""] * (len(JOURNAL_COLS) - len(vals))))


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
    print("UPDATED JOURNAL LINE:")
    print(",".join(JOURNAL_COLS))
    print(",".join(str(t.get(c, "")) for c in JOURNAL_COLS))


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
    slip = []
    for r in closed:
        try:
            bs, as_ = map(float, r["sold_bid_ask"].split("/"))
            slip.append((bs + as_) / 2 - float(r["fill_sold"]))
        except (ValueError, KeyError):
            pass
    if slip:
        print(f"  sold-call entry fill vs mid: average cost {sum(slip) / len(slip):+.2f} pts (positive = sold below the mid, i.e. paid away); "
              "the backtest assumed 0.25 pt per fill")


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
    x = s.add_parser("stop")
    x.add_argument("--fill", type=float, required=True)
    x = s.add_parser("close")
    x.add_argument("--row", required=True)
    x.add_argument("--stopped", action="store_true")
    x.add_argument("--exit-sold", type=float)
    x.add_argument("--exit-hedge", type=float)
    x.add_argument("--exit-time")
    x.add_argument("--settle", type=float)
    x.add_argument("--fill-sold", type=float)
    x.add_argument("--fill-hedge", type=float)
    x = s.add_parser("account")
    x.add_argument("--rows", required=True)
    a = ap.parse_args()
    {"rules": cmd_rules, "expiries": cmd_expiries, "pick": cmd_pick, "stop": cmd_stop, "close": cmd_close, "account": cmd_account}[a.cmd](a)


if __name__ == "__main__":
    main()
