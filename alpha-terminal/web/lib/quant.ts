// Browser port of the Python engine. engine/tests/test_parity.py checks both give the same numbers.
export type Bars = { t: number[]; o: number[]; h: number[]; l: number[]; c: number[]; v: number[] };
type A = number[];
const N = NaN;
const max = (a: A, i: number, j: number) => { let m = -Infinity; for (let k = i; k <= j; k++) if (a[k] > m) m = a[k]; return m; };
const min = (a: A, i: number, j: number) => { let m = Infinity; for (let k = i; k <= j; k++) if (a[k] < m) m = a[k]; return m; };
const sum = (a: A) => a.reduce((x, y) => x + y, 0);
export const mean = (a: A) => sum(a) / a.length;
export const std = (a: A, dd = 1) => { const m = mean(a); return Math.sqrt(a.reduce((s, x) => s + (x - m) ** 2, 0) / (a.length - dd)); };
export const quantile = (a: A, q: number) => { const s = [...a].sort((x, y) => x - y), p = q * (s.length - 1), i = Math.floor(p); return s[i] + (p - i) * ((s[i + 1] ?? s[i]) - s[i]); };
const roll = (a: A, n: number, f: (w: A) => number) => a.map((_, i) => { if (i < n - 1) return N; const w = a.slice(i - n + 1, i + 1); return w.some(Number.isNaN) ? N : f(w); });

