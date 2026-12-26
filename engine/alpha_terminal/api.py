"""Optional API for local use or a small server:  uvicorn alpha_terminal.api:app

The public website does not need this: it reads the same JSON as static files.
"""
from __future__ import annotations
import json
import os
import re
import time
from collections import defaultdict, deque
from pathlib import Path
import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from . import __version__, backtest, valuation
from .pipeline import rnd

DATA = Path(os.environ.get("ALPHA_DATA", "../web/public/data"))
SITE = Path(os.environ.get("ALPHA_SITE", "../web/out"))
LIMIT = int(os.environ.get("ALPHA_RATE_LIMIT", "120"))   # requests per minute per client
app = FastAPI(title="Alpha Terminal API", version=__version__, description="Research and education only. Not investment advice.")
_hits: dict[str, deque] = defaultdict(deque)


@app.middleware("http")
async def rate_limit(req: Request, call_next):
    if req.url.path.startswith("/api/"):
        q, now = _hits[req.client.host if req.client else "?"], time.monotonic()
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= LIMIT:
            return JSONResponse({"detail": "Too many requests, try again in a minute"}, 429, headers={"Retry-After": "60"})
        q.append(now)
    return await call_next(req)


def load(name: str):
    f = DATA / f"{name}.json"
    if not f.is_file():
        raise HTTPException(404, "Not found. Run the pipeline first, or check the symbol.")
    return json.loads(f.read_text())


def stock(symbol: str):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,20}", symbol):
        raise HTTPException(404, "Unknown symbol")
    return load(f"stock/{symbol.upper()}")


@app.get("/api/health")
def health():
    m = load("meta")
    return dict(status="ok", version=__version__, built=m["built"], sources={s["id"]: s["latest"] for s in m["sources"]})


@app.get("/api/{table}")
def table(table: str):
    if table not in ("meta", "market", "universe", "screener", "macro", "quant"):
        raise HTTPException(404, "Unknown table")
    return load(table)


@app.get("/api/stock/{symbol}")
def get_stock(symbol: str):
    return stock(symbol)


@app.get("/api/signal/{symbol}")
def signal(symbol: str, horizon: str = "balanced"):
    s = stock(symbol)
    if horizon not in s["signals"]:
        raise HTTPException(422, "horizon must be balanced, swing or long")
    return dict(symbol=s["row"]["sym"], price=s["row"]["last"], price_date=s["row"]["date"], **s["signals"][horizon], pillars=s["pillars"])


class Backtest(BaseModel):
    symbol: str
    strategy: str = Field(pattern="^(sma|macd|momentum|rsi|breakout|buyhold)$")
    params: dict[str, int] = {}
    cost_bps: float = Field(5, ge=0, le=500)
    slip_bps: float = Field(5, ge=0, le=500)
    stop_atr: float = Field(0, ge=0, le=20)


DEFAULTS = dict(sma=dict(fast=50, slow=200), momentum=dict(lookback=252), rsi=dict(low=30, high=55), breakout=dict(entry=55, exit=20))


@app.post("/api/backtest")
def run_backtest(q: Backtest):
    b = stock(q.symbol)["bars"]
    df = pd.DataFrame(dict(open=b["o"], high=b["h"], low=b["l"], close=b["c"], volume=b["v"]), index=pd.to_datetime(b["t"], format="%Y%m%d"))
    p = {**DEFAULTS.get(q.strategy, {}), **q.params}
    if any(not 1 <= v <= 600 for v in p.values()):
        raise HTTPException(422, "Parameters must be between 1 and 600")
    r = backtest.run(df, q.strategy, p, q.cost_bps, q.slip_bps, q.stop_atr, start=min(260, len(df) // 2))
    return rnd(dict(stats=r["stats"], trades=r["trade_stats"], equity=list(r["equity"]), benchmark=list(r["bench"])))


class Dcf(BaseModel):
    revenue: float = Field(gt=0)
    growth: float
    margin: float
    tax: float = .21
    reinvest: float = .3
    wacc: float = .09
    tg: float = .025
    shares: float = Field(gt=0)
    net_debt: float = 0


@app.post("/api/dcf")
def run_dcf(q: Dcf):
    try:
        return valuation.dcf(**q.model_dump())
    except ValueError as e:
        raise HTTPException(422, str(e))


if SITE.is_dir():
    app.mount("/", StaticFiles(directory=SITE, html=True))
