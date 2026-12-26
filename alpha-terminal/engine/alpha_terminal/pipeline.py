"""Builds the static JSON the website reads:  python -m alpha_terminal.pipeline --out ../web/public/data [--edgar]"""
from __future__ import annotations
import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
from . import config as C, indicators as ta, quant as Q, scoring as S
from .providers import open_github as gh, registry, sec_edgar
from .stats import beta_to

BARS = 2100     # about eight years on the site


def rnd(x, n=4):
    if isinstance(x, dict):
        return {k: rnd(v, n) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [rnd(v, n) for v in x]
    if isinstance(x, (float, np.floating)):
        return None if not math.isfinite(x) else float(f"{x:.{max(n + 2, 6)}g}")
    if isinstance(x, np.integer):
        return int(x)
    return x


def dump(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rnd(obj), separators=(",", ":"), allow_nan=False))


ymd = lambda ix: [int(d.strftime("%Y%m%d")) for d in ix]


def ret(c, n):
    return float(100 * (c.iloc[-1] / c.iloc[-1 - n] - 1)) if len(c) > n else None


def series(s: pd.Series, n=None):
    s = s.dropna()
    s = s.iloc[-n:] if n else s
    return dict(t=ymd(s.index), v=[float(v) for v in s])


def corporate_action_gap(df: pd.DataFrame) -> str | None:
    """NSE files are adjusted for splits and bonuses but not demergers, which show up as a crash that never happened."""
    r = df.close.pct_change().iloc[-300:]
    bad = r[r < -0.35]
    return f"Unadjusted corporate action on {bad.index[0]:%d %b %Y} ({100 * bad.iloc[0]:.0f}% in a day) distorts this price history" if len(bad) else None


def at(s: pd.Series, d):
    return s[:d].iloc[-1]


def macro_pillar(market, m) -> dict:
    ck, clip = S.check, S.clip
    chg = lambda s, days=182: float(s.iloc[-1] - at(s, s.index[-1] - pd.Timedelta(days=days)))
    pct = lambda s: 100 * chg(s) / float(at(s, s.index[-1] - pd.Timedelta(days=182)))
    if market == "US":
        v, spx = m["vix"].iloc[-252:], m["spx"]
        tr = 100 * (spx.iloc[-1] / spx.iloc[-10:].mean() - 1)
        cs = [ck("S&P 500 vs its 10-month average", tr, "%", clip(50 + 6 * tr)),
              ck("VIX percentile, past year", 100 * (v < v.iloc[-1]).mean(), "%", 100 - 100 * (v < v.iloc[-1]).mean(), f"VIX {v.iloc[-1]:.1f}"),
              ck("10-year yield, 6-month change", chg(m["y10"]), "pp", clip(50 - 50 * chg(m["y10"]))),
              ck("Inflation, 6-month change in the annual rate", chg(m["cpi_yoy"]), "pp", clip(50 - 30 * chg(m["cpi_yoy"])))]
    else:
        n, v = m["nifty"], m["invix"].iloc[-252:]
        tr = 100 * (n.iloc[-1] / n.iloc[-200:].mean() - 1)
        cs = [ck("Nifty 50 vs its 200-day average", tr, "%", clip(50 + 6 * tr)),
              ck("India VIX percentile, past year", 100 * (v < v.iloc[-1]).mean(), "%", 100 - 100 * (v < v.iloc[-1]).mean(), f"India VIX {v.iloc[-1]:.1f}"),
              ck("Brent crude, 6-month change", pct(m["brent"]), "%", clip(50 - 1.2 * pct(m["brent"])), "India imports most of its oil"),
              ck("Rupees per dollar, 6-month change", pct(m["usdinr"]), "%", clip(50 - 8 * pct(m["usdinr"])))]
    return S.pillar(cs, need=2)


