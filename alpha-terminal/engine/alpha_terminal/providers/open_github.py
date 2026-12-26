"""Open datasets published on GitHub. These need no key and no account."""
from __future__ import annotations
import io
from urllib.parse import quote
import pandas as pd
from .http import get

RAW = "https://raw.githubusercontent.com"
LFS = "https://media.githubusercontent.com/media/Pubmarks/datasets/main/data/stocks"


def csv(path: str, **kw) -> pd.DataFrame:
    return pd.read_csv(io.BytesIO(get(path if path.startswith("http") else f"{RAW}/{path}")), **kw)


def clean_bars(d: pd.DataFrame) -> pd.DataFrame:
    """Normalise to open/high/low/close/volume; drop duplicates, non-positive prices and impossible bars."""
    d = d.rename(columns=str.lower)
    d["date"] = pd.to_datetime(d["date"])
    d = d.drop_duplicates("date", keep="last").set_index("date").sort_index()
    d = d[["open", "high", "low", "close", "volume"]].apply(pd.to_numeric, errors="coerce")
    d = d[(d[["open", "high", "low", "close"]] > 0).all(axis=1)]
    d["high"] = d[["open", "high", "low", "close"]].max(axis=1)
    d["low"] = d[["open", "high", "low", "close"]].min(axis=1)
    return d


def us_bars(t):
    d = clean_bars(csv(f"{LFS}/{t}/ohlcv.csv"))
    return d[d.volume > 0]


def us_eps(t):
    d = csv(f"{LFS}/{t}/eps.csv", parse_dates=["date"]).set_index("date").sort_index()
    d = d.rename(columns={"ttm_net_eps": "ttm_eps", "pe_ratio": "pe"})[["ttm_eps", "pe"]].apply(pd.to_numeric, errors="coerce").dropna(subset=["ttm_eps"])
    return d[d.index.is_month_end]   # the feed appends today's price as a final row; keep quarter ends only


def in_bars(symbol):
    return clean_bars(csv(f"{RAW}/BennyThadikaran/eod2_data/main/daily/{quote(symbol.lower())}.csv"))


def datahub(repo, file):
    return csv(f"datasets/{repo}/main/data/{file}")