export const sma = (a: A, n: number) => roll(a, n, mean);
function seeded(a: A, n: number, k: number): A {
  const out = a.map(() => N), s = a.findIndex((x) => !Number.isNaN(x));
  if (s < 0 || a.length - s < n) return out;
  let y = mean(a.slice(s, s + n)); out[s + n - 1] = y;
  for (let i = s + n; i < a.length; i++) { y += k * (a[i] - y); out[i] = y; }
  return out;
}
export const ema = (a: A, n: number) => seeded(a, n, 2 / (n + 1));
export const wilder = (a: A, n: number) => seeded(a, n, 1 / n);
export const wma = (a: A, n: number) => roll(a, n, (w) => sum(w.map((x, i) => x * (i + 1))) / ((n * (n + 1)) / 2));
const diff = (a: A) => a.map((x, i) => (i ? x - a[i - 1] : N));
export function rsi(c: A, n = 14): A {
  const d = diff(c), pos = (s: number) => d.map((x) => (Number.isNaN(x) ? N : Math.max(s * x, 0)));
  const u = wilder(pos(1), n), w = wilder(pos(-1), n);
  return u.map((x, i) => (Number.isNaN(x) ? N : w[i] === 0 ? (x > 0 ? 100 : 50) : 100 - 100 / (1 + x / w[i])));
}
export function macd(c: A, f = 12, s = 26, g = 9) {
  const a = ema(c, f), b = ema(c, s), line = a.map((x, i) => x - b[i]), signal = ema(line, g);
  return { line, signal, hist: line.map((x, i) => x - signal[i]) };
}
export const trueRange = (b: Bars) => b.c.map((_, i) => (i ? Math.max(b.h[i] - b.l[i], Math.abs(b.h[i] - b.c[i - 1]), Math.abs(b.l[i] - b.c[i - 1])) : N));
export const atr = (b: Bars, n = 14) => wilder(trueRange(b), n);
export function adx(b: Bars, n = 14) {
  const up = diff(b.h), dn = diff(b.l).map((x) => -x), a = atr(b, n);
  const p = wilder(up.map((u, i) => (Number.isNaN(u) ? N : u > dn[i] && u > 0 ? u : 0)), n);
  const m = wilder(dn.map((d, i) => (Number.isNaN(d) ? N : d > up[i] && d > 0 ? d : 0)), n);
  const pdi = p.map((x, i) => (100 * x) / a[i]), ndi = m.map((x, i) => (100 * x) / a[i]);
  const dx = pdi.map((x, i) => (Number.isNaN(x) ? N : x + ndi[i] > 0 ? (100 * Math.abs(x - ndi[i])) / (x + ndi[i]) : 0));
  return { adx: wilder(dx, n), pdi, ndi };
}
export function bollinger(c: A, n = 20, k = 2) {
  const m = sma(c, n), s = roll(c, n, (w) => std(w, 0));
  return { lo: m.map((x, i) => x - k * s[i]), mid: m, hi: m.map((x, i) => x + k * s[i]) };
}
export function keltner(b: Bars, n = 20, k = 2) {
  const m = ema(b.c, n), a = atr(b, n);
  return { lo: m.map((x, i) => x - k * a[i]), mid: m, hi: m.map((x, i) => x + k * a[i]) };
}
export const donchian = (b: Bars, n = 20) => ({ lo: b.l.map((_, i) => (i < n - 1 ? N : min(b.l, i - n + 1, i))), hi: b.h.map((_, i) => (i < n - 1 ? N : max(b.h, i - n + 1, i))) });
export const stochRsi = (c: A, n = 14) => roll(rsi(c, n), n, (w) => { const lo = Math.min(...w), hi = Math.max(...w); return hi > lo ? (100 * (w[n - 1] - lo)) / (hi - lo) : N; });
export const roc = (c: A, n = 12) => c.map((x, i) => (i < n ? N : 100 * (x / c[i - n] - 1)));
const typical = (b: Bars) => b.c.map((c, i) => (b.h[i] + b.l[i] + c) / 3);
export const cci = (b: Bars, n = 20) => roll(typical(b), n, (w) => { const m = mean(w), d = mean(w.map((x) => Math.abs(x - m))); return d > 0 ? (w[n - 1] - m) / (0.015 * d) : N; });
export function williams(b: Bars, n = 14) { const d = donchian(b, n); return b.c.map((c, i) => (d.hi[i] > d.lo[i] ? (-100 * (d.hi[i] - c)) / (d.hi[i] - d.lo[i]) : N)); }
export function obv(b: Bars) { let s = 0; return b.c.map((c, i) => (s += i ? Math.sign(c - b.c[i - 1]) * b.v[i] : 0)); }
export function accDist(b: Bars) { let s = 0; return b.c.map((c, i) => { const r = b.h[i] - b.l[i]; return (s += r > 0 ? ((2 * c - b.h[i] - b.l[i]) / r) * b.v[i] : 0); }); }
export function mfi(b: Bars, n = 14) {
  const tp = typical(b);
  return tp.map((_, i) => { if (i < n) return N; let p = 0, m = 0; for (let k = i - n + 1; k <= i; k++) { const f = tp[k] * b.v[k]; if (tp[k] > tp[k - 1]) p += f; else if (tp[k] < tp[k - 1]) m += f; } return p + m > 0 ? (100 * p) / (p + m) : N; });
}
export function anchoredVwap(b: Bars, start: number) { const tp = typical(b); let pv = 0, v = 0; return tp.map((x, i) => { if (i < start) return N; pv += x * b.v[i]; v += b.v[i]; return v ? pv / v : N; }); }
export const histVol = (c: A, n = 20) => { const lr = c.map((x, i) => (i ? Math.log(x / c[i - 1]) : N)); return roll(lr, n, (w) => std(w) * Math.sqrt(252)); };
export function supertrend(b: Bars, n = 10, k = 3) {
  const a = atr(b, n), line = b.c.map(() => N), dir = b.c.map(() => 0);
  let ub = N, lb = N, d = 1;
  for (let i = 0; i < b.c.length; i++) {
    if (Number.isNaN(a[i])) continue;
    const mid = (b.h[i] + b.l[i]) / 2; let u = mid + k * a[i], l = mid - k * a[i];
    if (!Number.isNaN(ub)) { u = u < ub || b.c[i - 1] > ub ? u : ub; l = l > lb || b.c[i - 1] < lb ? l : lb; d = b.c[i] > ub ? 1 : b.c[i] < lb ? -1 : d; }
    ub = u; lb = l; line[i] = d > 0 ? lb : ub; dir[i] = d;
  }
  return { line, dir };
}
export function psar(b: Bars, step = 0.02, cap = 0.2): A {
  const { h, l } = b, out = h.map(() => N); if (h.length < 2) return out;
  let up = h[1] >= h[0], sar = up ? l[0] : h[0], ep = up ? h[1] : l[1], af = step; out[1] = sar;
  for (let i = 2; i < h.length; i++) {
    sar += af * (ep - sar);
    if (up) { sar = Math.min(sar, l[i - 1], l[i - 2]); if (l[i] < sar) { up = false; sar = ep; ep = l[i]; af = step; } else if (h[i] > ep) { ep = h[i]; af = Math.min(af + step, cap); } }
    else { sar = Math.max(sar, h[i - 1], h[i - 2]); if (h[i] > sar) { up = true; sar = ep; ep = h[i]; af = step; } else if (l[i] < ep) { ep = l[i]; af = Math.min(af + step, cap); } }
    out[i] = sar;
  }
  return out;
}
export function ichimoku(b: Bars) {
  const mid = (n: number) => { const d = donchian(b, n); return d.hi.map((x, i) => (x + d.lo[i]) / 2); }, shift = (a: A) => a.map((_, i) => (i < 26 ? N : a[i - 26]));
  const conv = mid(9), base = mid(26);
  return { conv, base, a: shift(conv.map((x, i) => (x + base[i]) / 2)), b: shift(mid(52)) };
}