def load_macro():
    s = lambda d, dc, vc: pd.Series(pd.to_numeric(d[vc], errors="coerce").to_numpy(), pd.to_datetime(d[dc])).dropna().sort_index()
    fx = gh.datahub("exchange-rates", "daily.csv")
    f = lambda c: s(fx[fx.Country == c], "Date", "Exchange rate")
    cpi = s(gh.datahub("cpi-us", "cpiai.csv"), "Date", "Index")
    cpi_m = cpi.asfreq("MS").interpolate(limit=2)      # one month can be missing when a release is skipped
    gdp = gh.datahub("gdp-us", "quarter.csv")
    m = dict(vix=s(gh.datahub("finance-vix", "vix-daily.csv"), "DATE", "CLOSE"), spx=s(gh.datahub("s-and-p-500", "data.csv"), "Date", "SP500"),
             y10=s(gh.datahub("bond-yields-us-10y", "monthly.csv"), "Date", "Rate"), cpi_yoy=(100 * cpi_m.pct_change(12, fill_method=None)).dropna(),
             gdp=s(gdp, "date", "change-chained"), brent=s(gh.datahub("oil-prices", "brent-daily.csv"), "Date", "Price"),
             wti=s(gh.datahub("oil-prices", "wti-daily.csv"), "Date", "Price"), natgas=s(gh.datahub("natural-gas", "daily.csv"), "Date", "Price"),
             gold=s(gh.datahub("gold-prices", "monthly-processed.csv"), "Date", "Price"),
             silver=s(gh.datahub("silver-prices", "monthly.csv"), "date", "price_usd_per_troy_ounce"),
             usdinr=f("India"), usdjpy=f("Japan"), usdcny=f("China"), eur=f("Euro") if (fx.Country == "Euro").any() else None)
    return {k: v for k, v in m.items() if v is not None and len(v)}


def fundamentals_table():
    d = gh.datahub("s-and-p-500-companies-financials", "constituents-financials.csv")
    g = gh.datahub("s-and-p-500-companies", "constituents.csv").set_index("Symbol")
    d = d.rename(columns={"Symbol": "sym", "Name": "name", "Fiscal Year End": "fy", "Revenue": "revenue", "Operating Income": "op_income",
                          "Net Income": "net_income", "EPS Diluted": "eps", "Total Assets": "assets", "Stockholders Equity": "equity",
                          "Operating Cash Flow": "ocf", "Diluted Shares": "shares", "10-K Filed": "filed", "CIK": "cik", "SEC Filings": "url"}).set_index("sym")
    d["sector"] = g["GICS Sector"].reindex(d.index)
    d["industry"] = g["GICS Sub-Industry"].reindex(d.index)
    return d[d.sector.notna()]


