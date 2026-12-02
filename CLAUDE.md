# CLAUDE.md – NIFTY expiry-day call credit spread backtest

## What this project is
A SEPARATE strategy with SEPARATE capital (user's decision, 1-Dec-2026): an intraday call credit spread on NIFTY's weekly expiry
day. It has no code or data link to the monthly iron-condor project (`../nifty-iron-condor-backtest`); the Breeze plumbing was
copied, not imported. The only planned contact is a read-only correlation check against that project's trade workbook at the end.
Owner: beginner-to-intermediate options trader, conservative, capital preservation first. Explain decisions plainly, in rupees.
Not investment advice.

## Status
- SELECTED RULE (user, 2-Dec-2026): R18C = on NIFTY weekly expiry day at 10:15 sell the call closest to ₹18, buy the call closest to ₹1.5 above it but
  never more than 300 pts above the sold strike, buy back both legs when the sold call reaches 1.5× its fill, else hold to expiry; 1 lot, no filters, no
  target, no re-entry. Capital ≈ ₹85–90k margin from pledged liquid-fund collateral + ≈ ₹10k cash. `SELECTED_VARIANT` in ccs/config.py.
  Trade list output/CCS_R18C_trade_list.xlsx (`python scripts/trade_list.py --variant R18C`): lot 65, 0.25 pt – 2022–26 256 tr ₹52,060 / ₹882 a month /
  1.04% of ₹85k / max DD −₹3,895 (4.6%) / worst month −₹1,460 / worst trade −₹1,094 / 55.5% wins / 110 stops / 142 expired worthless; 2019–26 407 tr ₹72,326 /
  0.91% / −₹6,258; every year positive (2019 11.9k, 2020 3.6k, 2021 4.8k, 2022 21.4k, 2023 6.8k, 2024 9.1k, 2025 8.6k, 2026 6.2k); worst case if a stop fails
  ≈ ₹19k a lot. Next: StockMock check by the user, then paper trading (log fills / bid-ask, the sold call's 09:20 price, VIX 5-day change).
- Created 1-Dec-2026; first commits 2-Dec-2026 at the user's request (repo-local identity amit <1357109+amitkumarpatel@users.noreply.github.com>, no
  remote). Commit only when the user asks; small, reviewable commits; never commit .env, logs/, data/cache/ or output/.
- Done: reference extracted from the StockMock run; weekly-expiry generator matches all 246 StockMock expiry days (Muhurat
  sessions are never expiry days – `MUHURAT_DAYS`); 2021 = 52 expiries, 2019–20 = 105; probe script ready (dry run: 11 sample days, ≈ 55 calls). Next: probe (needs the
  user's Breeze session), then the downloader and the engine, reconcile with StockMock 2022–26, then 2021, then 2019–20.

## Rules – StockMock "finalised" run (data/reference/stockmock_expiry_ccs_10_3.xlsx, label SM70)
- Weekly expiry day only (Thursday until Aug-2025, Tuesday from Sep-2025; holiday → previous trading day). 1 lot.
- 10:15 entry: SELL the expiry's call whose premium is closest to ₹10, BUY the call closest to ₹3. ATM by spot.
- Stop: combined MTM loss = 70% of the net credit ("Stop Loss: Combined Premium 70%"); no target; exit 15:29; no re-entry,
  no adjustment, no "move SL to cost". StockMock builds in 0.5% slippage on options.
- StockMock result Jan-2022 – Sep-2026: 246 expiries, net ₹34,385, 158 W / 88 L (88 stops), max DD −₹1,086, margin est. ₹79,912,
  by year 2022 ₹8,809 / 2023 ₹7,397 / 2024 ₹2,436 / 2025 ₹11,273 / 2026 (to Sep) ₹4,470.
- Reference quirks (scripts/make_reference.py): stopped losses run 0.70–2.85× the credit (median 0.84 – one-minute jumps);
  7-Sep-2023 and 16-Nov-2023 picked the SAME strike for both legs (zero-width, −₹1); SL checks start 10:16; lot 25 on 30-Jan-2025
  (monthly listed before the 20-Nov-2024 change → `LOT_SIZE_OVERRIDES`). 30-May-2024 lot = 25 (NSE: every contract expiring after 26-Apr-2024 got 25 – Zerodha bulletin of the 2-Apr-2024 circular).

PROBE 1-Dec-2026 (55 calls, output/probe_report.csv): Breeze has weekly-expiry call candles on all 11 sample days 2019–2026 (full day,
≈ 375 candles near the money; far strikes thin in 2019 – 9–134 candles) and NIFTY 1-minute index candles. ENTRY PRICE CONVENTION:
StockMock's 10:15 entry = the OPEN of the 10:15 candle less 0.5% slippage (sell × 0.995, buy × 1.005) – 4 of 5 sample days within
0.05 pt, 13-Apr-2026 0.3 off (fast minute). Premium levels: in 2019 the ₹10 call sat only ≈ 50–80 pts above spot (cheap expiry-day
options at NIFTY 11k), in Mar-2020 several hundred – the rupee-premium rule picks very different distances by year.

ENGINE CONVENTIONS (ccs/engine.py, reconciled with StockMock 1-Dec-2026): entry = OPEN of the entry minute, 0.5% slippage at entry only
(sell × 0.995, buy × 1.005; `EXIT_SLIPPAGE` False); stops and targets measured on the FILLED credit; stop check from the minute after
entry using both legs' minute HIGH (spread value = short high − long high), exit at those highs (`STOP_CHECK` = "high"; "close" =
alternative); short-leg stops (V1/V3/V3b) trigger on the short leg's high and fill at the level or the open if it jumped past; target on
minute closes; time exit at the OPEN of 15:15 / 15:29; settle = NSE official close (data/nifty_close_nse.csv), STT on an ITM long call.
First 12 StockMock days (Jan–Mar 2022): 11 within ₹50 (8 within ₹1; 27-Jan stop at 14:24 −₹313.60 vs −₹312); 10-Feb-2022 a ₹3 tie on the
hedge (17650 at 4.40 vs 17700 at 1.60 – both ₹1.40 from ₹3; data differ at the tick) → −₹468 vs −₹275.
DOWNLOADER (scripts/download.py, ccs/downloader.py): per expiry day the index, ATM CE + PE at each entry time, calls from ATM − 100 up to two
strikes below ₹3 at every entry time, and the V1 strikes; ≈ 13–18 calls a day; restart-safe; an empty index file is re-fetched, and if
Breeze still has none the band is centred on NSE's official open (31-Mar-2022 came back empty on the first pass).

FIRST FULL RUN 1-Dec-2026 (2021-01 .. 2026-11, 308 weekly expiries, 4,284 Breeze calls; output/CCS_backtest_report.xlsx; 1 lot, after costs).
RECONCILED: StockMock books every stop at exactly −70% of the credit even when its own leg prices show worse (30-Apr-2025 legs −₹1,054,
booked −₹435) → `STOP_FILL` = level reproduces it: ours ₹34,965 vs StockMock ₹34,385 gross, 239/246 days within ₹50 (TIME exits 158/158).
COSTS DOMINATE: avg credit 6.47 pts × lot ≈ 56 → avg gross ≈ ₹98 a trade vs costs ≈ ₹95 with a 15:29 exit (4 orders) / ₹66 holding to expiry
(2 orders; every trade that reached expiry expired worthless – 189/189). StockMock's ₹34,385 is before costs.
RESULTS, 10:15 entry, hold to expiry, no target (net / max DD / worst; stop fill level | close | high): SM70 ₹19,170 / −₹2,817 / −₹644 |
₹17,042 / −₹3,158 | ₹9,782 / −₹4,343 / −₹1,100; SM80 ₹17,031 | ₹14,176 | ₹6,457; V2 ₹16,671 | ₹15,047 | ₹7,258. V3 (short call stop at 2× entry, a
plain broker stop order) ₹17,870 / −₹4,265 / −₹1,015, 70.5% wins, by year +1.8k / +4.6k / +3.8k / −2.1k / +6.4k / +3.3k; V3b ₹13,365 / −₹6,102;
V1 (straddle strikes) ₹4,550. Exit 15:29 instead of expiry costs ≈ ₹9k (exit orders). 11:00 ENTRY loses or is flat in every version (SM70
₹−7.2k…+₹5.7k, DD −₹9k…−₹15k) → keep 10:15. TARGETS all worse than none – re-run with 60 / 70 / 80% at the user's request (SM70 10:15, close fill, net / DD): none ₹17,042 / −₹3,158;
80% −₹317 / −₹4,080; 70% −₹4,185 / −₹5,629; 60% −₹8,290 / −₹8,823 (level fill ₹19,170 / ₹1,936 / −₹1,566 / −₹5,599); V3 none ₹17,870, 80% −₹2,017,
70% −₹3,895, 60% −₹9,378. Each target exit pays 2 exit orders (≈ ₹47) and gives up 20–40% of a ≈ ₹360 credit; it saves only 9–23 stops.
With an 80% target every trade ends by target or stop. CLOSED: no target, hold to expiry (user's preference).
CORRELATION with the condor rulebook (monthly, 2021–26): 0.09 (SM70) / 0.13 (V3); of the rulebook's 8 worst months the expiry strategy lost in
3 (−₹26…−₹972). OPEN: real margin (StockMock estimate ₹79,912 looks high for a ₹100–150-wide spread – get a broker basket margin), real
slippage on ₹3 options (0.5% = 0.015 pt is optimistic; 0.25 pt a leg ≈ −₹8–9k over the period), 2019–20 (≈ 1,500 calls, next quota day).

VARIANT EXPLORATION 1-Dec-2026 (scripts/explore_variants.py -> output/CCS_variants.xlsx; 10:15, hold to expiry, no target, net stops filled at
the minute close; net / max DD / worst; 2021–23 | 2024–26). A STOP: net 50–200% all below net 70% (₹17,042 / −₹3,158); SHORT CALL 1.5× ₹19,632 /
−₹2,413 / −₹640 (11.6k | 8.1k) beats the base on both; short 2.5× ₹19,858 / −₹5,038; 3× ₹13,365; 4× ₹5,561; NIFTY-touch stops (sold strike −50…+25)
−₹3.2k…+₹2.7k / DD −₹12k…−₹27k; NO STOP −₹7,769 / −₹36,483 – the stop is essential. B STRIKES: profit rises steadily with the sold premium and with a
smaller hedge (₹1.5–2 > ₹3 > ₹5); fixed widths +50/+100 no better than ₹3 (+150/+200 often not downloaded). C ENTRY TIME (9:30–13:30): net70 peaks
sharply at 10:15 (10:00 ₹8.1k, 10:30 ₹5.5k – partly fitted, the user picked 10:15 from StockMock); short 2× flatter (10:00 ₹18.4k, 10:15 ₹17.9k,
11:30 ₹14.4k, 12:00 ₹13.8k); before 10:00 and after 12:30 poor. E RICH PREMIUMS (sell ₹12–40 / hedge ₹1.5–2): sell 20 / 1.5 short 1.5× ₹63,455 /
−₹4,916 / −₹1,132, 0 losing years; sell 30 / 1.5 short 1.5× ₹1,09,875 / −₹6,783 / −₹1,592 (60.2k | 49.7k); short 2× ₹1,24,963 / −₹8,546; net 70%
₹1,08,845 / −₹9,167 (high fill ₹85,877 / −₹11,693); sell 40 ≈ ₹1.25–1.40L / DD −₹10k…−₹13k. Max loss per trade if a stop fails = (width −
credit) × lot: avg ₹15–17k, up to ₹73k (hedge ₹1.5 is ≈ 300 pts away). SLIPPAGE (points per leg per fill, all fills incl. stops): base 10/3
0.5 pt −₹15,935, 1 pt −₹69,909 – its edge ≈ ¼ pt a fill, NOT tradeable; 10/3 short 1.5× 0.5 pt −₹6,198; 20/1.5 short 1.5× ₹35,985 / ₹7,179;
30/1.5 short 1.5× ₹88,162 / −₹7,465 (0.5 pt), ₹53,203 / −₹9,373 (1 pt); 30/1.5 short 2× ₹1,06,840 / ₹82,685; 40/1.5 short 1.5× ₹1,03,419 / ₹75,306.
Rich premiums survive costs because the credit is 4× larger against the same per-order charges. NOT ADOPTED – chosen after seeing the data;
needs 2019–20, real margin (closer to the money, wider spread) and real stop-fill slippage.
D FILTERS (terciles of features known at 10:15; data/nse_daily.csv = NSE NIFTY OHLC + India VIX 2018-12..2026-11): for sell 30 / 1.5 short 1.5×
EVERY bucket is profitable (weakest: VIX prev close 13.2–16.8 ₹6.2k on 102 tr vs ₹44.6k below / ₹59.1k above; monthly-expiry days avg ₹279 vs
₹380). Base 10/3: VIX middle third loses (−₹2.7k net70, −₹1.7k short 1.5×), low credit third ≈ 0, extreme previous-day / 5-day / morning moves
weaker. The VIX pattern is middle-only (not monotonic) – likely noise; no filter adds as much as the strike choice. Not adopted.

2019–20 DOWNLOAD (1-Dec-2026, first part): 56 of 99 expiry days done (14-Feb-2019 .. 5-Mar-2020, 600 calls, no errors; NSE closes for all 99); the rest
(12-Mar-2020 .. 31-Dec-2020, incl. the COVID crash) on the next quota day: `python scripts/download.py --from 2019-02-14 --to 2020-12-31 --limit 4700`.
PRELIMINARY OUT OF SAMPLE (56 days, 10:15, hold to expiry, close fill; net / max DD; 0.5-pt slippage in brackets): 10/3 net70 ₹5,568 / −₹1,247 (−₹1,867);
10/3 short 1.5× ₹5,841 / −₹1,840 (−₹1,487); 20/1.5 short 1.5× ₹14,329 / −₹3,479 (₹7,818); 30/1.5 short 1.5× ₹15,058 / −₹8,916 (₹10,392); 30/1.5 short 2×
₹5,860 / −₹9,779; 30/1.5 net70 ₹15,111 / −₹6,250. Jan–Mar 2020 negative for the rich versions (−₹1.3k…−₹6.3k). MONEYNESS DRIFT: a fixed rupee premium
sits at very different distances – median sold strike above spot: ₹30 = −3 pts in 2019 (AT the money) vs 13–69 pts (0.07–0.29%) in 2021–26; ₹20 =
19 pts in 2019 vs 37–98 pts; ₹10 = 56 pts in 2019 vs 84–164 pts (0.43–0.71%). A distance-based rule (% of spot or delta) is the natural correction.

2019–20 COMPLETE (1-Dec-2026, 507 more calls – Breeze served ≈ 5,450 calls that day, past its documented 5,000). OUT OF SAMPLE 2019–20, 99 expiries
(10:15, hold to expiry, close fill; net / max DD; 0.5-pt in brackets): 10/3 net70 ₹8,366 / −₹2,413 (−₹5,255); 10/3 short 1.5× ₹10,226 (−₹2,915); 10/3 short 2×
₹11,081 (₹2,359); 15/1.5 short 1.5× ₹25,309 / −₹2,191 (₹10,348); 20/1.5 short 1.5× ₹28,528 / −₹3,851 (₹16,379 / −₹7,866), no losing year; 30/1.5 short 1.5×
₹24,146 / −₹9,023 (₹15,993); 30/1.5 net70 ₹28,540 / −₹9,778. COVID weeks (Feb–Apr 2020): no week worse than −₹1.3k for 20/1.5 or 30/1.5 short 1.5× (the stop
held); 30/1.5 net70 −₹4,121 on 19-Mar-2020. COMBINED 2019 – Nov 2026 (407): 20/1.5 short 1.5× ₹91,982 / −₹4,916, every year positive (2019 15.6k, 2020 12.9k,
2021 7.9k, 2022 18.1k, 2023 5.8k, 2024 4.2k, 2025 17.8k, 2026 9.7k); 0.5 pt ₹52,363 / −₹7,866 (0 losing years); 1 pt ₹9,661. 30/1.5 short 1.5× ₹1,34,021 /
−₹9,023 (0.5 pt ₹1,04,155 / −₹11,313). 15/1.5 short 1.5× ₹69,581 / −₹3,837 (0.5 pt ₹26,132). Current 10/3 net70 ₹25,408 / −₹3,158 (0.5 pt −₹21,191).
LEADING CANDIDATE: sell ~₹20 / buy ~₹1.5 calls at 10:15, stop when the sold call reaches 1.5× its price, hold to expiry – NOT ADOPTED (user's decision;
next: distance-based strike rule, broker margin, real stop fills). output/CCS_2019_2026_candidates.xlsx.

RISK PROFILE 'about 2% a month, limited drawdown' (1-Dec-2026, scripts/risk_profile.py -> output/CCS_risk_profile.xlsx; 2019 – Nov 2026, 407 expiries,
94 months, every trade at lot 65, 10:15, hold to expiry, short-call stops; 145 variants: sell premium ₹12–25 or sell 0.15–0.5% above spot × hedge
₹1.5/2/3 × stop 1.25–2×). Ranked on drawdown as % of the capital that makes 2% a month (capital = avg monthly profit / 2%), at 0.5 pt slippage.
BEST FIT: sell ≈ ₹20 / buy ≈ ₹1.5, stop when the sold call reaches 1.5× – avg ₹1,096 a month, max DD −₹5,434, worst month −₹2,517, 74.5% positive
months with no slippage (2%/month on ≈ ₹54k → DD 9.9%); at 0.5 pt ₹652 a month, DD −₹7,213, worst month −₹4,152 (2%/month on ₹32.6k → DD 22%).
Monthly return at a drawdown limit (capital = DD / limit): DD ≤ 10% → 2.0%/month (no slippage) / 0.9% (0.5 pt); DD ≤ 15% → 3.0% / 1.36%; DD ≤ 5% → 1.0% /
0.45%. Next: premium 18 or 20 / hedge 1.5 / stop 2× (DD 13.7% no slip, 21.6–22.5% at 0.5 pt). Distance-based sold strikes (0.15–0.5% above spot)
ranked lower (best 31% DD at 0.5 pt). Current 10/3 net70 at lot 65: ₹327 a month no slip; loses at 0.5 pt. Real slippage decides which column
applies – paper-trade to measure it; capital must also cover the broker margin (not yet known).

USER DECISION 1-Dec-2026: maximum drawdown 10% of this strategy's capital. SIZING (candidate R20 = sell ≈ ₹20 / buy ≈ ₹1.5 / stop 1.5×, lot 65,
2019 – Nov 2026; output/CCS_sizing_10pct_dd.csv; capital = drawdown / 10%): on the HISTORICAL drawdown – no slippage ₹54k a lot → 2.0% a month;
0.25 pt ₹60k → 1.5%; 0.5 pt ₹72k → 0.9%. With a SAFETY MARGIN (drawdown in 95% of 20,000 reshuffled trade orders) – ₹99k → 1.1%; ₹1.18L → 0.74%;
₹1.42L → 0.46%. Worst month 2.3–5.8% of capital; longest losing run 5–6 expiries; 1% worst reshuffle ≈ 12% of the safety-sized capital.
Runners-up: sell 20 / hedge 2 / 1.5× ≈ same; sell 18 / 1.5 / 2× needs ≈ 40% more capital. 2% a month at ≤ 10% drawdown only holds with near-zero
slippage AND history repeating; realistic expectation ≈ 0.75–1.5% a month.
MARGIN (user, 2-Dec-2026): ≈ ₹80–90k for 1 lot, deployable with pledged collateral only → margin, not the 10% drawdown, sets the capital. On ₹85k a lot
(R20, all ≈ 4.3 weekly trades a month): options 1.29% a month (no slippage) / 1.04% (0.25 pt) / 0.77% (0.5 pt); historical DD 6.4 / 7.0 / 8.5% of ₹85k;
95%-of-reshuffles DD 11.7 / 13.9 / 16.7%; worst month 3.0 / 3.2 / 4.9%. Plus the pledged collateral's own yield (liquid fund ≈ 6.5%/yr ≈ 0.53%/month,
assumption) → ≈ 1.8 / 1.6 / 1.3% a month total. Index-fund collateral would break the 10% limit on its own (2020 −38%, 2022 −17%). Practical: losses
settle in ledger cash (keep ≈ ₹5–10k cash a lot); check the broker's cash vs collateral split (liquid ETFs/funds usually count as cash-equivalent).
Suggested paper trade: R20, 1 lot, ≈ ₹85–90k pledged in a liquid fund + ≈ ₹10k cash; log bid/ask on every fill (slippage decides the row).