// ---------- statistics ----------
export const returns = (c: A) => c.slice(1).map((x, i) => x / c[i] - 1);
export function drawdown(eq: A) { let m = -Infinity; return eq.map((x) => { m = Math.max(m, x); return x / m - 1; }); }
export type Perf = { total: number; cagr: number; vol: number; sharpe: number | null; sortino: number | null; maxdd: number; calmar: number | null; beta?: number | null; alpha?: number | null };
export function performance(r: A, bench?: A, P = 252): Perf {
  let e = 1; const eq = r.map((x) => (e *= 1 + x)), dd = Math.min(...drawdown([1, ...eq]));
  const cagr = e > 0 ? e ** (P / r.length) - 1 : -1, sd = std(r), m = mean(r), dn = Math.sqrt(mean(r.map((x) => Math.min(x, 0) ** 2)));
  const o: Perf = { total: e - 1, cagr, vol: sd * Math.sqrt(P), sharpe: sd > 0 ? (m / sd) * Math.sqrt(P) : null, sortino: dn > 0 ? (m / dn) * Math.sqrt(P) : null, maxdd: dd, calmar: dd < 0 ? cagr / -dd : null };
  if (bench) { const mb = mean(bench), v = std(bench) ** 2; o.beta = v > 0 ? sum(r.map((x, i) => (x - m) * (bench[i] - mb))) / (r.length - 1) / v : null; o.alpha = o.beta == null ? null : (m - o.beta * mb) * P; }
  return o;
}
export function varCvar(r: A, level = 0.95) { const q = quantile(r, 1 - level); return { var: -q, cvar: -mean(r.filter((x) => x <= q)) }; }
export function correlation(a: A, b: A) { const x = mean(a), y = mean(b); return sum(a.map((v, i) => (v - x) * (b[i] - y))) / ((a.length - 1) * std(a) * std(b)); }