def build(out: Path, edgar=False, as_of=None):
    now = datetime.now(timezone.utc)
    as_of = pd.Timestamp(as_of or now.date())
    m = load_macro()
    idx = {k: gh.in_bars(k) for k in {**C.IN_INDICES, **C.IN_SECTORS}}
    m["nifty"], m["invix"] = idx["nifty 50"].close, idx["india vix"].close
    inr = float(m["usdinr"].iloc[-1])
    fund = fundamentals_table()
    met = S.fundamental_metrics(fund)
    pct = S.sector_percentiles(met, fund.sector)
    y10 = float(m["y10"].iloc[-1])

    uni = []
    for t in C.US_STOCKS:
        nm, sec = (fund.name[t], fund.sector[t]) if t in fund.index else C.US_EXTRA[t]
        uni.append(dict(id=t, sym=t, name=nm, sector=sec, market="US", ccy="USD", df=gh.us_bars(t), eps=gh.us_eps(t)))
    for t, (nm, sec) in C.IN_STOCKS.items():
        uni.append(dict(id=C.slug(t), sym=t, name=nm, sector=sec, market="IN", ccy="INR", df=gh.in_bars(t), eps=None))
    for u in uni:
        u["df"] = u["df"][:as_of]
        u["ca"] = corporate_action_gap(u["df"]) if u["market"] == "IN" else None

    rows, qtab = [], {}
    for mk in ("US", "IN"):
        us = [u for u in uni if u["market"] == mk and not u["ca"]]
        raw = pd.DataFrame({u["id"]: S.quant_raw(u["df"]).iloc[-1] for u in us}).T
        qtab[mk] = (raw, S.quant_scores(raw))
    macro = {mk: macro_pillar(mk, m) for mk in ("US", "IN")}
    bench = {"IN": m["nifty"].pct_change()}
    usr = pd.DataFrame({u["id"]: u["df"].close.pct_change() for u in uni if u["market"] == "US"})
    bench["US"] = usr.mean(axis=1)

    for u in uni:
        df, eps, i = u["df"], u["eps"], u["id"]
        price = float(df.close.iloc[-1])
        traw, tsc = S.technical_frame(df)
        rraw, rsc = S.risk_frame(df, 1 if u["market"] == "US" else 1 / inr)
        P = dict(technical=S.pillar_from_rows(S.TECH_LABELS, traw.iloc[-1], tsc.iloc[-1]),
                 risk=S.pillar_from_rows(S.RISK_LABELS, rraw.iloc[-1], rsc.iloc[-1]), macro=macro[u["market"]])
        qraw, qsc = qtab[u["market"]]
        if i in qraw.index:
            P["quant"] = S.pillar_from_rows(S.QUANT_LABELS, qraw.loc[i], qsc.loc[i])
        f = fund.loc[i] if u["market"] == "US" and i in fund.index else None
        pe = None
        if u["market"] == "US":
            P["fundamental"] = S.fundamental_pillar(met.loc[i] if f is not None else None, pct.loc[i] if f is not None else None, eps)
            ocf_ps = f.ocf / f.shares if f is not None and f.shares > 0 and f.sector != "Financials" else None
            P["valuation"], pe = S.valuation_pillar(eps, price, ocf_ps, y10)
        e_now = float(eps.ttm_eps.iloc[-1]) if eps is not None and len(eps) else None
        sig = {h: S.make_signal(h, P, df, as_of, pe_stats=pe, eps_now=e_now, corp_action=u["ca"]) for h in C.WEIGHTS}
        c, r = df.close, df.close.pct_change()
        hi, lo = float(df.high.iloc[-252:].max()), float(df.low.iloc[-252:].min())
        row = dict(id=i, sym=u["sym"], name=u["name"], sector=u["sector"], market=u["market"], ccy=u["ccy"], last=price,
                   date=str(df.index[-1].date()), r1d=ret(c, 1), r5d=ret(c, 5), r1m=ret(c, 21), r3m=ret(c, 63), r6m=ret(c, 126), r1y=ret(c, 252),
                   rvol=float(df.volume.iloc[-1] / df.volume.iloc[-21:-1].mean()), adv=P["risk"]["checks"][2]["value"], hi52=hi, lo52=lo,
                   rsi=S.num(traw["rsi"].iloc[-1]), vol=P["risk"]["checks"][0]["value"], d50=S.num(traw.trend50.iloc[-1]), d200=S.num(traw.trend200.iloc[-1]),
                   beta=beta_to(r.iloc[-252:], bench[u["market"]]), pe=price / e_now if e_now and e_now > 0 else None, eps=e_now,
                   mcap=price * float(f.shares) if f is not None else None, flag=u["ca"],
                   newhigh=bool(df.high.iloc[-1] >= hi), newlow=bool(df.low.iloc[-1] <= lo),
                   sig={h: [s["label"], s["score"], s["completeness"]] for h, s in sig.items()},
                   pil={k: P[k]["score"] if k in P else None for k in C.PILLARS})
        rows.append(row)
        fd = None
        if f is not None:
            fd = {k: S.num(f[k]) for k in ("revenue", "op_income", "net_income", "assets", "equity", "ocf", "shares", "eps")}
            fd |= dict(fy=f.fy, filed=f.filed, cik=int(f.cik), url=f.url, industry=f.industry,
                       metrics={k: dict(v=S.num(met.loc[i, k]), pct=S.num(pct.loc[i, k])) for k in S.FUND})
            if edgar:
                try:
                    st = sec_edgar.statements(int(f.cik))
                    fd["statements"] = dict(fy=[str(d.date()) for d in st.index], **{k: [S.num(v) for v in st[k]] for k in st})
                except Exception as e:  # one bad filer must not stop the build
                    print("edgar", i, type(e).__name__, e)
        b = df.iloc[-BARS:]
        dump(out / "stock" / f"{i}.json", dict(row=row, pillars=P, signals=sig, pe=pe, fund=fd,
             eps=None if eps is None else dict(t=ymd(eps.index), eps=list(eps.ttm_eps), pe=list(eps.pe)),
             bars=dict(t=ymd(b.index), o=list(b.open.round(2)), h=list(b.high.round(2)), l=list(b.low.round(2)), c=list(b.close.round(2)), v=[int(v) for v in b.volume])))

    # ---- market overview ----
    def ix(name, s, group, unit="", freq="d", src=""):
        s = s.dropna()[:as_of]
        back = lambda days: float(100 * (s.iloc[-1] / at(s, s.index[-1] - pd.Timedelta(days=days)) - 1))
        return dict(name=name, group=group, unit=unit, freq=freq, src=src, last=float(s.iloc[-1]), date=str(s.index[-1].date()),
                    chg=float(100 * (s.iloc[-1] / s.iloc[-2] - 1)), prev=float(s.iloc[-2]), m1=back(30), m3=back(91), y1=back(365), spark=[float(v) for v in s.iloc[-60:]])
    inds = [ix(n, idx[k].close, "India", src="nse") for k, n in C.IN_INDICES.items()]
    inds += [ix("S&P 500", m["spx"], "United States", freq="m", src="spx"), ix("VIX", m["vix"], "United States", src="vix"),
             ix("US 10-year yield", m["y10"], "United States", "%", "m", "macro"), ix("Brent crude", m["brent"], "Commodities", "$", src="cmd"),
             ix("WTI crude", m["wti"], "Commodities", "$", src="cmd"), ix("Natural gas", m["natgas"], "Commodities", "$", src="cmd"),
             ix("Gold", m["gold"], "Commodities", "$", "m", "cmd"), ix("Silver", m["silver"], "Commodities", "$", "m", "cmd"),
             ix("USD / INR", m["usdinr"], "Currencies", src="fx"), ix("USD / JPY", m["usdjpy"], "Currencies", src="fx"), ix("USD / CNY", m["usdcny"], "Currencies", src="fx")]
    n = idx["nifty 50"].close
    rot = []
    for k, nm in C.IN_SECTORS.items():
        s = idx[k].close
        rel = (s / n).dropna()
        rot.append(dict(name=nm, r1m=ret(s, 21), r3m=ret(s, 63), r1y=ret(s, 252), rs3m=ret(rel, 63), rs1m=ret(rel, 21)))
    breadth = {}
    for mk in ("US", "IN"):
        cl = pd.DataFrame({u["id"]: u["df"].close for u in uni if u["market"] == mk and not u["ca"]}).iloc[-460:]
        a200 = (cl > cl.rolling(200).mean()).where(cl.rolling(200).mean().notna())
        rr = [r for r in rows if r["market"] == mk]
        breadth[mk] = dict(n=len(rr), up=sum(r["r1d"] > 0 for r in rr), down=sum(r["r1d"] < 0 for r in rr), above50=sum((r["d50"] or 0) > 0 for r in rr),
                           above200=sum((r["d200"] or 0) > 0 for r in rr), highs=sum(r["newhigh"] for r in rr), lows=sum(r["newlow"] for r in rr),
                           hist=series(100 * a200.mean(axis=1), 252))
    dump(out / "market.json", dict(indices=inds, rotation=rot, breadth=breadth, macro=macro))
    dump(out / "universe.json", rows)

    # ---- screener ----
    keep = {r["id"]: r for r in rows if r["market"] == "US"}
    scr = []
    for t, f in fund.iterrows():
        r = keep.get(t, {})
        scr.append(dict(id=t, name=f["name"], sector=f.sector, industry=f.industry, fy=f.fy if isinstance(f.fy, str) else None,
                        **{k: S.num(f[k]) for k in ("revenue", "net_income", "ocf", "equity", "eps")},
                        **{k: S.num(met.loc[t, k]) for k in S.FUND}, q=S.num(pct.loc[t].mean() if pct.loc[t].notna().sum() >= 3 else np.nan),
                        **{k: r.get(k) for k in ("last", "pe", "r6m", "d200", "vol", "mcap")}))
    dump(out / "screener.json", scr)

    # ---- macro ----
    g, inf = m["gdp"], m["cpi_yoy"]
    grow, dinf = g.iloc[-1] - g.iloc[-5:-1].mean(), inf.iloc[-1] - at(inf, inf.index[-1] - pd.Timedelta(days=182))
    regime = ("Reflation", "growth and inflation are both rising") if grow > 0 and dinf > 0 else ("Expansion", "growth is rising while inflation eases") if grow > 0 \
        else ("Stagflation risk", "growth is slowing while inflation rises") if dinf > 0 else ("Slowdown", "growth and inflation are both easing")
    risk = {}
    for mk, nm in (("US", "United States"), ("IN", "India")):
        sc = macro[mk]["score"]
        risk[mk] = dict(name=nm, score=sc, label="Risk-on" if sc >= 60 else "Risk-off" if sc < 40 else "Neutral")
    L = lambda n_, s, unit, src, k: dict(name=n_, unit=unit, src=src, **series(s, k))
    dump(out / "macro.json", dict(regime=dict(label=regime[0], why=regime[1], gdp=float(g.iloc[-1]), gdp_avg=float(g.iloc[-5:-1].mean()), gdp_date=str(g.index[-1].date()),
         cpi=float(inf.iloc[-1]), cpi_chg=float(dinf), cpi_date=str(inf.index[-1].date())), risk=risk, pillars=macro,
         series=dict(cpi=L("US inflation, annual rate", inf, "%", "macro", 120), y10=L("US 10-year Treasury yield", m["y10"], "%", "macro", 120),
                     gdp=L("US real GDP growth, annualised", g, "%", "macro", 24), vix=L("VIX", m["vix"], "", "vix", 756), invix=L("India VIX", m["invix"], "", "nse", 756),
                     brent=L("Brent crude", m["brent"], "$", "cmd", 756), usdinr=L("Rupees per US dollar", m["usdinr"], "₹", "fx", 756), gold=L("Gold", m["gold"], "$", "cmd", 120),
                     spx=L("S&P 500, monthly", m["spx"], "", "spx", 120), nifty=L("Nifty 50", m["nifty"], "", "nse", 756))))

    # ---- quant research ----
    qout = {}
    for mk in ("US", "IN"):
        us = [u for u in uni if u["market"] == mk and not u["ca"]]
        fr = {u["id"]: u["df"][u["df"].index >= "2016-06-01"] for u in us}
        cl = pd.DataFrame({k: v.close for k, v in fr.items()})
        full = {k: v for k, v in fr.items() if len(v) > 1000}
        corr = cl.pct_change(fill_method=None).iloc[-252:].corr()
        qout[mk] = dict(ids=list(corr.columns), corr=[[round(float(x), 2) for x in r] for r in corr.to_numpy()],
                        factors=[dict(id=i, **{k: dict(v=S.num(qtab[mk][0].loc[i, k]), p=S.num(qtab[mk][1].loc[i, k])) for k in S.QUANT_LABELS}, score=float(qtab[mk][1].loc[i].mean())) for i in qtab[mk][0].index],
                        study=Q.study(Q.score_history(full, usd=1 if mk == "US" else 1 / inr)), pairs=Q.pairs(cl, {u["id"]: u["sector"] for u in us}), ml=Q.ml_experiment(full))
    dump(out / "quant.json", dict(labels=S.QUANT_LABELS, **qout))

    fresh = dict(us_px=max(r["date"] for r in rows if r["market"] == "US"), nse=max(r["date"] for r in rows if r["market"] == "IN"), sec=str(fund.filed.dropna().max()),
                 spc=None, vix=str(m["vix"].index[-1].date()), spx=str(m["spx"].index[-1].date()), macro=str(inf.index[-1].date()), cmd=str(m["brent"].index[-1].date()), fx=str(m["usdinr"].index[-1].date()))
    dump(out / "meta.json", dict(built=now.isoformat(timespec="minutes"), as_of=str(as_of.date()), sources=[dict(id=k, latest=fresh[k], **v) for k, v in registry.SOURCES.items()],
         pillars=C.PILLARS, weights=C.WEIGHTS, thresholds=C.THRESHOLDS, min_completeness=C.MIN_COMPLETENESS, holding=C.HOLDING, inr=inr, edgar=edgar))
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=Path("../web/public/data"))
    ap.add_argument("--edgar", action="store_true", help="add up to ten years of statements from SEC EDGAR")
    a = ap.parse_args()
    r = build(a.out, a.edgar)
    print(f"built {len(r)} stocks into {a.out}")
