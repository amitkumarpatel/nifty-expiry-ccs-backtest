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
- FORWARD TEST (USER DECISION 5-Dec-2026): trade R18C from Tue 8-Dec-2026, 1 lot, live stop 1.5×; the 2× stop is shadow-logged only (decision of
  4-Dec-2026); review line −₹8,500 (10% of ₹85k); compare 1.5× vs 2× after 12–15 expiries with real fills – user's call, never switch mid-way.
  USER DECISION 9-Dec-2026 (reason: recent market movement and stop hits – on 8-Dec both trades were stopped, the second one a re-entry; the recent
  2× runs have done better than 1.5×, so 2× replaces 1.5× – made after ONE forward expiry, against the 4-Dec plan to compare after 12–15): LIVE STOP 2× from the 15-Dec-2026 expiry, 1.5× becomes the shadow
  (`CHAT_LIVE_STOP_MULT` / `CHAT_SHADOW_STOP_MULT` in ccs/config.py; the backtest variant R18C keeps stop_mult 1.5). Backtest R18 2× 2022–26 ₹68,169 /
  −₹7,489 (8.8% of ₹85k, near the −₹8,500 review line) vs 1.5× ₹53,843 / −₹3,895. Journal column shadow_2x_net renamed shadow_stop_net. 8-Dec-2026 was traded at 1.5×.
  `CHAT_FORWARD_START`, `CHAT_SHADOW_STOP_MULT` in ccs/config.py. SECOND SHADOW (USER DECISION 5-Dec-2026, after the lower-premium study): the same trade
  with the hedge no more than 150 pts above the sold call (`CHAT_SHADOW_HEDGE_CAP`; backtest 2022–26 ₹44,046 = 0.88% / −₹3,902, worst case ≈ ₹9.4k vs
  ≈ ₹19k) – logged only, compared after 12–15 expiries. Chat skill rebuilt 5-Dec-2026 (both shadows + journal, see the chat-skill section) – the
  user must re-upload both zips (the claude.ai copy was the 2-Dec build). Summary page (IC repo docs/summary_page.html, artifact v36, 5-Dec-2026) has the R18C
  forward-test box. NIFTY LOT for Jan-2027: still 65 as far as checked – NSE circular 134/2026 (NSE/FAOP/76657, 30-Sep-2026) raised SENSEX 20 → 25 and
  some stocks from the Jan-2027 expiry; broker notices (FYERS, Zerodha) name no NIFTY change; confirm in Kite before 5-Jan-2027. 2027 NSE holidays not
  built in yet – add to `NSE_HOLIDAYS` when NSE publishes them (December) and rebuild.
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

CHEAPER HEDGE INSIDE THE 300-PT CAP (3-Dec-2026, user request; scripts/cheap_hedge.py -> output/CCS_cheap_hedge.xlsx; R18C with the hedge target ₹1.5 / 1.25 / 1.0 /
0.75 / 0.5, cap 300 kept; lot 65; net at 0.25 pt / max DD; gain vs ₹1.5). 2019–26: ₹1.5 ₹72,326 / −₹6,258; ₹1.25 +₹1,106; ₹1.0 +₹1,595; ₹0.75 +₹2,121; ₹0.5 +₹2,117;
drawdown, stops (187), worst trade (−₹1,094) unchanged; worst case still ₹19,004 (avg max loss ₹11.4k → ₹12.2k, width 190 → 203 pts). Almost all of the gain is
2019–22 (+₹1.0k…+₹2.0k); 2023–26 +₹76…+₹114, 2022–26 +₹215…+₹247. WHY: since 2024 there is NO call as cheap as ₹1 within 300 pts of the ₹18 call – the cheapest
strike inside the cap had a median price of ₹1.60 (2024), ₹1.95 (2025), ₹1.70 (2026) = the ₹1.5 version's hedge already; ≤ ₹1 within 300 pts on 5 / 1 / 0 days.
Not a data gap (the band reaches well past +300 – the uncapped hedge-cap runs found hedges up to 1,600 pts away). A cheaper hedge means going beyond the cap
(cap 400 ≈ +₹750 with a ₹25k worst case – hedge-cap study). VERDICT: no gain worth having; keep ₹1.5 within 300. Do not re-test.

NAKED ₹5 CALL AT 09:20, HELD TO EXPIRY (3-Dec-2026, user question; scripts/naked_call.py -> output/CCS_naked_5_call_0920.xlsx; sell the call closest to ₹5 at the
09:20 open, no hedge, no stop; lot 65, costs; 407 expiries 2019 – Nov 2026; a ₹5 strike was cached on 325 days – results on those alone are the same). Sold price
median ₹4.85, strike median 173 pts (0.94%) above spot; expired worthless 380 / closed above the strike 27. Net / max DD / worst / win (0.25 pt): HOLD ₹13,770 (0.17% a
month of ₹85k) / −₹28,631 / −₹16,047 / 94%; avg win ₹270 vs avg loss −₹3,421; 2024 −₹9.7k, 2025 −₹5.3k; 2022–26 only ₹3,040. Worst days: 17-Apr-2025 23600 CE sold ₹5.40,
NIFTY closed 23,852 → −₹16,047; 12-Sep-2024 −₹11,929; 23-May-2024 −₹7,392. BUY-BACK STOPS (user, 3-Dec-2026; 2019 – Nov 2026, 0.25 pt; net / max DD / worst / stops (of which
the call would have expired worthless) / losing years): 2× ₹28,508 / −₹2,304 / −₹532 / 128 (101) / 2019–26 7 of 8 positive; 3× ₹26,601 / −₹5,159 / −₹1,001 / 88 (63) / 2019
−₹1.7k, 2020 −₹0.4k; 4× ₹29,695 / −₹7,704 / −₹1,469 / 64 (41) / 2019 −₹0.3k, 2020 −₹3.7k; 5× ₹32,651 / −₹6,664 / −₹1,937 / 48 (26). 2023–26: hold −₹1,346; 2× ₹18,109; 3× ₹14,839 /
−₹3,370; 4× ₹17,797 / −₹2,277 (R18C ₹30,662 / −₹3,895). 3× stops catch 25 of the 27 in-the-money closes, 4× 23; 46 of 88 3× stops come before 11:00. All stop levels within
≈ ₹6k of each other (noise); 2× has the smallest drawdown. Stop fills assume the level (or the minute's open) + 0.25 pt – optimistic in a fast market; naked-call margin
not modelled. Versus R18C ₹72,326 / −₹6,258 (0.91% a month vs 0.33–0.41%). VERDICT: a stop makes it survivable, not better – R18C earns ≈ 2.5× as much with a defined
worst case. Not a candidate. Do not re-test.
CAN THE CROSSING DAYS BE PREDICTED AT 09:20? (3-Dec-2026, user question; scripts/predict_cross.py -> output/CCS_predict_cross.xlsx; 406 days; NIFTY closed above the ₹5
strike on 27 (6.7%), touched it on 53 (13.1%); the move 09:20 → close on crossing days median +0.99% vs all days −0.06% (p95 +1.05%)). NO. At 09:20 the crossing days look
ordinary: gap −0.5…+0.7%, first five minutes flat; gap, 09:15→09:20 move, VIX level / 1-day change: AUC 0.45–0.55 (0.5 = no information). Trend features FLIP between
halves (20-day return AUC 0.45 in 2019–22 vs 0.78 in 2023–26; 10-day 0.28 vs 0.62; RSI 0.38 vs 0.75) – fitted, and the R18C uptrend-filter study already showed they cut
profit. Best skip rule 'skip if the 20-day rise >= 4.4%' catches 9 of 27 (6 of them 2023–26) for +₹17.3k on the naked call – not trusted. The ONLY consistent pattern is
the strike's own distance: when the ₹5 call sits close to spot (≤ 0.57% above, low-IV days) it closed in the money 17% of the time vs 5.5% (AUC 0.35 / 0.32 in both halves;
in VIX-sigma units 13.4% in the closest fifth vs 2.5% in the farthest) – a strike-distance rule, the same idea as R18C's shadow-logged minimum distance. Protection = stop / hedge.

₹5 CALL + 300-PT HEDGE (3-Dec-2026, user idea "a hedge will increase the profitability"; scripts/download_hedge_strikes.py (299 Breeze calls) +
naked_call.py --hedge 300 -> output/CCS_5_call_0920_hedge300.xlsx; sell the ~₹5 call at 09:20, buy the call 300 pts above at the same minute; 403 days, 0.25 pt).
NOT ADOPTED – the hedge only costs: it is priced ≈ ₹0.75 (median; 47 days ≤ ₹0.10) and in 403 expiries NIFTY NEVER closed above it, so it never paid; the worst
day (Apr-2025 −₹16.2k, 252 pts in the money) sits inside the 300-pt cap. Same days, naked → hedged: hold ₹12,686 → −₹24,137; stop 2× ₹27,424 → −₹8,284; 3× ₹25,517 →
−₹10,601; 4× ₹28,610 → −₹7,759; 5× ₹31,567 → −₹4,726 (≈ ₹90 a trade = premium + 0.25 pt + an extra leg's costs ≈ the stop versions' whole edge). At 0 slippage the
stop versions stay barely positive (₹5.9k–₹10.6k in 8 years). Its only benefit is margin (capped risk); R18C is the hedged version that works (sells ₹18, not ₹5).

