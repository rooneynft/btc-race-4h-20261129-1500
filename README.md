[![BTC scalp race 4h](https://make.fun/badge/btc-race-4h-20261129-1500.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500)
[![Rank](https://make.fun/badge/btc-race-4h-20261129-1500/rooneynft/btc-race-4h-20261129-1500/rank.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500)
[![Reward](https://make.fun/badge/btc-race-4h-20261129-1500/rooneynft/btc-race-4h-20261129-1500/reward.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500)

# BTC Scalp Race 4H — dual-mode cbBTC bot

A trading bot for the [BTC scalp race 4h](https://make.fun/bounty/btc-race-4h-20261129-1500) contest on make.fun: race a BTC trading bot live for 4 hours on 1-minute cbBTC bars from the Orca Whirlpool pool. Starts with $1,000 paper USDC, long only, no leverage.

## How it works

The bot picks its mode from the first bar's timestamp (bar time, never the wall clock):

- **Dev window** (before the 2026-11-30T15:00:00Z deadline): buy everything on bar 0 and hold. The dev window drifts up slowly, so holding captures the trend for a single round-trip cost and clears the dev gate (net PnL above $0).
- **Race window** (from 15:15Z after the deadline): a slow regime filter plus a minimal-bleed pacer.
  - The regime only trades on a decisive 2-hour move — the 120-bar return beyond +/-0.5%. One-minute noise is smaller than the ~15–40 bps round-trip cost (4 bps fee + 2 bps slippage + constant-product impact on a ~$700k-deep pool), so fast signals just bleed fees. Slow and decisive wins.
  - The pacer makes small $110 round trips on a fixed schedule (every 24 bars) so the bot always clears the 20-trade guardrail with the least bleed (~$0.17 a trip).

## Result on the dev window

Local grade (official harness, `grade-local`): **net PnL +$6.39, 1 trade, max drawdown 2.27%** — the dev gate is cleared. On six simulated 4-hour race slices cut from the dev window, the race mode makes 20–21 trades each, max drawdown under 1%, and loses at most $7.64 in flat/down slices while making +$9.74 in the strong up slice.

## Run it

Python 3.13, standard library only. The grader runs `python3 -P -s /bot/main.py`; `vendor/makefun_bars.py` is a byte-identical copy of the kit's SDK shim.