UPTREND FILTER FOR R20 (2-Dec-2026, user request after the Nov-2026 stops; scripts/trend_filter.py -> output/CCS_trend_filters.xlsx; 407 expiries,
lot 65, 0.25 pt; skip the week if a feature known before 10:15 is above its 50/60/70/80/90th percentile). NO UPTREND FILTER HELPS: every return /
EMA / RSI / up-days / gap rule cuts profit (10-day rise > 4.23% −₹12.2k; 20-day > 6.34% −₹12.4k; RSI > 69.5 −₹11.4k; above EMA10 > 1.79% −₹10.1k; looser
thresholds −₹25k…−₹56k) with drawdown about unchanged (±₹1–2k). Uptrend weeks WIN MORE OFTEN than average (10-day rise > 4.2%: 41 tr, ₹12,237, 58.5%
wins vs 53.6% overall) – the 1.5× stop keeps rally losses small (avg −₹702 vs avg win ₹1,007). Rules that skip the Nov-2026 losers (3/9/17-Nov) also
skip the 23-Nov winner (+₹1,059, same uptrend: 20-day +13.7%, RSI 78.6). Only VIX 5-day change > 13.85% (+₹5.3k, better in all periods) and morning
move to 10:15 > 0.69% (+₹3.0k, DD −₹1.1k) add anything – both single 90th-percentile knife edges (next thresholds −₹3.2k / −₹7.8k), not uptrend
filters. Not adopted; trade every week.

