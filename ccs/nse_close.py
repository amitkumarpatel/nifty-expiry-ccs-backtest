"""NIFTY 50 official closing value from NSE's public daily index file (no login) - the settlement price of expiring options.
Copied from the condor project's NSE fetcher (no link to it)."""
import csv
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

import pandas as pd

from ccs import config as C

URL = "https://archives.nseindia.com/content/indices/ind_close_all_{:%d%m%Y}.csv"


def fetch_close(day: date, field="Closing Index Value"):
    req = urllib.request.Request(URL.format(day), headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                text = r.read().decode("utf-8", "replace")
            break
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return None
            raise
        except OSError:
            if attempt == 5:
                raise
            time.sleep(2 ** (attempt + 1))
    for row in csv.DictReader(text.splitlines()):
        if (row.get("Index Name") or "").strip().lower() == "nifty 50":
            try:
                return float(row[field])
            except ValueError:
                return None
    return None


def load_closes() -> dict:
    p = Path(C.INDEX_CLOSE_CSV)
    return {} if not p.exists() else {date.fromisoformat(d): c for d, c in pd.read_csv(p).values}


def update(days):
    """Fetch the official close for every day in `days` not yet in data/nifty_close_nse.csv."""
    have = load_closes()
    need = [d for d in days if d not in have]
    for i, d in enumerate(need, 1):
        c = fetch_close(d)
        if c is not None:
            have[d] = c
        if i % 50 == 0:
            print(f"  NSE closes: {i}/{len(need)}")
        time.sleep(0.2)
    pd.DataFrame(sorted((d.isoformat(), c) for d, c in have.items()), columns=["date", "close"]).to_csv(C.INDEX_CLOSE_CSV, index=False)
    print(f"NSE official closes: {len(have)} days in {C.INDEX_CLOSE_CSV} ({len(need)} fetched)")


def fetch_day_all(day: date):
    """{'nifty': (open, high, low, close), 'vix': close} for one day from NSE's daily index file; {} if no file."""
    req = urllib.request.Request(URL.format(day), headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                text = r.read().decode("utf-8", "replace")
            break
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return {}
            raise
        except OSError:
            if attempt == 5:
                raise
            time.sleep(2 ** (attempt + 1))
    out = {}
    for row in csv.DictReader(text.splitlines()):
        name = (row.get("Index Name") or "").strip().lower()
        try:
            if name == "nifty 50":
                out["nifty"] = tuple(float(row[k]) for k in ("Open Index Value", "High Index Value", "Low Index Value", "Closing Index Value"))
            elif name == "india vix":
                out["vix"] = float(row["Closing Index Value"])
        except ValueError:
            pass
    return out


def update_daily(first: date, last: date):
    """NSE daily NIFTY OHLC + India VIX close for every weekday in [first, last] -> data/nse_daily.csv (keeps days already there)."""
    from datetime import timedelta
    p = Path(C.NSE_DAILY_CSV)
    old = pd.read_csv(p) if p.exists() else pd.DataFrame(columns=["date", "open", "high", "low", "close", "vix"])
    have, rows, d, n = set(old.date), [], first, 0
    while d <= last:
        if d.weekday() < 5 and d.isoformat() not in have:
            g = fetch_day_all(d)
            if "nifty" in g:
                rows.append((d.isoformat(), *g["nifty"], g.get("vix")))
            n += 1
            if n % 100 == 0:
                print(f"  {d} ({len(rows)} trading days fetched)", flush=True)
            time.sleep(0.15)
        d += timedelta(days=1)
    df = pd.concat([old, pd.DataFrame(rows, columns=old.columns)]).drop_duplicates("date").sort_values("date")
    df.to_csv(p, index=False)
    print(f"NSE daily: {len(df)} days in {p}")