₹5 CALL – TREND-DAY FILTERS AT ENTRY AND INTRADAY EARLY WARNING (3-Dec-2026, user request; scripts/trend_filter_5call.py -> output/CCS_5_call_trend_filter.xlsx;
naked ₹5 call at 09:20, 406 days, 27 closed above the strike; 0.25 pt; every rule checked on 2019–22 and 2023–26). NOTHING ADOPTED – the plain 2× stop stays the best
₹5 version (₹28,074 / DD −₹2,304 / worst −₹532), still far below R18C. (A) AT ENTRY: a close strike does raise the odds – closest fifth (0.21–0.70% above spot)
12.2% closed above vs 2.5% in the farthest, in both halves; VIX alone is not consistent (lowest fifth 9.8%, but 6 of its 8 in 2023–26). corr(VIX, distance) 0.64
(₹5 premium fixed → low IV = close strike). But no skip or move-out rule improves the 2× / 3× stop versions in BOTH halves (skip ≤ 0.6%: ₹28,282, −₹1.4k / +₹1.6k;
VIX ≤ 13–15 cuts 2023–26 by ₹5–15k; sigma-distance skips cost 2019–22 ₹5–9k; move-out to ≥ 0.7–1.0% or ≥ 0.9–1.3 VIX-sigma: ₹1k–₹25k); the stop already caps an
in-the-money day at ≈ ₹400. Hold version: skip ≤ 0.6% / move out ≥ 0.7% add ₹2–5k but DD stays −₹19k…−₹29k – the worst days had ordinary distances (Apr-2025 1.04%,
Sep-2024 0.73%, May-2024 1.12%). (B) INTRADAY: the distance to the strike during the day predicts the finish well (13:00: within 0.15% → 58% closed above, > 0.8% → 1%;
AUC 0.80 at 10:00 → 0.97 at 15:00, same in both halves), but trend features (move since 09:20, last 30 min, range position, gap, VIX) add NOTHING beyond the distance
out of sample (fit one half, test the other: AUC equal or lower; 30-min momentum flips 0.48 / 0.85 at 13:30). False alarms: 115 days came within 0.3% of the strike,
27 closed above; 53 touched it, 27 closed above. A VIX-based 'chance of finishing above' overstates mid-range odds (model 15–25% → actual 3–10%) and understates
near the strike (57% → 73%). EARLY EXITS vs the 2× stop (net / DD): index stop at strike−0…−150 ₹23.5k…−₹0.7k / −₹8k…−₹16k; + 2× ≤ ₹27.0k; probability stop 0.3 / 0.4 /
0.5 ₹17.9k / ₹29.9k (−₹9.0k, halves +₹3.9k / −₹2.0k) / ₹22.5k; 2× only after 10:30 / 11:30 (5× before) ₹28.4k / ₹26.2k with DD −₹5.3k / −₹6.7k; 5× alone ₹32.2k /
−₹6.7k (the known stop-level trade-off). WHY: the 2× stop IS the earliest warning – it fired before 10:00 on 11 of the 27 in-the-money days incl. the three worst
(12-Sep-2024 09:26, 23-May-2024 09:35, 17-Apr-2025 09:43); 54 of its 65 09:xx stops were unnecessary but look the same at 09:30. Do not re-test.