INTRADAY SIGNALS FOR R20 (2-Dec-2026, user request; scripts/intraday_signals.py -> output/CCS_intraday_signals.xlsx; 407 expiries, lot 65, 0.25 pt; base
₹82,675 / DD −₹5,982). NONE HELPS – no rule is at least as good in all three periods, every one cuts profit. (1) First-hour filters known at 10:15
(position in the 09:15–10:14 range, range width, 10:00→10:15 move, gap, above previous-day high / below low, gap-up holding, sold-strike distance in
first-hour ranges or ATM straddles; 10–90th-percentile thresholds): best profit loss −₹0.7k…−₹3.5k (distance filters, no DD gain); the only DD gain,
skip when NIFTY is in the top 40% of its first-hour range (DD −₹3,587), costs ₹9.1k and 2024–26 halves (₹30.1k → ₹18.7k); skip above previous-day high
−₹23.8k. (2) Wait-for-confirmation entry (sell only after the ₹20 call dips 5–30% by 11:30 / 12:30): −₹12.6k…−₹68.1k. (3) Breakout exit (NIFTY closes above
the first-hour high + 0–0.5%): −₹3.6k…−₹39.4k, no DD gain. Intraday direction on expiry day is not predictable from these; the 1.5× short-call stop is the
intraday control. Do not re-test.

