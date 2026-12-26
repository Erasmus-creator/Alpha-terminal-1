"""Cross-sectional research: score validation, pairs, correlation and a walk-forward ML experiment."""
from __future__ import annotations
import itertools
import numpy as np
import pandas as pd
from . import scoring as S


def t_stat(x) -> float | None:
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    return float(x.mean() / (x.std(ddof=1) / len(x) ** .5)) if len(x) > 2 and x.std() > 0 else None


def score_history(frames: dict[str, pd.DataFrame], start="2019-06-01", usd=1.0) -> pd.DataFrame:
    """Month-end price-only composite (technical, quant and risk at their swing weights) with the next 21 days' return.

    Entry is the open after the score date, so the score could have been acted on.
    """
    parts = {}
    for k, df in frames.items():
        _, t = S.technical_frame(df)
        _, r = S.risk_frame(df, usd)
        parts[k] = pd.concat([t.mean(axis=1, skipna=False).rename("tech"), r.mean(axis=1, skipna=False).rename("risk"), S.quant_raw(df)], axis=1)
        parts[k]["fwd"] = df.open.shift(-22) / df.open.shift(-1) - 1
    cal = max(frames.values(), key=len).index
    ends = pd.Series(cal, cal).groupby(cal.to_period("M")).last()
    rows = []
    for d in ends[ends >= start]:
        snap = pd.DataFrame({k: p.loc[d] for k, p in parts.items() if d in p.index}).T.dropna()
        if len(snap) < 8:
            continue
        q = S.quant_scores(snap[list(S.QUANT_LABELS)]).mean(axis=1)
        snap["score"] = (40 * snap.tech + 25 * q + 15 * snap.risk) / 80
        rows.append(snap.assign(date=d, excess=snap.fwd - snap.fwd.mean())[["date", "score", "fwd", "excess"]])
    return pd.concat(rows) if rows else pd.DataFrame(columns=["date", "score", "fwd", "excess"])


BUCKETS = [("70 and over (Buy)", 70, 101), ("45 to 70 (Hold)", 45, 70), ("Under 45 (Sell)", 0, 45)]


def study(h: pd.DataFrame) -> dict:
    by = lambda f: f.groupby("date")
    out = []
    for name, lo, hi in BUCKETS:
        x = h[(h.score >= lo) & (h.score < hi)]
        m = by(x).excess.mean()
        out.append(dict(bucket=name, n=len(x), months=len(m), mean_fwd=S.num(100 * x.fwd.mean()), mean_excess=S.num(100 * m.mean()),
                        hit=S.num(100 * (x.excess > 0).mean()), t=t_stat(m)))
    ic = by(h)[["score", "fwd"]].apply(lambda g: g.score.rank().corr(g.fwd.rank()))
    mid = ic.index[len(ic) // 2]
    return dict(buckets=out, ic=float(ic.mean()), ic_t=t_stat(ic), ic_first=float(ic[ic.index < mid].mean()),
                ic_second=float(ic[ic.index >= mid].mean()), months=len(ic), start=str(ic.index[0].date()),
                end=str(ic.index[-1].date()), names=int(by(h).size().max()))


def pairs(closes: pd.DataFrame, sector: dict[str, str], days=504, top=12) -> dict:
    """Engle-Granger on log prices for same-sector pairs. Reports how many were tested, since some pass by luck."""
    from statsmodels.tsa.stattools import coint
    lg = np.log(closes.iloc[-days:].dropna(axis=1))
    res = []
    for a, b in itertools.combinations(lg.columns, 2):
        if sector[a] != sector[b]:
            continue
        p = float(coint(lg[a], lg[b])[1])
        beta = float(np.polyfit(lg[b], lg[a], 1)[0])
        s = lg[a] - beta * lg[b]
        z = (s - s.mean()) / s.std()
        ar = np.polyfit(s.shift().dropna(), s.diff().dropna(), 1)[0]
        res.append(dict(a=a, b=b, sector=sector[a], p=p, beta=beta, z=float(z.iloc[-1]),
                        half_life=float(-np.log(2) / ar) if ar < 0 else None,
                        spread=[round(float(v), 2) for v in z.iloc[::7]]))
    res.sort(key=lambda r: r["p"])
    n = len(res)
    return dict(tested=n, expected_false=round(.05 * n, 1), passing=sum(r["p"] < .05 for r in res),
                bonferroni=.05 / n if n else None, days=days, rows=res[:top])


def ml_experiment(frames: dict[str, pd.DataFrame], first_test=2021) -> dict:
    """Does a model beat a constant forecast at picking which stocks beat their peers over the next 21 days?

    Expanding yearly walk-forward. Training rows whose 21-day label overlaps the test year are purged.
    """
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import brier_score_loss, roc_auc_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    parts = []
    for k, df in frames.items():
        raw, _ = S.technical_frame(df)
        x = pd.concat([raw, S.quant_raw(df)], axis=1)
        x["fwd"] = df.open.shift(-22) / df.open.shift(-1) - 1
        x["end"] = pd.Series(df.index, df.index).shift(-22)
        parts.append(x.iloc[::5].assign(id=k))
    d = pd.concat(parts).replace([np.inf, -np.inf], np.nan).dropna().sort_index()
    d["y"] = (d.fwd > d.groupby(level=0).fwd.transform("median")).astype(int)
    d = d[d.groupby(level=0).fwd.transform("count") >= 8]
    feats = [c for c in d.columns if c not in ("fwd", "end", "id", "y")]
    models = {"Logistic regression": lambda: make_pipeline(StandardScaler(), LogisticRegression(C=.1, max_iter=500)),
              "Gradient boosting": lambda: HistGradientBoostingClassifier(max_depth=3, learning_rate=.05, max_iter=120, min_samples_leaf=80, random_state=0)}
    pred = {m: [] for m in models}
    ys, base, years = [], [], []
    last = None
    for yr in range(first_test, d.index[-1].year + 1):
        tr, te = d[d.end < f"{yr}-01-01"], d[d.index.year == yr]
        if len(tr) < 500 or not len(te):
            continue
        row = dict(year=yr, train=len(tr), test=len(te))
        for m, mk in models.items():
            mod = mk().fit(tr[feats], tr.y)
            p = mod.predict_proba(te[feats])[:, 1]
            pred[m].append(p)
            row[m] = float(roc_auc_score(te.y, p))
            if m.startswith("Log"):
                last = mod
        ys.append(te.y.to_numpy()); base.append(np.full(len(te), tr.y.mean())); years.append(row)
    y, b = np.concatenate(ys), np.concatenate(base)
    names = {**S.TECH_LABELS, **S.QUANT_LABELS}
    coef = last[-1].coef_[0]
    return dict(rows=len(y), years=years, baseline_brier=float(brier_score_loss(y, b)),
                models=[dict(name=m, auc=float(roc_auc_score(y, np.concatenate(p))), brier=float(brier_score_loss(y, np.concatenate(p)))) for m, p in pred.items()],
                coefs=sorted([dict(name=names[f], w=float(c)) for f, c in zip(feats, coef)], key=lambda r: -abs(r["w"])))
