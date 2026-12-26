"""The browser and the Python engine must agree."""
import json
import shutil
import subprocess
from pathlib import Path
import numpy as np
import pytest
from alpha_terminal import backtest as B, indicators as ta, valuation as V
from alpha_terminal.stats import var_cvar

WEB = Path(__file__).parents[2] / "web"
CASES = [dict(s="sma", p=dict(fast=20, slow=60), stop=0, start=0), dict(s="sma", p=dict(fast=20, slow=60), stop=2, start=260), dict(s="rsi", p=dict(low=35, high=60), stop=1.5, start=0),
         dict(s="breakout", p=dict(entry=55, exit=20), stop=3, start=0), dict(s="macd", p={}, stop=0, start=100), dict(s="momentum", p=dict(lookback=126), stop=0, start=0), dict(s="buyhold", p={}, stop=0, start=0)]


@pytest.mark.skipif(not shutil.which("node"), reason="node is needed for the parity check")
def test_typescript_matches_python(bars):
    b = {k[0]: list(bars[k]) for k in ("open", "high", "low", "close", "volume")} | {"t": list(range(len(bars)))}
    r = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "test/parity.ts"], input=json.dumps(dict(bars=b, bt=CASES)), capture_output=True, text=True, cwd=WEB, check=True)
    js, c = json.loads(r.stdout), bars.close
    line, sig, _ = ta.macd(c)
    ad, pdi, _ = ta.adx(bars)
    bb, k, d, st, ich = ta.bollinger(c), ta.keltner(bars), ta.donchian(bars), ta.supertrend(bars), ta.ichimoku(bars)
    py = dict(sma=ta.sma(c, 20), ema=ta.ema(c, 20), wma=ta.wma(c, 20), rsi=ta.rsi(c), macd=line, macds=sig, atr=ta.atr(bars), adx=ad, pdi=pdi, bblo=bb[0], bbhi=bb[2], klo=k[0], dlo=d[0], dhi=d[1],
              stoch=ta.stoch_rsi(c), roc=ta.roc(c), cci=ta.cci(bars), wr=ta.williams_r(bars), obv=ta.obv(bars), ad=ta.acc_dist(bars), mfi=ta.mfi(bars), st=st[0], stdir=st[1], psar=ta.psar(bars), icha=ich[2], ichb=ich[3], hv=ta.hist_vol(c))
    assert set(py) == set(js["ind"])
    for name, s in py.items():
        np.testing.assert_allclose(np.array(js["ind"][name], float), s.to_numpy(float), rtol=1e-7, atol=1e-7, err_msg=name)
    for case, got in zip(CASES, js["bt"]):
        x = B.run(bars, case["s"], case["p"], 5, 5, case["stop"], case["start"])
        np.testing.assert_allclose(got["eq"], x["equity"], rtol=1e-9)
        assert got["trades"] == len(x["trades"]) and got["ts"]["n"] == x["trade_stats"]["n"]
        for key, v in x["stats"].items():
            assert got["stats"][key] == pytest.approx(v, rel=1e-7, abs=1e-9), (case, key)
    kw = dict(revenue=1000, margin=.3, tax=.21, reinvest=.3, wacc=.1, tg=.03, shares=100, net_debt=50)
    assert js["dcf"] == pytest.approx(V.dcf(growth=.12, **kw)["per_share"]) and js["rev"] == pytest.approx(.12, abs=1e-6)
    assert js["ri"] == pytest.approx(V.residual_income(500, .18, .1, 0, .4, 50))
    assert (js["vc"]["var"], js["vc"]["cvar"]) == pytest.approx(var_cvar(c.pct_change().dropna()))