09:15→10:15 MOVE × SOLD-STRIKE DISTANCE FOR R20 (2-Dec-2026, user request; scripts/move_distance.py -> output/CCS_move_distance.xlsx; 406 expiries (31-Mar-2022 has
no index candles), lot 65, 0.25 pt; base ₹81,826 / DD −₹5,982). BUCKETS: falling mornings best (avg ₹218–330 a trade), 09:15→10:15 +0.1…+0.25% weakest (avg ₹54;
+0.25…+0.5% ₹185, > +0.5% ₹223 – not monotonic); prev close→10:15 > +0.75% the only losing bucket (34 tr −₹2,795); sold strike 50–150 pts above spot best (avg
₹238–417), < 50 pts ₹109–140, > 150 pts −₹4,870 (29 tr – very high-premium days). GRID (terciles): rising morning × close strike avg ₹68 (weakest, still
positive), falling × close ₹428. ENTRY RULES: skip if rising AND strike < 0.1% above spot +₹2.1k / DD −₹4,828 but 2024–26 lower and neighbours −₹1.6k / +₹1.0k;
skip on distance or on the move alone −₹6k…−₹28k. MINIMUM DISTANCE (move the ₹20 call out to ≥ X% above spot): always 0.1–0.4% −₹3.2k…−₹44.8k; RISING MORNINGS ONLY
0.1% +₹2.0k / −₹5,539; 0.15% −₹1.3k / −₹4,852; 0.2% −₹0.2k / −₹4,846 (DD 7.0% → 5.7% of ₹85k; 2019–20 16.2k vs 18.5k, 2021–23 38.5k vs 33.3k, 2024–26 26.9k vs
30.1k – not better in all periods); 0.25–0.4% −₹5.6k…−₹16.6k. EXITS AFTER ENTRY all worse: NIFTY at/within 0–50 pts of the sold strike −₹26.7k…−₹87.0k (spot
touches usually revert); NIFTY +0.2…+1% from 10:15 −₹27.7k…+₹0.2k. VERDICT: small, period-dependent information; the only candidate is 'min distance 0.15–0.2%
on rising mornings' (≈ same profit, ≈ ₹1.1k less drawdown) – shadow-log, not adopted. The 1.5× premium stop beats any spot-based exit.

