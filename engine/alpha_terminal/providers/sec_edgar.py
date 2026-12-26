"""Multi-year statements from SEC EDGAR companyfacts (public domain, no key).

SEC asks automated clients to identify themselves: set ALPHA_USER_AGENT to "Your Name you@example.com".
"""
from __future__ import annotations
import json
import pandas as pd
from .http import get

URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{:010d}.json"
TAGS = {
    "revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"],
    "gross_profit": ["GrossProfit"], "op_income": ["OperatingIncomeLoss"], "net_income": ["NetIncomeLoss", "ProfitLoss"],
    "ocf": ["NetCashProvidedByUsedInOperatingActivities"], "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
    "assets": ["Assets"], "equity": ["StockholdersEquity"], "cash": ["CashAndCashEquivalentsAtCarryingValue"],
    "debt": ["LongTermDebt", "LongTermDebtNoncurrent"], "current_assets": ["AssetsCurrent"], "current_liabilities": ["LiabilitiesCurrent"],
}


def parse(facts: dict, years=10) -> pd.DataFrame:
    """Annual rows indexed by fiscal year end. Later filings win, so restatements replace first prints."""
    gaap = facts.get("facts", {}).get("us-gaap", {})
    cols = {}
    for name, tags in TAGS.items():
        merged: dict[str, float] = {}
        for tag in reversed(tags):        # the preferred tag is applied last and wins
            best: dict[str, tuple[str, float]] = {}
            for u in gaap.get(tag, {}).get("units", {}).get("USD", []):
                if not str(u.get("form", "")).startswith("10-K"):
                    continue
                if "start" in u and not 350 <= (pd.Timestamp(u["end"]) - pd.Timestamp(u["start"])).days <= 380:
                    continue              # quarterly figures also appear inside 10-Ks
                if u["end"] not in best or u["filed"] >= best[u["end"]][0]:
                    best[u["end"]] = (u["filed"], float(u["val"]))
            merged.update({k: v[1] for k, v in best.items()})
        cols[name] = pd.Series(merged, dtype=float)
    d = pd.DataFrame(cols)
    d.index = pd.to_datetime(d.index)
    return d.sort_index().dropna(subset=["revenue"]).tail(years)


def statements(cik: int, years=10) -> pd.DataFrame:
    return parse(json.loads(get(URL.format(int(cik)))), years)
