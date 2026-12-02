"""Contracts, trading calendar, weekly expiry days and lot sizes."""
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

from ccs import config as C


def contract_key(expiry, strike: int, opt_type: str) -> str:
    return f"{C.INDEX}_{pd.Timestamp(expiry).date().isoformat()}_{int(strike)}{opt_type}"


def cache_file(key: str, day: date) -> Path:
    return Path(C.CACHE_DIR) / key / f"{day.isoformat()}.csv"


def lot_size(expiry: date) -> int:
    if expiry.isoformat() in C.LOT_SIZE_OVERRIDES:
        return C.LOT_SIZE_OVERRIDES[expiry.isoformat()]
    return next(q for last, q in C.LOT_SIZES if expiry <= date.fromisoformat(last))


def trading_days() -> set:
    p = Path(C.CALENDAR_CSV)
    if not p.exists():
        raise SystemExit(f"{p} missing - run `python scripts/probe.py --calendar` (one Breeze call per ~900 days).")
    return {date.fromisoformat(d) for d in pd.read_csv(p).date} - {date.fromisoformat(h) for h in C.EXTRA_HOLIDAYS + C.MUHURAT_DAYS}


def expiry_weekday(d: date) -> int:
    return next(w for last, w in C.EXPIRY_WEEKDAYS if d <= date.fromisoformat(last))


def weekly_expiries(first: date, last: date) -> list:
    """Weekly expiry days: the scheduled weekday of each week, moved back to the previous trading day on a holiday."""
    td = trading_days()
    cal_end = max(td)
    out, d = [], first - timedelta(days=first.weekday())          # Monday of the first week
    while d <= last:
        wd = expiry_weekday(d + timedelta(days=3))
        x = d + timedelta(days=wd)
        if x > cal_end:                                           # scheduled day beyond the calendar: unknown yet
            break
        while x not in td and x >= d:
            x -= timedelta(days=1)
        if x >= d and first <= x <= last and x in td:
            out.append(x)
        d += timedelta(days=7)
    return out


def iso(dt: datetime) -> str:
    # Breeze reads these as IST wall-clock despite the trailing Z
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")