FIRST-HOUR STOPS OF R20 (2-Dec-2026, user's pain point; scripts/early_stops.py -> output/CCS_early_stops.xlsx; 407 expiries, lot 65, 0.25 pt; base ₹82,675 /
−₹5,982, 187 stops). TIMING: 107 of 187 stops come before 11:15 (10:16–10:30 53 stops −₹38.0k; 10:31–11:15 54 −₹40.6k); later windows 37 / 23 / 20 stops. Held
without the stop those 107 trades would have made −₹118k (60 would have recovered) – early stops are mostly real moves; no stop at all ₹33,786 / DD −₹45,336.
ENTRY TIME (fresh ~₹20 / ~₹1.5 strikes): 10:15 best; 10:30 ₹58.2k / −₹16.7k; 10:45 ₹43.1k / −₹14.1k; 11:00 ₹24.7k / −₹20.1k (2024–26 −₹5.8k); 11:15 ₹40.0k;
11:30 ₹23.0k; 12:00 ₹16.8k – later entries collect less premium with the same gamma risk. On the 105 days the 10:15 trade stopped before 11:15 (−₹77.0k) the
11:00 entry still lost −₹33.4k (80 stopped again); 11:15 −₹13.4k. FIRST-HOUR RULES: stop 2× until 11:15 +₹3.6k but DD −₹7,225 (2019–20 and 2021–23 lower);
no stop until 10:45 +₹2.6k / −₹6,793; 2.5× −₹8.8k; 1.25× −₹40.3k; 10:15 only after a 15-min fall else 11:00 −₹25.5k; delayed entry (10:30 / 10:45 / 11:00) only if
NIFTY is not above its 10:15 level −₹58k…−₹78k; one re-entry at 11:15 / 11:30 after an early stop −₹13.4k / −₹15.8k. VERDICT: no rule improves both profit
and drawdown in all periods; first-hour stops (avg −₹735) are the cost of the trade. Keep 10:15 and the 1.5× stop. Do not re-test.