// ---------- backtest ----------
export type Params = Record<string, number>;
export type Trade = { i0: number; i1: number; entry: number; exit: number; ret: number; why: string };
export const STRATEGIES: Record<string, { name: string; idea: string; entry: string; exit: string; weak: string; params: [string, string, number, number, number][] }> = {
  sma: { name: "Moving-average trend", idea: "Trend following: hold while the short average is above the long one.", entry: "Fast average closes above slow", exit: "Fast average closes below slow", weak: "Gives back gains in sideways markets", params: [["fast", "Fast average (days)", 50, 5, 100], ["slow", "Slow average (days)", 200, 20, 300]] },
  breakout: { name: "Channel breakout", idea: "Buy new highs and leave on new lows, as trend-following funds have done for decades.", entry: "Close above the prior entry-window high", exit: "Close below the prior exit-window low", weak: "Many small losses between large wins", params: [["entry", "Entry window (days)", 55, 10, 252], ["exit", "Exit window (days)", 20, 5, 126]] },
  rsi: { name: "RSI mean reversion", idea: "Buy short-term weakness and sell the rebound.", entry: "RSI falls below the entry level", exit: "RSI rises above the exit level", weak: "Keeps buying into genuine collapses", params: [["low", "Enter below RSI", 30, 10, 45], ["high", "Exit above RSI", 55, 46, 85]] },
  macd: { name: "MACD momentum", idea: "Hold while short-term momentum is accelerating.", entry: "MACD histogram turns positive", exit: "MACD histogram turns negative", weak: "Trades often, so costs matter", params: [] },
  momentum: { name: "Time-series momentum", idea: "Hold when the price is above where it was some months ago.", entry: "Price above its level N days ago", exit: "Price below its level N days ago", weak: "Slow to react to sudden reversals", params: [["lookback", "Lookback (days)", 252, 20, 504]] },
  buyhold: { name: "Buy and hold", idea: "The benchmark every strategy has to beat.", entry: "First day", exit: "Never", weak: "Takes every drawdown in full", params: [] },
};
export function signals(b: Bars, s: string, p: Params): A {
  const c = b.c, n = c.length;
  if (s === "buyhold") return c.map(() => 1);
  if (s === "sma") { const f = sma(c, p.fast), g = sma(c, p.slow); return f.map((x, i) => (x > g[i] ? 1 : 0)); }
  if (s === "macd") return macd(c).hist.map((x) => (x > 0 ? 1 : 0));
  if (s === "momentum") return c.map((x, i) => (i >= p.lookback && x > c[i - p.lookback] ? 1 : 0));
  const r = s === "rsi" ? rsi(c) : [];
  let pos = 0;
  return c.map((x, i) => {
    const enter = s === "rsi" ? r[i] < p.low : i >= p.entry && x > max(b.h, i - p.entry, i - 1);
    const leave = s === "rsi" ? r[i] > p.high : i >= p.exit && x < min(b.l, i - p.exit, i - 1);
    if (pos && leave) pos = 0; else if (!pos && enter) pos = 1;
    return pos;
  });
}
export function backtest(b: Bars, s: string, p: Params, costBps = 5, slipBps = 5, stopAtr = 0, start = 0) {
  const want = signals(b, s, p), a = atr(b), fee = (costBps + slipBps) / 1e4, eq: A = [], trades: Trade[] = [];
  let cash = 1, sh = 0, stop = 0, entry = 0, ei = 0, blocked = false;
  const close = (px: number, i: number, why: string) => { cash = sh * px * (1 - fee); trades.push({ i0: ei, i1: i, entry, exit: px, ret: (px * (1 - fee)) / (entry * (1 + fee)) - 1, why }); sh = 0; };
  for (let i = start; i < b.c.length; i++) {
    const sig = i > start ? want[i - 1] : 0;
    if (!sig) blocked = false;
    if (sh && !sig) close(b.o[i], i, "signal");
    else if (!sh && sig && !blocked) { entry = b.o[i]; ei = i; sh = cash / (b.o[i] * (1 + fee)); cash = 0; stop = stopAtr && !Number.isNaN(a[i - 1]) ? b.o[i] - stopAtr * a[i - 1] : 0; }
    if (sh && stop && b.l[i] <= stop) { close(Math.min(b.o[i], stop), i, "stop"); blocked = true; }
    eq.push(cash + sh * b.c[i]);
  }
  const ret = eq.map((x, i) => x / (i ? eq[i - 1] : 1) - 1), last = b.c.length - 1;
  const br = b.c.slice(start).map((x, i) => x / (i ? b.c[start + i - 1] : b.o[start]) - 1);
  if (sh) trades.push({ i0: ei, i1: last, entry, exit: b.c[last], ret: b.c[last] / (entry * (1 + fee)) - 1, why: "open" });
  let e = 1; const bench = br.map((x) => (e *= 1 + x));
  return { equity: eq, ret, benchRet: br, bench, trades, stats: performance(ret, br), ts: tradeStats(trades) };
}
export function tradeStats(t: Trade[]) {
  const r = t.filter((x) => x.why !== "open").map((x) => x.ret), w = r.filter((x) => x > 0), l = r.filter((x) => x <= 0);
  return { n: r.length, win: r.length ? w.length / r.length : null, avgWin: w.length ? mean(w) : null, avgLoss: l.length ? mean(l) : null, expectancy: r.length ? mean(r) : null, pf: l.length && sum(l) < 0 ? sum(w) / -sum(l) : null };
}

