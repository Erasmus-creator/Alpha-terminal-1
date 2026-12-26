// Pure rules behind the "Should I buy?" page, kept apart from the screen so they can be tested.
export type Decision = { id: string; sym: string; market: "US" | "IN"; ccy: string; kind: "bought" | "passed"; at: string; price: number; shares: number; stop: number; bench: number | null; why: string; wrong: string; horizon: string; warnings: string[]; closed?: { at: string; price: number; bench: number | null } };
export const ENOUGH = 30;
export type Size = { shares: number; cost: number; loss: number; limit: "risk" | "size" | "none" };
/** Shares such that hitting the stop loses at most risk% of the account, and the position stays within max% of it. */
export function sizeFor(account: number, riskPct: number, maxPct: number, price: number, stop: number): Size {
  const gap = price - stop;
  if (!(account > 0 && price > 0 && gap > 0 && stop >= 0)) return { shares: 0, cost: 0, loss: 0, limit: "none" };
  const a = Math.floor((account * riskPct) / 100 / gap + 1e-9), b = Math.floor((account * maxPct) / 100 / price + 1e-9), shares = Math.min(a, b);
  return { shares, cost: shares * price, loss: shares * gap, limit: a <= b ? "risk" : "size" };
}
export type Result = { ret: number; bench: number | null; edge: number | null };
export function result(d: Decision, now: number, benchNow: number | null): Result {
  const end = d.closed?.price ?? now, b1 = d.closed ? d.closed.bench : benchNow, ret = end / d.price - 1, bench = d.bench && b1 ? b1 / d.bench - 1 : null;
  return { ret, bench, edge: bench == null ? null : ret - bench };
}
export function summary(edges: number[]) {
  const n = edges.length; if (!n) return { n, mean: 0, wins: 0, t: null as number | null };
  const mean = edges.reduce((a, b) => a + b, 0) / n, sd = n > 1 ? Math.sqrt(edges.reduce((a, b) => a + (b - mean) ** 2, 0) / (n - 1)) : 0;
  return { n, mean, wins: edges.filter((e) => e > 0).length, t: sd > 0 ? mean / (sd / Math.sqrt(n)) : null };
}
export function verdict(s: { n: number; mean: number; t: number | null }) {
  if (!s.n) return "Nothing to compare yet";
  if (s.n < ENOUGH) return `Too early to tell: ${s.n} of ${ENOUGH} purchases`;
  if (s.t != null && s.t >= 2) return "Your picks are ahead of the index by more than luck would usually explain";
  if (s.t != null && s.t <= -2) return "Your picks are behind the index by more than luck would usually explain";
  return "No clear difference from simply buying the index";
}
/** Adds a purchase to the holdings, averaging the cost when the stock is already held. A cost of 0 means unknown. */
export function addHolding<T extends { id: string; qty: number; cost: number }>(h: T[], id: string, qty: number, cost: number) {
  const o = h.find((x) => x.id === id); if (!o) return [...h, { id, qty, cost }];
  return h.map((x) => (x.id === id ? { ...x, qty: x.qty + qty, cost: x.cost ? (x.cost * x.qty + cost * qty) / (x.qty + qty) : 0 } : x));
}
export function parseBackup(text: string): Decision[] | null {
  try { const a = JSON.parse(text); if (!Array.isArray(a)) return null; const ok = a.filter((d) => d && typeof d.id === "string" && typeof d.sym === "string" && (d.kind === "bought" || d.kind === "passed") && !Number.isNaN(Date.parse(d.at)) && d.price > 0 && (d.market === "US" || d.market === "IN")); return ok.length || !a.length ? ok.map((d) => ({ ...d, why: String(d.why ?? ""), wrong: String(d.wrong ?? ""), warnings: Array.isArray(d.warnings) ? d.warnings.map(String) : [], shares: +d.shares || 0, stop: +d.stop || 0, bench: d.bench > 0 ? +d.bench : null })) : null; } catch { return null; }
}
