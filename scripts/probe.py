#!/usr/bin/env python3
"""Data-availability probe on a sample of weekly expiry days (Breeze API, needs today's session in .env).

  python scripts/probe.py --dry-run          # list the days and count the calls, no login
  python scripts/probe.py --calendar         # build data/nifty_trading_days.csv (about 4 calls), needed first
  python scripts/probe.py                    # fetch and report

Per day: the NIFTY 1-minute index (1 call) and calls on the expiry: on StockMock days the two strikes StockMock traded, on
other days five strikes 100-300 points above the 10:15 spot. Reports candles, first/last minute, the 10:15 and 11:00
candles, and (StockMock days) our 10:15 / 10:16 closes against StockMock's entry prices."""
import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd  # noqa: E402

from ccs import config as C  # noqa: E402
from ccs.calendar import contract_key, weekly_expiries  # noqa: E402
from ccs.pricing import candles, price_at  # noqa: E402

SAMPLE = ["2019-03-07", "2019-10-17", "2020-03-26", "2020-09-24", "2021-02-04", "2021-09-09",
          "2022-01-27", "2023-06-22", "2024-09-12", "2025-07-31", "2026-04-13"]   # 2022+ are StockMock days


def plan():
    ref = pd.read_csv(C.REFERENCE_CSV).set_index("expiry")
    out = []
    for d in SAMPLE:
        if d in ref.index:
            r = ref.loc[d]
            out.append((d, [int(r.sell_strike), int(r.buy_strike)], r))
        else:
            out.append((d, None, None))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--calendar", action="store_true")
    a = ap.parse_args()
    P = plan()
    n = sum(1 + (len(k) if k else 5) for _, k, _ in P)
    print(f"{len(P)} sample expiry days, about {n} calls (+ about 4 for the calendar)")
    if a.dry_run:
        for d, k, _ in P:
            print(f"  {d}: index + " + (f"StockMock strikes {k}" if k else "5 calls 100-300 pts above the 10:15 spot"))
        return
    from ccs.breeze_client import connect
    from ccs.breeze_data import Api, build_calendar, fetch_index_day, fetch_option_day
    api = Api(connect())
    if a.calendar or not Path(C.CALENDAR_CSV).exists():
        build_calendar(api, date(2019, 1, 1), date.today())
        xs = weekly_expiries(date(2019, 1, 1), date.today())
        print(f"weekly expiry days 2019 - today: {len(xs)}")
    rows = []
    for d, ks, ref in P:
        day = date.fromisoformat(d)
        st, info = fetch_index_day(api, day)
        spot, q, _ = price_at(C.SPOT_KEY, day, "10:15")
        rows.append(dict(day=d, contract="NIFTY index", status=st, candles=info if st == "OK" else 0,
                         at_1015=spot, quality_1015=q, note="" if st == "OK" else info))
        if ks is None:
            if spot is None:
                continue
            atm = round(spot / C.STRIKE_STEP) * C.STRIKE_STEP
            ks = [atm + x for x in (100, 150, 200, 250, 300)]
        for k in ks:
            key = contract_key(day, k, "CE")
            st, info = fetch_option_day(api, day, k, "CE", day, key)
            df = candles(key, day)
            p15, q15, _ = price_at(key, day, "10:15")
            p16, _, _ = price_at(key, day, "10:16")
            p11, q11, _ = price_at(key, day, "11:00")
            sm = ""
            if ref is not None:
                smpx = ref.sell_entry if k == ref.sell_strike else ref.buy_entry
                sm = f"StockMock entry {smpx}"
            rows.append(dict(day=d, contract=f"{k} CE", status=st, candles=0 if df is None else len(df),
                             first=None if df is None or not len(df) else str(df.index[0])[11:16],
                             last=None if df is None or not len(df) else str(df.index[-1])[11:16],
                             at_1015=p15, quality_1015=q15, at_1016=p16, at_1100=p11, quality_1100=q11,
                             note=sm if st == "OK" else info))
    R = pd.DataFrame(rows)
    pd.set_option("display.width", 250)
    print(R.to_string(index=False))
    C.OUTPUT_DIR.mkdir(exist_ok=True)
    R.to_csv(C.OUTPUT_DIR / "probe_report.csv", index=False)
    print(f"API calls used: {api.calls}; saved {C.OUTPUT_DIR / 'probe_report.csv'}")


if __name__ == "__main__":
    main()