// ---------- valuation ----------
export type DcfIn = { revenue: number; growth: number; margin: number; tax: number; reinvest: number; wacc: number; tg: number; shares: number; netDebt: number; years?: number };
export function dcf(q: DcfIn) {
  const Y = q.years ?? 10, half = Math.floor(Y / 2); let pv = 0, rev = q.revenue, fcf = 0; const rows: { y: number; g: number; rev: number; fcf: number }[] = [];
  if (q.wacc <= q.tg) return null;
  for (let y = 1; y <= Y; y++) { const g = y <= half ? q.growth : q.growth + ((q.tg - q.growth) * (y - half)) / (Y - half); rev *= 1 + g; fcf = rev * q.margin * (1 - q.tax) * (1 - q.reinvest); pv += fcf / (1 + q.wacc) ** y; rows.push({ y, g, rev, fcf }); }
  const tv = (fcf * (1 + q.tg)) / (q.wacc - q.tg) / (1 + q.wacc) ** Y, ev = pv + tv;
  return { ev, equity: ev - q.netDebt, perShare: (ev - q.netDebt) / q.shares, tvShare: tv / ev, rows };
}
export function reverseDcf(price: number, q: DcfIn): number | null {
  const f = (g: number) => (dcf({ ...q, growth: g })?.perShare ?? N) - price; let lo = -0.3, hi = 0.8;
  if (!(f(lo) <= 0 && f(hi) >= 0)) return null;
  for (let i = 0; i < 80; i++) { const m = (lo + hi) / 2; if (f(m) < 0) lo = m; else hi = m; }
  return (lo + hi) / 2;
}
export function residualIncome(book: number, roe: number, ke: number, payout: number, shares: number, Y = 10) {
  let pv = 0, b = book; for (let y = 1; y <= Y; y++) { const r = roe + ((ke - roe) * (y - 1)) / (Y - 1); pv += (b * (r - ke)) / (1 + ke) ** y; b += b * r * (1 - payout); }
  return (book + pv) / shares;
}

// ---------- simulation ----------
export function rng(seed: number) { let a = seed >>> 0; return () => { a = (a + 0x6d2b79f5) >>> 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
/** Block bootstrap of historical daily returns: keeps fat tails and some volatility clustering. */
export function monteCarlo(r: A, days: number, paths = 2000, block = 10, seed = 7) {
  const rand = rng(seed), at = Math.max(1, Math.round(days / 40)), grid: number[] = []; for (let d = 0; d <= days; d += at) grid.push(d); if (grid[grid.length - 1] !== days) grid.push(days);
  const cols: A[] = grid.map(() => []), mdd: A = [];
  for (let p = 0; p < paths; p++) {
    let e = 1, pk = 1, dd = 0, k = 0, s = 0, g = 0;
    for (let d = 0; d <= days; d++) { if (d) { if (k === 0) { s = Math.floor(rand() * (r.length - block)); k = block; } e *= 1 + r[s + block - k]; k--; pk = Math.max(pk, e); dd = Math.min(dd, e / pk - 1); } if (d === grid[g]) { cols[g].push(e); g++; } }
    mdd.push(dd);
  }
  const end = cols[cols.length - 1];
  return { grid, bands: [0.05, 0.25, 0.5, 0.75, 0.95].map((q) => cols.map((c) => quantile(c, q))), loss: end.filter((x) => x < 1).length / paths, p5: quantile(end, 0.05), p50: quantile(end, 0.5), p95: quantile(end, 0.95), mdd: quantile(mdd, 0.5), mdd5: quantile(mdd, 0.05) };
}

// ---------- composite score ----------
export function composite(pil: Record<string, number | null | undefined>, w: Record<string, number>) {
  let s = 0, have = 0, tot = 0; for (const k in w) { tot += w[k]; const v = pil[k]; if (w[k] && v != null) { s += v * w[k]; have += w[k]; } }
  return { score: have ? s / have : null, completeness: tot ? have / tot : 0 };
}
