"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { AreaSeries, CandlestickSeries, createChart, HistogramSeries, LineSeries, LineStyle } from "lightweight-charts";
import { day, fx, nice, type Plan } from "../lib/data.ts";
import * as q from "../lib/quant.ts";
import { css, useApp, useWidth } from "./ui.tsx";

export type LineS = { name: string; v: (number | null)[]; color?: string; dash?: boolean };
/** Line chart with crosshair. x is yyyymmdd or a plain label. */
export function Lines({ x, series, h = 200, f = (v) => fx(v, 1), base, area, xf = (v) => nice(v as number), label }: { x: (number | string)[]; series: LineS[]; h?: number; f?: (v: number) => string; base?: number; area?: boolean; xf?: (v: number | string) => string; label: string }) {
  const [ref, w] = useWidth(); const [hi, setHi] = useState<number | null>(null);
  const cols = ["--s1", "--s2", "--s3", "--s4"], n = x.length;
  const all = series.flatMap((s) => s.v).filter((v): v is number => v != null && Number.isFinite(v)); if (base != null) all.push(base);
  let lo = Math.min(...all), up = Math.max(...all); const pad = (up - lo || 1) * 0.06; lo -= pad; up += pad;
  const L = 8, R = 52, T = 8, B = 22, X = (i: number) => L + (i / Math.max(n - 1, 1)) * (w - L - R), Y = (v: number) => T + (1 - (v - lo) / (up - lo)) * (h - T - B);
  const step = (() => { const r = (up - lo) / 4, p = 10 ** Math.floor(Math.log10(r)); return [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => k >= r)!; })();
  const ticks: number[] = []; for (let t = Math.ceil(lo / step) * step; t <= up; t += step) ticks.push(Math.abs(t) < step / 1e6 ? 0 : t);
  const path = (v: LineS["v"]) => { let d = "", pen = false; v.forEach((y, i) => { if (y == null || !Number.isFinite(y)) { pen = false; return; } d += `${pen ? "L" : "M"}${X(i).toFixed(1)} ${Y(y).toFixed(1)}`; pen = true; }); return d; };
  const nt = Math.max(2, Math.min(6, Math.floor(w / 130)));
  return <div className="chart" ref={ref}>{w > 0 && <svg height={h} role="img" aria-label={label} onPointerMove={(e) => { const b = e.currentTarget.getBoundingClientRect(); setHi(Math.max(0, Math.min(n - 1, Math.round(((e.clientX - b.left - L) / (w - L - R)) * (n - 1))))); }} onPointerLeave={() => setHi(null)}>
    <rect width={w} height={h} fill="transparent" />
    {ticks.map((t) => <g key={t}><line x1={L} x2={w - R} y1={Y(t)} y2={Y(t)} stroke="var(--line)" strokeWidth={t === base ? 1.5 : 0.7} /><text x={w - R + 6} y={Y(t) + 4}>{f(t)}</text></g>)}
    {Array.from({ length: nt }, (_, k) => Math.round((k * (n - 1)) / (nt - 1))).map((i, k) => <text key={k} x={X(i)} y={h - 5} textAnchor={k === 0 ? "start" : k === nt - 1 ? "end" : "middle"}>{xf(x[i])}</text>)}
    {series.map((s, k) => <g key={s.name}>{area && k === 0 && <path d={`${path(s.v)}L${X(n - 1)} ${Y(base ?? lo)}L${X(0)} ${Y(base ?? lo)}Z`} fill={s.color ?? `var(${cols[k]})`} opacity={0.15} />}<path d={path(s.v)} fill="none" stroke={s.color ?? `var(${cols[k]})`} strokeWidth={2} strokeLinejoin="round" strokeDasharray={s.dash ? "5 4" : undefined} /></g>)}
    {hi != null && <><line x1={X(hi)} x2={X(hi)} y1={T} y2={h - B} stroke="var(--dim)" strokeWidth={1} />{series.map((s, k) => s.v[hi] != null && Number.isFinite(s.v[hi]!) && <circle key={k} cx={X(hi)} cy={Y(s.v[hi]!)} r={4} fill={s.color ?? `var(${cols[k]})`} stroke="var(--panel)" strokeWidth={2} />)}</>}
  </svg>}{hi != null && <div className="tip" style={{ top: 0, ...(X(hi) > w / 2 ? { right: w - X(hi) + 10 } : { left: X(hi) + 10 }) }}><div className="dim">{xf(x[hi])}</div>{series.map((s) => <div key={s.name}>{series.length > 1 && <>{s.name}: </>}<b>{s.v[hi] == null || !Number.isFinite(s.v[hi]!) ? "n/a" : f(s.v[hi]!)}</b></div>)}</div>}
    {series.length > 1 && <div className="legend">{series.map((s, k) => <span key={s.name}><i style={{ background: s.color ?? `var(${cols[k]})` }} />{s.name}</span>)}</div>}</div>;
}
export function Spark({ v, h = 34 }: { v: number[]; h?: number }) {
  const lo = Math.min(...v), r = Math.max(...v) - lo || 1, up = v[v.length - 1] >= v[0];
  return <svg viewBox={`0 0 100 ${h}`} width="100%" height={h} preserveAspectRatio="none" aria-hidden><polyline points={v.map((x, i) => `${(i / (v.length - 1)) * 100},${h - 2 - ((x - lo) / r) * (h - 4)}`).join(" ")} fill="none" stroke={up ? "var(--up)" : "var(--down)"} strokeWidth={1.6} vectorEffect="non-scaling-stroke" /></svg>;
}
/** Horizontal bars that can diverge around zero. */
export function HBars({ rows, f, color }: { rows: { name: string; v: number }[]; f: (v: number) => string; color?: string }) {
  const m = Math.max(...rows.map((r) => Math.abs(r.v)), 1e-9), neg = rows.some((r) => r.v < 0);
  return <div style={{ display: "grid", gap: 6 }}>{rows.map((r) => <div key={r.name} title={`${r.name}: ${f(r.v)}`} style={{ display: "grid", gridTemplateColumns: "minmax(0,158px) minmax(0,1fr) 54px", gap: 10, alignItems: "center" }}><span className="sm" style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{r.name}</span><div style={{ position: "relative", height: 12 }}><div style={{ position: "absolute", top: 0, bottom: 0, borderRadius: 3, background: color ?? (r.v >= 0 ? "var(--up)" : "var(--down)"), width: `${(Math.abs(r.v) / m) * (neg ? 50 : 100)}%`, ...(neg ? (r.v >= 0 ? { left: "50%" } : { right: "50%" }) : { left: 0 }) }} />{neg && <div style={{ position: "absolute", left: "50%", top: -3, bottom: -3, width: 1, background: "var(--dim)" }} />}</div><span className="num sm">{f(r.v)}</span></div>)}</div>;
}

