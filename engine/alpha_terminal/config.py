"""Universe, weights and thresholds. Everything here is a research hypothesis, not a fitted optimum."""
from __future__ import annotations

PILLARS = {
    "fundamental": "Fundamental quality", "technical": "Technical strength", "valuation": "Valuation",
    "quant": "Quantitative factors", "institutional": "Institutional positioning",
    "macro": "Macro environment", "news": "News and sentiment", "risk": "Risk and liquidity",
}

# Weights per horizon, in percent. "balanced" is the general equity model from the specification.
WEIGHTS = {
    "balanced": dict(fundamental=20, technical=20, valuation=15, quant=15, institutional=10, macro=10, news=5, risk=5),
    "swing": dict(fundamental=5, technical=40, valuation=0, quant=25, institutional=0, macro=10, news=5, risk=15),
    "long": dict(fundamental=35, technical=5, valuation=25, quant=10, institutional=10, macro=5, news=5, risk=5),
}
HOLDING = {"balanced": "1 to 6 months", "swing": "2 to 8 weeks", "long": "1 year or more"}
THRESHOLDS = [(85, "STRONG BUY"), (70, "BUY"), (45, "HOLD"), (30, "SELL"), (0, "STRONG SELL")]
MIN_COMPLETENESS = 0.60       # below this no signal is issued
STRONG_COMPLETENESS = 0.80    # below this STRONG labels are downgraded
STALE_DAYS = 10               # calendar days
MIN_BARS = 252

US_STOCKS = ["AAPL", "ACN", "ADBE", "CRM", "DELL", "GOOG", "INTU", "LRCX", "META", "MSFT", "NFLX", "NVDA",
             "ORCL", "QCOM", "RMD", "SAP", "TSLA", "TSM", "UBER"]
US_EXTRA = {"SAP": ("SAP SE (ADR)", "Information Technology"), "TSM": ("Taiwan Semiconductor (ADR)", "Information Technology")}

IN_STOCKS = {
    "ADANIENT": ("Adani Enterprises", "Metals & Mining"), "ADANIPORTS": ("Adani Ports", "Services"),
    "APOLLOHOSP": ("Apollo Hospitals", "Healthcare"), "ASIANPAINT": ("Asian Paints", "Consumer"),
    "AXISBANK": ("Axis Bank", "Financials"), "BAJAJ-AUTO": ("Bajaj Auto", "Automobile"),
    "BAJFINANCE": ("Bajaj Finance", "Financials"), "BAJAJFINSV": ("Bajaj Finserv", "Financials"),
    "BEL": ("Bharat Electronics", "Capital Goods"), "BHARTIARTL": ("Bharti Airtel", "Telecom"),
    "CIPLA": ("Cipla", "Healthcare"), "COALINDIA": ("Coal India", "Energy"),
    "DRREDDY": ("Dr. Reddy's Laboratories", "Healthcare"), "EICHERMOT": ("Eicher Motors", "Automobile"),
    "ETERNAL": ("Eternal", "Consumer"), "GRASIM": ("Grasim Industries", "Materials"),
    "HCLTECH": ("HCL Technologies", "Information Technology"), "HDFCBANK": ("HDFC Bank", "Financials"),
    "HDFCLIFE": ("HDFC Life", "Financials"), "HINDALCO": ("Hindalco", "Metals & Mining"),
    "HINDUNILVR": ("Hindustan Unilever", "Consumer"), "ICICIBANK": ("ICICI Bank", "Financials"),
    "INDIGO": ("InterGlobe Aviation", "Services"), "INFY": ("Infosys", "Information Technology"),
    "ITC": ("ITC", "Consumer"), "JIOFIN": ("Jio Financial Services", "Financials"),
    "JSWSTEEL": ("JSW Steel", "Metals & Mining"), "KOTAKBANK": ("Kotak Mahindra Bank", "Financials"),
    "LT": ("Larsen & Toubro", "Capital Goods"), "M&M": ("Mahindra & Mahindra", "Automobile"),
    "MARUTI": ("Maruti Suzuki", "Automobile"), "MAXHEALTH": ("Max Healthcare", "Healthcare"),
    "NESTLEIND": ("Nestle India", "Consumer"), "NTPC": ("NTPC", "Energy"), "ONGC": ("ONGC", "Energy"),
    "POWERGRID": ("Power Grid", "Energy"), "RELIANCE": ("Reliance Industries", "Energy"),
    "SBILIFE": ("SBI Life", "Financials"), "SBIN": ("State Bank of India", "Financials"),
    "SHRIRAMFIN": ("Shriram Finance", "Financials"), "SUNPHARMA": ("Sun Pharma", "Healthcare"),
    "TATASTEEL": ("Tata Steel", "Metals & Mining"), "TCS": ("Tata Consultancy Services", "Information Technology"),
    "TECHM": ("Tech Mahindra", "Information Technology"), "TITAN": ("Titan", "Consumer"),
    "TMPV": ("Tata Motors Passenger Vehicles", "Automobile"), "TRENT": ("Trent", "Consumer"),
    "ULTRACEMCO": ("UltraTech Cement", "Materials"), "WIPRO": ("Wipro", "Information Technology"),
}
IN_INDICES = {
    "nifty 50": "Nifty 50", "nifty 500": "Nifty 500", "nifty midcap 100": "Nifty Midcap 100",
    "nifty smallcap 100": "Nifty Smallcap 100", "india vix": "India VIX",
}
IN_SECTORS = {
    "nifty bank": "Bank", "nifty it": "IT", "nifty auto": "Auto", "nifty pharma": "Pharma", "nifty fmcg": "FMCG",
    "nifty metal": "Metal", "nifty energy": "Energy", "nifty realty": "Realty", "nifty psu bank": "PSU Bank",
    "nifty media": "Media", "nifty financial services": "Financial Services", "nifty healthcare index": "Healthcare",
    "nifty consumer durables": "Consumer Durables", "nifty oil & gas": "Oil & Gas",
}


def slug(symbol: str) -> str:
    return symbol.replace("&", "_")
