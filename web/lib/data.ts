import type { Bars } from "./quant.ts";
export type Sig = [label: string, score: number | null, completeness: number];
export type Check = { name: string; value: number | null; unit: string; score: number | null; note: string };
export type Pillar = { score: number | null; checks: Check[] };
export type Row = { id: string; sym: string; name: string; sector: string; market: "US" | "IN"; ccy: string; last: number; date: string; r1d: number; r5d: number; r1m: number; r3m: number; r6m: number; r1y: number | null; rvol: number; adv: number; hi52: number; lo52: number; rsi: number; vol: number; d50: number; d200: number; beta: number; pe: number | null; eps: number | null; mcap: number | null; flag: string | null; live?: number; sig: Record<string, Sig>; pil: Record<string, number | null> };
export type Plan = { price: number; entry: [number, number]; stop: number; target: number; basis: string; atr: number; rr: number; support: number; resistance: number; invalidation: string };
export type Signal = { horizon: string; holding: string; score: number | null; completeness: number; missing: string[]; vetoes: string[]; plan: Plan | null; label: string; raw: string | null; reason: string | null; note?: string };
export type Fund = { revenue: number; op_income: number | null; net_income: number; assets: number; equity: number; ocf: number; shares: number; eps: number; fy: string; filed: string; url: string; industry: string; metrics: Record<string, { v: number | null; pct: number | null }>; statements?: Record<string, (number | null)[]> & { fy: string[] } };
export type Stock = { row: Row; pillars: Record<string, Pillar>; signals: Record<string, Signal>; pe: { pe: number; p25: number; p50: number; p75: number; n: number; eps: number } | null; fund: Fund | null; eps: { t: number[]; eps: number[]; pe: number[] } | null; bars: Bars };
export type Series = { name: string; unit: string; src: string; t: number[]; v: number[] };
export type Index = { name: string; group: string; unit: string; freq: string; src: string; last: number; date: string; chg: number; m1: number; m3: number; y1: number; prev: number; spark: number[] };
export type Meta = { built: string; as_of: string; inr: number; edgar: boolean; sources: { id: string; name: string; url: string; assets: string; freq: string; licence: string; redistribution: string; fallback: string; latest: string | null }[]; pillars: Record<string, string>; weights: Record<string, Record<string, number>>; thresholds: [number, string][]; min_completeness: number; holding: Record<string, string> };

const cache = new Map<string, Promise<any>>();
export function load<T = any>(name: string): Promise<T> {
  if (!cache.has(name)) {
    const p = fetch(`./data/${name}.json`).then((r) => { if (!r.ok) throw new Error(`${name}: ${r.status}`); return r.json(); });
    p.catch(() => cache.delete(name)); cache.set(name, p);
  }
  return cache.get(name)!;
}
export const day = (n: number) => `${Math.floor(n / 1e4)}-${String(Math.floor(n / 100) % 100).padStart(2, "0")}-${String(n % 100).padStart(2, "0")}`;
const M = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const nice = (d: string | number | null | undefined) => { if (!d) return "n/a"; const s = typeof d === "number" ? day(d) : d; return `${+s.slice(8, 10)} ${M[+s.slice(5, 7) - 1]} ${s.slice(0, 4)}`; };
export const sym = (c: string) => (c === "INR" ? "₹" : "$");
export const fx = (x: number | null | undefined, d = 2) => (x == null || !Number.isFinite(x) ? "n/a" : (+x.toFixed(d) || 0).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }).replace("-", "−"));
export const money = (x: number | null | undefined, c = "USD") => (x == null || !Number.isFinite(x) ? "n/a" : (x < 0 ? "−" : "") + sym(c) + fx(Math.abs(x)));
export const pct = (x: number | null | undefined, d = 1) => (x == null || !Number.isFinite(x) ? "n/a" : `${+x.toFixed(d) > 0 ? "+" : +x.toFixed(d) < 0 ? "−" : ""}${fx(Math.abs(x), d)}%`);
export const compact = (x: number | null | undefined, c = "") => { if (x == null || !Number.isFinite(x)) return "n/a"; const a = Math.abs(x), [k, u] = a >= 1e12 ? [1e12, "tn"] : a >= 1e9 ? [1e9, "bn"] : a >= 1e6 ? [1e6, "m"] : [1, ""]; return `${x < 0 ? "−" : ""}${c}${fx(a / k, u ? (a / k >= 100 ? 0 : 1) : 0)}${u}`; };
export const store = {
  get<T>(k: string, d: T): T { try { const s = localStorage.getItem("alpha." + k); return s ? JSON.parse(s) : d; } catch { return d; } },
  set(k: string, v: unknown) { try { localStorage.setItem("alpha." + k, JSON.stringify(v)); } catch { /* storage can be unavailable */ } },
};
declare global { interface Window { claude?: any } }
/** Saves a file; returns a short status for the button. */
export async function save(filename: string, data: string): Promise<string> {
  try {
    if (window.claude?.use) { const d = await window.claude.use("downloads"); if (d) { await d.save({ filename, data }); return "Saved"; } await navigator.clipboard.writeText(data); return "Copied"; }
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([data], { type: "text/plain" })); a.download = filename; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000); return "Saved";
  } catch { return "Not saved"; }
}
export const toCsv = (head: string[], rows: (string | number | null | undefined)[][]) => [head, ...rows].map((r) => r.map((v) => { let s = v == null ? "" : String(v); if (typeof v === "string" && /^[=+\-@]/.test(s)) s = "'" + s; return /[",\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s; }).join(",")).join("\n");