export type Overlay = "sma" | "ema" | "bb" | "kc" | "dc" | "st" | "psar" | "ich" | "avwap" | "none";
export const OVERLAYS: [Overlay, string, string][] = [["sma", "Moving averages 20, 50, 200", "Smoothed price. Above a rising 200-day average is the usual definition of a long-term uptrend."], ["ema", "Exponential averages 20, 50", "Like a moving average but quicker to react."], ["bb", "Bollinger Bands", "Two standard deviations around the 20-day average. Narrow bands mean a quiet market, not a direction."], ["kc", "Keltner Channels", "Two average true ranges around the 20-day exponential average."], ["dc", "Donchian Channel", "Highest high and lowest low of 20 days, the classic breakout levels."], ["st", "Supertrend", "A trailing level three average true ranges away that flips side when broken."], ["psar", "Parabolic SAR", "A trailing stop that speeds up as the trend extends."], ["ich", "Ichimoku cloud", "Midpoints of 9, 26 and 52-day ranges, with the cloud shifted 26 days forward."], ["avwap", "Anchored VWAP, 1 year", "Average price paid, weighted by volume, over the past year."], ["none", "No overlay", ""]];
export const PANES: [string, string, string][] = [["rsi", "RSI", "Speed of recent gains against losses. Above 70 is stretched, below 30 is washed out; strong trends can stay at extremes."], ["macd", "MACD", "Gap between fast and slow averages. The bars show whether momentum is building or fading."], ["adx", "ADX", "Trend strength regardless of direction. Below about 20 there is little trend to follow."], ["stoch", "Stochastic RSI", "Where RSI sits in its own recent range. Very sensitive."], ["mfi", "Money Flow Index", "RSI weighted by volume."], ["obv", "On-balance volume", "Running total of volume, added on up days and subtracted on down days."], ["ad", "Accumulation/distribution", "Volume weighted by where each day closed in its range."], ["cci", "CCI", "Distance from a typical price in units of average deviation."], ["wr", "Williams %R", "Close relative to the 14-day range, from 0 to −100."], ["roc", "Rate of change", "Percent change over 12 days."], ["atr", "ATR", "Average daily range including gaps, in price units."], ["hv", "Historical volatility", "Annualised 20-day volatility in percent."]];

