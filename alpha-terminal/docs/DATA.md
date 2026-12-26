# Data sources and licences

Checked on 26 December 2026. This is not legal advice.

| Source | Used for | Licence | Public display |
| --- | --- | --- | --- |
| [S&P 500 financials](https://github.com/datasets/s-and-p-500-companies-financials) | Latest 10-K figures | CC BY-SA 4.0; SEC filings are public | Yes, credit Wikipedia and SEC EDGAR |
| [S&P 500 constituents](https://github.com/datasets/s-and-p-500-companies) | GICS sectors | Open data | Yes, with credit |
| [Pubmarks](https://github.com/Pubmarks/datasets) | US prices, 12-month EPS | **No licence file.** The README invites use in applications; its workflow names Macrotrends as the upstream site | **Unclear** |
| [EOD2](https://github.com/BennyThadikaran/eod2_data) | NSE prices and indices | **No licence file.** Taken from NSE daily reports, whose terms apply | **Unclear** |
| DataHub [VIX](https://github.com/datasets/finance-vix), [S&P 500](https://github.com/datasets/s-and-p-500), [10-year yield](https://github.com/datasets/bond-yields-us-10y), [CPI](https://github.com/datasets/cpi-us), [GDP](https://github.com/datasets/gdp-us), [oil](https://github.com/datasets/oil-prices), [gas](https://github.com/datasets/natural-gas), [gold](https://github.com/datasets/gold-prices), [silver](https://github.com/datasets/silver-prices), [exchange rates](https://github.com/datasets/exchange-rates) | Macro and market series | Open data packages; check each repository | Generally yes |
| [SEC EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) | Ten-year statements, optional | Public | Yes |

Looked at and not used: **Alpha Vantage** allows personal, non-commercial use and treats giving others access to its data as commercial, so nothing from it is stored here. **Yahoo Finance** has no official public API.

For a public site, ask both price publishers for permission or replace them. Prices enter through `us_bars` and `in_bars` in `engine/alpha_terminal/providers/open_github.py`; return the same columns from another source and nothing else changes.

## Quality rules

- Duplicate dates, non-positive prices and zero-volume US days are dropped. Highs and lows are widened to include the open and close.
- NSE prices are adjusted for splits and bonuses, not demergers. A one-day fall over 35% within 300 days marks the stock `AVOID` and removes it from rankings. Tata Motors Passenger Vehicles (October 2025) is the current case.
- Prices older than 10 days produce no signal.
- NVDA was compared with Alpha Vantage's daily file and matched.
