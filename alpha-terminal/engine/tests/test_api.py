import json
import pytest
from .conftest import make_bars

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient
from alpha_terminal import api


@pytest.fixture
def client(tmp_path, monkeypatch):
    d = make_bars(600)
    (tmp_path / "stock").mkdir()
    s = dict(row=dict(sym="TEST", last=1, date="2024-01-01"), signals=dict(balanced=dict(label="HOLD", score=50)), pillars={},
             bars=dict(t=[int(x.strftime("%Y%m%d")) for x in d.index], o=list(d.open), h=list(d.high), l=list(d.low), c=list(d.close), v=list(d.volume)))
    (tmp_path / "stock/TEST.json").write_text(json.dumps(s))
    (tmp_path / "meta.json").write_text(json.dumps(dict(built="now", sources=[])))
    monkeypatch.setattr(api, "DATA", tmp_path)
    api._hits.clear()
    return TestClient(api.app)


def test_endpoints(client):
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.get("/api/signal/test").json()["label"] == "HOLD"
    assert client.get("/api/signal/test?horizon=x").status_code == 422
    assert client.get("/api/stock/..%2Fmeta").status_code == 404
    assert client.get("/api/stock/NOPE").status_code == 404
    r = client.post("/api/backtest", json=dict(symbol="TEST", strategy="sma"))
    assert r.status_code == 200 and len(r.json()["equity"]) == 340
    assert client.post("/api/backtest", json=dict(symbol="TEST", strategy="magic")).status_code == 422
    assert client.post("/api/dcf", json=dict(revenue=1, growth=.1, margin=.2, wacc=.02, tg=.03, shares=1)).status_code == 422


def test_rate_limit(client, monkeypatch):
    monkeypatch.setattr(api, "LIMIT", 3)
    assert [client.get("/api/health").status_code for _ in range(4)] == [200, 200, 200, 429]
