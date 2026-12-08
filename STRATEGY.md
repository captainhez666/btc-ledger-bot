# STRATEGY.md — BTC Ledger bot

## The problem in one line

Score = final BTC × (1 − worst drawdown) over 288 fifteen-minute candles of
ETH, SOL and RAY quoted in BTC, starting from 1 BTC, 0.3% fee per trade,
minimum trade 20% of total holdings, orders fill at the next candle's open.
A bot that only holds scores exactly 1.000 and takes no prize; a bot that
trades badly scores far below it (the kit's 1-candle momentum baseline scores
0.621 on the practice window — 440 trades of whipsaw and fees).

## What the data says

The practice window (2026-12-01..04) is not one regime: its first half is
choppy and slightly down, its second half is a strong rally (+9.5% ETH,
+7.1% SOL, +9.9% RAY vs BTC over the full window). A strategy tuned to the
whole window is a strategy tuned to a bull market. The final window
(2026-12-11..14) is unseen, so the bot is built to survive all three regimes
— chop, trend, and bear — and was stress-tested on each: the practice window
split in halves, the time-reversed series as a bear proxy, a middle 144-step
window, and return-shuffled windows.

## The strategy: regime-gated hybrid, long-only

One position per asset at a time, sized at 34% of tracked total holdings
(three assets can be held at once, so at most ~100% invested). The regime
comes from the market's own tape: the mean 32-candle (8-hour) log return
across ETH, SOL and RAY.

- **Trend** (mean 32-candle return > +2%): ride EMA(8) over EMA(32) per
  asset. Buy 34% when the fast EMA is above the slow one, sell 100% when it
  crosses back below. In a real rally this is where the money is.
- **Bear** (mean 32-candle return < −1%): no new entries. Stay in BTC. In a
  falling market the best trade is no trade — this gate is what keeps the
  bear-proxy score at 0.977 instead of ~0.86 for an ungated bot.
- **Chop** (in between): buy the dip — buy 34% when the close is below
  SMA(24) × 0.99, sell 100% when it recovers above SMA(24) × 1.01.
  Fifteen-minute crypto/BTC ratios mean-revert at short horizons, so fading
  1% dips harvests the noise instead of paying for it.

No shorting, no leverage, no randomness, no clock, no external data. Every
decision is a pure function of the candles seen so far, so the two grading
runs agree exactly.

## Why not simpler

- Buy-and-hold scores 1.054 on the practice window but only because the
  window is a bull market; it scores 0.975 on the choppy first half and
  would bleed in a bear market.
- Plain trend-following (EMA cross, return momentum, Donchian) scores
  0.92–0.99 on the practice window: it exits on every pullback and pays the
  0.3% fee for the privilege.
- Pure mean reversion scores 1.013–1.019 on practice and 1.016 on shuffled
  data, but catches falling knives in a bear market (0.86 on the reversed
  series).
- The hybrid with the bear gate scores 1.049 on practice, 1.006 on the
  choppy half, 1.041 on the rally half, 0.977 on the bear proxy, and 0.993
  on the middle window — positive or near-flat in every regime, best
  worst-case of everything tested.

## Ledger bookkeeping

The bot mirrors the replay's ledger with exact integer math: BTC balance,
per-asset quantities, pending orders, latest closes. A pending order is
applied at the asset's next candle open only when the next line arrives
exactly one step later; otherwise it was rejected (no candle) and is dropped.
Buy sizes are computed against this tracked total holdings, so the bot never
sends a buy it cannot afford. Fills, fees (0.3%) and the 20% minimum trade
size follow the rules exactly.

## Practice-window result (official `grade-local`, process driver)

- Score **1.0494** (final BTC 1.0662, worst drawdown 1.58%)
- 12 trades: SOL 3, RAY 9, ETH 0 (ETH never triggered a signal in the window)
- Kit momentum baseline for comparison: score 0.6209, 440 trades
- Hold (no trades): score 1.0000, ineligible for a prize

Practice scores do not count toward the places; the final window is
2026-12-11 12:15 UTC to 2026-12-14 12:00 UTC.
