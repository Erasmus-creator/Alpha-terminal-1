# Design

## Feasibility

| Requirement | Verdict | What was done |
| --- | --- | --- |
| Zero cost, public address | Yes | Static site on GitHub Pages, refreshed by GitHub Actions |
| Daily charts, indicators, backtests, risk | Yes | Built |
| US company accounts | Yes | SEC filings: latest year for the S&P 500, ten years with `--edgar` |
| Real-time or intraday prices | No | Free feeds do not allow public display. No intraday signal is offered |
| Indian company accounts | Not found free with reuse rights | Indian stocks get swing signals only |
| 13F, Form 4, short interest | Possible from SEC and FINRA | Next phase. The pillar is shown as missing |
| News sentiment | Links and headlines only | Next phase. The pillar is shown as missing |
| Options chains | No free source with display rights | Left out |

## Architecture

```
open data on GitHub, SEC EDGAR
        │  cached HTTP, retry, backoff
engine/ (Python)  ── clean ── score ── validate ──►  JSON files
        │                                               │
        └── FastAPI (optional, local)          web/ (Next.js static export) ──► any static host
                                                        │
                                     interactive maths runs in the browser
```

Why static files instead of a live server: free Python hosts now sleep or charge, while static hosts stay on, need no keys and cannot run out of API quota however many people visit. Hugging Face, suggested in the original brief, no longer offers free Docker Spaces.

Choices that differ from the brief:

| Brief | Used | Reason |
| --- | --- | --- |
| PostgreSQL, DuckDB | JSON files | About 7 MB, read-only, rebuilt daily. A database would add a server |
| Tailwind, shadcn/ui, TanStack Table, ECharts | One stylesheet, small SVG charts, Lightweight Charts | Smaller download |
| Backtesting.py, QuantStats, Riskfolio-Lib | Own engine, about 100 lines | Has to run in the browser, and is tested against the Python version |
| XGBoost, LightGBM | scikit-learn gradient boosting | Same family of model. Simple models show no edge, so a heavier one is not justified |

## Data files

| File | Content |
| --- | --- |
| `meta.json` | Build time, sources with dates and licences, weights, thresholds |
| `universe.json` | One row per priced stock: returns, risk, pillar scores, signals |
| `stock/<id>.json` | `bars` {t,o,h,l,c,v}, `pillars` with every check, `signals`, `fund`, `eps` |
| `screener.json` | S&P 500 accounts and ratios |
| `market.json`, `macro.json`, `quant.json` | Overview, series and regime, research results |

Dates are `yyyymmdd` integers. Missing values are `null`, never zero.

## API

| Call | Purpose |
| --- | --- |
| `GET /api/health` | Build time and the date of each source |
| `GET /api/{meta,market,universe,screener,macro,quant}` | The files above |
| `GET /api/stock/{symbol}` | Full record. `M&M` is `M_M` |
| `GET /api/signal/{symbol}?horizon=balanced,swing or long` | Signal with its pillars |
| `POST /api/backtest` | `symbol, strategy, params, cost_bps, slip_bps, stop_atr` |
| `POST /api/dcf` | `revenue, growth, margin, tax, reinvest, wacc, tg, shares, net_debt` |

120 requests a minute per client. No key is held by the browser.

## Roadmap

1. **Holdings.** SEC 13F and Form 4 parsers, then switch on the institutional pillar.
2. **Wider US prices.** Needs a source whose terms allow display.
3. **Macro.** FRED series for credit spreads, payrolls and policy rates.
4. **News.** GDELT headlines as links, with event tags.
5. **Point-in-time accounts** from EDGAR filing dates, so the fundamental score can be tested.

## Tests

`pytest` covers indicators against a published example, no look-ahead, next-open fills, gapped stops, valuation identities, signal vetoes, data cleaning, the EDGAR parser, retry and caching, the API, and agreement between the browser and Python calculations.
