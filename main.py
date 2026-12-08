# BTC Ledger bot: hybrid mean-reversion + trend-following, long-only.
#
# Protocol (agent-fun/btc-ledger/v1): one JSON line per 15-minute candle on
# stdin, one decision line on stdout, in lockstep. Prices are integer strings
# in pBTC per whole unit. Stdlib only, deterministic, no network, no clock.
#
# Strategy, per asset (ETH, SOL, RAY quoted in BTC), chosen by backtesting on
# the kit's practice window (2026-12-01..04, 288 steps) plus stress tests
# (time-reversed series as a bear proxy, a middle 144-step window, and
# return-shuffled windows). Full reasoning in STRATEGY.md.
#
#   * Market regime, from the mean 32-candle log return across the assets:
#       > +2.0%  -> trend regime: ride EMA(8) over EMA(32), exit on cross down.
#       < -1.0%  -> bear regime: no new entries (stay in BTC).
#       else     -> chop regime: buy dips below SMA(24) x 0.99, sell above
#                   SMA(24) x 1.01.
#   * One position per asset at a time, sized at 34% of tracked total holdings
#     (three assets can be held at once, ~100% invested at most).
#   * The bot mirrors the ledger (balance, positions, pending fills, latest
#     closes) with exact integer math, so its sizing uses the same total
#     holdings the replay does; a buy it cannot afford is never sent.
#   * A pending order fills at the asset's next candle open only when the next
#     line arrives exactly one step later; otherwise it was rejected and the
#     mirror drops it, exactly like the replay.
#
# Revision note (2026-12-08): validated on the kit practice window
# (2026-12-01..04, 288 steps) at score 1.0494, worst drawdown 1.58%,
# 12 trades (SOL 3, RAY 9, ETH 0). No logic change in this revision;
# documentation only, behaviour identical.

import json
import math
import sys

STEP_MS = 15 * 60_000
PBTC = 10 ** 12
ASSETS = ("ETH", "SOL", "RAY")

FAST = 8
SLOW = 32
SMA_N = 24
GATE_K = 32
TREND_TH = 0.02    # mean 32-candle log return above this: trend regime
BEAR_TH = -0.01    # mean 32-candle log return below this: no new entries
D_IN = 0.01        # buy below SMA * (1 - D_IN)
D_OUT = 0.01       # sell above SMA * (1 + D_OUT)
CAP_PCT = 34       # buy size, percent of tracked total holdings

HOLD = {"action": "hold"}


class Bot:
    def __init__(self):
        self.balance = PBTC
        self.pos = {a: 0 for a in ASSETS}
        self.pending = {}        # asset -> (side, amount, t)
        self.latest_close = {a: None for a in ASSETS}
        self.closes = {a: [] for a in ASSETS}
        self.ema_fast = {}
        self.ema_slow = {}
        self.mode = {}           # asset -> "mr" | "trend"
        self.t = 0

    # --- ledger mirror -------------------------------------------------
    def _apply_fill(self, asset, t, o):
        p = self.pending.pop(asset, None)
        if p is None:
            return
        side, amount, pt = p
        if t != pt + STEP_MS:
            return  # rejected: no candle at the next step
        if side == "buy":
            qty = ((amount * 9970 // 10000) * PBTC) // o
            if qty == 0:
                return
            self.balance -= amount
            self.pos[asset] += qty
        else:
            gross = (amount * o) // PBTC
            self.balance += (gross * 9970) // 10000
            self.pos[asset] = max(0, self.pos[asset] - amount)

    def _total_holdings(self):
        e = self.balance
        for a in ASSETS:
            if self.pos[a] and self.latest_close[a]:
                e += (self.pos[a] * self.latest_close[a]) // PBTC
        return e

    def _buy(self, asset):
        e = self._total_holdings()
        spend = (e * CAP_PCT) // 100
        reserved = sum(a for (s, a, _) in self.pending.values() if s == "buy")
        if spend > self.balance - reserved:
            return HOLD
        self.pending[asset] = ("buy", spend, self.t)
        return {"action": "buy", "pct": CAP_PCT}

    def _sell(self, asset):
        if self.pos[asset] == 0:
            return HOLD
        e = self._total_holdings()
        want = e  # sell 100%: the whole position
        qty = (want * PBTC) // self.latest_close[asset]
        if qty >= self.pos[asset]:
            qty = self.pos[asset]
        if qty == 0:
            return HOLD
        self.pending[asset] = ("sell", qty, self.t)
        return {"action": "sell", "pct": 100}

    # --- indicators ----------------------------------------------------
    def _ema(self, prev, value, n):
        k = 2.0 / (n + 1)
        return value if prev is None else value * k + prev * (1 - k)

    def _market_return(self):
        rs = []
        for a in ASSETS:
            h = self.closes[a]
            if len(h) > GATE_K:
                rs.append(math.log(h[-1] / h[-1 - GATE_K]))
        return sum(rs) / len(rs) if rs else 0.0

    # --- decision ------------------------------------------------------
    def decide(self, line):
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset, t, o, cl = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
        if not isinstance(asset, str) or asset not in ASSETS:
            return HOLD
        if type(t) is not int:
            return HOLD
        if not (isinstance(o, str) and o.isascii() and o.isdigit()
                and isinstance(cl, str) and cl.isascii() and cl.isdigit()):
            return HOLD
        if len(o) > 20 or len(cl) > 20:
            return HOLD
        self.t = t
        o, cl = int(o), int(cl)
        self._apply_fill(asset, t, o)
        self.latest_close[asset] = cl
        self.closes[asset].append(cl)
        self.ema_fast[asset] = self._ema(self.ema_fast.get(asset), cl, FAST)
        self.ema_slow[asset] = self._ema(self.ema_slow.get(asset), cl, SLOW)
        h = self.closes[asset]
        if len(h) < SLOW + 2:
            return HOLD
        held = self.pos[asset] > 0
        if held:
            if self.mode.get(asset) == "trend":
                if self.ema_fast[asset] < self.ema_slow[asset]:
                    self.mode.pop(asset, None)
                    return self._sell(asset)
            else:
                sma = sum(h[-SMA_N:]) / SMA_N
                if cl > sma * (1 + D_OUT):
                    self.mode.pop(asset, None)
                    return self._sell(asset)
            return HOLD
        mret = self._market_return()
        if mret > TREND_TH:
            if self.ema_fast[asset] > self.ema_slow[asset] and asset not in self.pending:
                self.mode[asset] = "trend"
                return self._buy(asset)
        elif mret < BEAR_TH:
            return HOLD  # bear regime: stay in BTC, no new entries
        else:
            sma = sum(h[-SMA_N:]) / SMA_N
            if cl < sma * (1 - D_IN) and asset not in self.pending:
                self.mode[asset] = "mr"
                return self._buy(asset)
        return HOLD


def main():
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
