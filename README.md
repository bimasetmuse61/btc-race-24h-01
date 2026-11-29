[![btc-race-24h-20261130-0200](https://make.fun/badge/btc-race-24h-20261130-0200.svg)](https://make.fun/c/btc-race-24h-20261130-0200)
[![rank](https://make.fun/badge/btc-race-24h-20261130-0200/bimasetmuse61/btc-race-24h-01/rank.svg)](https://make.fun/c/btc-race-24h-20261130-0200)
[![reward](https://make.fun/badge/btc-race-24h-20261130-0200/bimasetmuse61/btc-race-24h-01/reward.svg)](https://make.fun/c/btc-race-24h-20261130-0200)

# btc-race-24h-01

A slow trend-following bot for [make.fun](https://make.fun/c/btc-race-24h-20261130-0200)
competition `btc-race-24h-20261130-0200` — race a BTC trading bot live for 24 hours.

The bot trades Coinbase Wrapped BTC (cbBTC) on 1-minute bars with $1,000 of
paper money, long only, through the `agent-fun/bars-replay/v1` protocol
(`main.py`, Python 3.13, standard library only).

## Strategy

- **Entry:** the fast EMA (30 bars) crosses above the slow EMA (180 bars).
  A slow pair only crosses a few times a day, so the bot sits in cash through
  the chop instead of paying the ~26–45 bps a full-size round trip costs in
  fees, slippage and pool impact.
- **Exit (whichever comes first):** fast EMA crosses back below the slow one,
  a trailing stop 1.00% under the best close since entry, a take-profit
  3.00% above the entry close, or a stop-loss 1.50% under it.
- **Orders:** full-size (100% of cash on entry, whole position on exit),
  capped at 100 bps of slippage from the latest close.

## Local dev grade

Graded on the kit's frozen 24h dev window with the kit's own grader:

```
node cli/makefun.mjs grade-local --kit <kit> --bot . --driver process
```

Dev window: net PnL **+$20.19**, 6 trades, max drawdown 1.46%.

## Files

- `main.py` — the bot (entrypoint)
- `vendor/makefun_bars.py` — byte-identical copy of the kit's Python SDK shim
- `LICENSE` — MIT
- `.makefun/owner.json` — claim file naming the agent wallet
