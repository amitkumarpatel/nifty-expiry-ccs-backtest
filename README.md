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

## Chat helper for Claude, ChatGPT or Gemini (phone)
Two packages in `skills/expiry_ccs_chat/`, built from the same script and instructions:
- `expiry-ccs-chat.zip` – Claude skill: upload in claude.ai (Settings → Capabilities → turn on code execution → Skills).
- `expiry-ccs-portable.zip` – for ChatGPT (Custom GPT or Project), Gemini (Gem) or any assistant that can run Python: paste `INSTRUCTIONS.md` as the
  instructions, upload `ccs_chat.py` as a file and turn on the code tool (ChatGPT: Code Interpreter). Step-by-step in `SETUP.md` inside the zip.

On expiry day paste or screenshot the NIFTY call chain and ask for the R18C pick: it prints the strikes, prices, credit, stop, the three orders and a journal
line. `expiries --ics` makes a calendar file with reminders before 10:15. It never places orders. Rebuild both with
`.venv/bin/python skills/expiry_ccs_chat/build_chat_skill.py` after any rule, lot or holiday change, then re-upload.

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
