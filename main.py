# BTC Ledger entry v2 for @number41: core + trend-filtered swing reserve.
#
# What v2 keeps from v1 (which scored 1.070 BTC on practice):
#   - A buy-and-hold CORE: 60% of holdings into ETH and 20% into RAY at the
#     first candle of each, with a 6% per-asset trailing stop and a rebuy at
#     2% above the exit close. On the practice window every active rule
#     tested lost to buy-and-hold, so the core still does the heavy lifting.
#
# What v2 adds, and why (see ANALYSIS.md for the full evidence):
#   - The remaining 20% is a SWING RESERVE that dip-buys causally: it buys
#     an asset only when its close is within 0.3% of its trailing-16 low,
#     at least 2.5% below its trailing-16 high, after a down close, AND the
#     asset's 32-step return is no worse than -1% (the trend filter: never
#     catch a knife in a falling market). It exits on a 1.2% trailing stop
#     and waits 4 steps before re-entering the same asset.
#   - The pattern is what the hindsight optimum does (41 of its 50 legs
#     bought within 0.09% of the trailing-16 low, median hold 7.5 steps,
#     mostly RAY), but the trend filter is what makes it causal: without
#     it, dip-buying loses to buy-and-hold on every down/chop window we
#     built, because most dips keep dipping.
#   - Deliberately NOT copied from the top 10: no precomputed schedule, no
#     practice timestamps, leg numbers or prices anywhere in this file.
#     The top practice score (1.429 BTC) sits at 99.99% of the exact
#     hindsight optimum (1.437 BTC) and cannot be reached by any causal
#     rule; v2 is built to generalise to the unseen final window instead.
#
# The protocol (agent-fun/btc-ledger/v1): one JSON candle per line on
# stdin, one JSON decision per line on stdout, nothing else. Prices are
# decimal integer strings in pBTC per whole unit; every amount is an exact
# integer, so this bot never touches a float for money. It keeps its own
# ledger (BTC balance, quantities, latest closes, pending orders) mirroring
# the replay engine exactly, so total holdings E is exact and every buy it
# sends is affordable. Core and swing lots are tracked separately per
# asset because the engine only sees one combined position.
#
# Determinism: no randomness, no clock, no I/O besides stdin/stdout, fixed
# decision order. Two runs on the same candles give byte-identical answers.
# Standard library only, no network.

import json
import sys

STEP_MS = 15 * 60_000
SCALE = 10 ** 12
START_PBTC = 10 ** 12
FEE_NUM = 9970  # 0.3% fee: keep 9970/10000
FEE_DEN = 10000

# Core split of total holdings for the opening buys (and rebuys).
CORE = {"ETH": 60, "RAY": 20}
CORE_STOP_BP = 600   # sell the core lot when close falls this far below its peak
CORE_REBUY_BP = 200  # rebuy the core lot when close recovers this far above the exit

# Swing reserve: the BTC left after the core buys (20% of holdings).
SWING_PCT = 20
SWING_N = 16         # trailing window (candles) for the dip low/high
SWING_MIN_HIST = 8   # closes needed before any swing signal
SWING_EPS_BP = 30    # entry: close within this of the trailing-N low
SWING_DIP_BP = 250   # entry: close at least this far below the trailing-N high
SWING_TREND_BP = -100  # entry: 32-step return must be no worse than this
SWING_STOP_BP = 120  # exit: trailing stop from the swing peak
SWING_COOLDOWN = 4   # steps to wait before re-entering the same asset

HOLD = {"action": "hold"}
ASSETS = ("ETH", "SOL", "RAY")


def after_fee(x):
    return x * FEE_NUM // FEE_DEN


def value(qty, price):
    return qty * price // SCALE


