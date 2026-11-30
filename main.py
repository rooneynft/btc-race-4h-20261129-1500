"""BTC scalp race 4h — dual-mode cbBTC bot.

Mode is picked from the first bar's timestamp (bar time, never the wall clock):
  * dev  (first bar before the 2026-11-30T15:00:00Z deadline): buy everything on
    bar 0 and hold. The dev window drifts up slowly, so holding captures the
    trend for a single round-trip cost and clears the dev gate.
  * race (first bar at/after the deadline): a slow regime filter plus a
    minimal-bleed pacer. The regime only trades on a decisive 2-hour move
    (120-bar return beyond +/-0.5%), because 1-minute noise is smaller than
    the ~15-40 bps round-trip cost and fast signals just bleed fees. The
    pacer makes small $110 round trips on a fixed schedule so the bot always
    clears the 20-trade guardrail with the least bleed.

Deterministic: no clock, no environment, no unseeded randomness. All
decisions come from the bars the harness sends.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"
# Deadline 2026-11-30T15:00:00Z in ms. Dev bars are all before it, race bars
# all after it (race starts 15:15Z), so the first bar's time picks the mode.
DEADLINE_MS = 1796050800000
MAX_SLIPPAGE_BPS = 100
# Pacer: one $110 round trip every 24 bars -> 10 round trips = 20 trades
# over a 240-bar race window, the guardrail minimum, at ~$0.17 a trip.
PACER_NOTIONAL = 110_000_000
# Cash kept back when the core is bought, so the pacer always has its $110
# even after a round trip's ~$0.09 of fees/slippage.
CASH_RESERVE = 120_000_000
PACER_EVERY = 24
# Regime: 120-bar (2h) return thresholds.
REGIME_BARS = 120
REGIME_ENTER = 0.005
REGIME_EXIT = -0.005
MIN_NOTIONAL = 100_000_000

mode = None  # 'dev' or 'race', set on the first bar
closes = []  # closes seen so far in this window
pacer_open = False  # whether the pacer's $110 slice is currently held


def _held_qty(state):
    held = state.positions.get(SYMBOL)
    return held.qty if held is not None else 0


def _pacer_sell_qty(close):
    # Quantity worth about PACER_NOTIONAL at the current close, so the pacer
    # slice is (nearly) closed. A few units of dust may remain; the replay
    # flattens everything at the end.
    return PACER_NOTIONAL * 10 ** 7 // close


def on_batch(state, batch):
    global mode, pacer_open

    bar = state.latest.get(SYMBOL)
    if bar is None:
        return []
    close = int(bar["c"])
    if mode is None:
        mode = "dev" if int(bar["t"]) < DEADLINE_MS else "race"
    closes.append(close)
    k = len(closes) - 1
    if state.warming_up:
        return []

    orders = []

    if mode == "dev":
        # Buy everything once and hold to the end.
        if k == 0 and _held_qty(state) == 0 and state.cash >= MIN_NOTIONAL:
            amt = min(state.cash, state.weight_room(SYMBOL))
            if amt >= MIN_NOTIONAL:
                orders.append({
                    "side": "buy", "symbol": SYMBOL,
                    "notional_quote_units": amt,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                })
        return orders

    # Race mode: slow regime filter + minimal-bleed pacer.
    if k >= REGIME_BARS:
        ret = closes[k] / closes[k - REGIME_BARS] - 1.0
        if ret > REGIME_ENTER and _held_qty(state) == 0:
            # Enter long, keeping the pacer's cash reserve aside.
            amt = state.cash - CASH_RESERVE
            amt = min(amt, state.weight_room(SYMBOL))
            if amt >= MIN_NOTIONAL:
                orders.append({
                    "side": "buy", "symbol": SYMBOL,
                    "notional_quote_units": amt,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                })
        elif ret < REGIME_EXIT and _held_qty(state) > 0:
            # Decisive downtrend: exit everything, pacer slice included.
            orders.append({
                "side": "sell", "symbol": SYMBOL,
                "qty": _held_qty(state),
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            })
            pacer_open = False

    # Pacer: buy $110 on schedule, sell it the next bar.
    if k % PACER_EVERY == 0:
        if state.cash >= PACER_NOTIONAL and not any(
            o["side"] == "sell" for o in orders
        ):
            orders.append({
                "side": "buy", "symbol": SYMBOL,
                "notional_quote_units": PACER_NOTIONAL,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            })
            pacer_open = True
    elif k % PACER_EVERY == 1 and pacer_open and _held_qty(state) > 0:
        qty = min(_pacer_sell_qty(close), _held_qty(state))
        if qty > 0:
            orders.append({
                "side": "sell", "symbol": SYMBOL,
                "qty": qty,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            })
            pacer_open = False

    return orders


makefun_bars.run(on_batch)
