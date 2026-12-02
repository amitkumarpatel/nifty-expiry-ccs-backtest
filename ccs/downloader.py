"""Download the 1-minute candles one expiry day needs: NIFTY index, ATM call + put at each entry time, the call band from
BAND_BELOW_ATM below ATM up to two strikes priced below BUY_PREMIUM, and the V1 (ATM + k x straddle) strikes. Restart-safe:
a cached file (even an empty one = no trades) is never fetched again."""
from ccs import config as C
from ccs.breeze_data import fetch_index_day, fetch_option_day
from ccs.calendar import cache_file, contract_key
from ccs.pricing import candles, entry_price


def nearest_strike(x):
    return int(round(x / C.STRIKE_STEP) * C.STRIKE_STEP)


class DayLoader:
    def __init__(self, api, day):
        self.api, self.day, self.calls, self.errors = api, day, 0, []

    def ensure(self, strike, opt):
        key = contract_key(self.day, strike, opt)
        if not cache_file(key, self.day).exists():
            st, info = fetch_option_day(self.api, self.day, strike, opt, self.day, key)
            self.calls += 1
            if st != "OK":
                self.errors.append(f"{strike}{opt}: {info}")
                return None
            candles.cache_clear()
        return key

    def run(self):
        d = self.day
        f = cache_file(C.SPOT_KEY, d)
        if not f.exists() or f.stat().st_size < 80:            # missing, or an empty file from an earlier glitch -> fetch again
            st, info = fetch_index_day(self.api, d)
            self.calls += 1
            if st != "OK":
                self.errors.append(f"index: {info}")
                return self
            candles.cache_clear()
        spots = {t: entry_price(C.SPOT_KEY, d, t)[0] for t in C.ENTRY_TIMES}
        if any(v is None for v in spots.values()):             # Breeze has no index candles: centre the band on NSE's open
            from ccs.nse_close import fetch_close
            o = fetch_close(d, "Open Index Value")
            if o is None:
                self.errors.append("index: no price at an entry time and no NSE open")
                return self
            self.errors.append(f"index: no Breeze candles - band centred on NSE open {o}")
            spots = {t: o for t in C.ENTRY_TIMES}
        atms = sorted({nearest_strike(v) for v in spots.values()})
        for a in atms:
            self.ensure(a, "CE")
            self.ensure(a, "PE")
        k, below, empty = atms[0] - C.BAND_BELOW_ATM, 0, 0
        while k <= atms[-1] + C.BAND_MAX_ABOVE_ATM:
            key = self.ensure(k, "CE")
            px = [entry_price(key, d, t)[0] for t in C.ENTRY_TIMES] if key else [None]
            if all(p is None for p in px):
                empty += 1
                if empty >= C.BAND_MAX_EMPTY:
                    break
            else:
                empty = 0
                below = below + 1 if all(p is None or p < C.BUY_PREMIUM for p in px) and k > atms[-1] else 0
                if below >= C.BAND_STRIKES_BELOW_BUY:
                    break
            k += C.STRIKE_STEP
        for t, s in spots.items():                       # V1: sell ATM + 2.5 x SP, buy ATM + 7 x SP
            a = nearest_strike(s)
            ce, pe = entry_price(contract_key(d, a, "CE"), d, t)[0], entry_price(contract_key(d, a, "PE"), d, t)[0]
            if ce is None or pe is None:
                continue
            for name, v in C.VARIANTS.items():
                if v["strikes"] == "sp":
                    ks = nearest_strike(a + v["sell_sp_mult"] * (ce + pe))
                    kb = max(nearest_strike(a + v["buy_sp_mult"] * (ce + pe)), ks + C.STRIKE_STEP)
                    for kk in (ks, kb):
                        self.ensure(kk, "CE")
        return self
