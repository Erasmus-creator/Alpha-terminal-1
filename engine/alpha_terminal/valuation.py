"""Valuation models. Every assumption is an argument; nothing is inferred silently."""
from __future__ import annotations


def dcf(revenue, growth, margin, tax, reinvest, wacc, tg, shares, net_debt=0.0, years=10, fade=True) -> dict:
    """Two-stage unlevered DCF. Growth fades linearly to the terminal rate over the second half.

    reinvest is the share of after-tax operating profit put back into the business.
    """
    if wacc <= tg:
        raise ValueError("discount rate must exceed terminal growth")
    pv, rev, rows = 0.0, revenue, []
    half = years // 2
    for y in range(1, years + 1):
        g = growth if not fade or y <= half else growth + (tg - growth) * (y - half) / (years - half)
        rev *= 1 + g
        fcf = rev * margin * (1 - tax) * (1 - reinvest)
        pv += fcf / (1 + wacc) ** y
        rows.append((y, g, rev, fcf))
    tv = rows[-1][3] * (1 + tg) / (wacc - tg)
    pv_tv = tv / (1 + wacc) ** years
    ev = pv + pv_tv
    return dict(ev=ev, equity=ev - net_debt, per_share=(ev - net_debt) / shares, tv_share=pv_tv / ev, rows=rows)


def reverse_dcf(price, **kw) -> float | None:
    """Revenue growth that makes the DCF equal the market price; None when it lies outside -30%..+80%."""
    lo, hi = -0.30, 0.80
    f = lambda g: dcf(growth=g, **kw)["per_share"] - price
    if f(lo) > 0 or f(hi) < 0:
        return None
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
    return (lo + hi) / 2


def residual_income(book, roe, ke, g, payout, shares, years=10) -> float:
    """Book value plus discounted residual income; ROE fades to the cost of equity by the final year."""
    pv, b = 0.0, book
    for y in range(1, years + 1):
        r = roe + (ke - roe) * (y - 1) / (years - 1)
        pv += b * (r - ke) / (1 + ke) ** y
        b += b * r * (1 - payout)
    return (book + pv) / shares


def ddm(dividend, g, ke) -> float:
    if ke <= g:
        raise ValueError("cost of equity must exceed dividend growth")
    return dividend * (1 + g) / (ke - g)
