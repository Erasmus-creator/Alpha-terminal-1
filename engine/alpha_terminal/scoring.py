"""Transparent 0-100 scoring. Every pillar is an average of named checks so each point can be explained."""
from __future__ import annotations
import numpy as np
import pandas as pd
from . import indicators as ta
from .config import (HOLDING, MIN_BARS, MIN_COMPLETENESS, PILLARS, STALE_DAYS, STRONG_COMPLETENESS, THRESHOLDS, WEIGHTS)

clip = lambda x: np.clip(x, 0, 100)


def num(x):
    return None if x is None or not np.isfinite(x) else float(x)


def interp(x, xs, ys):
    return np.where(np.isnan(x), np.nan, np.interp(x, xs, ys))


# ---------- price-only pillars, vectorised so the same code scores history and today ----------
TECH_LABELS = {
    "trend200": "Price vs 200-day average", "cross": "50-day vs 200-day average", "trend50": "Price vs 50-day average",
    "macd": "MACD histogram (in ATRs)", "rsi": "RSI (14)", "adx": "Directional trend (ADX)",
    "range52": "Position in 52-week range", "upvol": "Up-day share of 20-day volume",
}


def technical_frame(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(raw values, 0-100 scores) for every bar; each row uses only data up to that bar."""
    c = df.close
    s50, s200, a = ta.sma(c, 50), ta.sma(c, 200), ta.atr(df)
    adx, pdi, ndi = ta.adx(df)
    lo, hi = df.low.rolling(252).min(), df.high.rolling(252).max()
    up = df.volume.where(c.diff() > 0, 0.0).rolling(20).sum() / df.volume.rolling(20).sum()
    raw = pd.DataFrame({
        "trend200": 100 * (c / s200 - 1), "cross": 100 * (s50 / s200 - 1), "trend50": 100 * (c / s50 - 1),
        "macd": ta.macd(c)[2] / a, "rsi": ta.rsi(c), "adx": np.sign(pdi - ndi) * adx,
        "range52": 100 * (c - lo) / (hi - lo), "upvol": 100 * up})
    sc = pd.DataFrame({
        "trend200": clip(50 + 2.5 * raw.trend200), "cross": clip(50 + 4 * raw.cross), "trend50": clip(50 + 4 * raw.trend50),
        "macd": clip(50 + 100 * raw["macd"]),
        # strength is rewarded, exhaustion above 75 is not; deeply oversold is less negative than a steady decline
        "rsi": interp(raw.rsi, [0, 25, 35, 50, 62, 70, 80, 100], [40, 35, 20, 50, 85, 80, 45, 20]),
        "adx": clip(50 + raw.adx), "range52": clip(raw.range52), "upvol": clip(50 + 2.5 * (raw.upvol - 50))}, index=df.index)
    return raw, sc


QUANT_LABELS = {"mom": "12-month momentum, skipping the last month", "rs6": "6-month return",
                "lowvol": "1-year volatility (lower ranks higher)", "quality": "Trend smoothness (6-month R², signed)"}


def quant_raw(df: pd.DataFrame) -> pd.DataFrame:
    c, lg = df.close, np.log(df.close)
    n = 126
    t = pd.Series(np.arange(len(c), dtype=float), c.index)
    r = lg.rolling(n).corr(t)
    return pd.DataFrame({"mom": 100 * (c.shift(21) / c.shift(252) - 1), "rs6": 100 * (c / c.shift(126) - 1),
                         "lowvol": 100 * lg.diff().rolling(252).std() * 252 ** .5, "quality": 100 * np.sign(r) * r ** 2})


def quant_scores(table: pd.DataFrame) -> pd.DataFrame:
    """Percentile rank within one market; rows are stocks, columns the raw factors."""
    pct = lambda s: 100 * (s.rank() - 0.5) / s.notna().sum()
    return pd.DataFrame({k: pct(-table[k] if k == "lowvol" else table[k]) for k in QUANT_LABELS})


RISK_LABELS = {"vol": "Annualised volatility (60 days)", "dd": "Worst drawdown, past year", "adv": "Median daily value traded"}


def risk_frame(df: pd.DataFrame, usd: float = 1.0) -> tuple[pd.DataFrame, pd.DataFrame]:
    c = df.close
    vol = 100 * ta.hist_vol(c, 60)
    dd = 100 * (c / c.rolling(252, min_periods=60).max() - 1).rolling(252, min_periods=60).min()
    adv = (c * df.volume).rolling(20).median() * usd / 1e6
    raw = pd.DataFrame({"vol": vol, "dd": dd, "adv": adv})
    sc = pd.DataFrame({"vol": interp(vol, [12, 25, 40, 60, 90], [95, 75, 45, 15, 0]),
                       "dd": interp(-dd, [8, 20, 35, 60], [95, 70, 35, 5]),
                       "adv": interp(np.log10(adv.clip(lower=1e-6)), [-1, 0, 1, 2, 3], [0, 20, 60, 90, 100])}, index=df.index)
    return raw, sc


def check(name, value, unit, score, note=""):
    return dict(name=name, value=num(value), unit=unit, score=num(score), note=note)


def pillar(checks, need=1):
    ok = [c["score"] for c in checks if c["score"] is not None]
    return dict(score=float(np.mean(ok)) if len(ok) >= need else None, checks=checks)


UNITS = {"trend200": "%", "cross": "%", "trend50": "%", "macd": "x", "rsi": "", "adx": "", "range52": "%", "upvol": "%",
         "mom": "%", "rs6": "%", "lowvol": "%", "quality": "", "vol": "%", "dd": "%", "adv": "$m"}


def pillar_from_rows(labels, raw, sc):
    return pillar([check(labels[k], raw[k], UNITS[k], sc[k]) for k in labels], need=len(labels) // 2 + 1)


# ---------- fundamentals: ranked against the same GICS sector in the S&P 500 ----------
FUND = {"net_margin": ("Net margin", "%"), "op_margin": ("Operating margin", "%"), "roe": ("Return on equity", "%"),
        "roa": ("Return on assets", "%"), "cash_conv": ("Operating cash flow / net income", "x"),
        "equity_ratio": ("Equity / assets", "%")}


def fundamental_metrics(f: pd.DataFrame) -> pd.DataFrame:
    """f has revenue, op_income, net_income, assets, equity, ocf. Ratios that would mislead are left blank."""
    o = pd.DataFrame(index=f.index)
    rev, eq = f.revenue.where(f.revenue > 0), f.equity.where(f.equity > 0)
    o["net_margin"] = 100 * f.net_income / rev
    o["op_margin"] = 100 * f.op_income / rev
    o["roe"] = 100 * f.net_income / eq
    o["roa"] = 100 * f.net_income / f.assets
    o["cash_conv"] = f.ocf / f.net_income.where(f.net_income > 0)
    o["equity_ratio"] = 100 * f.equity / f.assets
    fin = f.sector == "Financials"
    o.loc[fin, ["op_margin", "cash_conv"]] = np.nan   # not meaningful for banks and insurers
    return o


def sector_percentiles(m: pd.DataFrame, sector: pd.Series) -> pd.DataFrame:
    g = m.groupby(sector)
    return 100 * (g.rank() - 0.5) / g.transform("count")


def eps_checks(eps: pd.DataFrame | None):
    """eps: date index, columns ttm_eps and pe, quarterly."""
    if eps is None or len(eps) < 13:
        return []
    e = eps.ttm_eps
    out = []
    now, then = e.iloc[-1], e.iloc[-21] if len(e) >= 21 else e.iloc[0]
    yrs = (e.index[-1] - (e.index[-21] if len(e) >= 21 else e.index[0])).days / 365.25
    if now > 0 and then > 0:
        g = 100 * ((now / then) ** (1 / yrs) - 1)
        out.append(check(f"Earnings growth per year, {yrs:.0f} years", g, "%", clip(np.interp(g, [-15, 0, 10, 25, 50], [0, 30, 60, 85, 100]))))
    yoy = 100 * (now / e.iloc[-5] - 1) if e.iloc[-5] > 0 else np.nan
    out.append(check("Earnings growth, past year", yoy, "%", None if np.isnan(yoy) else clip(np.interp(yoy, [-40, 0, 15, 50], [0, 40, 70, 100]))))
    ch = e.iloc[-21:].diff().dropna()
    up = 100 * (ch > 0).mean()
    out.append(check("Quarters with rising 12-month earnings", up, "%", clip(np.interp(up, [30, 50, 75, 95], [0, 40, 80, 100]))))
    return out


def fundamental_pillar(metrics: pd.Series | None, pct: pd.Series | None, eps):
    checks = []
    if metrics is not None:
        checks = [check(l, metrics[k], u, pct[k], "Percentile within sector") for k, (l, u) in FUND.items()]
    checks += eps_checks(eps)
    return pillar(checks, need=4)


def valuation_pillar(eps, price, ocf_ps, y10):
    checks = []
    stats = None
    if eps is not None and len(eps) >= 13:
        e = eps.ttm_eps.iloc[-1]
        pe = price / e if e > 0 else np.nan
        h = eps.pe[(eps.pe > 0) & (eps.pe < 200)].iloc[-41:-1]
        if len(h) >= 12 and pe > 0:
            rank = 100 * (h < pe).mean()
            stats = dict(pe=float(pe), p25=float(h.quantile(.25)), p50=float(h.median()), p75=float(h.quantile(.75)), n=len(h), eps=float(e))
            checks.append(check("P/E percentile in its own history", rank, "%", 100 - rank, f"{len(h)} quarters"))
        ey = 100 * e / price
        checks.append(check(f"Earnings yield minus 10-year Treasury ({y10:.2f}%)", ey - y10, "pp", clip(np.interp(ey - y10, [-5, -2, 0, 3, 6], [0, 30, 55, 85, 100]))))
        if len(eps) >= 21 and eps.ttm_eps.iloc[-21] > 0 and e > 0:
            g = 100 * ((e / eps.ttm_eps.iloc[-21]) ** .2 - 1)
            if g > 1:
                checks.append(check("P/E divided by 5-year growth", pe / g, "x", clip(np.interp(pe / g, [.5, 1, 2, 4], [100, 80, 45, 5]))))
    if ocf_ps:
        oy = 100 * ocf_ps / price
        checks.append(check("Operating cash flow yield", oy, "%", clip(np.interp(oy, [0, 2, 4, 7, 11], [0, 25, 50, 80, 100]))))
    return pillar(checks, need=2), stats


# ---------- signal ----------
def label_for(score):
    return next(l for t, l in THRESHOLDS if score >= t)


def composite(pillars: dict, horizon: str):
    w = WEIGHTS[horizon]
    have = {k: v for k, v in w.items() if v and pillars.get(k) and pillars[k]["score"] is not None}
    tot = sum(have.values())
    score = sum(pillars[k]["score"] * v for k, v in have.items()) / tot if tot else None
    return score, tot / sum(w.values())


def trade_plan(df: pd.DataFrame, horizon: str, pe_stats=None) -> dict:
    c, a = float(df.close.iloc[-1]), float(ta.atr(df).iloc[-1])
    hi55, lo55 = float(df.high.iloc[-55:].max()), float(df.low.iloc[-55:].min())
    lo20 = float(df.low.iloc[-20:].min())
    s200 = float(ta.sma(df.close, 200).iloc[-1])
    if horizon == "long":
        stop = 0.97 * s200 if c > s200 * 1.03 else float(df.low.iloc[-252:].min()) * 0.98
        hi52 = float(df.high.iloc[-252:].max())
        if pe_stats:
            tgt, basis = pe_stats["p50"] * pe_stats["eps"], "Median historical P/E applied to current 12-month earnings"
        else:
            tgt, basis = hi52, "52-week high"
        inval = "Weekly close below the stop scenario, or two consecutive quarters of falling 12-month earnings"
    else:
        stop = max(min(c - 2 * a, lo20 - .25 * a), c - 3 * a)
        if hi55 > c + 1.5 * a:
            tgt, basis = hi55, "55-day high (nearest major resistance)"
        else:
            tgt, basis = c + 0.5 * (hi55 - lo55), "Half of the 55-day range projected from the current price"
        inval = "Daily close below the stop, or the 50-day average turning down through the 200-day average"
    risk = c - stop
    return dict(price=c, entry=[c - .5 * a, c + .25 * a], stop=stop, target=tgt, basis=basis, atr=a,
                rr=(tgt - c) / risk if risk > 0 else None, support=lo55, resistance=hi55, invalidation=inval)


def make_signal(horizon, pillars, df, as_of, *, pe_stats=None, eps_now=None, corp_action=None) -> dict:
    score, comp = composite(pillars, horizon)
    missing = [PILLARS[k] for k, v in WEIGHTS[horizon].items() if v and (not pillars.get(k) or pillars[k]["score"] is None)]
    out = dict(horizon=horizon, holding=HOLDING[horizon], score=num(score), completeness=comp, missing=missing, vetoes=[], plan=None)
    age = (pd.Timestamp(as_of) - df.index[-1]).days
    if score is None or comp < MIN_COMPLETENESS - 1e-9 or len(df) < MIN_BARS or age > STALE_DAYS:
        why = (f"The last price is {age} days old." if age > STALE_DAYS else f"Only {len(df)} daily bars." if len(df) < MIN_BARS
               else f"Only {comp:.0%} of the model's weight has data; {MIN_COMPLETENESS:.0%} is required.")
        return out | dict(label="INSUFFICIENT DATA", raw=None, reason=why)
    raw = lab = label_for(score)
    plan = trade_plan(df, horizon, pe_stats)
    vol = pillars["risk"]["checks"][0]["value"]
    adv = pillars["risk"]["checks"][2]["value"]
    dist = pillars["technical"]["checks"][0]["value"]
    veto, severe = [], False
    if corp_action:
        veto.append(corp_action); severe = True
    if adv is not None and adv < 1:
        veto.append("Less than $1m trades on a typical day"); severe = True
    if "BUY" in raw:
        if vol and vol > 70:
            veto.append(f"Volatility of {vol:.0f}% a year is above the 70% limit")
        if horizon != "long" and dist is not None and dist < 0:
            veto.append("Price is below its 200-day average")
        if horizon != "long" and plan["rr"] is not None and plan["rr"] < 1.5:
            veto.append(f"Reward-to-risk of {plan['rr']:.1f} is below the 1.5 minimum")
        if horizon == "long" and eps_now is not None and eps_now <= 0:
            veto.append("The company is loss-making over the past 12 months")
    if severe:
        lab = "AVOID"
    elif veto:
        lab = "HOLD"
    elif lab.startswith("STRONG") and comp < STRONG_COMPLETENESS - 1e-9:
        lab = lab[7:]
        out["note"] = "Conviction capped because some pillars have no data"
    return out | dict(label=lab, raw=raw, vetoes=veto, plan=plan, reason=None)
