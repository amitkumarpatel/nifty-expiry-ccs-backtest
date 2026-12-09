# R18C forward test – expiry-day checklist (first day: Tue 8-Dec-2026)

Rule (unchanged, R18C): at 10:15 on NIFTY's weekly expiry day SELL the call priced closest to ₹18, BUY the call priced closest to ₹1.5 above it
(never more than 300 pts above the sold strike). Stop: buy back both legs when the sold call trades at **2× its fill** (from 15-Dec-2026, your decision 9-Dec; 8-Dec was 1.5×). No target, hold to expiry,
1 lot (65), no re-entry, no filters. Shadow logs only: 1.5× stop, hedge ≤ 150 pts. Review line: drawdown −₹8,500. You place every order.

## Before 10:00
- [ ] Today is an expiry: Tue 8-Dec-2026, lot 65 (`ccs_chat.py expiries` confirms). Margin ≈ ₹85–90k free (pledged liquid fund) + ≈ ₹10k cash.
- [ ] Note for the journal (already looked up for today, from NSE's daily index file):
      NIFTY close Mon 7-Dec 25,921.20; India VIX close 7-Dec 14.96, five sessions earlier (30-Nov) 16.16 → **vix_5d_chg_pct −7.4**.
- [ ] Optional: the sold call's 09:20 price – only once you know which strike you sold (read it off its chart later).

## 10:00 – automatic alert (Mac)
launchd job `com.r18c.expiry-alert` runs `scripts/expiry_alert.py` every weekday at 10:00; on an expiry day it fetches NSE's chain, runs the pick
and shows a macOS notification: SELL / BUY legs, credit, stop. Full output in `logs/expiry_alert.log`. It is a 10:00 preview – re-check at 10:15.

## Phone only (no Mac)
Journal = Google Sheet 'R18C forward test journal' https://docs.google.com/spreadsheets/d/109IOagdh3GLdKXSabiYMYEcDxwwEAhKkCpzfLGm4uo0/edit
(tabs Journal / Summary / Guide; Summary uses whole-column formulas so appended rows are always counted).
Calendar file `journal/r18c_expiries.ics` (expiries to 25-Jan-2027, reminders 10:05 and 10:14; 26-Jan-2027 Republic Day → Mon 25-Jan). At 10:15 screenshot the
broker's NIFTY call chain (today's expiry, ATM to ~800 pts above, with bid / ask / LTP) and send it to Claude with the expiry-ccs-chat skill: "R18C pick".
Regenerate the calendar when NSE publishes the 2027 holidays: `expiries --n 26 --ics r18c_expiries.ics` (after adding them and rebuilding).

## 10:10–10:15 – the pick
1. Fetch the chain (read-only, NSE public data, lags a few minutes):
   `python3 scripts/nse_chain.py` → writes `output/chain_2026-12-08.csv` and prints the spot and the next command.
   Or screenshot the call side (ATM to ~800 pts above: strike, bid, ask, LTP) and paste it into the Claude chat skill.
2. Run the pick: `python3 skills/expiry_ccs_chat/dist/expiry-ccs-chat/scripts/ccs_chat.py pick --chain output/chain_2026-12-08.csv --spot <spot> --expiry 2026-12-08 --time 10:15 --vix-5d-chg -7.4`
3. Check the two strikes' bid/ask **in the broker** – the NSE page lags; if the broker's prices put a different strike closest to ₹18 / ₹1.5,
   go by the broker's live prices and note it.
   (Dry run on Monday's close, NOT today's prices: sold 26100 CE ≈ ₹20, hedge capped at 300 pts → 26400 CE ≈ ₹2.2; by 10:15 on expiry day the
   ₹18 call will sit closer to the money.)

## 10:15 – orders (limit orders near the mid)
1. BUY 65 × hedge call first.
2. SELL 65 × the ≈ ₹18 call.
3. Immediately: STOP-LOSS (stop-limit) BUY 65 × the sold call – trigger = **2 × your actual sell fill**, limit = trigger + 10%
   (`ccs_chat.py stop --fill <fill>` prints both). Example: fill ₹18.00 → trigger ₹27.00, limit ₹29.70.
   If the stop fills, sell the hedge right away (and note the 150-pt shadow hedge's price at that moment).
4. Paste the JOURNAL LINE that `pick` prints into `journal/r18c_forward_journal.csv`, with fill_sold / fill_hedge = real fills and the bid/ask.

## During the day (no action unless the stop fills)
- Shadow log only: the time the sold call first trades at 1.5× and at 2× its fill, and its day high (the high decides the 1.5× shadow on days the 2× stop does not fill). **No re-entry after a stop.**
- ⚠ **15:15–15:30 closing session: your broker blocks orders.** R18C needs no order at the close (it holds to expiry, cash-settled), so the rule
  is not broken. The one exposure: a stop that triggers after 15:15 – you could not place or modify an order then. Backtest 2019–Nov-2026:
  **0 of 182 stops came after 15:15** (latest 15:09) and only 7 of 407 days settled above the sold strike (all small, net +₹4.8k together).
  Check in the broker whether a pending stop order placed in the morning still triggers in that window; if NIFTY is close to the sold strike
  around 15:05, that is your one chance to act (any early exit = a deviation – write it in `notes`).

## After 15:30
- Get NSE's official NIFTY close (archives.nseindia.com/content/indices/ind_close_all_08122026.csv, "Nifty 50" close) and run
  `close --row "<line>" --settle <close>` (no stop) or `close --stopped ...` then `shadow ...` (stopped day). Save the updated line in the journal.
- `account --rows journal/r18c_forward_journal.csv` once trades are closed: net, drawdown vs −₹8,500, fill costs, both shadows.
