"""1-minute candles from the cache and trading costs."""
from datetime import date, datetime
from functools import lru_cache

import pandas as pd

from ccs import config as C
from ccs.calendar import cache_file


@lru_cache(maxsize=None)
def candles(key: str, day: date):
    """DataFrame (open, high, low, close, volume) indexed by minute, or None if not downloaded; empty if no trades."""
    f = cache_file(key, day)
    if not f.exists():
        return None
    df = pd.read_csv(f)
    if not len(df):
        return df
    df.index = pd.to_datetime(df.datetime.str[:16])
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df[["open", "high", "low", "close"] + (["volume"] if "volume" in df else [])].astype(float)


def price_at(key, day, hhmm, field="close"):
    """Value of the candle labelled hh:mm; else the last candle before it that day; else the first after.
    Returns (price, quality, minutes_off)."""
    df = candles(key, day)
    if df is None:
        return None, "NOT_DOWNLOADED", None
    if not len(df):
        return None, "NO_TRADES", None
    t = datetime.combine(day, datetime.strptime(hhmm, "%H:%M").time())
    if t in df.index:
        return float(df.at[t, field]), "EXACT", 0
    before = df[df.index < t]
    if len(before):
        m = int((t - before.index[-1]).total_seconds() // 60)
        return float(before.iloc[-1][field]), ("STALE" if m > C.STALE_WARN_MIN else "FFILL"), m
    after = df[df.index > t]
    m = int((after.index[0] - t).total_seconds() // 60)
    return float(after.iloc[0][field]), "AFTER", -m


def entry_price(key, day, hhmm):
    """StockMock convention: the OPEN of the candle labelled hh:mm; if that candle is missing, the last close before it
    (quality FFILL/STALE with minutes), else the first open after it within MAX_AFTER_MIN_AT_ENTRY. (price, quality, minutes)."""
    df = candles(key, day) if key else None
    if df is None:
        return None, "NOT_DOWNLOADED", None
    if not len(df):
        return None, "NO_TRADES", None
    t = datetime.combine(day, datetime.strptime(hhmm, "%H:%M").time())
    if t in df.index:
        return float(df.at[t, "open"]), "EXACT", 0
    before = df[df.index < t]
    if len(before):
        m = int((t - before.index[-1]).total_seconds() // 60)
        return float(before.iloc[-1]["close"]), ("STALE" if m > C.STALE_WARN_MIN else "FFILL"), m
    after = df[df.index > t]
    m = int((after.index[0] - t).total_seconds() // 60)
    return (float(after.iloc[0]["open"]), "AFTER", -m) if m <= C.MAX_AFTER_MIN_AT_ENTRY else (None, "TOO_LATE", -m)
