"""Single-asset long/flat backtester.

Rules that avoid look-ahead: a decision uses data up to the close of day t and is filled at the open of day t+1.
Costs (commission + slippage, in basis points) are charged on each side. An ATR stop uses the ATR known at the
decision, and a gap through the stop fills at the open. web/lib/quant.ts is a line-for-line port.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from . import indicators as ta
from .stats import performance


def signals(df: pd.DataFrame, strategy: str, p: dict) -> np.ndarray:
    """Desired position (1 long, 0 flat) at each close."""
    c = df.close
    n = len(df)
    if strategy == "buyhold":
        return np.ones(n)
    if strategy == "sma":
        f, s = ta.sma(c, p["fast"]), ta.sma(c, p["slow"])
        return ((f > s) & s.notna()).to_numpy(float)
    if strategy == "macd":
        return (ta.macd(c)[2] > 0).to_numpy(float)
    if strategy == "momentum":
        return (c > c.shift(p["lookback"])).to_numpy(float)
    if strategy == "rsi":
        r = ta.rsi(c, 14).to_numpy()
        enter, leave = r < p["low"], r > p["high"]
    elif strategy == "breakout":
        enter = (c > df.high.shift().rolling(p["entry"]).max()).to_numpy()
        leave = (c < df.low.shift().rolling(p["exit"]).min()).to_numpy()
    else:
        raise ValueError(f"unknown strategy {strategy}")
    out, pos = np.zeros(n), 0.0
    for i in range(n):
        if pos and leave[i]:
            pos = 0.0
        elif not pos and enter[i]:
            pos = 1.0
        out[i] = pos
    return out


def run(df: pd.DataFrame, strategy: str, params: dict | None = None, cost_bps=5.0, slip_bps=5.0, stop_atr=0.0,
        start=0) -> dict:
    p = params or {}
    want = signals(df, strategy, p)
    o, l, c = df.open.to_numpy(float), df.low.to_numpy(float), df.close.to_numpy(float)
    a = ta.atr(df, 14).to_numpy()
    fee = (cost_bps + slip_bps) / 1e4
    cash, sh, stop, entry, ei, blocked = 1.0, 0.0, 0.0, 0.0, 0, False
    eq, trades = [], []

    def close_trade(px, i, why):
        nonlocal cash, sh
        cash = sh * px * (1 - fee)
        trades.append(dict(i0=ei, i1=i, entry=entry, exit=px, ret=px * (1 - fee) / (entry * (1 + fee)) - 1, why=why))
        sh = 0.0

    for i in range(start, len(c)):
        sig = want[i - 1] if i > start else 0.0   # yesterday's decision, filled at today's open
        if not sig:
            blocked = False
        if sh and not sig:
            close_trade(o[i], i, "signal")
        elif not sh and sig and not blocked:
            entry, ei = o[i], i
            sh, cash = cash / (o[i] * (1 + fee)), 0.0
            stop = o[i] - stop_atr * a[i - 1] if stop_atr and not np.isnan(a[i - 1]) else 0.0
        if sh and stop and l[i] <= stop:
            close_trade(min(o[i], stop), i, "stop")
            blocked = True   # wait for the rule to reset before re-entering
        eq.append(cash + sh * c[i])
    eq = np.array(eq)
    ret = eq / np.r_[1.0, eq[:-1]] - 1
    b = c[start:] / np.r_[o[start], c[start:-1]] - 1
    if sh:
        trades.append(dict(i0=ei, i1=len(c) - 1, entry=entry, exit=c[-1], ret=c[-1] / (entry * (1 + fee)) - 1, why="open"))
    return dict(equity=eq, ret=ret, bench=np.cumprod(1 + b), trades=trades, stats=performance(ret, b), trade_stats=trade_stats(trades))


def trade_stats(trades) -> dict:
    r = np.array([t["ret"] for t in trades if t["why"] != "open"])
    if not len(r):
        return dict(n=0)
    w, ls = r[r > 0], r[r <= 0]
    return dict(n=len(r), win=len(w) / len(r), avg_win=float(w.mean()) if len(w) else None,
                avg_loss=float(ls.mean()) if len(ls) else None, expectancy=float(r.mean()),
                profit_factor=float(w.sum() / -ls.sum()) if len(ls) and ls.sum() < 0 else None)
