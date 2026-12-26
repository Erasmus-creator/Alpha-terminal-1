import json
import urllib.error
import numpy as np
import pandas as pd
import pytest
from alpha_terminal import backtest as B, config as C, indicators as ta, quant as Q, scoring as S, stats, valuation as V
from alpha_terminal.pipeline import corporate_action_gap
from alpha_terminal.providers import http, sec_edgar
from alpha_terminal.providers.open_github import clean_bars
from .conftest import make_bars


# ---------- indicators against independently known values ----------
def test_rsi_published_example():
    # The worked example widely reproduced from Wilder's method: first 14-period RSI is about 70.5
    p = [44.3389, 44.0902, 44.1497, 43.6124, 44.3278, 44.8264, 45.0955, 45.4245, 45.8433, 46.0826, 45.8931, 46.0328, 45.6140, 46.2820, 46.2820, 46.0028]
    r = ta.rsi(pd.Series(p))
    assert r.iloc[14] == pytest.approx(70.53, abs=.05) and r.iloc[15] == pytest.approx(66.32, abs=.05)


def test_indicator_edge_cases():
    up = pd.Series(np.arange(1., 40)); assert ta.rsi(up).iloc[-1] == 100
    flat = pd.Series(np.ones(40)); assert ta.rsi(flat).iloc[-1] == 50
    assert ta.wma(pd.Series([1., 2, 3]), 3).iloc[-1] == pytest.approx(14 / 6)
    assert ta.ema(pd.Series([1., 2, 3, 4]), 3).tolist()[2:] == [2, 3]


def test_no_indicator_looks_ahead(bars):
    """Changing the future must not change the past."""
    cut = 500
    a, b = bars.copy(), bars.copy()
    b.iloc[cut:] *= 3
    for f in (lambda d: S.technical_frame(d)[1], lambda d: S.risk_frame(d)[1], S.quant_raw, lambda d: ta.supertrend(d)[0].to_frame(), lambda d: ta.psar(d).to_frame()):
        pd.testing.assert_frame_equal(f(a).iloc[:cut], f(b).iloc[:cut])
    for s, p in [("sma", dict(fast=20, slow=50)), ("breakout", dict(entry=20, exit=10)), ("rsi", dict(low=30, high=55))]:
        np.testing.assert_array_equal(B.signals(a, s, p)[:cut], B.signals(b, s, p)[:cut])


# ---------- backtest ----------
def frame(o, l=None, c=None):
    c = c or o
    return pd.DataFrame(dict(open=map(float, o), high=[max(x, y) + 1. for x, y in zip(o, c)], low=[float(x) for x in (l or [min(x, y) - 1 for x, y in zip(o, c)])], close=map(float, c), volume=1e6), index=pd.bdate_range("2024-01-01", periods=len(o)))


def test_fills_next_open_and_charges_costs():
    d = frame([10, 11, 12, 13], c=[10, 12, 12, 14])
    r = B.run(d, "buyhold", {}, cost_bps=100, slip_bps=0)
    assert r["equity"][0] == 1                                   # nothing is held on the decision day
    assert r["equity"][1] == pytest.approx(12 / (11 * 1.01))     # filled at the next open, plus cost
    assert r["trades"][0]["why"] == "open" and r["trade_stats"]["n"] == 0


def test_stop_gap_fills_at_open():
    n = 40
    o = [100.] * n; l = [99.] * n; c = [100.] * n
    o[30], l[30], c[30] = 80, 78, 79                             # gaps far below any stop
    # the ATR stop is only armed once ATR exists, so start late
    r = B.run(frame(o, l, c), "buyhold", {}, 0, 0, stop_atr=2, start=20)
    t = r["trades"][0]
    assert t["why"] == "stop" and t["exit"] == 80 and len(r["trades"]) == 1


def test_performance_maths():
    r = np.array([.1, -.1, .05])
    p = stats.performance(r)
    assert p["total"] == pytest.approx(1.1 * .9 * 1.05 - 1) and p["maxdd"] == pytest.approx(-.1)
    assert stats.performance(r, r)["beta"] == pytest.approx(1) and stats.performance(r, r)["alpha"] == pytest.approx(0)
    v, cv = stats.var_cvar(np.arange(-50, 51) / 1000)
    assert v == pytest.approx(.045) and cv == pytest.approx(.0475)


# ---------- valuation ----------
def test_dcf_matches_growing_perpetuity():
    kw = dict(revenue=100, growth=.03, margin=.2, tax=0, reinvest=0, wacc=.08, tg=.03, shares=1)
    assert V.dcf(**kw)["per_share"] == pytest.approx(100 * 1.03 * .2 / .05)
    with pytest.raises(ValueError):
        V.dcf(**{**kw, "wacc": .02})
    assert V.residual_income(100, .1, .1, 0, .5, 10) == pytest.approx(10)      # earning exactly the cost of equity is worth book
    assert V.ddm(2, .04, .09) == pytest.approx(41.6)
    assert V.reverse_dcf(1e9, **{k: v for k, v in kw.items() if k != "growth"}) is None


# ---------- scoring ----------
def pil(v, **kw):
    base = {k: dict(score=v, checks=[dict(value=20.)] * 3) for k in C.PILLARS}
    base.update(kw)
    return base


