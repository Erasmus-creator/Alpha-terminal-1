import numpy as np
import pandas as pd
import pytest


def make_bars(n=700, seed=1, drift=0.0004, vol=0.018):
    g = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(g.normal(drift, vol, n)))
    o = c * np.exp(g.normal(0, vol / 3, n))
    h, l = np.maximum(o, c) * (1 + abs(g.normal(0, vol / 3, n))), np.minimum(o, c) * (1 - abs(g.normal(0, vol / 3, n)))
    return pd.DataFrame(dict(open=o, high=h, low=l, close=c, volume=g.integers(1e6, 5e6, n).astype(float)), index=pd.bdate_range("2021-01-01", periods=n))


@pytest.fixture
def bars():
    return make_bars()
