# Methods

## Score

Each pillar is the average of named checks scored 0 to 100. The composite is the weighted average of the pillars that have data. The app lists the weights under Data and methods.

- **No signal** if data covers under 60% of the model's weight, the price is over 10 days old, or there are under 252 daily bars.
- **Strong labels** need 80% coverage.
- **A Buy becomes Hold** if the price is below its 200-day average (swing and balanced), volatility is over 70%, reward-to-risk is under 1.5 (swing and balanced), or the company lost money over 12 months (long term).
- **Avoid** if under $1m trades a day or the price history is distorted.

The weights, thresholds and curves were set by judgement before testing and have not been tuned.

## Does it work?

The price-based part was scored at every month-end from June 2019 to October 2026, entering at the next open and holding 21 days.

| | US, 19 stocks | India, 47 stocks |
| --- | --- | --- |
| Rank correlation with next-month return | 0.003 (t = 0.1) | −0.057 (t = −2.2) |
| Score 70 and over, against peers | +0.8 points (t = 1.3) | −0.7 points (t = −2.1) |
| Score under 45, against peers | −0.2 points (t = −0.3) | +0.5 points (t = 1.3) |
| Logistic regression, AUC | 0.495 | 0.505 |
| Gradient boosting, AUC | 0.493 | 0.492 |

**There is no evidence that the score predicts returns.** In India high scores were followed by slightly weaker ones. Treat signals as a checklist. The pipeline recomputes this table's inputs on every run.

Known biases: today's index members only (survivorship), a small US sample dominated by technology, no costs in the study, price returns without dividends. The fundamental and valuation pillars are untested because the free data does not say what was known on each date.

## Backtests

Decisions use data up to the close and fill at the next open. Costs apply on each side. A gap through a stop fills at the open. After a stop, the rule has to reset before it can re-enter. The first 70% is for choosing settings and the last 30% for judging them.

## Machine learning

The label is whether a stock beats the median of its market over the next 21 days. Models are retrained each year on earlier data only, and training rows whose label period runs into the test year are removed. The baseline is a constant probability.

## Valuation

Ten-year DCF. Growth holds for five years, then fades to the terminal rate. Net debt is not in the base dataset and starts at zero, so enter it. Residual income fades return on equity to the discount rate over ten years, with 40% paid out.

## Simulation

2,000 paths built from random 10-day blocks of the past five years of returns, with a fixed seed.