export function resample(b: q.Bars, tf: string): q.Bars {
  if (tf === "D") return b;
  const o: q.Bars = { t: [], o: [], h: [], l: [], c: [], v: [] }; let key = "";
  b.t.forEach((t, i) => { const d = day(t), k = tf === "M" ? d.slice(0, 7) : String(Math.floor((Date.parse(d) / 864e5 + 3) / 7)), j = o.t.length - 1;
    if (k !== key) { key = k; o.t.push(t); o.o.push(b.o[i]); o.h.push(b.h[i]); o.l.push(b.l[i]); o.c.push(b.c[i]); o.v.push(b.v[i]); }
    else { o.h[j] = Math.max(o.h[j], b.h[i]); o.l[j] = Math.min(o.l[j], b.l[i]); o.c[j] = b.c[i]; o.v[j] += b.v[i]; } });
  return o;
}
export function Candles({ bars, tf = "D", overlay = "sma", pane = "rsi", range = 252, plan, fib, h = 520, marks }: { bars: q.Bars; tf?: string; overlay?: Overlay; pane?: string; range?: number; plan?: Plan | null; fib?: boolean; h?: number; marks?: { price: number; name: string }[] }) {
  const ref = useRef<HTMLDivElement>(null), { mode } = useApp();
  const b = useMemo(() => resample(bars, tf), [bars, tf]);
  useEffect(() => {
    const el = ref.current!, up = css("--up"), dn = css("--down"), dim = css("--dim"), line = css("--line"), S = [css("--s1"), css("--s2"), css("--s3"), css("--s4")];
    const ch = createChart(el, { autoSize: true, layout: { background: { color: "transparent" }, textColor: dim, fontFamily: css("--cond"), panes: { separatorColor: line } }, grid: { vertLines: { color: line + "55" }, horzLines: { color: line + "77" } }, rightPriceScale: { borderColor: line }, timeScale: { borderColor: line, rightOffset: 4 } });
    const T = b.t.map(day), pts = (a: number[]) => a.map((v, i) => (Number.isFinite(v) ? { time: T[i], value: v } : { time: T[i] })) as any;
    const px = ch.addSeries(CandlestickSeries, { upColor: up, downColor: dn, wickUpColor: up, wickDownColor: dn, borderVisible: false }); px.setData(b.t.map((_, i) => ({ time: T[i], open: b.o[i], high: b.h[i], low: b.l[i], close: b.c[i] })));
    const add = (a: number[], c: string, title: string, p = 0, extra = {}) => { const s = ch.addSeries(LineSeries, { color: c, lineWidth: 2, title, priceLineVisible: false, lastValueVisible: !!title, crosshairMarkerVisible: false, ...extra }, p); s.setData(pts(a)); return s; };
    if (overlay === "sma") [20, 50, 200].forEach((n, i) => add(q.sma(b.c, n), S[[2, 0, 1][i]], String(n)));
    if (overlay === "ema") [20, 50].forEach((n, i) => add(q.ema(b.c, n), S[i], "E" + n));
    const band = overlay === "bb" ? q.bollinger(b.c) : overlay === "kc" ? q.keltner(b) : overlay === "dc" ? { ...q.donchian(b), mid: null } : null;
    if (band) { add(band.hi, S[0], ""); if (band.mid) add(band.mid, S[1], "Mid"); add(band.lo, S[0], ""); }
    if (overlay === "st") { const s = q.supertrend(b); add(s.line.map((x, i) => (s.dir[i] > 0 ? x : NaN)), up, ""); add(s.line.map((x, i) => (s.dir[i] < 0 ? x : NaN)), dn, ""); }
    if (overlay === "psar") add(q.psar(b), S[1], "", 0, { lineVisible: false, pointMarkersVisible: true, pointMarkersRadius: 1.6 });
    if (overlay === "ich") { const i = q.ichimoku(b); add(i.conv, S[0], "9"); add(i.base, S[1], "26"); add(i.a, up, "", 0, { lineWidth: 1 }); add(i.b, dn, "", 0, { lineWidth: 1 }); }
    if (overlay === "avwap") add(q.anchoredVwap(b, Math.max(0, b.c.length - (tf === "D" ? 252 : tf === "W" ? 52 : 12))), S[1], "VWAP");
    const lvl = (price: number, title: string, color = dim, style = LineStyle.Dashed) => px.createPriceLine({ price, title, color, lineWidth: 1, lineStyle: style, axisLabelVisible: true });
    if (plan) { lvl(plan.stop, "Stop", dn); lvl(plan.target, "Target", up); }
    marks?.forEach((m) => lvl(m.price, m.name));
    if (fib) { const k = Math.max(0, b.c.length - (tf === "D" ? 252 : tf === "W" ? 52 : 12)), hh = Math.max(...b.h.slice(k)), ll = Math.min(...b.l.slice(k)), rising = b.l.indexOf(ll, k) < b.h.indexOf(hh, k); [0.236, 0.382, 0.5, 0.618].forEach((r) => lvl(rising ? hh - r * (hh - ll) : ll + r * (hh - ll), `${(r * 100).toFixed(1)}%`, S[3], LineStyle.Dotted)); }
    const vol = ch.addSeries(HistogramSeries, { priceFormat: { type: "volume" }, priceLineVisible: false, lastValueVisible: false }, 1); vol.setData(b.t.map((_, i) => ({ time: T[i], value: b.v[i], color: (b.c[i] >= b.o[i] ? up : dn) + "88" })));
    if (pane !== "none") {
      const P = 2, guide = (s: any, v: number) => s.createPriceLine({ price: v, color: dim, lineWidth: 1, lineStyle: LineStyle.Dotted, axisLabelVisible: false });
      if (pane === "macd") { const m = q.macd(b.c); const hs = ch.addSeries(HistogramSeries, { priceLineVisible: false, lastValueVisible: false }, P); hs.setData(m.hist.map((v, i) => (Number.isFinite(v) ? { time: T[i], value: v, color: v >= 0 ? up : dn } : { time: T[i] })) as any); add(m.line, S[0], "MACD", P); add(m.signal, S[1], "Signal", P); }
      else if (pane === "adx") { const a = q.adx(b); const s = add(a.adx, S[0], "ADX", P); add(a.pdi, up, "+DI", P, { lineWidth: 1 }); add(a.ndi, dn, "−DI", P, { lineWidth: 1 }); guide(s, 20); }
      else { const F: Record<string, () => number[]> = { rsi: () => q.rsi(b.c), stoch: () => q.stochRsi(b.c), mfi: () => q.mfi(b), obv: () => q.obv(b), ad: () => q.accDist(b), cci: () => q.cci(b), wr: () => q.williams(b), roc: () => q.roc(b.c), atr: () => q.atr(b), hv: () => q.histVol(b.c).map((x) => 100 * x) }; const s = add(F[pane](), S[0], PANES.find((x) => x[0] === pane)![1], P, pane === "obv" || pane === "ad" ? { priceFormat: { type: "volume" } } : {}); (({ rsi: [30, 70], stoch: [20, 80], mfi: [20, 80], cci: [-100, 100], wr: [-80, -20], roc: [0] }) as any)[pane]?.forEach((v: number) => guide(s, v)); }
    }
    const ps = ch.panes(); ps[0]?.setStretchFactor(6); ps[1]?.setStretchFactor(1.2); ps[2]?.setStretchFactor(2);
    const n = b.t.length, show = range ? Math.ceil(range / (tf === "D" ? 1 : tf === "W" ? 5 : 21)) : n; ch.timeScale().setVisibleLogicalRange({ from: n - show, to: n + 3 });
    return () => ch.remove();
  }, [b, tf, overlay, pane, range, plan, fib, mode, marks]);
  return <div ref={ref} style={{ height: h }} role="img" aria-label="Candlestick price chart with volume and indicators" />;
}
void AreaSeries;