EARLY-STOP SKIP FILTER, FIT 2023–26 / TEST 2019–22 (2-Dec-2026, user request; scripts/early_stop_filter.py -> output/CCS_early_stop_filter.xlsx +
CCS_early_stop_filter_robustness.csv; R20, lot 65, 0.25 pt). 2023–Nov 2026: 204 trades ₹36,744, 66 stops before 11:15 (32%, −₹48,283); 2019–22: 203 trades ₹45,931,
39 early stops. No signal separates early stops well (|corr with P&L| <= 0.12 in the fit period). Best fit-period rules mostly FAIL the test: skip after a
1-day fall < −0.43% fit +₹4.6k / test −₹7.6k; 3-day fall < −1.48% +₹4.6k / −₹2.9k; first-hour range > 0.62% +₹2.3k / −₹23.7k; gap < −0.2% +₹1.8k / −₹14.0k.
GAIN IN BOTH (whole period, gain / max DD; by 2019–20 | 2021–22 | 2023–26): VIX up > 12–20% over 5 days +₹4.3k…+₹9.2k, DD ≈ −₹5.9k (2021–22 −₹0.7k…+₹1.1k;
8–10% lose) – the most consistent; the ₹20 call already > 25–50% above its 09:20 price at 10:15 +₹5.2k…+₹7.3k, DD −₹4.4k…−₹5.1k but 2021–22 always −₹2.3k…−₹3.2k
(10–15% lose; 89 such days: 38% wins, −₹6.6k); sold strike > 150–175 pts above spot +₹4.0k…+₹4.9k, almost all in 2023–26. COMBINED (call > 25% OR VIX > 14–16%
OR strike > 160–175 pts) +₹9.0k…+₹13.7k, DD −₹4.4k…−₹5.1k (5.2–6.0% of ₹85k), skips 125–132 days incl. 48 of 105 early stops, 2021–22 −₹2.2k…−₹4.6k. Fitted
after looking; candidates for the shadow log (log VIX 5-day change, the sold call's 09:20 price, strike distance), not adopted.

EARLY-STOP SKIP FILTER ON 2022–26 ONLY (2-Dec-2026, user: 'recent period only, no older data'; scripts/early_stop_filter_recent.py ->
output/CCS_early_stop_filter_recent.xlsx; R20, lot 65, 0.25 pt; 256 trades ₹59,356 / DD −₹4,828). Stops before 11:15: 74 (29%, −₹54,653) – 2022 8, 2023 21, 2024 13,
2025 13, 2026 19 of 47 (rising). Signals weak (|corr with P&L| <= 0.11). NO rule gains in all five years; the best single rules gain in 3 of 5: credit > 21.75 pts
+₹4.9k (all from 2022); VIX up > 14% over 5 days +₹4.1k / DD −₹5,124 (2022 and 2024 negative); strike > 147 pts +₹2.9k (all 2024). SPLIT CHECK inside the window
(thresholds from 2022–24 applied to 2025–26 and the reverse): only 'VIX 5-day change above its 90th percentile' (≈ 13–14%) gains both ways (+₹2.9k / +₹1.9k on the
test halves); its p75/p80 versions lose → knife edge. The ₹20 call's 09:20 → 10:15 rise (useful in 2019–20) loses in 2022–26 (−₹2.3k…−₹12.7k); skipping
monthly-expiry days −₹2.6k; skipping Tuesday expiries −₹11.9k. VERDICT: the recent rise in first-hour stops cannot be filtered with signals known at 10:15;
shadow-log the VIX 5-day change.

SOLD PREMIUM × HEDGE × STOP ON 2022–26 ONLY (2-Dec-2026, user request; scripts/premium_stop_recent.py -> output/CCS_premium_stop_recent.xlsx; 256 expiries, lot 65,
0.25 pt, ₹85k capital; 270 versions: sell ₹10–40 × hedge ₹1.5/2/3 × stop short 1.25–3× or net 50/70/100%). Profit rises with the sold premium; drawdown too.
1.5× short stop has the lowest drawdown at every premium ≤ ₹25; 1.25× worst (too many stops); 2.5–3× deep drawdowns. Wider stops cut first-hour stops (₹30:
69 at 1.5×, 44 at 1.75×, 31 at 2×) but raise the drawdown. Net / %-a-month / max DD (% of ₹85k) / worst month / 0.5 pt: sell 18 / 1.5 / 1.5× ₹53,843 / 1.07% /
−₹3,895 (4.6%) / −₹1,460 / ₹39,497; sell 20 / 1.5 / 1.5× (R20) ₹59,356 / 1.18% / −₹4,828 (5.7%) / ₹45,063; sell 22 ₹65,167 / 1.30% / 6.3%; sell 25 / 2 / 1.5× ₹69,233 /
1.38% / 8.5%; SELL 30 / 2 / 1.5× ₹98,438 / 1.96% / −₹8,896 (10.5%) / −₹5,956 / ₹89,217, every year positive (37.2k, 9.3k, 18.5k, 20.7k, 12.7k); sell 30 / 2 / 1.75×
₹1,11,253 / 2.22% / 11.3%; sell 30 / 2 / 2× ₹1,23,947 / 2.47% / 12.4%; sell 35 / 2 / 1.5× ₹1,23,787 / 2.47% / 12.9%. Original 10 / 3 / net 70% ₹7,148 (loses at
0.5 pt). Smooth across neighbours (no knife edge). CAVEATS: chosen on 2022–26 only; in 2019–20 a ₹30 call was at the money (bigger drawdown – see the
2019–20 entry above); the margin of a ₹30 / ₹2 spread may differ from R20's ₹80–90k (check); ₹2 hedge ≈ same profit as ₹1.5 with a smaller worst case.

WIDE STOP + TRENDING-DAY SKIP FILTER, 2022–26 ONLY (2-Dec-2026, user idea; scripts/wide_stop_filter.py -> output/CCS_wide_stop_filter.xlsx; lot 65, 0.25 pt;
benchmark sell 18 / hedge 1.5 / stop 1.5× ₹52,994 / DD −₹3,895 on the 255 days with signals). TREND DAYS BARELY PREDICTABLE at 10:15: NIFTY's rise after 10:15
(median 0.22%, top fifth > 0.69%) correlates at most 0.21 with any signal (first-hour range 0.21, straddle change 0.14). Wide stops without a filter: 18 / 2×
₹67,319 / −₹7,489; 18 / 2.5× ₹63,789 / −₹11,530; 20 / 2× ₹73,906 / −₹8,662; 15 / 2× ₹50,566 / −₹6,915. Best filters add only +₹1–6k to a wide-stop version and
only ONE rule passed the split check (15 / 2×, skip after 5 up days of 5, +₹1k – noise). Versions beating the benchmark on BOTH profit and drawdown (all fail the
split check): 20 / 2× skip if 09:15→10:15 > +0.105% (84 days skipped) ₹67,226 / −₹3,665; 18 / 2× same ₹59,777 / −₹3,205; 18 / 2× skip monthly-expiry days ₹65,617 /
−₹3,890 (simple calendar rule; by year 25.8k / 13.8k / 9.1k / 12.4k / 4.5k); neighbours of the morning-rise threshold (p75–p90) lose the drawdown gain and the
rule loses ₹7.4–13.8k on the test halves. VERDICT: wider stops add profit but their extra drawdown cannot be reliably filtered out with 10:15 information.
Keep 18 / 1.5 / 1.5× for the ≈ 1% target; '18 / 2× + skip monthly expiry' is the only candidate worth a shadow log.

R18 ADDED (2-Dec-2026, user request; ccs/config.py VARIANTS['R18'] = sell ≈ ₹18 / buy ≈ ₹1.5 / stop 1.5×, not adopted; trade list
output/CCS_R18_trade_list.xlsx via `python scripts/trade_list.py --variant R18 --shadow-stop 2.0`). Lot 65 (net / per month / % of ₹85k / max DD / worst month):
2019 – Nov 2026, 407 tr: no slippage ₹97,471 / ₹1,037 / 1.22% / −₹5,382 / −₹1,917; 0.25 pt ₹74,586 / ₹793 / 0.93% / −₹6,199 (7.3%); actual lots ₹86,464.
2022 – Nov 2026, 256 tr: 0.25 pt ₹53,843 / ₹913 / 1.07% / −₹3,895 (4.6%) / −₹1,460; 110 stops, 142 expired worthless. Every year positive (2020 weakest
₹3.5k at 0.25 pt). SHADOW 2× stop: all years ₹89,078 / −₹8,010; 2022–26 ₹68,169 / −₹7,489; '2× + skip monthly expiry' 2022–26 ₹65,617 / −₹3,890 BUT over
2019–26 ₹75,649 / −₹9,689 (worse than 2× alone) – the monthly-expiry skip only helped in recent years. Last 5 expiries: same strikes as R20 except 17-Nov-2026
(25500 CE @ 13.75 / 25700 CE @ 1.25, stop 10:18, −₹509).

R15 WIDE-STOP STUDY, 2022–26 ONLY (2-Dec-2026, user request; scripts/r15_stop_study.py -> output/CCS_R15_stop_study.xlsx; sell ≈ ₹15 / buy ≈ ₹1.5, lot 65, 0.25 pt;
benchmark R18 ₹53,843 / −₹3,895). Bases: R15 2× ₹51,415 / −₹6,915 (78 stops); 2.5× ₹45,098 / −₹11,724; 1.5× ₹35,264 / −₹5,452. SMARTER STOPS – none beats R18 on both:
best '2× until 13:00, then 1.5×' ₹53,811 / −₹5,354 (same profit, more DD); '2× until 11:15, then 1.5×' ₹45,931 / −₹4,027; '2× until 12:00, then 1.5×' ₹49,080 /
−₹4,605; confirmed stops (1.5× only if NIFTY +0.1–0.3% from 10:15, else 2× / 2.5×) ₹41k–₹48k / −₹7.0k…−₹9.4k; stops on 1-minute closes ₹37k–₹47k, worse DD;
close-if-losing at 14:00 / 15:00 ≈ no change. STOPPED TRADES: the ₹15 call had already risen from 09:20 to 10:15 (+15% / +22% for 2× / 2.5× stops vs −13% for
the others; corr −0.15 / −0.19) and monthly-expiry days are over-represented (31% vs 20%). SKIP RULES: 'skip if the ₹15 call is > 24.6% above its 09:20
price' with 2× ₹54,875 / −₹3,588 (beats R18 by ₹1.0k / ₹0.3k) but fails the split – 2022–24 +₹7.9k, 2025–26 −₹4.4k (2026 only ₹1.4k); only robust rule: skip after
5 up days of 5 (+₹975). VERDICT: no filter or stop design makes R15 with a wide stop better than R18; R18 stays the choice.

HEDGE-DISTANCE CAP FOR R18 (2-Dec-2026, user request; scripts/hedge_cap.py -> output/CCS_hedge_cap.xlsx; engine option `max_width`: hedge = the call closest to
₹1.5 but never more than N points above the sold strike, else the farthest priced strike within N; lot 65, 0.25 pt). 2022–26 (net / max DD / worst-case loss
per trade avg | max / days capped): no cap ₹53,843 / −₹3,895 / ₹17,556 | ₹67,126 / 0; 500 pts ₹53,276 / −₹3,895 / ₹14,986 | ₹31,847 / 31; 400 ₹52,812 / ₹25,422 / 46;
300 ₹52,060 / −₹3,895 / ₹13,321 | ₹19,004 / 61; 250 ₹51,277 / ₹15,780 / 86; 200 ₹49,119 / −₹3,847 / ₹12,602 / 127; 150 ₹44,046 / ₹9,430; 100 ₹33,135 / ₹6,284.
2019–26: no cap ₹74,586 / −₹6,199 / worst case ₹1,02,794 (19-Mar-2020, 1,600-pt hedge); 300 ₹72,326 / −₹6,258 / ₹19,004; 250 ₹71,396 / ₹15,780; 200 ₹69,059 /
₹12,602. Drawdown, stops and worst real trade (−₹1,094) unchanged – the sold-call stop acts before the hedge matters; the cap is insurance for a failed
stop. A 300-pt cap costs ≈ ₹1.8k over 2022–26 (₹2.3k 2019–26, ≈ 3% of profit) and cuts the worst case by 70–80%. Added as variant R18C (not adopted).

ALTERNATIVE PREMIUMS WITH SIMILAR CREDIT (2-Dec-2026, user request; scripts/alt_spreads.py -> output/CCS_alt_spreads.xlsx; lot 65, 0.25 pt; 2022–26 net / max DD /
worst case avg | max; 2019–26 net / DD in brackets). R18 ₹53,843 / −₹3,895 / ₹17.6k | ₹67.1k (₹74,586 / −₹6,199); R18C ₹52,060 / −₹3,895 / ₹13.3k | ₹19.0k (₹72,326 /
−₹6,258). SELL 20 / BUY 4 (credit 14.8, width 143): short 1.5× ₹46,025 / −₹4,541 / ₹8.4k | ₹41.1k (₹63,714 / −₹5,630); short 2× ₹60,275 / −₹8,862; net 100% ₹63,552 /
−₹7,379 (2019–26 ₹70,866 / −₹10,399); net 70% ₹39,784 / −₹7,099. SELL 25 / BUY 9 (credit 15.0, width 89): short 1.5× ₹31,142 / −₹7,708, 2023 negative (₹41,085 /
−₹9,804); 2× ₹42,368 / −₹15,298; net stops ₹19–31k / −₹16.5k…−₹21.3k. SELL 25 / BUY 10: short 1.5× ₹28,416 / −₹7,908; others worse. The closer the sold call and
hedge, the less profit and the deeper the drawdown for the same credit; sell 20 / buy 4 has a smaller typical worst case but R18C caps it lower (₹19k) with
more profit and less drawdown. VERDICT: R18 / R18C stay the choice.

## Variants (keep separate and labelled – ccs/config.py VARIANTS)
SM70 (above) · SM80 (stop at 80% of the net credit; user 1-Dec-2026) · V1 sell ATM + 2.5×SP / buy ATM + 7×SP (SP = ATM straddle), stop at 3× short premium · V2 premium 10/3, stop 1× net
credit · V3 premium, stop 2× short premium · V3b premium, stop 3× short premium (the 29-Sep-2026 live trade: 22800/23000 CE, ₹8.95 /
₹2.70, stop ₹27, −₹1,014). Entry 10:15 and 11:00 (user: both looked best). Exits: 15:15, 15:29, hold to settlement (NSE closing
value; STT on an in-the-money long call at expiry). Target grid: none (user's preference, hold to expiry), 30 / 50 / 70 / 90% of the net credit. Same-strike case: buy the next strike
up (`HEDGE_ABOVE_SOLD`); the user may revise the rupee-premium strike rule after the first test.

## Decisions taken with the user (1-Dec-2026)
- Separate folder and capital; 1 lot; test 2021–26 first, then 2019–20; check correlation with the condor rulebook if it looks good.

## Chat skill for Claude.ai, ChatGPT and other assistants / mobile (2-Dec-2026, user request)
`skills/expiry_ccs_chat/`: `ccs_chat_template.py` (script) + `instructions_body.md` (shared instructions, placeholders __BUILT__ / __RUN__ / __RULES__) +
`SKILL_header.md` (Claude front matter) + `SETUP_template.md` → `build_chat_skill.py` embeds the live values of `SELECTED_VARIANT` (R18C), lot sizes, expiry
weekdays, `NSE_HOLIDAYS`, Muhurat days, costs and the `CHAT_*` settings and writes TWO packages (both committed; `dist/` ignored):
- `expiry-ccs-chat.zip` – native Claude skill (SKILL.md + scripts/ccs_chat.py), uploaded in claude.ai (Settings → Capabilities → Skills).
- `expiry-ccs-portable.zip` – any assistant with a Python tool (made portable 2-Dec-2026 at the user's request): INSTRUCTIONS.md (paste as a ChatGPT Custom
  GPT's / Project's / Gemini Gem's instructions; the build warns above ChatGPT's 8,000-character limit – 5,741 now), ccs_chat.py (upload as Knowledge / file;
  needs Code Interpreter; run via runpy with SystemExit caught), SETUP.md (step-by-step for ChatGPT, Gemini, Claude). INSTRUCTIONS.md includes a no-Python
  fallback (the pick algorithm in words) for assistants that cannot run code.
Standalone, stdlib only, no internet: the user pastes / screenshots the call chain (or a read-only connector). `--chain` / `--rows` take a file path, '-' (stdin)
or the pasted text itself. Commands: rules, expiries (+ `--ics` calendar file with reminders at 10:05 and 10:14 – the 'alert'; a chat cannot push notifications),
pick (strikes, prices, credit, stop trigger and stop-limit, max loss, the 3 orders, journal line), stop --fill, close (after a stop or at settlement, net of costs),
account (net, drawdown vs the ₹8,500 review line = 10% of ₹85k, fill cost vs mid). Never places orders. Tested 2-Dec-2026: picks on chains rebuilt from the cache
for 9 / 17 / 23-Nov-2026 match the backtest (25150/25450 capped, 25500/25700, 25900/26200 capped); portable script tested through runpy (rules, expiries --ics,
pick from file and inline text, stop, close settle / stop, account, missing-file message). REBUILD + tell the user to re-upload BOTH packages whenever the rule,
lot size or holiday list changes (add each year's NSE holidays to `NSE_HOLIDAYS` in December; dates beyond the list are flagged 'confirm the date').

## Layout
- `ccs/config.py` = every setting (no secrets). `ccs/` = calendar, Breeze client/data, pricing. `scripts/` = thin entry points.
- `data/reference/` (committed when the user agrees): the StockMock workbook, `stockmock_trades.csv`, the rules notes PDF.
- Generated, git-ignored: `data/cache/` (1-minute candles, `<NIFTY_expiry_strikeCE>/<date>.csv`, index in `NIFTY_SPOT/`),
  `data/nifty_trading_days.csv`, `output/`.
- Do NOT name a top-level module `config` – the Breeze SDK imports its own `config` and gets shadowed (fixed 1-Dec-2026).

## Rules for working in this repo
- NEVER read, print, edit or commit `.env`; never echo API keys, secrets or session tokens. The user creates `.env` from `.env.example`.
- NEVER place, modify or cancel orders. Historical data only.
- Breeze limits: 100 calls/min, 5,000/day. Ask the user before any call that uses the API (needs today's session).
- Keep tunable values in `ccs/config.py`; keep scripts thin. No commits until the user validates.

## Commands
```bash
source .venv/bin/activate
python scripts/make_reference.py          # offline: StockMock workbook -> data/reference/stockmock_trades.csv + checks
python scripts/login_url.py               # daily Breeze login URL
python scripts/probe.py --dry-run         # sample days and call count, no login
python scripts/probe.py                   # API: calendar (first run) + sample-day data check -> output/probe_report.csv
python scripts/download.py --from 2021-01-01 --to 2026-11-30 --first-from 2022-01-01 [--limit 4700]   # API, restart-safe
python scripts/backtest.py [--from ..] [--to ..]   # offline: full grid + StockMock reconciliation -> output/CCS_backtest_report.xlsx
python scripts/explore_variants.py | risk_profile.py | trend_filter.py | intraday_signals.py   # offline studies (see notes above)
python scripts/trade_list.py [--variant R20|R18] [--slip 0.25] [--capital 85000] [--shadow-stop 2.0]   # offline: trade-by-trade workbook -> output/CCS_<variant>_trade_list.xlsx
python skills/expiry_ccs_chat/build_chat_skill.py   # rebuild both chat packages (Claude skill + portable ChatGPT/Gemini) – then re-upload
```
