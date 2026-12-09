# NIFTY expiry-day call credit spread – backtest

A separate strategy with separate capital: on NIFTY's weekly expiry day, sell an out-of-the-money call (premium near ₹10) and buy
a further call (near ₹3) as the hedge, and close the same day. This project replays it on ICICI Breeze 1-minute option prices and
reconciles it with the StockMock run in `data/reference/`.

## Setup
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env        # then fill in your Breeze key and secret (never commit .env)
source .venv/bin/activate
python scripts/login_url.py # each day: log in, copy apisession=... into BREEZE_SESSION in .env
```

## Selected rule (2-Dec-2026): R18C
On NIFTY's weekly expiry day at 10:15: sell the call priced closest to ₹18, buy the call priced closest to ₹1.5 above it (never more than 300 points above
the sold strike). Buy back both legs if the sold call reaches 1.5× its sale price; otherwise hold to expiry. 1 lot, every expiry, no target, no re-entry.
Backtest (lot 65, 0.25 pt slippage, costs): 2022 – Nov 2026 ₹52,060, ≈ 1.04% a month on ₹85k margin, max drawdown −₹3,895; 2019 – Nov 2026 ₹72,326 / −₹6,258.
Trade list: `python scripts/trade_list.py --variant R18C` → output/CCS_R18C_trade_list.xlsx. Every study behind the choice is listed in CLAUDE.md.

**Forward test from Tue 8-Dec-2026** (user's decision 5-Dec-2026): R18C exactly as above, 1 lot, live stop 1.5× on 8-Dec; **from the 15-Dec-2026 expiry the live stop is 2×** (user's decision 9-Dec-2026: after the 8-Dec stop hits and the recent market movement 2× has done better than 1.5× recently, so it replaces it; 1.5× is now the shadow). Two versions of the same trade are
shadow-logged only (live stop 2× from the 15-Dec-2026 expiry, user decision 9-Dec-2026; until then 1.5× live and 2× shadow): the stop at the other multiple (decided 4-Dec-2026) and the hedge no more than 150 points above the sold call (decided 5-Dec-2026; backtest 2022 – Nov 2026
₹44,046 ≈ 0.88% a month, same drawdown −₹3,902, worst case if a stop fails ≈ ₹9.4k instead of ≈ ₹19k). Review line: a drawdown of ₹8,500 (10% of ₹85k).
Compare them after 12–15 expiries, with real fills. Journal: fills and bid/ask, the sold call's 09:20 price, India VIX 5-day change, the first time the
sold call trades at 1.5× / 2× its fill and its day high, and the 150-point hedge's price at the pick and, on a stop, at that moment.

## Expiry-day alert (Mac, read-only)
`scripts/expiry_alert.py` runs every weekday at 10:00 through launchd (`scripts/launchd/com.r18c.expiry-alert.plist`, installed in
~/Library/LaunchAgents). On a NIFTY weekly expiry day it fetches NSE's public call chain (`scripts/nse_chain.py`), runs the R18C pick and shows a
notification with the SELL / BUY legs, credit and stop; the full pick and journal line go to `logs/expiry_alert.log`. Other days it does nothing.
The Mac must be on and logged in (if asleep at 10:00 it runs on wake). Test: `.venv/bin/python scripts/expiry_alert.py --force`.
Remove: `launchctl bootout gui/$(id -u)/com.r18c.expiry-alert && rm ~/Library/LaunchAgents/com.r18c.expiry-alert.plist`. Never places orders.

## NIFTY and SENSEX
The same engine and scripts run on SENSEX (BSE) with `--symbol sensex`; `trade_list.py --symbol both` also builds a combined sheet (one margin,
two trades a week – SENSEX expires Fri / Tue / Thu, NIFTY Thu / Tue; only 5 days in 2024 had both, after a Friday holiday). SENSEX uses the NIFTY rule in rupees per lot: premiums × 3.25
and widths × 3.25 (R18C = sell ≈ ₹58.5, buy ≈ ₹4.9 within 1,000 points, stop 1.5×), settled at BSE's final settlement price from its public bhavcopy.
```bash
python scripts/probe.py --symbol sensex            # Breeze check (~50 calls); Breeze has SENSEX options only from the 31-May-2024 expiry
python scripts/download.py --symbol sensex --from 2024-05-01 --to 2026-11-30   # ~2,600-3,900 calls, restart-safe
python scripts/trade_list.py --variant R18C --symbol both
python scripts/backtest.py --symbol sensex
```
Slippage (`--slip`) is in NIFTY points; SENSEX gets 3.25× that (same rupees per lot).

**First result (3-Dec-2026, 31-May-2024 – 26-Nov-2026, 0.25-pt slippage, ₹85k capital):** NIFTY alone 130 trades ₹23,388 (0.89%/month, max drawdown −₹3,730);
SENSEX alone 129 trades ₹2,678 (0.10%/month, −₹6,028, 2025 a losing year); both together ₹26,065 (0.99%/month, −₹5,420). Monthly correlation −0.08.
SENSEX's expiry days rose more after 10:15 (the index reached the sold strike on 40% of days vs 33%), so it stopped out more; every SENSEX variant
is weak in this period. Breeze has SENSEX option candles only from the 31-May-2024 expiry. Not adopted.

## Chat helper for Claude, ChatGPT or Gemini (phone)
Two packages in `skills/expiry_ccs_chat/`, built from the same script and instructions:
- `expiry-ccs-chat.zip` – Claude skill: upload in claude.ai (Settings → Capabilities → turn on code execution → Skills).
- `expiry-ccs-portable.zip` – for ChatGPT (Custom GPT or Project), Gemini (Gem) or any assistant that can run Python: paste `INSTRUCTIONS.md` as the
  instructions, upload `ccs_chat.py` as a file and turn on the code tool (ChatGPT: Code Interpreter). Step-by-step in `SETUP.md` inside the zip.

On expiry day paste or screenshot the NIFTY call chain and ask for the R18C pick: it prints the strikes, prices, credit, stop, the 2× shadow level, the
150-point hedge shadow, the three orders and a journal line. `log` fills in journal fields, `close` books a stop or the settlement (and both shadows when
they are known), `shadow` adds the shadow results of a stopped day (2× after 15:30; the 150-point hedge from its price at the stop), `account` shows net,
drawdown, fill costs and both shadows. `expiries --ics` makes a calendar file with
reminders before 10:15. It never places orders. Rebuild both with
`.venv/bin/python skills/expiry_ccs_chat/build_chat_skill.py` after any rule, lot or holiday change, then re-upload.

Google Sheets journal (9-Dec-2026): `CHAT_JOURNAL_SHEET_URL` in `ccs/config.py` points the Claude skill at the forward-test sheet; the
build appends `sheet_section.md` to SKILL.md (Claude only), so the chat writes every journal line to the sheet's `Journal` tab with the
Google Sheets connector (turn it on in the chat). Set it to None to leave the section out.

## Rules being tested
See `CLAUDE.md` ("Rules" and "Variants"). Reference: StockMock, Jan-2022 – Sep-2026, 246 expiry days, net ₹34,385, max drawdown −₹1,086.

## Steps
1. `python scripts/make_reference.py` – reads the StockMock workbook into `data/reference/stockmock_trades.csv` and checks lot sizes and
   stop levels (offline).
2. `python scripts/probe.py --dry-run`, then `python scripts/probe.py` – checks that Breeze has weekly-expiry option candles on 11 sample
   expiry days from 2019 to 2026 (≈ 55 API calls) and compares our 10:15 prices with StockMock's.
3. Downloader and engine – next, after the probe.

## Notes
- Backtest results are not a forecast; 1 lot; costs approximate (`ccs/config.py` COSTS).
- Historical data only – nothing here places orders.
