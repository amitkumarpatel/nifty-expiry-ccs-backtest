"""Breeze data: rate-limited API wrapper, trading calendar, and one day of 1-minute candles for an option or the index."""
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

from ccs import config as C
from ccs.calendar import cache_file, iso

COLS = ["datetime", "open", "high", "low", "close", "volume", "open_interest"]


class Api:
    def __init__(self, breeze):
        self.b, self.calls = breeze, 0

    def hist(self, **p):
        last_err = None
        for attempt in range(3):
            if self.calls >= C.DAILY_CALL_LIMIT:
                raise RuntimeError("DAILY_LIMIT")
            try:
                r = self.b.get_historical_data_v2(**p)
                self.calls += 1
                time.sleep(C.PAUSE_SEC)
                return r or {}
            except Exception as e:  # network / SDK error -> back off and retry
                self.calls += 1
                last_err = str(e)
                time.sleep(3 * (attempt + 1))
        return {"Success": None, "Error": f"EXCEPTION: {last_err}"}


def build_calendar(api, first: date, last: date):
    """NIFTY trading days from Breeze daily candles (keeps days already in the file)."""
    p = Path(C.CALENDAR_CSV)
    p.parent.mkdir(parents=True, exist_ok=True)
    days = set(pd.read_csv(p).date) if p.exists() else set()
    s = first - timedelta(days=5)
    while s <= last:
        e = min(s + timedelta(days=900), last)
        r = api.hist(interval="1day", from_date=iso(datetime(s.year, s.month, s.day, 9, 15)),
                     to_date=iso(datetime(e.year, e.month, e.day, 15, 30)),
                     stock_code=C.BREEZE_CODE, exchange_code="NSE", product_type="cash")
        for c in r.get("Success") or []:
            days.add(str(c["datetime"])[:10])
        s = e + timedelta(days=1)
    pd.DataFrame({"date": sorted(days)}).to_csv(p, index=False)
    print(f"Calendar: {len(days)} NIFTY trading days in {p}")


def _save(rows, key, day):
    df = pd.DataFrame(rows or [])
    if len(df):
        df = df[[c for c in COLS if c in df.columns]]
        df["datetime"] = df["datetime"].astype(str).str[:19]
        df = df[df.datetime.str[:10] == day.isoformat()]
    f = cache_file(key, day)
    f.parent.mkdir(parents=True, exist_ok=True)
    (df if len(df) else pd.DataFrame(columns=COLS)).to_csv(f, index=False)     # empty file = fetched, no trades
    return len(df)


def fetch_option_day(api, expiry: date, strike: int, opt: str, day: date, key: str):
    """1-minute candles of one option contract for one day (one call). Returns ('OK'|'ERROR', candles or message)."""
    r = api.hist(interval="1minute", from_date=iso(datetime(day.year, day.month, day.day, 9, 15)),
                 to_date=iso(datetime(day.year, day.month, day.day, 15, 30)),
                 stock_code=C.BREEZE_CODE, exchange_code="NFO", product_type="options",
                 expiry_date=iso(datetime(expiry.year, expiry.month, expiry.day, 6, 0)),
                 right="call" if opt == "CE" else "put", strike_price=str(int(strike)))
    err, rows = str(r.get("Error") or ""), r.get("Success")
    if rows is None and err and "no data" not in err.lower():
        return "ERROR", err                       # not cached; retried next run
    return "OK", _save(rows, key, day)


def fetch_index_day(api, day: date):
    """1-minute NIFTY index candles for one day (one call)."""
    r = api.hist(interval="1minute", from_date=iso(datetime(day.year, day.month, day.day, 9, 15)),
                 to_date=iso(datetime(day.year, day.month, day.day, 15, 30)),
                 stock_code=C.BREEZE_CODE, exchange_code="NSE", product_type="cash")
    err, rows = str(r.get("Error") or ""), r.get("Success")
    if rows is None and err and "no data" not in err.lower():
        return "ERROR", err
    return "OK", _save(rows, C.SPOT_KEY, day)
