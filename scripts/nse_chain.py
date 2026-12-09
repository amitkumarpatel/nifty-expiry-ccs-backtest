#!/usr/bin/env python3
"""Read-only: fetch NSE's public NIFTY option chain (calls) for one expiry and write the CSV the chat helper's `pick` reads
(strike,ce_bid,ce_ask,ce_ltp), from about the money to --above points above spot. No login, no Breeze, no orders.

  python scripts/nse_chain.py [--expiry YYYY-MM-DD] [--out output/chain_YYYY-MM-DD.csv] [--above 1000]
  python skills/expiry_ccs_chat/dist/expiry-ccs-chat/scripts/ccs_chat.py pick --chain <csv> --spot <printed spot> --expiry <date> --time HH:MM

NSE's chain lags a few minutes; confirm the two prices in the broker before placing orders (the user places every order)."""
import argparse
import csv
import datetime as dt
import http.cookiejar
import json
import time
import urllib.request
from pathlib import Path

HOME = "https://www.nseindia.com/option-chain"
INFO = "https://www.nseindia.com/api/option-chain-contract-info?symbol=NIFTY"
CHAIN = "https://www.nseindia.com/api/option-chain-v3?type=Indices&symbol=NIFTY&expiry={}"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def session():
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    op.addheaders = [("User-Agent", UA), ("Accept", "application/json, text/html"), ("Accept-Language", "en-US,en;q=0.9"), ("Referer", HOME)]
    op.open(HOME, timeout=25).read()
    return op


def get(op, url, tries=3):
    for i in range(tries):
        try:
            with op.open(url, timeout=25) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except (OSError, ValueError):
            if i == tries - 1:
                raise
            time.sleep(2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--expiry", default=dt.date.today().isoformat())
    ap.add_argument("--out")
    ap.add_argument("--above", type=float, default=1000, help="points above spot to include")
    a = ap.parse_args()
    exp = dt.date.fromisoformat(a.expiry)
    tag = f"{exp:%d-%b-%Y}"
    op = session()
    listed = get(op, INFO).get("expiryDates", [])
    if tag not in listed:
        raise SystemExit(f"{tag} is not a listed NIFTY expiry. NSE lists: {', '.join(listed[:6])} ...")
    rec = get(op, CHAIN.format(tag))["records"]
    spot = float(rec["underlyingValue"])
    ts = dt.datetime.strptime(rec["timestamp"], "%d-%b-%Y %H:%M:%S")
    rows = []
    for row in rec["data"]:
        ce, k = row.get("CE") or {}, float(row["strikePrice"])
        if spot - 100 <= k <= spot + a.above:
            rows.append((int(k), ce.get("buyPrice1") or ce.get("bidprice") or 0, ce.get("sellPrice1") or ce.get("askPrice") or 0,
                         ce.get("lastPrice") or 0))
    rows.sort()
    out = Path(a.out or f"output/chain_{exp}.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["strike", "ce_bid", "ce_ask", "ce_ltp"])
        w.writerows(rows)
    age = (dt.datetime.now() - ts).total_seconds() / 60
    print(f"NSE chain {tag}: snapshot {ts:%d-%b-%Y %H:%M:%S}, NIFTY {spot:.2f}, {len(rows)} call strikes -> {out}")
    if age > 10:
        print(f"WARNING: snapshot is {age:.0f} minutes old (market closed or NSE delay) - NOT entry prices.")
    print(f"next: ccs_chat.py pick --chain {out} --spot {spot:.2f} --expiry {exp} --time {ts:%H:%M}")


if __name__ == "__main__":
    main()