def test_spec_worked_example_and_thresholds():
    ex = dict(fundamental=85, technical=80, valuation=65, quant=82, institutional=75, macro=70, news=80, risk=85)
    s, comp = S.composite({k: dict(score=v) for k, v in ex.items()}, "balanced")
    # The project brief quotes 77.8 for these inputs
    assert s == pytest.approx(77.80, abs=.005) and comp == 1
    assert [S.label_for(x) for x in (85, 84.9, 70, 45, 30, 29.9)] == ["STRONG BUY", "BUY", "BUY", "HOLD", "SELL", "STRONG SELL"]
    assert all(sum(w.values()) == 100 for w in C.WEIGHTS.values())


def test_missing_stale_and_vetoed_data_never_gives_conviction():
    d = make_bars(400, drift=.002)
    now = d.index[-1]
    assert S.make_signal("long", pil(95), d, now)["label"] == "STRONG BUY"
    gone = dict(institutional=None, news=None, fundamental=None)
    assert S.make_signal("long", pil(95, **gone), d, now)["label"] == "INSUFFICIENT DATA"
    assert S.make_signal("long", pil(95, valuation=None), d, now)["label"] == "BUY"               # 75% complete: capped
    assert S.make_signal("long", pil(95), d, now + pd.Timedelta(days=30))["label"] == "INSUFFICIENT DATA"
    assert S.make_signal("long", pil(95), d.iloc[-100:], now)["label"] == "INSUFFICIENT DATA"
    assert S.make_signal("long", pil(95), d, now, eps_now=-1)["label"] == "HOLD"
    assert S.make_signal("swing", pil(95), d, now, corp_action="demerger")["label"] == "AVOID"
    assert S.make_signal("long", pil(95, risk=dict(score=95, checks=[dict(value=90.), dict(value=-60.), dict(value=50.)])), d, now)["label"] == "HOLD"


def test_misleading_ratios_are_blank():
    f = pd.DataFrame(dict(revenue=[100, 100], op_income=[10, 10], net_income=[-5, 10], assets=[200, 200], equity=[-20, 50], ocf=[5, 12], sector=["Energy", "Financials"]))
    m = S.fundamental_metrics(f)
    assert np.isnan(m.roe[0]) and np.isnan(m.cash_conv[0])           # negative equity, loss-making
    assert np.isnan(m.op_margin[1]) and m.roe[1] == 20               # operating margin is meaningless for banks


def test_quant_rank_direction():
    t = pd.DataFrame(dict(mom=[1, 2, 3], rs6=[1, 2, 3], lowvol=[10, 20, 30], quality=[0, 1, 2]))
    q = S.quant_scores(t)
    assert q.mom.is_monotonic_increasing and q.lowvol.is_monotonic_decreasing


def test_study_finds_nothing_in_noise():
    r = Q.study(Q.score_history({str(i): make_bars(1200, seed=i, drift=0) for i in range(12)}, start="2022-06-01"))
    assert abs(r["ic"]) < .1 and abs(r["ic_t"]) < 3


# ---------- data hygiene ----------
def test_clean_bars_and_demerger_guard():
    raw = pd.DataFrame(dict(Date=["2024-01-02", "2024-01-01", "2024-01-02", "2024-01-03"], Open=[10, 9, 10, 0], High=[10, 9.5, 9, 1], Low=[9, 9, 9, 1], Close=[10, 9, 11, 1], Volume=[1, 1, 1, 1]))
    d = clean_bars(raw)
    assert list(d.close) == [9, 11] and d.high.iloc[1] == 11 and d.index.is_monotonic_increasing
    b = make_bars(300)
    assert corporate_action_gap(b) is None
    b.iloc[200:, :4] *= .6
    assert "Unadjusted corporate action" in corporate_action_gap(b)


def test_edgar_parser():
    u = lambda s, e, v, filed, form="10-K": dict(start=s, end=e, val=v, filed=filed, form=form)
    facts = dict(facts={"us-gaap": {
        "Revenues": dict(units=dict(USD=[u("2022-01-01", "2022-12-31", 90, "2023-02-01"), u("2022-10-01", "2022-12-31", 25, "2023-02-01"), u("2022-01-01", "2022-12-31", 95, "2024-02-01")])),
        "RevenueFromContractWithCustomerExcludingAssessedTax": dict(units=dict(USD=[u("2023-01-01", "2023-12-31", 120, "2024-02-01"), u("2023-01-01", "2023-12-31", 1, "2023-11-01", "10-Q")])),
        "Assets": dict(units=dict(USD=[dict(end="2023-12-31", val=500, filed="2024-02-01", form="10-K")]))}})
    d = sec_edgar.parse(facts)
    assert list(d.revenue) == [95, 120] and d.assets.iloc[1] == 500 and np.isnan(d.assets.iloc[0])


def test_http_retries_then_caches(tmp_path, monkeypatch):
    monkeypatch.setattr(http, "CACHE", tmp_path)
    calls = []

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b"ok"

    def opener(req, timeout):
        calls.append(1)
        if len(calls) < 3:
            raise urllib.error.HTTPError(req.full_url, 429, "slow down", {}, None)
        return R()
    kw = dict(opener=opener, sleep=lambda s: None)
    assert http.get("https://x.test/a", **kw) == b"ok" and len(calls) == 3
    assert http.get("https://x.test/a", **kw) == b"ok" and len(calls) == 3

    def gone(req, timeout): raise urllib.error.HTTPError(req.full_url, 404, "no", {}, None)
    with pytest.raises(urllib.error.HTTPError):
        http.get("https://x.test/b", opener=gone, sleep=lambda s: None)