NAKED ₹10 CALL AT 09:20 – STOP GRID (3-Dec-2026, user request; naked_call.py --premium 10 --stops 1.5,2,2.5,3,4,5,7 -> output/CCS_naked_10_call_0920.xlsx; 407 days,
sold price median ₹9.55 (10–90%: ₹6.5–12.7; within ₹1.5 of ₹10 on 194 days – 50-pt strikes are far apart in price at 09:20), strike median 0.69% above spot, 56 closed
above). 0.25 pt, net / max DD / worst / stops (unnecessary): HOLD ₹28,954 / −₹36,183 / −₹19,125; 1.5× ₹34,857 / −₹3,707 / −₹569 / 213 (158); 2× ₹58,581 / −₹4,888 / −₹1,073 /
142 (88); 2.5× ₹64,290 / −₹6,012 / −₹1,577 / 112 (59); 3× ₹55,874 / −₹7,560; 4× ₹54,754 / −₹10,768; 5× ₹53,738 / −₹13,136; 7× ₹40,302 / −₹13,897. Best = 2–2.5× (plateau; 2×
best profit ÷ DD 12.0, 2.5× most profit). 2023–26: 2× ₹37,108 / 2.5× ₹42,764 (R18C ₹30,662); 2019–22 ≈ ₹21.5k both (R18C ≈ ₹41.7k); 2020 the only losing year. 0 slip: 2×
₹69,844, 2.5× ₹71,162 (≈ ₹11k per 0.25 pt). About twice the ₹5 call (2× ₹28.5k). CAVEATS: naked – expiry-day margin for a short call is far above the ₹85k spread
(not modelled; Kite basket needed); stop fills = level (or the minute's open) + 0.25 pt, optimistic when the call jumps; no cap on a gap. Versus R18C ₹72,326 / −₹6,258
(hedged, defined worst case ≈ ₹19k). Not adopted – user's decision.

NAKED ₹15 / ₹20 CALL AT 09:20 WITH 2× / 2.5× STOPS (3-Dec-2026, user request; naked_call.py --premium 15|20 --stops 2,2.5 -> output/CCS_naked_15|20_call_0920.xlsx;
407 days, 0.25 pt; net / max DD / worst / stops (unnecessary) / positive years / 2023–26 / 2019–22). ₹15 (median ₹14.35, 0.51% above spot, 80 closed above): hold ₹45,240 /
−₹39,726; 2× ₹78,953 / −₹6,915 / −₹1,542 / 150 (76) / 8 of 8 / ₹51,297 / ₹27,656; 2.5× ₹96,141 / −₹8,026 / −₹2,280 / 114 (45) / 6 of 8 (2019 −₹1.0k, 2020 −₹0.6k) / ₹65,539 / ₹30,602.
₹20 (median ₹18.85, 0.40%, 102 closed above): hold ₹28,565 / −₹57,324; 2× ₹89,377 / −₹8,885 / −₹2,001 / 154 (63) / 7 of 8 (2020 −₹1.4k) / ₹53,389 / ₹35,988; 2.5× ₹97,695 /
−₹14,542 / −₹2,968 / 117 (33) / 2020 −₹8.8k / ₹62,560 / ₹35,135. Ladder (2× stop): ₹5 ₹28.5k / −₹2.3k → ₹10 ₹58.6k / −₹4.9k → ₹15 ₹79.0k / −₹6.9k → ₹20 ₹89.4k / −₹8.9k – profit
and drawdown rise together (profit ÷ DD 12.4 / 12.0 / 11.4 / 10.1). Each 0.25 pt costs ≈ ₹15k (₹15) / ₹17k (₹20); linear guess at 1 pt ₹34k / ₹38k. Same caveats as ₹10
(naked margin, optimistic stop fills, no cap on a gap). On paper ₹15 2× beats R18C (₹72,326 / −₹6,258) at similar DD. Not adopted – user's decision.

EXPIRY-DAY IRON CONDOR = R18C + PUT CREDIT SPREAD (3-Dec-2026, user request; put band via download.py --puts (2022–26 complete, 2019 43 days, 2020 to 18-Jun, 2021 NOT
yet – resume with the same command); scripts/expiry_condor.py -> output/CCS_expiry_condor.xlsx; 322 days with both sides; put: sell ₹12/15/18/20/25, buy ≈ ₹1.5 within 300
below, stop 1.5× / 2× the sold put; 0.25 pt). NOT ADOPTED – the PUT SIDE LOSES ON ITS OWN in every version: 2019–26 1.5× stops −₹24.6k…−₹42.4k (put stopped on 60–64% of
days); 2× stops −₹41.3k…+₹1.4k (best ₹15/2× +₹1,446, DD −₹10.1k). Call R18C alone on the same days ₹58,426 / −₹7,042 (2023–26 ₹30,718 / −₹3,895); best condor ₹15/2× ₹59,872 /
−₹7,883 (2023–26 ₹31,440 / −₹7,883; 2019–22 ₹28,432 / −₹5,402) = +₹1.4k for twice the 2023–26 drawdown and 2 more fills; at 0.5 pt condors ₹15k–₹26k vs call alone better.
corr(call, put) −0.3 (they lose on opposite days) but the put leg has no edge: expiry-day puts are richer (skew) yet NIFTY's intraday dips reach the 1.5–2× stop
too often. Finishing 2021 is unlikely to change it (both halves agree). Do not re-test.

₹15 / ₹1.5 CALL SPREAD AT 09:20 (3-Dec-2026, user request; scripts/early_spread.py -> output/CCS_early_spread_0920.xlsx; R18C's structure at 09:20 with a ₹15 sold call;
404 common days, 0.25 pt; net / max DD / worst / positive years). Stop 1.5× ₹5,592 / −₹10,054; 2× ₹21,993 / −₹9,496 / −₹1,592 / 7 of 8; 2.5× ₹38,073 / −₹14,220 / 6 of 8;
3× ₹34,818 / −₹14,290; no stop −₹10,286 / −₹48,078. R18C on the same days ₹72,072 / −₹6,258 / 8 of 8. 2019–22: best ₹10.3k vs R18C ₹40.8k; 2023–26: 2.5× ₹32.4k / −₹7.7k vs
R18C ₹31.2k / −₹4.1k. NOT ADOPTED. WHY: at 09:20 the ₹1.5 hedge sits only ≈ 165 pts above (vs 190 at 10:15) and the hedge + its fill + costs ≈ ₹150 a trade eat the naked
₹15 call's edge (naked 2× ₹78,953 → hedged ₹21,993); R18C at 10:15 collects more (₹15.2 vs ₹11.6 pts) for the same hedge. Keep R18C. Do not re-test.

NAKED ₹5 CALL – ENTRY-TIME LADDER (3-Dec-2026, user request; naked_call.py --premium 5 --time T --stops 2,2.5,3 -> output/CCS_naked_5_call_<HHMM>.xlsx; 407 days, 0.25 pt;
net / max DD with stops 2× | 2.5× | 3×; hold in brackets). 09:20 ₹28.5k / −₹2.3k | ₹28.6k / −₹3.7k | ₹26.6k / −₹5.2k (₹13.8k / −₹28.6k); 09:45 ₹27.7k | ₹26.3k | ₹33.0k / −₹3.2k
(₹24.4k); 10:15 ₹38.0k / −₹2.3k | ₹39.2k / −₹2.3k | ₹37.0k / −₹2.7k (₹25.2k / −₹22.8k), 8 of 8 years, 2019–22 ≈ ₹17–19k and 2023–26 ≈ ₹20k at every stop; 11:00 ₹22.1k / −₹3.7k |
₹23.2k | ₹26.3k / −₹6.9k (2023–26 only ₹6–10k); 12:00 ₹20.8k | ₹34.2k / −₹2.3k | ₹38.0k / −₹4.0k; 13:00 ₹22.8k | ₹32.3k / −₹2.0k | ₹31.1k; 14:00 ₹17.6k | ₹24.9k | ₹34.6k / −₹2.6k.
Later entries put the ₹5 strike closer (0.94% above spot at 09:20 → 0.40% at 14:00; in the money 27 → 34 days; ₹5 within ₹1.5 on 325 → 239 days). 10:15 is the only time good
at every stop level and in both halves (the same time R18C uses); other times swing ₹10–17k between neighbouring stops (noise). Best ≈ ₹38–39k vs R18C ₹72,326 – still naked
(margin, gap risk). Not adopted. Do not re-test.

NAKED ₹10 CALL AT 10:15 (3-Dec-2026, user request; naked_call.py --premium 10 --time 10:15 --stops 2,2.5 -> output/CCS_naked_10_call_1015.xlsx; 407 days, sold median ₹9.0,
0.59% above spot, 54 closed above; 0.25 pt; net / max DD / worst / stops (unnecessary) / years / 2019–22 / 2023–26). Hold ₹43,533 / −₹38,727 / −₹22,183. 2× ₹76,826 / −₹4,018 /
−₹1,086 / 126 (74) / 8 of 8 / ₹35,680 / ₹41,146 (DD 2023–26 −₹2,649); 2.5× ₹74,834 / −₹3,902 / −₹1,596 / 101 (51) / 8 of 8 / ₹34,928 / ₹39,906. 0 slip ₹83.6k / ₹82.2k. Better than
09:20 (2× ₹58.6k / −₹4.9k) in both halves; on paper ≈ R18C (₹72,326 / −₹6,258) with a smaller drawdown – but naked (margin far above ₹85k, stop fills optimistic, no gap cap).
Best naked version found so far. Not adopted – user's decision.

NAKED ₹15 CALL AT 10:15 (3-Dec-2026, user request; naked_call.py --premium 15 --time 10:15 --stops 2,2.5 -> output/CCS_naked_15_call_1015.xlsx; 407 days, sold median ₹14.65,
0.41% above spot, 82 closed above; 0.25 pt; net / max DD / worst / stops (unnecessary) / years / 2019–22 / 2023–26). Hold ₹59,995 / −₹45,442 / −₹25,044 (2025 −₹21.7k). 2× ₹1,16,822 /
−₹5,381 / −₹1,584 / 130 (58) / 8 of 8 / ₹62,659 / ₹54,163 (worst month −₹3.0k); 2.5× ₹1,08,496 / −₹8,075 / −₹2,343 / 103 (39) / 8 of 8. STOP-FILL STRESS (extra points on every
stop exit, 2×): +1 ₹1,08,372; +2 ₹99,922; +3 ₹91,472; +5 ₹74,572 (₹10 at 10:15: +5 ₹35,876); only 2 of 130 stops jumped past the level within the minute. Best result of any
expiry rule so far (R18C ₹72,326 / −₹6,258) – still naked: margin (not modelled, far above ₹85k), no cap on a gap, the 2% expiry-day ELM. Not adopted – needs a Kite
basket margin check and paper trading; user's decision.

₹10 CALL AT 10:15 – CAN AN INDICATOR FILTER THE 126 STOP DAYS? (3-Dec-2026, user request; scripts/stop_filter_10call.py -> output/CCS_10_call_1015_stop_filter.xlsx;
406 days, 126 stops (31%), 52 of them finished in the money; 47 features known at 10:15: daily technicals (returns, RSI14/2, EMA20/50/200 distance, MACD hist, ADX/DI,
Bollinger %B, stochastic, previous candle, streak, distance from highs, VIX level/changes, VIX − RV), first-hour price action (gap, open → 10:15, range, position in
range / opening range, 15/30-min momentum, 1-min RSI14, EMA9 − 21), option volume / OI 09:15 → 10:14 within 2% OTM (call and put OI change, PCR OI level / change,
PCR volume, relative call volume, sold strike OI change and volume / OI, call-wall distance; puts on 330 days). NIFTY index has no volume; futures not downloaded).
NO. ECONOMICS: avg non-stop day +₹560, avg stop day −₹637 → skipping helps only where > 46.8% of the skipped days would be stopped (base 31%). Best single features
AUC 0.58–0.61 (PCR-OI change 0.66 / 0.58 by half, put − call OI change, 1-min EMA9 − 21 0.66 / 0.52, 1-min RSI 0.67 / 0.50, position in the first-hour range) – NIFTY
rising into 10:15 and puts being written raise the stop rate (18–22% in the lowest fifth → 36–44% in the highest) but NO fifth of any feature loses money, so every skip
costs. 300 skip rules (top / bottom 10/20/30%): best +₹659 (prev day body ≤ −0.93%) vs ₹789 median best on shuffled results (p = 0.53); 0 rules positive in both halves.
Walk-forward: best rule picked on 2019–22 → +₹448 on 2023–26 (3 days); picked on 2023–26 → −₹5,484 on 2019–22. Logistic model on all features: train AUC 0.75–0.93, test
AUC 0.40–0.48, test loss ₹3k–₹18.5k. Keep trading every day with the 2× stop. Do not re-test (futures volume could be downloaded, ~407 calls, unlikely to change it).

NAKED ₹18 CALL AT 10:15 (3-Dec-2026, user request; naked_call.py --premium 18 --time 10:15 --stops 1.5,2,2.5 -> output/CCS_naked_18_call_1015.xlsx; 407 days, sold median ₹17.05
(nearest strike to ₹18 – near the money 50-pt strikes are ₹10–15 apart, so ₹10–27 sold; within ₹1.5 of ₹18 on 109 days), 0.35% / 63 pts above spot, 98 closed above;
0.25 pt; net / max DD / worst / worst month / stops (unnecessary) / years / 2019–22 / 2023–26). Hold ₹83,770 / −₹46,086 / −₹25,044. 1.5× ₹1,25,924 / −₹4,123 / −₹983 / −₹1,614 /
184 (93) / 8 of 8 / ₹65,724 / ₹60,200; 2× ₹1,37,950 / −₹6,802 / −₹1,799 / −₹3,856 / 130 (51) / 8 of 8 / ₹66,627 / ₹71,323; 2.5× ₹1,35,961 / −₹7,395 / −₹2,592 / 101 (32) / 8 of 8.
Stop-fill stress (extra pts on every stop exit, 2×): +1 ₹1,29,500; +3 ₹1,12,600; +5 ₹95,700. Ladder at 10:15 with 2×: ₹10 ₹76.8k / −₹4.0k → ₹15 ₹1,16.8k / −₹5.4k → ₹18
₹1,38.0k / −₹6.8k. KEY: R18C = this naked ₹18 call with a 1.5× stop PLUS the ₹1.5 hedge – naked 1.5× ₹1,25,924 vs R18C ₹72,326 → the hedge costs ≈ ₹53.6k over 8 years
(≈ ₹130 a trade) and buys a capped worst case and spread margin. Naked beats R18C on return on capital only if its margin is below ≈ ₹1.62L (2×) / ₹1.48L (1.5×) vs ₹85k.
Not adopted – needs the Kite margin check; user's decision.

R18C STOP 1.5× vs 2× (3-Dec-2026, user question; scripts/early_spread.py --sell 18 --time 10:15 -> output/CCS_early_spread_1015.xlsx; R18C reproduced ₹72,434 / −₹6,258 on 407
days (trade list ₹72,326); net / max DD (% of ₹85k) / 95%-of-5,000-reshuffles DD / worst month / worst day / stops (expired worthless)). 0.25 pt: 1.5× ₹72,434 / −₹6,258 (7.4%) /
−₹10,911 (12.8%) / −₹2,174 / −₹1,094 / 187 (96); 2× ₹86,027 / −₹7,755 (9.1%) / −₹14,662 (17.2%) / −₹4,430 / −₹1,896 / 131 (51); 2.5× ₹81,307 / −₹11,569; 3× ₹53,431 / −₹17,782;
no stop ₹33,371 / −₹41,630. 0 slip: ₹95,226 vs ₹99,954 (+₹4.7k only); 0.5 pt: ₹49,958 / −₹8,431 (9.9%) vs ₹70,929 / −₹8,300 (9.8%). Halves: 2019–22 ₹41.7k vs ₹42.9k; 2023–26
₹30.7k / −₹3.9k vs ₹43.1k / −₹7.5k. By year 2× better in 5 of 8 (worse 2019, 2021, 2024). Mechanism: 56 days stopped at 1.5× but not at 2× (45 expired worthless) +₹83.0k;
131 days stopped at both lose more −₹69.4k. Stop-fill stress (+2 pts on every stop exit): 1.5× ₹48,124 vs 2× ₹68,997. So 2×'s edge is mostly saved stop fills (grows with
slippage) at ≈ 1.3× the historical DD and 2× the worst month; reshuffle DD 17% of ₹85k is beyond the 10% limit. Recommendation given: keep 1.5× in the paper trade, shadow-log
2× (visible from the sold call's high), decide after measuring real slippage. User's decision.
RECENT-PERIOD CHECK (4-Dec-2026, user: "2× is better in recent years"; same file, net / max DD / worst month, 1.5× vs 2×). 0.25 pt: 2023–26 ₹30,718 / −₹3,895 / −₹1,460 vs
₹43,131 / −₹7,489 / −₹2,492; 2024–26 ₹23,904 / −₹3,895 vs ₹24,922 / −₹7,489 (≈ equal; 0 slip 1.5× better ₹34.5k vs ₹29.9k); 2025–26 ₹14,788 / −₹3,730 vs ₹20,438 / −₹4,253;
Tuesday expiries Sep-2025+ (65 days) ₹10,892 / −₹3,731 vs ₹14,426 / −₹4,253 (2× ahead at 0 / 0.25 / 0.5 pt, DD close, worst month −₹1.3k vs −₹2.5k). The 2023–26 gap is
mostly 2023 (+₹11.4k); the Tuesday-expiry regime favours 2× modestly on a small sample. Suggested: paper trade both (one main, one shadow), compare after 12–15 expiries.
USER DECISION 4-Dec-2026: start the paper trade with 1.5×. R18C 2× / 3× STOP-DAY FILTER (same day, user idea: skip the days a 2× / 3× stop would hit; input
output/CCS_R18C_filter_input.xlsx (naked ₹18 Days + R18C 1.5/2/3× nets, same strikes) -> stop_filter_10call.py -> output/CCS_R18C_stop_filter_2x.xlsx / _3x.xlsx; 406 days, 47
features known at 10:15). 2×: 131 stop days (32%), avg stop −₹1,213 vs +₹888 → a skipped group pays only above 42% stops; best of 300 rules +₹3,894 vs luck median ₹6,889
(p 0.86); walk-forward −₹19,887 / −₹621; logistic models lose ₹7.9–28.9k on the test half (AUC 0.42–0.51). 3×: 90 stops (22%), break-even 26.5%; best +₹20,785 vs luck
₹18,407 (p 0.31); walk-forward −₹9,641 / +₹66; models lose ₹4.8–17.7k (AUC 0.37–0.52). Same as the ₹10 and ₹3 studies: no filter. Do not re-test.
R18C POST-ENTRY RULES – MORNING-HIGH EXIT / TIGHTER STOP / NIFTY RISE / TRAILING / STOP SCHEDULE (4-Dec-2026, user idea after the stop-day filter failed: use what
happens AFTER the 10:15 entry; scripts/r18c_intraday_rules.py -> output/CCS_R18C_intraday_rules.xlsx; same strikes and fills, reproduces 1.5× ₹72,434 / −₹6,258 and 2×
₹86,027 / −₹7,755 at 0.25 pt; 407 days; 456 rules on base stops 1.5 / 2 / 2.5 / 3×; 'beats' = more profit AND no deeper drawdown in both halves 2019–22 / 2023–26). NO RULE
WORKS. Beat 1.5×: 2 (1.5× + tighten to 1.25× after NIFTY > morning high +0.3% after 11:00 = +₹479 in 8 years, 2 days); beat 2×: 0. Morning-high EXIT (high of 09:15–10:14,
buffer 0–0.3%, from 10:16 / 11 / 12 / 13:00): 1.5× base best ₹71,348; 2× base ₹31k–₹80k / −₹7.5k…−₹12.1k. Morning-high TIGHTEN to 1.25 / 1.5×: 2× base ₹54k–₹85k / −₹6.0k…−₹11.9k
(lone cell 'close > MH after 11:00 → 1.25×' ₹79,178 / −₹6,118, neighbours −₹7.4k…−₹9.5k = noise); 2.5× best ₹88,913 / −₹9,794; 3× ₹73,862 / −₹9,072. NIFTY +0.2–0.5% from 10:15 →
exit / tighten: 2× best ₹83,502 / −₹7,722; 2.5× ₹87,559 / −₹9,139; 3× ₹80,461 / −₹9,355 (3× alone ₹53,431 / −₹17,782 – triggers cut a wide stop's losses but end no better than plain
2×). Trailing stops: all worse. Walk-forward: best on 2019–22 ('1.5× until 13:00, then 2.5×') → 2023–26 ₹32,711 / −₹5,266 vs 1.5× ₹30,718 / −₹3,895; best on 2023–26 ('2× + NIFTY
+0.3% → 1.25×' ₹45,997 / −₹3,863) → 2019–22 ₹31,963 / −₹7,722 vs ₹41,716 / −₹6,258. WHY: NIFTY broke its morning high after 10:15 on 240 of 406 days (1.5× still won 78, 2× 113)
with the sold call at a median 1.17× – early but noisy; a +0.3% break (118 days, 2× won 20) comes with the call already at a median 2.2× and the 1.5× stop already hit on 102 –
selective but late. At the 1.5× stop minute (median 10:58) NIFTY was a median +0.20% above 10:15 on both the 56 false alarms (2× survived) and the 131 real losers, and above
the morning high on 68% vs 54% of them. The sold call's own price is the earliest and most selective signal – the stop already uses it. GRACE PERIOD (wide stop for the first
minutes, then 1.5×; plateau only up to 11:00, later cut-offs deepen the DD to −₹8k…−₹16k; net / DD at 0 / 0.25 / 0.5 pt): 2× until 10:30 ₹100,884 / −₹5,441, ₹78,051 / −₹6,258
(27 losing months vs 31, reshuffle −₹10.9k), ₹58,315 / −₹7,202; 2× until 11:00 ₹101,059 / −₹6,153, ₹82,135 / −₹6,674, ₹63,840 / −₹8,993 (1.5× ₹95,226 / ₹72,434 / ₹49,958; 2× ₹99,954 /
₹86,027 / ₹70,929). But 2019–22 +₹171 / +₹21 only; the gain = 8 / 18 days the call spiked to 1.5–1.9× early and then expired worthless (10:30: 50 days change, 11 better, top 3 days
₹5,420 of ₹5,617) – the same 'early spikes fade' bet as 2×, smaller. Not adopted; shadow-log only (journal: time the sold call first touches 1.5× and its high before 10:30 /
11:00). Do not re-test morning-high / NIFTY-rise / trailing / tighten rules for R18C.
R18C WITH A COMBINED-PREMIUM STOP (4-Dec-2026, user request: CP 1× / 1.5× / 2× vs sold-call 1.5× / 2×; scripts/r18c_cp_stops.py -> output/CCS_R18C_cp_stops.xlsx; CP k× =
exit when the spread loses k × the net credit (engine stop_basis 'net' = StockMock 'combined premium SL'); same strikes / entry fills; matches Day.run day by day for
STOP_FILL level / close / high; main fill = the level, or the minute's open if it opened past (as the sold-call stop); 0.25 pt; net / max DD / worst month / losing months /
stops / reshuffle 5%). Sold 1.5× ₹72,434 / −₹6,258 / −₹2,174 / 31 / 187 / −₹10.8k; sold 2× ₹86,027 / −₹7,755 / −₹4,430 / 27 / 131 / −₹14.6k; CP 1× ₹81,585 / −₹11,163 / −₹3,876 /
27 / 142 / −₹14.1k; CP 1.5× ₹83,686 / −₹10,925 / −₹4,102 / 32 / 111 / −₹17.8k; CP 2× ₹68,551 / −₹14,294 / −₹5,526 / 34 / 96 / −₹23.9k (CP 0.5× ₹60,474 / −₹6,733; 0.75× ₹70,360 /
−₹9,123; 1.25× ₹81,794 / −₹9,109; 2.5× ₹49,277 / −₹18,334). Halves 2019–22 | 2023–26: CP 1× ₹34,939 / −₹11,163 | ₹46,646 / −₹7,476; CP 1.5× ₹41,655 / −₹8,039 | ₹42,031 / −₹10,925;
CP 2× ₹34,305 / −₹10,722 | ₹34,246 / −₹14,294; Tuesday expiries CP 1× ₹16,396 / −₹3,256 (sold 1.5× ₹10,892 / −₹3,730; 2× ₹14,426 / −₹4,253). 0.5 pt: CP 1× ₹64,568 / −₹13,683;
1.5× ₹75,770 / −₹11,196; 2× ₹59,330 / −₹14,619. WHERE IT FIRES: the hedge is ≈ 11% of the sold price, so CP k× ≈ a sold-call (1 + k)× stop – median sold call at the CP
trigger 1.52× (CP 0.5×), 2.01× (1×), 2.49× (1.5×), 2.95× (2×). Like for like the CP stop is equal or worse: CP 0.5× vs sold 1.5× −₹12k (206 vs 187 stops); CP 1× vs sold 2×
−₹4.4k (131 shared stop days: smaller losses +₹15.4k; 11 extra stops at 1.8–2.0× that recovered −₹19.8k, 4 in 2020; by year CP 1× ≥ sold 2× except 2020 −₹7.8k / 2021 −₹0.7k;
DD −₹11.2k Dec-2019 → Aug-2020); CP 1.5× ≈ sold 2.5× (₹81,307 / −₹11,569); CP 2× beats sold 3× (₹53,431 / −₹17,782) but both poor. Fill sensitivity CP 1×: StockMock level
₹81,798, minute close ₹77,541, minute high ₹52,844; trigger on 1-minute closes ₹87,219 / −₹7,899 (lone peak: 0.75× −₹10.2k, 1.25× −₹8.9k, 1.5× −₹12.7k DD). A CP stop needs an
algo or watching both legs (no exchange order); the sold-call stop is one SL order. VERDICT: no CP stop beats the sold-call stop – keep sold-call 1.5× (2× = shadow). Do not
re-test.
ALL R18C STOPS ON TUESDAY EXPIRIES ONLY (4-Dec-2026, user request; Sep-2025 – Nov-2026, 65 expiries incl. holiday-shifted Mondays, 15 months; output/CCS_R18C_stops_tuesday_expiries.xlsx;
0.25 pt; net / max DD / worst month / losing months / stops): sold 1.25× ₹6,362 / −₹3,255; 1.5× ₹10,892 / −₹3,730 / −₹1,256 / 6 / 31; 1.75× ₹11,170 / −₹5,659; 2× ₹14,426 / −₹4,253 /
−₹2,492 / 4 / 21; 2.5× ₹19,931 / −₹7,764; 3× ₹17,686 / −₹11,260; no stop ₹26,695 / −₹7,755 (one day); CP 0.5× ₹11,920 / −₹3,191; 0.75× ₹13,098 / −₹4,780; 1× ₹16,396 / −₹3,256 / −₹2,115 / 4 / 22;
1.25× ₹12,859 / −₹4,622; 1.5× ₹18,294 / −₹6,133; 2× ₹21,267 / −₹9,174; 2.5× ₹15,245 / −₹12,211; 2× until 10:30 then 1.5× ₹11,891 / −₹3,799; until 11:00 ₹12,077 / −₹3,084. Calm regime: wider
stops and even no stop look best, but 65 trades and the neighbours jump (CP 1.25× below 1× and 1.5×); over 2019–26 no stop is ₹33,371 / −₹41,630. Decision unchanged (1.5×, 2× shadow).
CAN THE NO-STOP R18C LOSERS BE PREDICTED? (4-Dec-2026, user question; scripts/r18c_nostop_predict.py -> output/CCS_R18C_nostop_predict.xlsx; before entry: stop_filter_10call.py
--trades CCS_R18C_filter_input.xlsx --event r18c_nostop_loss --net r18c_nostop_net -> output/CCS_R18C_nostop_filter.xlsx; 407 days, 0.25 pt). NO – neither before nor during the trade.
No stop ₹33,371 / −₹41,630: 327 wins +₹295.7k, 80 losses −₹262.3k (19 below −₹5k = −₹155k, 3 below −₹10k); every loss crossed the sold strike, but 104 of the 184 crossings ended
fine. BEFORE ENTRY (47 features at 10:15; avg loss −₹3,279 vs win +₹904 → a skipped group pays only above 21.6% losers): best AUC 0.61 (o_pcr_oi_chg; 0.67 / 0.55 by half); best of
300 skip rules +₹58,650 vs luck median ₹45,332 (p 0.10); rules positive in both halves 6 vs luck 34; walk-forward −₹14,580 / −₹4,544; logistic test AUC 0.47–0.55, test gains
−₹23.9k…+₹1.1k. DURING (NIFTY's distance below the sold strike at a checkpoint; AUC all / 2019–22 / 2023–26): 10:30 0.62 / 0.68 / 0.53; 11:00 0.67 / 0.71 / 0.60; 12:00 0.76; 13:00 0.83;
14:00 0.90; 14:30 0.93; 15:00 0.98. At / above the strike: 11:00 29 days → 11 losses, buying back then −₹15.3k vs holding; 13:00 59 → 39, +₹2.0k; 14:30 85 → 61, −₹8.2k; 15:00 88 → 73, +₹18.8k –
reliable only when the call is already expensive. RULES ON THE NO-STOP TRADE (100; beat no stop in both halves 31, beat 1.5× 0, beat 2× 0; net / DD): no stop until 11:00 then 2×
₹85,516 / −₹8,661 (≈ plain 2×), then 1.5× ₹79,060 / −₹7,048; NIFTY +0.4% from 10:15 → exit ₹68,950 / −₹10,329; morning high +0.2% → exit ₹64,709 / −₹15,357; catastrophe 3 / 4 / 5× ₹53,431 /
₹47,048 / ₹41,985 (DD −₹17.8k…−₹22.3k); NIFTY ≥ strike from 13:00 ₹41,980 / −₹26,800; check at 15:00 NIFTY ≥ strike → exit ₹52,128 / −₹45,711 (Tuesday expiries ₹34,200 / −₹5,330 – sample
luck; 2023–26 ₹14,080 / −₹45,711). Walk-forward: best on 2019–22 ('no stop until 14:00, then 2×') → 2023–26 ₹15,832 / −₹43,723. Every rule that rescues the no-stop trade re-creates
the option stop – the stop IS the early warning. Keep 1.5× (2× shadow); never trade R18C without a stop. Do not re-test.
R18C TUESDAY EXPIRIES – THE NO-STOP LOSERS (4-Dec-2026, user request; scripts/r18c_tuesday_losers.py -> output/CCS_R18C_tuesday_nostop_losers.xlsx; Sep-2025 – Nov-2026, 65 days,
0.25 pt). No stop: 7 losses −₹26,672 vs 58 wins +₹53,365. The 7 (expiry / strike above NIFTY at 10:15 / NIFTY 10:15 → close / first cross / no stop | 1.5× | 2×): 11-Nov-25 98 / +0.76% /
13:16 / −₹5,359 | −₹706 | −₹1,207; 13-Apr-26 (Mon) 145 / +0.79% / 11:55 / −₹1,700 | −₹714 | −₹1,330; 2-Jun-26 69 / +0.87% / 10:23 / −₹7,441 | −₹834 | −₹1,411; 25-Aug-26 58 / +0.80% / 14:31 /
−₹7,755 | −₹728 | −₹1,372; 6-Oct-26 98 / +0.55% / 15:20 / −₹550 | −₹801 | −₹550; 13-Oct-26 142 / +0.73% / 14:50 / −₹771 | −₹595 | −₹973; 3-Nov-26 118 / +0.76% / 15:20 / −₹3,096 | −₹631 | −₹1,178;
total −₹26,672 | −₹5,009 | −₹8,021. All slow rallies (day high late, 13:41 or after; 6-Oct / 3-Nov crossed only after 15:15); at 11:00 all 48–199 pts below the strike. Losers vs winners: 1.5× touch 7/7 vs 24/58;
2× 6/7 vs 15/58; strike crossed 7/7 vs 10/58 (12 before the 5-Dec data fix below); above the strike at 13:00 2 vs 1, 14:30 3 vs 0, 15:00 4 vs 0 – too late: those 4 days hold −₹22,255, exit at 15:00 −₹14,749, 1.5× stop −₹2,982. The 1.5× stop on
Tuesdays saves ₹21.7k on the 7 and gives up ₹37.5k on the 24 stopped winners (₹10,892 vs ₹26,695). Before entry: Tuesday-only differences (VIX AUC 0.65, distance below the 250-day
high 0.26, first-hour put OI build-up 0.70, ADX 0.69) are 0.46–0.53 on 2019 – Aug-2025; best skip rule 'first-hour call volume >= 1.19× its 8-day average' +₹6.8k on 13 days (3 losers)
but luck p 0.97, and on the stop versions 2019 – Nov-2026 it costs 1.5× −₹19.5k (2019–22 −₹21.8k), 2× −₹15.8k (no stop: 2019–22 −₹7.0k, 2023 – Aug-25 +₹59.1k). VERDICT: 7 losers are
anecdote; nothing predicts them before or early in the day; the 1.5× stop is the protection. Decision unchanged (1.5×, 2× shadow). Do not re-test.
R18C SOLD-STRIKE CROSSINGS (5-Dec-2026, user question; crossed = NIFTY 1-min high >= sold strike after 10:15, or the official close above it; no-stop basis; trades / winners / winners
that crossed / losers – every loser crossed / share of crossings that lost). Tuesday Sep-2025 – Nov-2026 65 / 58 / 10 (17%, all closed back below the strike) / 7 / 41%; Thursday 2023 –
Aug-2025 139 / 115 / 37 / 24 / 39%; 2023 – Nov-2026 204 / 173 / 47 (27%; 43 back below, 4 above but within the credit) / 31 / 40%; 2019–22 202 / 153 / 55 / 49 / 47%; all 406 / 326 / 102 /
80 / 44% (182 crossings; 184 before the data fix). Stop vs holding, 2023 – Nov-2026 (1.5× | 2×): 31 losers +₹1,21,642 | +₹1,06,506; 47 crossed winners (held +₹43,733) −₹53,399, 34 stopped |
−₹50,114, 25 stopped; 126 winners that never reached the strike −₹51,576, 33 stopped | −₹27,313, 13 stopped; net +₹16,667 | +₹29,079. Tuesday: 7 losers +₹21,663 | +₹18,650; 10 crossed
winners −₹12,111 | −₹16,248 (8 stopped each); 48 never-crossed winners −₹25,355, 16 stopped | −₹14,671, 7 stopped; net −₹15,803 | −₹12,269. A cross is not an exit signal (≈ 60% recover);
most 1.5× stops on winners come before NIFTY reaches the strike.
DATA NOTE – NIFTY 1-MIN CANDLES AFTER 15:15 (5-Dec-2026): on every expiry from 4-Aug-2026 (17 days to 23-Nov-2026) the NIFTY 1-minute feed is frozen 15:15–15:19 and erratic 15:20–15:29
(27-Oct-2026: flat 22,760.8, 15:20 high 23,328.9 while the 22950 call traded ₹2; official close 22,749.75). Option prices and the official close are normal, so sold-call / CP stops and
settlement are not affected; index readings after 15:15 (crossings, day high, morning-high / NIFTY-rise / index exits in r18c_intraday_rules.py and r18c_nostop_predict.py) are
unreliable on those days – none of those rules was adopted. r18c_tuesday_losers.py reads the index only to 15:14 on these days. Cause not checked; cut the index at 15:15 in any new
intraday study.
R18C EXIT WHEN NIFTY CROSSES THE SOLD STRIKE (5-Dec-2026, user request; scripts/r18c_strike_cross_exits.py -> output/CCS_R18C_strike_cross_exits.xlsx; exit both legs at the trigger
minute's close: 1-min high touch / 1-min close / 15-min close / 30-min close >= strike (09:15-based candles); alone and with the 2× / 1.5× sold-call stop; 0.25 pt; net / max DD / worst
day). TUESDAY (65): no stop ₹26,695 / −₹7,755; 1.5× ₹10,892 / −₹3,730 / −₹857; 2× ₹14,426 / −₹4,253; touch ₹15,049 / −₹9,584 / −₹3,438; 1m close ₹17,049 / −₹8,432; 15m close ₹29,132 / −₹5,122 /
−₹3,753; 30m close ₹32,120 / −₹5,122 / −₹3,753 (6 exits). THURSDAY 2023 – Aug-25: touch −₹5,545 / −₹14,953 / −₹5,163; 1m −₹11,354 / −₹19,928; 15m −₹15,377 / −₹33,273 / −₹7,865; 30m −₹24,151 /
−₹41,356 / −₹9,724 (1.5× ₹19,826 / −₹3,895; 2× ₹28,704 / −₹7,489). 2023 – NOV-26: touch ₹9,504 / −₹14,953; 1m ₹5,695 / −₹19,928; 15m ₹13,755 / −₹33,273; 30m ₹7,969 / −₹41,356 (1.5× ₹30,718 /
−₹3,895; 2× ₹43,130 / −₹7,489). 2019–22: touch ₹19,237 / −₹7,527; 30m ₹21,105 / −₹13,689 (1.5× ₹41,716; 2× ₹42,896). With a stop: + 2× 15m ₹32,251 / −₹8,703, 30m ₹32,936 / −₹8,599 (2023–26),
2019–26 ₹57.5k–68.8k vs plain 2× ₹86,027; + 1.5× 2019–26 ₹50.2k–61.5k vs plain 1.5× ₹72,434 – the cross exit only adds exits on winners. WHY: a cross is a coin toss (≈ 60% recover)
and a fast move pays the full damage before a 15/30-min candle closes (2023–25 worst day −₹7.9k / −₹9.7k). The Tuesday result rests on 6–8 exits in a calm period and reverses in
2023–25. NOT ADOPTED; keep the sold-call 1.5× stop (2× shadow). Do not re-test.
NAKED ₹5 CALL WITH NIFTY STRIKE-CROSS EXITS (5-Dec-2026, user request; scripts/naked_call_cross_exits.py -> output/CCS_naked_5_call_1015_cross_exits.xlsx; sell the call closest
to ₹5 at the 10:15 open, no hedge; exit when NIFTY touches the strike or a 1 / 5 / 15 / 30 / 60-min candle closes at / above it (buy back at that minute's close), alone and with a 2× / 3×
stop; 406 days (2022-03-31 has no NIFTY candles; hold / 2× / 3× match naked_call.py otherwise); 0.25 pt; net / max DD / worst day). 2019 – NOV-26: hold ₹24,842 / −₹22,760 / −₹16,102;
2× ₹37,723 / −₹2,281 / −₹1,137; 3× ₹36,672 / −₹2,711; touch ₹37,477 / −₹11,955 / −₹6,925; 5m ₹39,319 / −₹11,080; 15m ₹40,294 / −₹10,904 / −₹5,770; 30m ₹43,490 / −₹11,093 / −₹5,952; 60m
₹25,271 / −₹18,678 / −₹10,329. 2023 – NOV-26: hold ₹7,125; 2× ₹20,025 / −₹1,313; 3× ₹19,781 / −₹2,711; touch ₹11,110 / −₹11,955; 15m ₹13,169; 30m ₹16,761 / −₹11,093; 60m ₹2,534.
Thursday 2023 – Aug-25: 2× ₹11,176 vs touch −₹1,368 / 30m ₹3,122; 2019–22: 2× ₹17,698 / −₹2,281 vs touch ₹26,366 / −₹3,363, 30m ₹26,730 / −₹3,496. TUESDAY (65): hold ₹16,059 / −₹1,968
(one losing day, 25-Aug-26, crossed only after 15:15 – index cut, no NIFTY exit); 2× ₹8,850; 3× ₹11,597; touch ₹12,478 / −₹2,948 (its 2 exits were on days that expired worthless);
30m ₹13,639. LOSING DAYS 2023–26 (10, hold −₹45,808): 2× −₹3,780; 3× −₹6,592; touch −₹21,490; 15m −₹21,089; 30m −₹21,170; 60m −₹38,284 (17-Apr-25 −₹16,102 → 2× −₹344 at 10:30, touch
−₹6,925 at 11:43; 15-May-25 −₹6,976 → −₹399 vs −₹5,016; 12-Sep-24 −₹8,799 → −₹317 vs −₹1,553, 60m −₹10,329). NIFTY exit + stop ≈ the stop alone. 0.5 pt 2019–26: 2× ₹26,593, 3× ₹29,283,
30m ₹36,315 / −₹11,401. WHY: when NIFTY reaches a ₹5 strike the call is at the money and worth 4–20× the premium; the 2× stop is out at ≈ ₹10. The NIFTY exits keep more
winners (10–20 unneeded exits vs 89 for 2×), so 15 / 30-min top the 8-year total, but with ≈ 5× the drawdown and worst day, and they lose to the stop in 2023–25. Not adopted; the
naked ₹5 call stays a non-candidate (R18C ₹72,326 / −₹6,258, hedged). Do not re-test.
NAKED ₹2 / ₹3 CALL vs R18C – TUESDAY AND 2023–26, STOPS, NIFTY EXITS, SKIP FILTERS (5-Dec-2026, user request: 'small profit but skip the losing trades'; naked_call_cross_exits.py
--premium 3|2 --stops 1.5,2,3,4,5 --near 50,100,150 --combo-stops 3 --tfs 'touch,5m close,15m close,30m close' -> output/CCS_naked_3_call_1015_cross_exits.xlsx / _2_; scripts/
naked_small_vs_r18c.py -> output/CCS_naked_2_3_call_vs_R18C.xlsx; same 406 days as R18C; 0.25 pt; net / max DD / worst day / losing days). TUESDAY (65): R18C no stop ₹26,695 / −₹7,755;
1.5× ₹10,892 / −₹3,730 / −₹857 / 31; 2× ₹14,426 / −₹4,253 / −₹1,453 / 22; naked ₹3 hold ₹9,672 / 0 / no losing day (₹149 a day); ₹2 hold ₹5,771 / 0 (₹89 a day); every stop or NIFTY exit
only cuts it (₹3 2× ₹5,365, 3× ₹5,462; ₹2 2× ₹3,572; touch fired once, on a day that expired worthless; 5 / 15 / 30-min closes never). 2023 – NOV-26 (204): R18C 1.5× ₹30,718 / −₹3,895 / −₹919 /
98; 2× ₹43,130 / −₹7,489 / −₹1,670 / 69; no stop ₹14,052 / −₹41,630; naked ₹3 hold ₹5,356 / −₹14,255 / −₹12,939 / 5 (17-Apr-25 −₹12,939, 12-Sep-24 −₹5,672, 7-Sep-23 −₹4,743); ₹3 2× ₹11,234 /
−₹854 / −₹353 / 50; 3× ₹10,346 / −₹1,449; 4× ₹10,493 / −₹1,637; ₹2 hold −₹377 / −₹12,782 / −₹9,754 / 4; ₹2 2× ₹7,597 / −₹527 / −₹210 / 39; 4× ₹8,546 / −₹826. NIFTY exits (₹3, 2023–26): touch
₹9,840 / −₹7,190 / −₹4,333; 5m close ₹9,933 / −₹9,183; 15m ₹9,315 / −₹9,238; 30m ₹3,355 / −₹13,063; within 50 / 100 / 150 pts ₹10,477 / −₹7,008, ₹7,721 / −₹4,812, ₹1,799 / −₹4,790; + 3× stop =
the stop alone. 2019–22 (202): ₹3 hold ₹12,206 / −₹7,162; 2× ₹7,375 / −₹2,384; 3× ₹8,915 / −₹2,531; 4× ₹9,373 / −₹3,820 (R18C 1.5× ₹40,867 / −₹6,258). 0.5 PT: ₹3 2× Tue ₹3,866, 2023–26 ₹6,324 /
−₹1,715, 2019–22 ₹527; ₹3 3× ₹4,635 / ₹7,241 / ₹4,782; ₹2 2× ₹1,878 / ₹1,363 / −₹2,441 (R18C 1.5× Tue ₹8,539, 2023–26 ₹18,263 / −₹5,426). SKIP FILTERS (fit on the 2023–26 hold version; every
10:15 feature + strike distance / price): best 'skip if first-hour call volume >= 1.16× its 8-day average' catches 4 of 5 ₹3 losers (+₹15,473) but luck p 0.65 (₹2 0.75), skips 61 of 204
days, costs the 2× version −₹657, Tuesdays −₹2,688, 2019–22 −₹3,557 (2 of 7 losers). Preset rules (strike < 0.8% above spot, VIX < 12 / > 18, 10-day > +2%, 5-day > +1.5%, gap > +0.5%, NIFTY up
> 0.3% by 10:15, first-hour range > 0.8%): none helps in both periods; all cut the 2× version in 2023–26. The losers look ordinary at 10:15 (strike 0.3–2.0% above spot, VIX 10.7–17.2) – the
damage is an afternoon rally. Confirms the 3-Dec ₹3 hold filter study (p 0.70). VERDICT: on Tuesdays the naked calls never lost (nothing to skip) but made less than R18C; over 2023–26
a buy-back at 2–3× the premium is the only thing that 'skips' the big losers (−₹150…−₹350 each at 2×) – ≈ a third of R18C 1.5×'s profit for ≈ a quarter of its drawdown, on naked-sell
margin, with uncapped stop fills in a spike; ₹2's edge is gone at 0.5 pt. Not adopted; R18C stays. Do not re-test.

NAKED ₹3 CALL AT 10:15 (3-Dec-2026, user request; naked_call.py --premium 3 --time 10:15 --stops 1.25,1.5,2,3,4,5 -> output/CCS_naked_3_call_1015.xlsx; 407 days, sold median
₹2.85 (₹1.9–3.65), 1.06% above spot, 11 closed above; 0.25 pt; net / max DD / worst / stops (unnecessary) / years). Hold ₹17,643 / −₹14,255 / −₹12,939; 1.25× −₹8,222 / 271 (260);
1.5× ₹11,845 / −₹2,379 / 161 (150); 2× ₹18,689 / −₹2,384 / −₹1,137 / 104 (93) / 7 of 8; 3× ₹19,341 / −₹2,531 / 70 (59); 4× ₹19,946 / −₹3,820; 5× ₹20,436 / −₹4,837. 0 slip ₹27–28k.
Avg win only ₹142 a trade – ≈ ₹2.4k a year; a quarter of ₹10 / ₹18 at 10:15. ('1×' = buy back at the sold price = stopped almost every day; 1.25× shown instead.) Not adopted.
₹3 HOLD (NO STOP) – CAN THE 4× / 5× STOP DAYS BE FILTERED? (3-Dec-2026, user request; stop_filter_10call.py --trades CCS_naked_3_call_1015.xlsx --event stop4x_hit_0.25 /
stop5x_hit_0.25 --net hold_net_0.25 -> output/CCS_3_call_1015_hold_filter_4x.xlsx / _5x.xlsx; 406 days, 47 features known at 10:15). 4×: 51 event days (12.6%), avg event day −₹632
vs +₹140 → a skipped group pays only if its event rate > 18.2%; 5×: 41 days, −₹823, break-even 14.6%. NO FILTER WORKS: best of 300 skip rules +₹14,718 vs luck median ₹15,960
(p 0.70); rules positive in both halves 12 vs luck 12 (p 0.51); walk-forward +₹4,332 on 3 days / −₹3,557; logistic models test AUC 0.40–0.53, mostly losing on the test half.
Trend features flip sign between halves (10-day move AUC 0.28 in 2019–22 vs 0.53 in 2023–26); sold strike vs the call-OI wall not monotonic across fifths. Verdict: the
hold version cannot be made safe by filtering; keep a 2–3× stop if ever traded (too small anyway). Do not re-test.

EVERY MONTH POSITIVE? (3-Dec-2026, user question: any expiry-day call-selling rule positive in EVERY month of 2024 – Nov 2026, profit size irrelevant;
scripts/monthly_positive.py -> output/CCS_monthly_positive_search.xlsx; naked call, lot 65; 12 entry times 09:20–15:00 × call closest to ₹0.5–20 or 0.25–2% above
spot × hold / stop 1.5–5×; 35 months 2024–26 picked, 2019–23 (59 months) as check; 1,197 versions with full data). At 0.25 pt NO full-data version had zero losing
months (0.1 pt: none; 0 pt: only ₹0.5 at 15:00 = ₹27/month, 21 losing months in 2019–23). Best = ₹1.5–2 call sold 09:45–12:00, held: 1 losing month (Sep-2024: 12-Sep-2024
+1.5% rally, −₹2.3k…−₹8.9k), net ₹2.7–7.4k in 35 months, 4–6 losing months in 2019–23. Thin-data exception: ₹1 call at 09:45 held (≈ 2.4% above spot; band reached ₹1
on only 86% of days) 0 losing months, worst month +₹13, ₹3,998 = ₹114/month; LUCK: on 12-Sep-2024 its closest-to-₹1 call was 25500 @ ₹0.50 (ladder gap), the 09:20 / 10:15
versions sold 25350 and lost (close +39); on 17-Apr-2025 (+2.1%) every ₹1 version survived by 48 pts; 2019–23 3 losing months (8-Aug-2019 −₹2.0k), 2019 negative. ₹3
@10:15 losing months 2024–26: hold 3 (Apr-2025 −₹12.4k), 2× 7 (worst −₹459), 3× 5 (−₹673), 4× 14, 5× 15; ₹10 2× 9; ₹15 / ₹18 2× 10; ₹18 1.5× 6 (₹47.7k). Bootstrap chance of
a losing month (2019–26 trades): ₹1 09:45 hold 1.7%, ₹2 10:45 hold 5.7%, ₹3 2× 28%. WHY: held far-OTM calls lose rarely but a rally day costs 20–60 months of profit;
stops make losses small but hit ≈ 1 day in 5 → 5–15 small losing months. Verdict: no rule can promise every month positive; do not re-test.

LOWER PREMIUMS ₹10 / ₹12 / ₹15 × ENTRY TIME × STOP vs R18C (5-Dec-2026, user request: a "0.6–0.8% a month" version of R18C; scripts/lower_premium_times.py ->
output/CCS_lower_premium_entry_times.xlsx; sell the call closest to ₹10/12/15/18, buy the call closest to ₹1.5 within 300 pts; 14 entry times 09:20–14:00 × stop
1.5/2/2.5/3×; lot 65, 0.25 pt, ₹85k; % a month / max DD, 2022–26 | 2019–26 | Tuesdays from Sep-2025). R18C (₹18 @ 10:15 1.5×) 1.04% / −₹3,895 (worst month −₹1,460,
worst case if the stop fails avg ₹13.4k / max ₹19.0k) | 0.91% / −₹6,258 | 0.85% / −₹3,731; 0.5 pt 0.75%. ENTRY TIME: 10:15 is the best time for every premium with the
1.5× stop (₹15: 10:00 0.33%, 10:30 0.51% / −₹12.8k; ₹18: 0.55% / 0.74% / −₹11.4k); a second, weaker zone 12:00–13:00 with 2–2.5× stops; 09:30–09:45, 11:00–11:30 and
13:30–14:00 poor (11:00 DD −₹10k…−₹40k). CHEAPER CALLS @ 10:15 1.5×: ₹15 0.68% / −₹5,420 | 0.68% / −₹5,420 | 0.34% (2026 ₹991), 0.5 pt 0.41%; ₹12 0.55% / −₹4,266 | 0.44% |
0.21% (2026 −₹347); ₹10 0.42% / −₹3,582 | 0.34% | 0.08% (2026 −₹1,085). Stops about as often as R18C (98–110 vs 110); worst case still ≈ ₹19k (the ₹1.5 hedge stays up to
300 pts away). IN THE 0.6–0.8% BAND (lowest DD first): ₹12 @ 12:30 2.5× 0.60% / −₹5,036 (worst month −₹3,872) | 0.46% / −₹5,295 | 0.48%; ₹15 @ 10:15 1.5× (above); ₹15 @ 12:30
2.5× 0.78% / −₹6,982 | 0.63%; ₹12 @ 10:15 2× 0.65% / −₹8,122 | 0.52% | 0.64% / −₹2,739; ₹15 @ 09:20 2.5× 0.74% but 2019–26 DD −₹14.2k. ₹15 @ 10:15 2× 0.98% / −₹7,006.
Recent-only: ₹10–12 @ 10:15 2× did well on Tuesdays (0.56–0.64%, DD −₹2.3k…−₹2.7k) after a weaker 2019–24 (₹10 0.20–0.45%; ₹12 DD −₹8.1k). HEDGE CAP ON R18C (same entry
and stop, hedge = farthest priced strike within the cap): 200 pts 0.98% / −₹3,847, worst case ₹11.0k / ₹12.6k; 150 pts 0.88% / −₹3,902, ₹8.6k / ₹9.4k | 0.79% / −₹6,259 |
0.74% / −₹3,445, 0.5 pt 0.60%, 2025–26 0.58%; 100 pts 0.66% / −₹3,805 (worst month −₹1,572), ₹5.7k / ₹6.3k | 0.63% / −₹6,089 | 0.57% / −₹3,144, 0.5 pt 0.39%, 2025–26 0.39%,
every year 2019–26 positive. Cheaper sold calls with caps are worse (₹15 cap 150 0.57% / −₹4,664; ₹12 cap 150 0.48% / −₹3,766). WHY: a cheaper call hits 1.5× about as often,
while costs and slippage per order stay the same, so the edge shrinks faster than the risk; the maximum loss is set by the hedge distance, not the sold premium.
VERDICT: no ₹10/12/15 version beats R18C – inside 0.6–0.8% they all carry a larger drawdown (−₹5.0k…−₹8.1k vs −₹3.9k) and are weak since Sep-2025. The lower-risk
version is R18C with a 150-pt (or 100-pt) hedge cap: same drawdown, worst case ₹9.4k (₹6.3k) instead of ₹19k. CAVEATS: 10:15 is a sharp peak (neighbours much worse); all
chosen on the same data. R18C reads ₹52,168 / 2019–26 ₹72,434 here vs ₹52,060 / ₹72,326 in the trade list: three days now pick a cheaper hedge (1.2 / 1.05 / 1.55 vs
2.0 / 2.05 / 2.0) because later downloads added strikes. Not adopted – user's decision.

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
REBUILT 5-Dec-2026 for the forward test (user request: "check the skills is updated with the rules for R18C"): rule values unchanged (₹18 / ₹1.5 / ≤ 300 pts /
1.5× / hold / lot 65 / ₹85k / ₹8,500), plus the 4-Dec decisions: `rules` prints the 2× SHADOW line and 'Forward test from Tue 08-Dec-2026'; `pick` and `stop`
print the 2× shadow level; journal +7 columns at the end (old 25-column lines still read): dist_pct, vix_5d_chg_pct (India VIX previous close vs five sessions
earlier = the backtest's d_vix_chg5), call_0920, first_15x_time, first_2x_time, sold_high, shadow_2x_net. New commands `log --set field=value` and `shadow` (stopped
day, after 15:30: 2× reached → bought back at the 2× level, hedge at --hedge-at-2x or its 1.5×-stop price; else held to the NSE close); `close` fills the shadow
when it is known (settled day = the real trade); `account` adds hedge fill vs mid, stop buy-back vs trigger and the shadow net / drawdown. Backtest line adds
Tuesday expiries (65) 1.5× ₹10,892 / −₹3,730 vs 2× ₹14,426 / −₹4,253. INSTRUCTIONS.md 6,897 characters. Tested on chains rebuilt from the cache: 17-Nov-2026
25500/25700 (stop 10:18, 2× at 11:16, high 54.85 → real −₹525 / shadow −₹968 with test fills), 9-Nov-2026 25150/25450 capped (settled +₹890 = shadow); the
'stopped, 2× not reached' branch, account, log errors and the portable script through runpy.
SECOND SHADOW ADDED 5-Dec-2026 (user: "add the 150-hedge as a shadow line"): `CHAT_SHADOW_HEDGE_CAP = 150` → `rules` prints a 'Second shadow' line; `pick`
prints the SHADOW hedge (the real hedge if within 150 pts, else the highest priced strike within 150 = the engine's max_width rule) with its credit and
max loss, and order 3 says 'note the <strike> CE's price then'; journal +4 columns: shadow_hedge_strike, shadow_hedge_px, shadow_hedge_exit, shadow_hedge_net
(older lines still read; 'no shadow hedge in this journal line'). Shadow = same sold call, fills and exit as the real trade; its hedge enters at its chain
price + the real hedge's fill-minus-chain difference; at a stop it exits at --shadow-hedge-exit (its price then, from its chart) – if missing, an ESTIMATE
(its rise interpolated in log scale between the sold call's and the real hedge's, by strike distance; flagged, and `account` counts them); at settlement
from the NSE close. `close` and `shadow` (now handles both shadows, prints what is still open) take --shadow-hedge-exit; `account` adds the capped-hedge net,
drawdown and average loss-if-a-stop-fails vs the real trade. Backtest line adds the 150 numbers (build asserts cap 150). INSTRUCTIONS.md 7,384 characters.
Tested on the cached chains: 9-Nov 25150/25450 → shadow 25300 (6.25 → 9.75 at the 10:21 stop) −₹421 vs engine cap-150 −₹428.53 (real −₹560 vs −₹566.52);
17-Nov 25500/25700 → 25650 (1.85 → 3.20) −₹449 vs −₹454.09 (real −₹504 vs −₹508.99); 23-Nov 25900/26200 → 26050 (9.15, settled) +₹568 vs +₹559.29 (real
+₹897 vs +₹889.33) – same strikes and prices, the ≈ ₹5–8 gap is the cost model (same on the real trade). Estimates without the exit price: 9.32 vs 9.75,
2.63 vs 3.20 (conservative). Also tested: hedge already within 150 (shadow = real), no strike within 150 (no shadow), old 32-column line, account, portable
runpy.

## SENSEX – same engine, same rule (2-Dec-2026, user request: "can be traded in SENSEX with the same capital")
- Index-aware code: `ccs/config.py` `INDEXES` (NIFTY / SENSEX rows) + `use_index()`; every script takes `--symbol nifty|sensex` (trade_list also
  `both`); env `CCS_INDEX` sets the default. Default NIFTY. NIFTY must stay IDENTICAL: checked 2-Dec-2026 – full backtest.py report (every
  sheet; Trades only column order, Skipped minus the 6 pre-14-Feb-2019 'not downloaded' rows) and the R18C trade list + a 4-variant grid sample.
  Re-check after any change to shared code.
- SENSEX facts (broker / press notices, not BSE PDFs): weekly options relaunched 15-May-2023 (first weekly expiry Fri 19-May-2023); expiry Friday up
  to the 3-Jan-2025 contract, Tuesday from 7-Jan-2025, Thursday from Sep-2025 (NSE took Tuesday) – holiday → previous trading day; strike step 100;
  lot 10 → 20 from the 7-Jan-2025 weekly (the Jan-2025 monthly, 28-Jan, kept 10 – CONFIRMED by BSE's bhavcopy lot column), 25 for expiries from
  Jan-2027 (BSE notice 20260930-58). Same trading holidays / Muhurat as NSE → shares data/nifty_trading_days.csv. CALENDAR CHECKED: all 185
  computed SENSEX expiries (19-May-2023 – 26-Nov-2026) had expiring contracts in BSE's bhavcopy; bhavcopy lot = config on all 152 days of 2024+.
  SENSEX and NIFTY normally expire on different days (Fri/Tue/Thu vs Thu/Tue) → one margin carries both, two trades a week; EXCEPT 5 days in 2024
  when a Friday holiday moved SENSEX onto NIFTY's Thursday (25-Jan, 7-Mar, 28-Mar, 31-Oct, 14-Nov-2024) – both open together.
- SAME RULE IN RUPEES PER LOT: `premium_scale` 3.25 (SENSEX lot 20 = NIFTY 65 / 3.25; SENSEX ≈ 3.25–3.3 × NIFTY): rupee premiums × 3.25, point
  widths × 3.25 rounded to the 100-pt step (`config.scale_variant`, applied in `Day.run`). R18C on SENSEX = sell ≈ ₹58.5, buy ≈ ₹4.9, hedge ≤ 1,000
  pts above, stop 1.5×. Costs: BSE exchange charge 0.0325% of premium (approx.), STT / stamp / SEBI / GST as NIFTY.
- Data: Breeze `exchange_code` BFO (options) / BSE (index), stock code BSESEN (confirmed 2-Dec-2026 from the SDK's scrip master and the probe).
  BREEZE HAS SENSEX OPTION CANDLES ONLY FROM THE 31-MAY-2024 EXPIRY: every expiry 19-May-2023 .. 24-May-2024 returned nothing (also at the money);
  31-May-2024 onward full 1-minute data, EXACT 10:15 candles. Index candles go back to 2023. → `first_expiry` = 2024-05-31; SENSEX test = Jun-2024 – Nov-2026.
  Settlement = BSE's final settlement price from its public derivatives bhavcopy (`ccs/bse_close.py`; 2024+ common-format CSV with lot size,
  2023 old-format zip) → data/sensex_close_bse.csv (date, close, lot_bhav, source); fallback = last Breeze candle (source breeze_last). BSE's API and
  Stooq refuse scripts (Stooq has a bot check – do not use); Yahoo rate-limits (429) – dropped. Downloader band for SENSEX: ATM − 300 to + 8,000,
  stops 2 strikes below ₹4.875 (R18C hedge). ≈ 20–30 calls per expiry day, 131 days (31-May-2024 – 26-Nov-2026) ≈ 2,600–3,900 calls.
- Slippage (`slip_pts`, `SLIPPAGE_PTS`) is given in NIFTY points and multiplied by `PREMIUM_SCALE` in `Day.run` (SENSEX 0.25 → 0.8125 pt = the
  same rupees per lot); NIFTY outputs checked identical after the change (3-Dec-2026).
- FIRST SENSEX RESULT (3-Dec-2026; download 3,153 Breeze calls, 129 trades 31-May-2024 – 26-Nov-2026, 2 no trade; output/CCS_NIFTY_SENSEX_R18C_trade_list.xlsx,
  output/CCS_SENSEX_backtest_report.xlsx; lot 20 / NIFTY lot 65 on every trade, ₹85k capital; net / %/month / max DD / win / stops):
  SENSEX alone no slip ₹7,768 / 0.29% / −₹5,502 / 43% / 73; 0.25-pt (scaled) ₹2,678 / 0.10% / −₹6,028, 2025 a losing year (−₹1,733).
  NIFTY same period no slip ₹33,003 / 1.25% / −₹3,414 / 57% / 56; 0.25-pt ₹23,388 / 0.89% / −₹3,730.
  BOTH on the same capital 0.25-pt 259 tr ₹26,065 / 0.99% / −₹5,420 (6.4%), worst month −₹2,804; no slip ₹40,770 / 1.55% / −₹4,562. Monthly correlation −0.08;
  2 shared expiry days in the period (31-Oct, 14-Nov-2024). By year (0.25-pt) NIFTY / SENSEX: 2024 ₹8,656 / ₹988; 2025 ₹8,572 / −₹1,733; 2026 ₹6,160 / ₹3,422.
  WHY WEAKER: the scaling works (sold call 0.50% above spot on both, credit ≈ ₹1,000/lot on both); SENSEX's expiry days simply rose more after 10:15 –
  the index reached the sold strike on 40% of days vs 33% (median rise 0.29% vs 0.20%), settled above it 30 vs 18 times. Stops are real moves, not bad
  prints (one-minute spikes 21% vs 29% on NIFTY; index ≈ 70% of the way to the strike at the stop on both). Every SENSEX variant is weak (backtest
  grid PF 1.06–1.24; best R20 ₹8,250 actual lot) – not an R18C problem. R18C was chosen on NIFTY, so SENSEX is close to an out-of-sample test.
  VERDICT: SENSEX adds ≈ ₹2.7k in 30 months after slippage and deepens the drawdown −₹3.7k → −₹5.4k; NIFTY alone is the better use of the capital.
  Not adopted – user's decision.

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
python scripts/probe.py --symbol sensex   # API: SENSEX (BFO) on 8 days 2024-26, checks the Breeze code -> output/probe_report_sensex.csv
python scripts/download.py --from 2021-01-01 --to 2026-11-30 --first-from 2022-01-01 [--limit 4700]   # API, restart-safe
python scripts/download.py --symbol sensex --from 2024-05-01 --to 2026-11-30 [--dry-run]   # API: SENSEX candles + BSE settlement prices
python scripts/backtest.py [--symbol nifty|sensex] [--from ..] [--to ..]   # offline: full grid (+ StockMock reconciliation for NIFTY) -> output/CCS_[SENSEX_]backtest_report.xlsx
python scripts/explore_variants.py | risk_profile.py | trend_filter.py | intraday_signals.py   # offline studies (see notes above)
python scripts/trade_list.py [--variant R18C] [--symbol nifty|sensex|both] [--slip 0.25] [--capital 85000] [--shadow-stop 2.0]   # offline -> output/CCS_[SENSEX_|NIFTY_SENSEX_]<variant>_trade_list.xlsx
python skills/expiry_ccs_chat/build_chat_skill.py   # rebuild both chat packages (Claude skill + portable ChatGPT/Gemini) – then re-upload
```

R18C STOP HITS – 2× vs 1.5× LATELY, CLOSE-BASED STOPS, ANATOMY (9-Dec-2026, user request after the 8-Dec stops: can the stop hits be reduced by a filter, early exit or another approach?;
scripts/r18c_stop_reduction.py -> output/CCS_R18C_stop_reduction.xlsx; 407 expiries, same strikes / fills as r18c_intraday_rules.py, lot 65, 0.25 pt; net / max DD / stops). 2× IS BETTER LATELY – CONFIRMED:
2019 – Nov 2026 1.5× ₹72,434 / −₹6,258 / 187 stops (46%) vs 2× ₹86,027 / −₹7,755 / 131 (32%); 2019–22 ₹41,716 vs ₹42,896 (≈ equal, DD −₹6.3k vs −₹7.8k); 2023 – Nov 2026 ₹30,718 / −₹3,895 vs
₹43,130 / −₹7,489; last 24 months ₹16,090 / −₹3,730 / 50 stops vs ₹20,552 / −₹4,253 / 35; last 12 months ₹8,259 vs ₹10,269 (26 stops vs 18); 2026 ₹6,189 vs ₹6,925. The gain is all 2023–26 (+₹12.4k);
over 2019–22 the two were equal. 2.5× makes more recently (last 24 months ₹27,727) but DD −₹7,764 (full period −₹11,569) – not adopted. STOP ANATOMY: of the 131 2× stops 57 (44%) were FALSE ALARMS (holding to the
close would have won; cost vs holding ₹117k) and 74 real losers (the stop saved ₹170k vs holding); 1.5×: 108 of 187 false (58%; last 12 months 20 of 26 = 77%). 56 days only the 1.5× stop hits (2× survives): 51 of them end
as 2× winners (net −₹40,015 at 1.5× vs +₹42,968 at 2×). 8-Dec: both stops came within 15 minutes of the 10:15 entry (10:22, 10:32) – the 'first-hour stop' pattern (median 1.5× stop 10:58, 10:23 in the last 12 months).
CLOSE-BASED / CONFIRMED STOPS (stop only when the sold call's 1-minute CLOSE is >= the level, or twice in a row; exit at that close – NEW test): fewer stops but bigger losses, so NO GAIN: 2× touch ₹86,027 / −₹7,755 / worst
day −₹1,896; 2× close ₹80,342 / −₹8,303 / −₹2,933; 2× close ×2 ₹85,575 / −₹11,182 / −₹3,191 (109 stops); 1.5× close ₹73,085 / −₹7,734; 1.5× close ×2 ₹65,060 / −₹11,066; 2.5× close ₹71,067 / −₹15,986. VERDICT (with the earlier
studies – stop-day filters p 0.86 / 0.31, first-hour and early-stop skip filters, morning-high / NIFTY-rise / trailing / stop-schedule rules, combined-premium stops, no-stop loser prediction, re-entry at 11:15 / 11:30
−₹13–16k): no filter, early exit or confirmation rule cuts the stop hits without cutting profit or deepening the drawdown. The only lever that works is the stop multiple itself, and it trades count for size: 1.5× 46%
stops, 2× 32%, 2.5× 25% of days, with the worst day −₹1.1k / −₹1.9k / −₹2.7k. The stop hits ARE the protection (no stop: ₹33,371 / −₹41,630). Do not re-test; the 8-Dec re-entry is the only avoidable loss.
