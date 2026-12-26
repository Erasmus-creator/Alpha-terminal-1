# Alpha Terminal

A research terminal for US and Indian stocks. Every score shows the evidence behind it, what argues against it, which data is missing, and whether scores like it have worked in the past.

**Research and education only, not investment advice.** Data is end of day. Live US prices are optional, with your own free Finnhub key.

## What is in it

| Dashboard | What it does |
| --- | --- |
| Markets | Heatmaps, 16 indices and macro prices, breadth, movers, Indian sector rotation, watchlist |
| Live prices | Real-time US trades with your own free Finnhub key; TradingView links for Indian stocks |
| Stock research | Candles with 9 overlays and 12 lower indicators, market structure, accounts, risk simulation, explained signal, report |
| Signals | Ranked scores for three horizons with editable weights and CSV export |
| Screener | S&P 500 accounts plus 68 priced stocks, 10 presets, pass or fail reasons, saved screens |
| Valuation lab | DCF, reverse DCF, scenarios, sensitivity, residual income, historical P/E |
| Quant research | Score validation, walk-forward ML against a baseline, factor ranks, pairs, correlations |
| Macro | Growth and inflation regime, market conditions for both countries, 10 series |
| Backtest lab | 6 strategies with costs, stops, a held-out period and a nearby-settings check |
| Portfolio and risk | VaR, CVaR, risk contribution, stress tests, position sizing |
| Paper trading | Market, limit and stop orders on hidden real history |

## Run it locally

Needs Python 3.11 or newer and Node 22.

```bash
cd engine && pip install -e ".[api,test]"
python -m pytest
python -m alpha_terminal.pipeline --out ../web/public/data    # about 30 seconds, no keys
cd ../web && npm ci && npm run dev                            # http://localhost:3000
```

Or `docker compose up --build`, then open http://localhost:8000. API documentation is at `/docs`.

## Publish it for free

1. Create a **public** GitHub repository and push this folder to `main`.
2. In Settings → Pages, set Source to **GitHub Actions**.
3. The workflow tests, builds and publishes, then refreshes every weekday at 23:17 UTC. Your address is `https://<user>.github.io/<repo>/`.
4. Optional: add a repository secret `SEC_USER_AGENT` such as `Your Name you@example.com` to add up to ten years of statements from SEC EDGAR.

**Before step 1, read [the data licence notes](docs/DATA.md).** The two price sources state no licence, and you are responsible for displaying them publicly.

GitHub can delay scheduled runs, and it pauses schedules after 60 days without repository activity.

## Documents

- [Design: feasibility, architecture, schema, API, roadmap](docs/DESIGN.md)
- [Data sources and licences](docs/DATA.md)
- [Methods, validation results and limitations](docs/METHODS.md)

MIT licence for the code. It does not cover the data.
