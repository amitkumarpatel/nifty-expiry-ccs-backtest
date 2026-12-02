"""All settings for the NIFTY expiry-day call credit spread backtest (separate strategy, separate capital).
Secrets live in .env (see .env.example), never here. Scripts stay thin; every tunable value is in this file."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv missing -> plain environment variables still work
    load_dotenv = None

ROOT = Path(__file__).resolve().parent.parent          # repository root
if load_dotenv:
    load_dotenv(ROOT / ".env")

# ---- instrument ----
INDEX = "NIFTY"
BREEZE_CODE = "NIFTY"            # ICICI Breeze stock code (options and 1-minute index)
STRIKE_STEP = 50
SPOT_KEY = "NIFTY_SPOT"          # cache folder for the index's 1-minute candles

# Weekly expiry weekday (Mon=0 .. Thu=3): Thursday up to Aug-2025, Tuesday from Sep-2025. A holiday moves the expiry to the
# previous trading day. (last date the weekday applies, weekday)
EXPIRY_WEEKDAYS = [("2025-08-31", 3), ("2099-12-31", 1)]

# Lot size by weekly expiry date (first row whose date >= the expiry). StockMock's note: 75 till 22-Jul-21, 50 till 25-Apr-24,
# 25 till 26-Dec-24 (its text says "26 Dec'25" - read as a typo), 75 till 30-Dec-25, 65 after. TO VERIFY against NSE circulars
# and the StockMock rows (scripts/make_reference.py prints every expiry where this table and StockMock's lot differ).
LOT_SIZES = [("2021-07-22", 75), ("2024-04-25", 50), ("2024-12-26", 25), ("2025-12-30", 75), ("2099-12-31", 65)]
# Expiries that kept the old lot size because the contract was listed before the change (monthly contracts). 30-Jan-2025 =
# StockMock's lot and NSE's rule (contracts listed before 20-Nov-2024 kept 25). 50 -> 25 on 26-Apr-2024 applied to every contract
# expiring after that date (first weekly 2-May-2024, first monthly 30-May-2024 - Zerodha bulletin of NSE's 2-Apr-2024 circular,
# checked 1-Dec-2026; the circular PDF itself could not be fetched), so 30-May-2024 = 25, as StockMock.
LOT_SIZE_OVERRIDES = {"2025-01-30": 25}

# ---- strategy (StockMock "finalised" run: data/reference/stockmock_expiry_ccs_10_3.xlsx) ----
# Expiry day only, 1 lot. Sell the call whose premium is closest to SELL_PREMIUM, buy the call closest to BUY_PREMIUM (both on
# the weekly expiry, at the entry candle). No re-entry, no adjustment.
# Hedge strike must be ABOVE the sold strike: when the call closest to BUY_PREMIUM is the sold strike itself (StockMock 7-Sep-2023,
# 16-Nov-2023), take the next strike up (user, 1-Dec-2026). The user may revise the rupee-premium selection after the first test.
HEDGE_ABOVE_SOLD = True
SELECTED_VARIANT = "R18C"                   # the rule chosen for paper trading (user, 2-Dec-2026)
ENTRY_TIMES = ["10:15", "11:00"]             # first = the StockMock run; 11:00 = the user's other candidate
SELL_PREMIUM = 10.0
BUY_PREMIUM = 3.0
EXIT_TIME_SM = "15:29"                      # StockMock's exit time (last candle)

# Variants - keep them separate and labelled (rules notes, section 3). stop_basis: "net" = spread loss vs the net credit,
# "short" = short call price vs its entry price. strikes: "premium" (closest to SELL/BUY_PREMIUM) or "sp" (ATM + k x ATM straddle).
VARIANTS = {
    "SM70": dict(strikes="premium", stop_basis="net", stop_mult=0.70,
                 note="StockMock finalised run: stop when the spread loses 70% of the net credit (combined premium SL 70%)"),
    "SM80": dict(strikes="premium", stop_basis="net", stop_mult=0.80,
                 note="as SM70 with the stop at 80% of the net credit (the '0.8xSL' in the StockMock file name; user 1-Dec-2026)"),
    "R20": dict(strikes="premium", sell_premium=20.0, buy_premium=1.5, stop_basis="short", stop_mult=1.5,
                note="risk-profile candidate (1-Dec-2026): sell ~Rs 20, buy ~Rs 1.5, stop when the sold call reaches 1.5x - not adopted"),
    "R18": dict(strikes="premium", sell_premium=18.0, buy_premium=1.5, stop_basis="short", stop_mult=1.5,
                note="~1%-a-month candidate (2-Dec-2026): sell ~Rs 18, buy ~Rs 1.5, stop when the sold call reaches 1.5x - lowest drawdown in the 2022-26 grid; not adopted"),
    "R18C": dict(strikes="premium", sell_premium=18.0, buy_premium=1.5, max_width=300, stop_basis="short", stop_mult=1.5,
                 note="SELECTED RULE (user, 2-Dec-2026): R18 with the hedge capped at 300 pts above the sold call - sell ~Rs 18, buy ~Rs 1.5 (max 300 pts above), "
                      "stop when the sold call reaches 1.5x, hold to expiry"),
    "V1": dict(strikes="sp", sell_sp_mult=2.5, buy_sp_mult=7.0, stop_basis="short", stop_mult=3.0,
               note="original structure version: sell ATM + 2.5 x SP, buy ATM + 7 x SP, stop at 3x the short premium"),
    "V2": dict(strikes="premium", stop_basis="net", stop_mult=1.0, note="premium version, stop at 1x the net credit"),
    "V3": dict(strikes="premium", stop_basis="short", stop_mult=2.0, note="premium version, stop at 2x the short premium"),
    "V3b": dict(strikes="premium", stop_basis="short", stop_mult=3.0,
                note="premium version, stop at 3x the short premium (the 29-Sep-2026 live trade)"),
}
EXIT_MODES = ["15:15", "15:29", "settle"]   # settle = hold to expiry, settled at NSE's official closing value
# Target as % of the net credit. User (1-Dec-2026): preferred none (hold to expiry); find the most suitable one -> tested as a grid.
TARGET_PCTS = [None, 30, 50, 60, 70, 80, 90]      # 80, 60 added 1-Dec-2026 (user requests)

# ---- chat skill (skills/expiry_ccs_chat; forward use of SELECTED_VARIANT) ----
# NSE trading holidays (weekdays) used to move an expiry to the previous trading day. Copied 2-Dec-2026 from NSE's 2026 F&O list;
# add each new year's list when NSE publishes it (usually in December) and rebuild the chat skill.
NSE_HOLIDAYS = ["2026-01-15", "2026-01-26", "2026-03-03", "2026-03-26", "2026-03-31", "2026-04-03", "2026-04-14", "2026-05-01",
                "2026-05-28", "2026-06-26", "2026-09-14", "2026-10-02", "2026-10-20", "2026-11-10", "2026-11-24", "2026-12-25"]
CHAT_CAPITAL_PER_LOT = 85000      # broker margin per lot (user, 2-Dec-2026), met with pledged collateral
CHAT_DD_REVIEW_RS = 8500          # pause and review at a drawdown of 10% of the capital (user's limit)
CHAT_STOP_LIMIT_BUFFER_PCT = 10   # stop-limit order: limit price this % above the trigger (stop-market is often not allowed on options)
CHAT_WIDE_QUOTE_PCT = 25          # a quote whose bid-ask is wider than this % of its mid (and > 0.5 pt) is flagged WIDE
CHAT_ALERT_TIME = "10:05"         # calendar reminder time on expiry days (entry at 10:15)

# ---- data handling ----
STALE_WARN_MIN = 5                          # intraday: a fallback price older than this is flagged STALE
MAX_AFTER_MIN_AT_ENTRY = 5
CACHE_DIR = ROOT / "data" / "cache"         # data/cache/<key>/<date>.csv, 1-minute candles
CALENDAR_CSV = ROOT / "data" / "nifty_trading_days.csv"
REFERENCE_XLSX = ROOT / "data" / "reference" / "stockmock_expiry_ccs_10_3.xlsx"
REFERENCE_CSV = ROOT / "data" / "reference" / "stockmock_trades.csv"
OUTPUT_DIR = ROOT / "output"
EXTRA_HOLIDAYS = []                         # confirmed holidays missing from Breeze's daily calendar
# Diwali Muhurat sessions (about one hour in the evening): Breeze lists them as trading days, but they are never an expiry day
# (21-Oct-2025 expiry moved to Mon 20-Oct; Thu 4-Nov-2021 to Wed 3-Nov). Add each year's date when NSE announces it.
MUHURAT_DAYS = ["2019-10-27", "2020-11-14", "2021-11-04", "2022-10-24", "2023-11-12", "2024-11-01", "2025-10-21", "2026-11-08"]

# ---- downloader (ccs/downloader.py): which call strikes to fetch on each expiry day ----
BAND_BELOW_ATM = 100              # start the call band this many points below ATM (the Rs 10 call can be at the money on calm days)
BAND_MAX_ABOVE_ATM = 2500         # never go further than this above ATM
BAND_STRIKES_BELOW_BUY = 2        # stop after this many consecutive strikes priced below BUY_PREMIUM at every entry time
BAND_MAX_EMPTY = 3                # ... or after this many consecutive strikes with no trades at all
INDEX_CLOSE_CSV = ROOT / "data" / "nifty_close_nse.csv"   # NSE official closing value on expiry days (settlement)
NSE_DAILY_CSV = ROOT / "data" / "nse_daily.csv"            # NSE daily NIFTY OHLC + India VIX close (filters)

# ---- Breeze API limits ----
PAUSE_SEC = float(os.environ.get("CCS_PAUSE_SEC", 0.65))   # stays under 100 calls/min
DAILY_CALL_LIMIT = 4800                                     # Breeze allows 5000/day

# ---- fills ----
SLIPPAGE_PCT = 0.5                # % of premium against us on every fill, as StockMock (sell x 0.995, buy x 1.005); none at settlement
# Stop check, StockMock's way (reconciled 1-Dec-2026 on 27-Jan / 10-Feb-2022): every minute, spread value = short leg's HIGH - long
# leg's HIGH; exit at those two highs. "close" = minute closes instead. StockMock applies its 0.5% slippage at entry only.
STOP_CHECK = "high"
# How a net-credit stop is filled once triggered: "level" = exactly at the stop (StockMock books every stop at -70% of the credit even
# when its own leg prices show worse - optimistic); "close" = the trigger minute's closes; "high" = both legs at the minute's high
# (pessimistic). The report shows all three for the key combinations.
STOP_FILL = "high"
STOP_FILLS_REPORTED = ["level", "close", "high"]
EXIT_SLIPPAGE = False
SLIPPAGE_PTS = 0.0               # extra points against us on every fill (entry and exit, incl. stops) - sensitivity tests
STT_SELL_HISTORY = [("2024-09-30", 0.0625), ("2099-12-31", 0.10)]   # % STT on option sell premium, by trade date

# ---- costs (approximate; check the broker's contract note) ----
COSTS = dict(
    brokerage_per_order=20.0,     # Rs per executed order (4 per spread: 2 in, 2 out; 2 if both legs expire)
    stt_exercise_pct=0.125,       # % of settlement value of a long option that expires in the money (hold-to-expiry mode)
    exch_txn_pct=0.03503,         # % of premium turnover
    sebi_per_crore=10.0,
    stamp_buy_pct=0.003,
    gst_pct=18.0,
    slippage_pts_per_leg=0.0,     # adverse points per leg per fill (StockMock builds in 0.5% of premium)
)
