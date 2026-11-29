"""btc-race-24h-01: a slow trend follower for cbBTC on 1-minute bars.

Strategy (long only, one position at a time, full size):
  - Two EMAs of the close, fast 30 bars and slow 180 bars. Each EMA is seeded
    with the mean of its first span of closes, then moves 2 / (span + 1) of the
    way to each new close, exactly like the kit's EMA baseline seeds its own.
  - Enter when the fast EMA crosses above the slow one (above now, at or under
    on the previous bar). A slow pair like this only crosses a few times a day,
    so the bot sits in cash through the chop instead of paying the ~26-45 bps
    a full-size round trip costs in fees, slippage and pool impact.
  - Exit the whole position on whichever comes first: the fast EMA crossing
    back below the slow one, a trailing stop 1.00% under the best close since
    entry, a take-profit 3.00% above the entry close, or a stop-loss 1.50%
    under it. The take-profit banks the big swing instead of giving it back;
    the trailing stop lets a runner keep running while it keeps rising.
  - Every order caps its slippage at 100 bps from the latest close, so a fill
    far past the close is refused rather than chased.

Determinism: only the bars feed the decisions. No clock, no environment, no
randomness, no files. The same bars always give the same orders.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

FAST_SPAN = 30
SLOW_SPAN = 180
TRAIL_BPS = 100          # 1.00% under the best close since entry
TAKE_PROFIT_BPS = 300    # 3.00% above the entry close
STOP_LOSS_BPS = 150      # 1.50% under the entry close
MAX_SLIPPAGE_BPS = 100   # 1.00% past the latest close, either side


class Ema:
    """One EMA: seeded with the mean of its first span of closes."""

    def __init__(self, span):
        self.span = span
        self.alpha = 2.0 / (span + 1)
        self.warm = []
        self.value = None

    def push(self, close):
        if self.value is not None:
            self.value += self.alpha * (close - self.value)
            return self.value
        self.warm.append(close)
        if len(self.warm) == self.span:
            self.value = sum(self.warm) / self.span
        return self.value


class Trend:
    """The EMA pair and the open-trade bookkeeping for one symbol."""

    def __init__(self):
        self.fast = Ema(FAST_SPAN)
        self.slow = Ema(SLOW_SPAN)
        self.gap = None       # fast - slow after this bar
        self.prev_gap = None  # fast - slow after the previous bar
        self.holding = False
        self.entry_close = None
        self.peak_close = None

    def push(self, close):
        fast = self.fast.push(close)
        slow = self.slow.push(close)
        self.prev_gap = self.gap
        if fast is None or slow is None:
            self.gap = None
        else:
            self.gap = fast - slow

    def crossed_up(self):
        return (
            self.gap is not None
            and self.prev_gap is not None
            and self.gap > 0
            and self.prev_gap <= 0
        )

    def crossed_down(self):
        return (
            self.gap is not None
            and self.prev_gap is not None
            and self.gap < 0
            and self.prev_gap >= 0
        )

    def note_entry(self, close):
        self.holding = True
        self.entry_close = close
        self.peak_close = close

    def note_exit(self):
        self.holding = False
        self.entry_close = None
        self.peak_close = None

    def should_exit(self, close):
        """True when any exit rule fires on this close.

        Every comparison is exact integer cross-multiplication, so no
        division truncation can move a threshold by a unit.
        """
        if self.peak_close is None or self.entry_close is None:
            return False
        if close > self.peak_close:
            self.peak_close = close
        if close * 10000 <= self.peak_close * (10000 - TRAIL_BPS):
            return True
        if close * 10000 >= self.entry_close * (10000 + TAKE_PROFIT_BPS):
            return True
        if close * 10000 <= self.entry_close * (10000 - STOP_LOSS_BPS):
            return True
        return self.crossed_down()


TRENDS = {}


def on_batch(state, batch):
    # Feed every bar into its symbol's EMAs first, warm-up bars included:
    # the indicators must be seeded before the first tradable batch.
    for bar in batch["bars"]:
        symbol = bar["symbol"]
        trend = TRENDS.get(symbol)
        if trend is None:
            trend = Trend()
            TRENDS[symbol] = trend
        trend.push(int(bar["c"]))

    if state.warming_up:
        return []

    orders = []
    for symbol in state.hello["symbols"]:
        name = symbol["symbol"]
        trend = TRENDS.get(name)
        if trend is None:
            continue
        held = state.positions.get(name)
        close = state.close(name)
        if close is None:
            continue

        # Reconcile the tracker's idea of the trade with the account the
        # harness reports: a buy the market refused leaves no position.
        if trend.holding and held is None:
            trend.note_exit()
        elif not trend.holding and held is not None:
            trend.note_entry(close)

        if trend.holding:
            if trend.should_exit(close):
                orders.append(
                    {
                        "side": "sell",
                        "symbol": name,
                        "qty": held.qty,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    }
                )
                trend.note_exit()
        elif trend.crossed_up():
            notional = state.cash
            if notional >= int(state.hello["fees"]["min_notional_quote_units"]):
                orders.append(
                    {
                        "side": "buy",
                        "symbol": name,
                        "notional_quote_units": notional,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    }
                )
                trend.note_entry(close)

    return orders


makefun_bars.run(on_batch)
