#!/usr/bin/env python3
"""Download 1-minute candles for every weekly expiry day in a range (Breeze API, needs today's session in .env), then NSE's official
closes for those days. Restart-safe; stops cleanly at the daily call limit.

  python scripts/download.py --from 2021-01-01 --to 2026-11-30 --first-from 2022-01-01 [--limit 4700]
  (--first-from: do days from that date first, then the earlier ones - e.g. the StockMock years first)"""
import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ccs import config as C  # noqa: E402
from ccs.calendar import weekly_expiries  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="first", required=True)
    ap.add_argument("--to", dest="last", required=True)
    ap.add_argument("--first-from", help="process days on/after this date first")
    ap.add_argument("--limit", type=int, default=C.DAILY_CALL_LIMIT)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    days = [d for d in weekly_expiries(date.fromisoformat(a.first), date.fromisoformat(a.last)) if d < date.today()]
    if a.first_from:
        ff = date.fromisoformat(a.first_from)
        days.sort(key=lambda d: (d < ff, d))
    print(f"{len(days)} expiry days ({min(days)} .. {max(days)}); about 15-20 calls each on a first download")
    if a.dry_run:
        return
    from ccs.breeze_client import connect
    from ccs.breeze_data import Api
    from ccs.downloader import DayLoader
    from ccs import nse_close
    api = Api(connect())
    C.DAILY_CALL_LIMIT = a.limit
    bad_run = 0
    for i, d in enumerate(days, 1):
        try:
            r = DayLoader(api, d).run()
        except RuntimeError as e:
            if "DAILY_LIMIT" in str(e):
                print(f"Daily call limit reached at {d} ({api.calls} calls). Run the same command tomorrow to continue.")
                break
            raise
        bad_run = bad_run + 1 if r.errors and r.calls and len(r.errors) >= r.calls else 0
        print(f"[{i}/{len(days)}] {d}: {r.calls} calls (total {api.calls})" + (f"  ERRORS: {'; '.join(r.errors[:3])}" if r.errors else ""), flush=True)
        if bad_run >= 5:
            print("Five days in a row failed - session expired or Breeze down. Stopping; refresh the session and run again.")
            break
    nse_close.update(days)
    print(f"done: {api.calls} API calls")


if __name__ == "__main__":
    main()