/** Squarified treemap grouped by sector. Colour is the day's move; every tile carries its number. */
export function Heatmap({ items, onPick, h: h0 = 440 }: { items: { id: string; sym: string; group: string; size: number; v: number; title: string }[]; onPick: (id: string) => void; h?: number }) {
  const [ref, w] = useWidth();
  const h = w && w < 420 ? Math.max(h0, items.length * 13) : h0;
  const layout = (xs: { size: number }[], x: number, y: number, W: number, H: number) => {
    const out: number[][] = []; const tot = xs.reduce((a, b) => a + b.size, 0); const a = xs.map((s) => (s.size / tot) * W * H); let i = 0;
    while (i < a.length) { const s = Math.min(W, H); let r = [a[i]], best = Infinity, sum = a[i]; const worst = (r: number[], S: number) => Math.max((s * s * Math.max(...r)) / (S * S), (S * S) / (s * s * Math.min(...r))); best = worst(r, sum);
      while (i + r.length < a.length) { const nx = a[i + r.length], c = worst([...r, nx], sum + nx); if (c > best) break; r.push(nx); sum += nx; best = c; }
      const t = sum / s; let p = 0; for (const v of r) { const len = v / t; out.push(W >= H ? [x, y + p, t, len] : [x + p, y, len, t]); p += len; } if (W >= H) { x += t; W -= t; } else { y += t; H -= t; } i += r.length; }
    return out;
  };
  const gs = Object.entries(Object.groupBy(items, (i) => i.group) as Record<string, typeof items>).map(([name, l]) => ({ name, l: l.sort((a, b) => b.size - a.size), size: l.reduce((a, b) => a + b.size, 0) })).sort((a, b) => b.size - a.size);
  const R = w ? layout(gs, 0, 0, w, h) : [];
  const col = (v: number) => { const k = Math.min(Math.abs(v) / 3, 1), c = v >= 0 ? [10, 122, 82] : [176, 38, 54], g = [70, 82, 104]; return `rgb(${c.map((x, i) => Math.round(g[i] + (x - g[i]) * (0.25 + 0.75 * k))).join(",")})`; };
  const cvd = typeof document !== "undefined" && document.documentElement.dataset.cvd === "on"; const col2 = (v: number) => { const k = Math.min(Math.abs(v) / 3, 1), c = v >= 0 ? [20, 87, 168] : [176, 74, 0], g = [70, 82, 104]; return `rgb(${c.map((x, i) => Math.round(g[i] + (x - g[i]) * (0.25 + 0.75 * k))).join(",")})`; };
  return <div className="heat" ref={ref} style={{ height: h }}>{gs.map((g, i) => { const [x, y, W, H] = R[i] ?? [0, 0, 0, 0], cap = H > 60 && W > 60 ? 20 : 0; if (!W) return null; return <div key={g.name}>{cap > 0 && <span className="cap" style={{ left: x + 3, top: y, width: W - 6 }}>{g.name}</span>}{layout(g.l, x, y + cap, W, H - cap).map(([a, b, c, d], k) => { const t = g.l[k]; return <button key={t.id} title={t.title} aria-label={t.title} onClick={() => onPick(t.id)} style={{ left: a + 1, top: b + 1, width: Math.max(c - 2, 2), height: Math.max(d - 2, 2), background: (cvd ? col2 : col)(t.v) }}>{(() => { const z = Math.min(20, (c - 13) / (t.sym.length * 0.6), Math.sqrt(c * d) / 6); return z >= 8.5 && d > 22 ? <><b style={{ fontSize: Math.max(z, 9), whiteSpace: "nowrap" }}>{t.sym}</b>{c > 42 && d > 44 && <span>{t.v >= 0.05 ? "+" : t.v <= -0.05 ? "−" : ""}{Math.abs(t.v).toFixed(1)}%</span>}</> : null; })()}</button>; })}</div>; })}</div>;
}
