"""Technical indicators. Input frames have columns open, high, low, close, volume and a sorted date index.

Wilder smoothing is seeded with a simple average of the first n values, which is the textbook definition.
web/lib/quant.ts implements the same formulas; tests/test_parity.py keeps the two in agreement.
"""
from __future__ import annotations
import numpy as np
import pandas as pd


def sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n).mean()


def _seeded(s: pd.Series, n: int, alpha: float) -> pd.Series:
    x = s.to_numpy(float)
    out = np.full(len(x), np.nan)
    ok = np.flatnonzero(~np.isnan(x))
    if len(ok) < n:
        return pd.Series(out, s.index)
    i0 = ok[0] + n - 1
    out[i0] = x[ok[0]:i0 + 1].mean()
    for i in range(i0 + 1, len(x)):
        out[i] = out[i - 1] + alpha * (x[i] - out[i - 1])
    return pd.Series(out, s.index)


def ema(s, n):
    return _seeded(s, n, 2 / (n + 1))


def wilder(s, n):
    return _seeded(s, n, 1 / n)


def wma(s, n):
    w = np.arange(1, n + 1)
    return s.rolling(n).apply(lambda x: float(x @ w) / w.sum(), raw=True)


def rsi(c, n=14):
    d = c.diff()
    up, dn = wilder(d.clip(lower=0), n), wilder((-d).clip(lower=0), n)
    out = 100 - 100 / (1 + up / dn.where(dn > 0))
    return out.where(dn != 0, np.where(up > 0, 100.0, 50.0)).where(up.notna())


def macd(c, fast=12, slow=26, sig=9):
    line = ema(c, fast) - ema(c, slow)
    signal = ema(line, sig)
    return line, signal, line - signal


def true_range(df):
    pc = df.close.shift()
    tr = pd.concat([df.high - df.low, (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1)
    return tr.where(pc.notna())


def atr(df, n=14):
    return wilder(true_range(df), n)


def adx(df, n=14):
    up, dn = df.high.diff(), -df.low.diff()
    pdm = up.where((up > dn) & (up > 0), 0.0).where(up.notna())
    ndm = dn.where((dn > up) & (dn > 0), 0.0).where(dn.notna())
    a = atr(df, n)
    pdi, ndi = 100 * wilder(pdm, n) / a, 100 * wilder(ndm, n) / a
    dx = (100 * (pdi - ndi).abs() / (pdi + ndi).where((pdi + ndi) > 0)).where(pdi.isna(), lambda x: x.fillna(0))
    return wilder(dx, n), pdi, ndi


def bollinger(c, n=20, k=2.0):
    m, sd = sma(c, n), c.rolling(n).std(ddof=0)
    return m - k * sd, m, m + k * sd


def keltner(df, n=20, k=2.0):
    m, a = ema(df.close, n), atr(df, n)
    return m - k * a, m, m + k * a


def donchian(df, n=20):
    return df.low.rolling(n).min(), df.high.rolling(n).max()


def stoch_rsi(c, n=14):
    r = rsi(c, n)
    lo, hi = r.rolling(n).min(), r.rolling(n).max()
    return 100 * (r - lo) / (hi - lo).where(hi > lo)


def roc(c, n=12):
    return 100 * (c / c.shift(n) - 1)


def cci(df, n=20):
    tp = (df.high + df.low + df.close) / 3
    m = sma(tp, n)
    md = tp.rolling(n).apply(lambda x: np.abs(x - x.mean()).mean(), raw=True)
    return (tp - m) / (0.015 * md.where(md > 0))


def williams_r(df, n=14):
    hi, lo = df.high.rolling(n).max(), df.low.rolling(n).min()
    return -100 * (hi - df.close) / (hi - lo).where(hi > lo)


def obv(df):
    return (np.sign(df.close.diff()).fillna(0) * df.volume).cumsum()


def mfi(df, n=14):
    tp = (df.high + df.low + df.close) / 3
    flow, d = tp * df.volume, tp.diff()
    pos = flow.where(d > 0, 0.0).where(d.notna()).rolling(n).sum()
    neg = flow.where(d < 0, 0.0).where(d.notna()).rolling(n).sum()
    return 100 * pos / (pos + neg).where((pos + neg) > 0)


def acc_dist(df):
    rng = df.high - df.low
    mult = (((df.close - df.low) - (df.high - df.close)) / rng.where(rng > 0)).fillna(0)
    return (mult * df.volume).cumsum()


def supertrend(df, n=10, k=3.0):
    """Returns (line, direction) with direction +1 in an uptrend and -1 in a downtrend."""
    a, mid = atr(df, n).to_numpy(), ((df.high + df.low) / 2).to_numpy()
    c = df.close.to_numpy()
    line, direc = np.full(len(c), np.nan), np.zeros(len(c))
    ub = lb = np.nan
    d = 1
    for i in range(len(c)):
        if np.isnan(a[i]):
            continue
        u, l = mid[i] + k * a[i], mid[i] - k * a[i]
        if not np.isnan(ub):
            u = u if (u < ub or c[i - 1] > ub) else ub
            l = l if (l > lb or c[i - 1] < lb) else lb
            d = 1 if c[i] > ub else -1 if c[i] < lb else d
        ub, lb = u, l
        line[i], direc[i] = (lb if d > 0 else ub), d
    return pd.Series(line, df.index), pd.Series(direc, df.index)


def psar(df, step=0.02, cap=0.2):
    h, l = df.high.to_numpy(), df.low.to_numpy()
    out = np.full(len(h), np.nan)
    if len(h) < 2:
        return pd.Series(out, df.index)
    up = h[1] >= h[0]
    sar, ep, af = (l[0], h[1], step) if up else (h[0], l[1], step)
    out[1] = sar
    for i in range(2, len(h)):
        sar += af * (ep - sar)
        if up:
            sar = min(sar, l[i - 1], l[i - 2])
            if l[i] < sar:
                up, sar, ep, af = False, ep, l[i], step
            elif h[i] > ep:
                ep, af = h[i], min(af + step, cap)
        else:
            sar = max(sar, h[i - 1], h[i - 2])
            if h[i] > sar:
                up, sar, ep, af = True, ep, h[i], step
            elif l[i] < ep:
                ep, af = l[i], min(af + step, cap)
        out[i] = sar
    return pd.Series(out, df.index)


def ichimoku(df):
    mid = lambda n: (df.high.rolling(n).max() + df.low.rolling(n).min()) / 2
    conv, base = mid(9), mid(26)
    return conv, base, ((conv + base) / 2).shift(26), mid(52).shift(26)


def hist_vol(c, n=20, periods=252):
    return np.log(c).diff().rolling(n).std() * np.sqrt(periods)