class Bot:
    def __init__(self):
        self.bal = START_PBTC
        self.qty = {}          # asset -> total quantity in 1e-12 units
        self.core_qty = {}     # asset -> quantity held as core
        self.swing_qty = {}    # asset -> quantity held as swing
        self.latest = {}       # asset -> latest close (pBTC)
        # pending[asset] = (side, amount, t_decided, lot); amount is spend
        # for a buy or quantity for a sell.
        self.pending = {}
        self.core_bought = set()
        self.core_peak = {}    # asset -> highest close since core entry
        self.swing_peak = {}   # asset -> highest close since swing entry
        self.sell_price = {}   # asset -> close at which the core lot stopped out
        self.cool_until = {}   # asset -> step before which no swing re-entry
        self.hist = {a: [] for a in ASSETS}

    # -- ledger, mirroring the replay engine --------------------------------
    def equity(self):
        e = self.bal
        for a, q in self.qty.items():
            if q:
                e += value(q, self.latest[a])
        return e

    def _pending_buy_spend(self):
        return sum(a for (s, a, _t, _l) in self.pending.values() if s == "buy")

    def _apply_pending(self, asset, t, open_):
        """Settle the pending order for this asset against this line: it
        filled at this candle's open iff this line is exactly one step after
        the decision; otherwise it was rejected (gap in the candles)."""
        pr = self.pending.pop(asset, None)
        if pr is None:
            return None
        side, amount, t_dec, lot = pr
        if t != t_dec + STEP_MS:
            return None
        if side == "buy":
            q = after_fee(amount) * SCALE // open_
            if q == 0:
                return None
            self.bal -= amount
            self.qty[asset] = self.qty.get(asset, 0) + q
            if lot == "core":
                self.core_qty[asset] = self.core_qty.get(asset, 0) + q
            else:
                self.swing_qty[asset] = self.swing_qty.get(asset, 0) + q
            return ("buy", lot)
        q = min(amount, self.qty.get(asset, 0))
        if q == 0:
            return None
        self.bal += after_fee(value(q, open_))
        self.qty[asset] = self.qty.get(asset, 0) - q
        if lot == "core":
            self.core_qty[asset] = self.core_qty.get(asset, 0) - q
        else:
            self.swing_qty[asset] = self.swing_qty.get(asset, 0) - q
        return ("sell", lot)

    def _buy(self, asset, pct, t, lot):
        """Buy pct% of total holdings, capped at what the BTC balance
        affords after pending buys. Returns the decision; a pct below the
        20% minimum after capping is a hold."""
        e = self.equity()
        if e <= 0:
            return HOLD
        want = e * pct // 100
        afford = self.bal - self._pending_buy_spend()
        spend = want if want < afford else afford
        if spend <= 0:
            return HOLD
        pct_out = spend * 100 // e
        if pct_out < 20:
            return HOLD
        if pct_out > 100:
            pct_out = 100
        self.pending[asset] = ("buy", e * pct_out // 100, t, lot)
        return {"action": "buy", "pct": pct_out}

    def _sell_lot(self, asset, lot, t):
        """Sell exactly one lot (core or swing) of an asset: the pct is
        computed from that lot's quantity so the other lot is untouched."""
        book = self.core_qty if lot == "core" else self.swing_qty
        q = book.get(asset, 0)
        if q <= 0:
            return HOLD
        e = self.equity()
        close = self.latest[asset]
        # Need want >= q * close / SCALE, i.e. pct >= q * close * 100 / (e * SCALE).
        pct = (q * close * 100 + e * SCALE - 1) // (e * SCALE)
        if pct < 20:
            return HOLD
        if pct > 100:
            pct = 100
        want = e * pct // 100
        # Cap the sale at the lot's own quantity: rounding the pct up
        # must never eat into the other lot of the same asset.
        sell_q = min(want * SCALE // close, q)
        if sell_q <= 0:
            return HOLD
        self.pending[asset] = ("sell", sell_q, t, lot)
        return {"action": "sell", "pct": pct}

    # -- decision ------------------------------------------------------------
    def decide(self, line):
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset, t = c.get("asset"), c.get("t")
        open_, close = c.get("open"), c.get("close")
        if not isinstance(asset, str) or type(t) is not int:
            return HOLD
        if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
                and isinstance(close, str) and close.isascii() and close.isdigit()):
            return HOLD
        if len(open_) > 20 or len(close) > 20:
            return HOLD
        o, k = int(open_), int(close)
        if o <= 0 or k <= 0 or asset not in ASSETS:
            return HOLD
        step = t // STEP_MS

        filled = self._apply_pending(asset, t, o)
        self.latest[asset] = k
        self.hist[asset].append(k)
        if len(self.hist[asset]) > 64:
            self.hist[asset].pop(0)
        if filled == ("buy", "core"):
            self.core_peak[asset] = k
        elif filled == ("buy", "swing"):
            self.swing_peak[asset] = k

        core_held = self.core_qty.get(asset, 0) > 0
        swing_held = self.swing_qty.get(asset, 0) > 0

        # 1) Core entry: once, on the first line of each core asset.
        if asset in CORE and asset not in self.core_bought:
            self.core_bought.add(asset)
            return self._buy(asset, CORE[asset], t, "core")

        # 2) Core trailing stop: 6% below the peak close since entry.
        # (A stop that fires on the very last step is rejected by the
        # engine as after_end and counts as a hold; the closing sale at
        # the end still sells the position at its latest close, so this
        # costs nothing. The bot cannot know a step is the last one.)
        if core_held:
            if k > self.core_peak.get(asset, k):
                self.core_peak[asset] = k
            if k * 10000 < self.core_peak[asset] * (10000 - CORE_STOP_BP):
                self.sell_price[asset] = k
                return self._sell_lot(asset, "core", t)

        # 3) Swing exit: 1.2% trailing stop from the swing peak.
        if swing_held:
            if k > self.swing_peak.get(asset, k):
                self.swing_peak[asset] = k
            if k * 10000 < self.swing_peak[asset] * (10000 - SWING_STOP_BP):
                self.cool_until[asset] = step + SWING_COOLDOWN
                return self._sell_lot(asset, "swing", t)

        # 4) Core rebuy: 2% above the close at which the core stopped out.
        if (not core_held and asset in CORE and asset in self.core_bought
                and self.sell_price.get(asset)):
            if k * 10000 > self.sell_price[asset] * (10000 + CORE_REBUY_BP):
                self.sell_price.pop(asset, None)
                self.core_peak.pop(asset, None)
                return self._buy(asset, CORE[asset], t, "core")

        # 5) Swing dip entry: only with a flat swing lot for this asset,
        #    past the cooldown, with enough history, at the trailing low,
        #    deep below the trailing high, after a down close, and with the
        #    32-step trend no worse than -1% (never catch a falling knife).
        if not swing_held and asset not in self.pending:
            if self.cool_until.get(asset, -1) <= step:
                h = self.hist[asset]
                if len(h) >= SWING_MIN_HIST:
                    w = h[-SWING_N:]
                    lo, hi = min(w), max(w)
                    trend_ok = True
                    if len(h) > 32:
                        base = h[-33]
                        trend_ok = k * 10000 >= base * (10000 + SWING_TREND_BP)
                    if (trend_ok
                            and k * 10000 <= lo * (10000 + SWING_EPS_BP)
                            and k * 10000 <= hi * (10000 - SWING_DIP_BP)
                            and (len(h) < 2 or k < h[-2])):
                        return self._buy(asset, SWING_PCT, t, "swing")
        return HOLD


def main():
    """Answer every line on stdin (split on "\\n" alone; an empty one too,
    with a hold) with one decision line on stdout, flushed at once, until
    end of input."""
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(bot.decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
