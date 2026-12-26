"use client";
import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { load, nice, pct, save, store, type Meta, type Row, type Stock } from "../lib/data.ts";
import { when } from "../lib/live.ts";

export type Ctx = { meta: Meta; rows: Row[]; market: "ALL" | "US" | "IN"; go: (view: string, id?: string) => void; watch: string[]; toggleWatch: (id: string) => void; mode: string; last: string };
export const App = createContext<Ctx>(null as any);
export const useApp = () => useContext(App);

export function useLoad<T>(name: string | null): { data: T | null; err: string | null } {
  const [s, set] = useState<{ n: string | null; data: T | null; err: string | null }>({ n: null, data: null, err: null });
  useEffect(() => { let on = true; if (name) load<T>(name).then((data) => on && set({ n: name, data, err: null }), (e) => on && set({ n: name, data: null, err: String(e.message) })); return () => { on = false; }; }, [name]);
  return s.n === name ? s : { data: null, err: null };
}
export function useStored<T>(k: string, d: T): [T, (v: T) => void] {
  const [v, set] = useState<T>(() => store.get(k, d));
  return [v, (x) => { set(x); store.set(k, x); }];
}
export const Wait = ({ err }: { err?: string | null }) => <div className="load" role="status">{err ? `This data could not be loaded (${err}). Reload the page to try again.` : "Loading data…"}</div>;

export function Chg({ v, d = 1 }: { v: number | null | undefined; d?: number }) {
  if (v == null || !Number.isFinite(v)) return <span className="dim">n/a</span>;
  const s = +v.toFixed(d);
  return <span className={s > 0 ? "up" : s < 0 ? "down" : "dim"}>{s > 0 ? "▲" : s < 0 ? "▼" : ""} {pct(v, d).replace(/^[+−]/, "")}</span>;
}
export function Sig({ l }: { l: string }) {
  const k = l.includes("BUY") ? "b" : l.includes("SELL") || l === "AVOID" ? "s" : l === "HOLD" ? "" : "n";
  const t = l === "INSUFFICIENT DATA" ? "Not enough data" : l[0] + l.slice(1).toLowerCase();
  return <span className={`sig ${k}`}>{k === "b" ? "▲" : k === "s" ? "▼" : k === "n" ? "?" : "■"} {t}</span>;
}
export function Seg<T extends string>({ v, set, opts, label }: { v: T; set: (v: T) => void; opts: [T, string][]; label: string }) {
  return <div className="seg" role="group" aria-label={label}>{opts.map(([k, n]) => <button key={k} aria-pressed={v === k} onClick={() => set(k)}>{n}</button>)}</div>;
}
export const HORIZONS: [string, string][] = [["swing", "Swing"], ["balanced", "Balanced"], ["long", "Long term"]];
export function Slider({ label, v, set, min, max, step = 1, f = String }: { label: string; v: number; set: (n: number) => void; min: number; max: number; step?: number; f?: (n: number) => string }) {
  return <label className="field"><span className="r"><span>{label}</span><output>{f(v)}</output></span><input type="range" min={min} max={max} step={step} value={v} onChange={(e) => set(+e.target.value)} /></label>;
}
export function Num({ label, v, set, min = 0, step = "any" }: { label: string; v: number; set: (n: number) => void; min?: number; step?: number | "any" }) {
  const [t, st] = useState(String(v)); useEffect(() => { st((x) => (+x === v ? x : String(v))); }, [v]);
  return <label className="field"><span>{label}</span><input type="number" inputMode="decimal" min={min} step={step} value={t} onChange={(e) => { st(e.target.value); if (e.target.value !== "" && Number.isFinite(+e.target.value) && +e.target.value >= min) set(+e.target.value); }} /></label>;
}
export function Pick({ id, set, market, label = "Stock" }: { id: string; set: (id: string) => void; market?: "US" | "IN"; label?: string }) {
  const { rows } = useApp();
  return <label className="field" style={{ minWidth: 220 }}><span>{label}</span><select value={id} onChange={(e) => set(e.target.value)}>{(["US", "IN"] as const).filter((m) => !market || m === market).map((m) => <optgroup key={m} label={m === "US" ? "United States" : "India"}>{rows.filter((r) => r.market === m).map((r) => <option key={r.id} value={r.id}>{r.sym} · {r.name}</option>)}</optgroup>)}</select></label>;
}
export function SaveBtn({ name, make, children }: { name: string; make: () => string; children: ReactNode }) {
  const [s, set] = useState("");
  return <button className="btn" onClick={async () => { set(await save(name, make())); setTimeout(() => set(""), 2500); }}>{s || children}</button>;
}
export type Col<T> = { k: string; h: string; num?: boolean; v: (r: T) => number | string | null | undefined; r?: (r: T) => ReactNode };
export function Table<T>({ cols, rows, id, sort, limit = 60 }: { cols: Col<T>[]; rows: T[]; id: (r: T) => string; sort?: [string, 1 | -1]; limit?: number }) {
  const [s, set] = useState(sort); const [n, more] = useState(limit);
  const c = cols.find((x) => x.k === s?.[0]);
  const sorted = c ? [...rows].sort((a, b) => { const x = c.v(a), y = c.v(b); if (x == null || Number.isNaN(x)) return 1; if (y == null || Number.isNaN(y)) return -1; return (x < y ? -1 : x > y ? 1 : 0) * s![1]; }) : rows;
  return <><div className="scroll"><table><thead><tr>{cols.map((x) => <th key={x.k} className={x.num ? "num" : ""} aria-sort={s?.[0] === x.k ? (s[1] > 0 ? "ascending" : "descending") : undefined}><button onClick={() => set([x.k, s?.[0] === x.k ? (-s[1] as 1) : x.num ? -1 : 1])}>{x.h}{s?.[0] === x.k ? (s[1] > 0 ? " ↑" : " ↓") : ""}</button></th>)}</tr></thead>
    <tbody>{sorted.slice(0, n).map((r) => <tr key={id(r)}>{cols.map((x) => <td key={x.k} className={x.num ? "num" : ""}>{x.r ? x.r(r) : x.v(r) ?? <span className="dim">n/a</span>}</td>)}</tr>)}</tbody></table></div>
    {rows.length > n && <div><button className="btn" onClick={() => more(n + 100)}>Show more ({rows.length - n} left)</button></div>}</>;
}
export function Stat({ k, v, note }: { k: string; v: ReactNode; note?: string }) { return <div><dt>{k}</dt><dd>{v}</dd>{note && <span className="dim sm">{note}</span>}</div>; }
export const asOf = (r: Row) => (r.live ? when(r.live) : `End of day, ${nice(r.date)}`);

/** Theme colours for canvas charts. */
export const css = (v: string) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
export function useWidth() { const ref = useRef<HTMLDivElement>(null); const [w, set] = useState(0); useEffect(() => { const el = ref.current!; const ro = new ResizeObserver(() => set(el.clientWidth)); ro.observe(el); return () => ro.disconnect(); }, []); return [ref, w] as const; }
export function useStocks(ids: string[]) { const key = ids.join(","); const [s, set] = useState<{ key: string; data: Record<string, Stock> }>({ key: "?", data: {} }); useEffect(() => { let on = true; const l = key ? key.split(",") : []; Promise.all(l.map((i) => load<Stock>("stock/" + i).catch(() => null))).then((r) => on && set({ key, data: Object.fromEntries(l.map((i, k) => [i, r[k]]).filter((x) => x[1])) as any })); return () => { on = false; }; }, [key]); return s.key === key ? s.data : null; }
