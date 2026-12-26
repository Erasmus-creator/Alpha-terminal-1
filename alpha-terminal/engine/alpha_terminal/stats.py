"""Performance and risk statistics on daily simple returns."""
from __future__ import annotations
import numpy as np
import pandas as pd

P = 252


def drawdown(eq):
    eq = np.asarray(eq, float)
    return eq / np.maximum.accumulate(eq) - 1


def performance(ret, bench=None, periods=P) -> dict:
    r = np.asarray(ret, float)
    if len(r) < 2:
        return {}
    eq = np.cumprod(1 + r)
    dd = float(drawdown(np.r_[1, eq]).min())
    cagr = eq[-1] ** (periods / len(r)) - 1 if eq[-1] > 0 else -1.0
    sd = r.std(ddof=1)
    down = np.sqrt(np.mean(np.minimum(r, 0) ** 2))
    out = dict(total=eq[-1] - 1, cagr=cagr, vol=sd * periods ** .5,
               sharpe=r.mean() / sd * periods ** .5 if sd > 0 else None,
               sortino=r.mean() / down * periods ** .5 if down > 0 else None,
               maxdd=dd, calmar=cagr / -dd if dd < 0 else None)
    if bench is not None:
        b = np.asarray(bench, float)
        v = b.var(ddof=1)
        beta = np.cov(r, b, ddof=1)[0, 1] / v if v > 0 else None
        out["beta"] = beta
        out["alpha"] = (r.mean() - beta * b.mean()) * periods if beta is not None else None
    return {k: None if x is None else float(x) for k, x in out.items()}


def var_cvar(ret, level=0.95) -> tuple[float, float]:
    """Historical one-day VaR and CVaR as positive losses (linear interpolation between order statistics)."""
    r = np.asarray(ret, float)
    q = np.quantile(r, 1 - level)
    return float(-q), float(-r[r <= q].mean())


def beta_to(r: pd.Series, b: pd.Series) -> float:
    j = pd.concat([r, b], axis=1, join="inner").dropna()
    return float(np.cov(j.iloc[:, 0], j.iloc[:, 1])[0, 1] / j.iloc[:, 1].var())
