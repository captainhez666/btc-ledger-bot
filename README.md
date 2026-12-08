[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/captainhez666/btc-ledger-bot/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/captainhez666/btc-ledger-bot/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

# BTC Ledger bot — Trade 3 Assets, Keep the Most BTC

An entry for [make.fun's BTC Ledger bounty](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4):
a paper-trading bot that starts with 1 BTC and trades ETH, SOL and RAY
against BTC on 15-minute candles, judged on the BTC it finishes with times
one minus its worst drawdown.

## Strategy

A regime-gated hybrid, long-only, one position per asset at 34% of total
holdings. The regime comes from the mean 32-candle log return across the
three assets: above +2% it rides EMA(8)/EMA(32) trend; below −1% it makes no
new entries and stays in BTC; in between it buys dips below SMA(24) × 0.99
and sells above SMA(24) × 1.01. Full reasoning, backtests and stress tests in
[STRATEGY.md](STRATEGY.md).

## Practice-window result (official `grade-local`)

- **Score 1.0494** — final BTC 1.0662, worst drawdown 1.58%, 12 trades
- Kit momentum baseline: 0.6209 · Hold: 1.0000 (no prize)

## Run it

```sh
python3 main.py   # reads candle lines on stdin, answers one decision per line
```

Python 3.13, standard library only, deterministic. See the kit's
`protocol.schema.json` for the line protocol.
