"use client";
// Live US prices with the visitor's own free Finnhub key. The key is kept in this browser and sent only to Finnhub.
import { useEffect, useSyncExternalStore } from "react";
import { store } from "./data.ts";

export type Quote = { p: number; pc: number; t: number };          // last price, previous close, time in ms
export type LiveState = { status: "off" | "connecting" | "on" | "retrying" | "badkey"; q: Record<string, Quote>; ticks: Record<string, [number, number][]> };
export const FRESH = 120_000;                                      // a trade older than two minutes is not called live
const off: LiveState = { status: "off", q: {}, ticks: {} };
let state = off, ws: WebSocket | null = null, run = 0, dirty = false, timer: ReturnType<typeof setInterval> | undefined;
const subs = new Set<() => void>();
const emit = (x: Partial<LiveState>) => { state = { ...state, ...x }; subs.forEach((f) => f()); };
export const getKey = () => store.get<string>("finnhub", "");
export const available = () => typeof window !== "undefined" && !window.claude;   // claude.ai pages may not open outside connections
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

function trade(s: string, p: number, t: number) {
  const o = state.q[s]; if (!(p > 0) || (o && t < o.t)) return;
  state.q[s] = { p, t, pc: o?.pc ?? NaN };
  const k = (state.ticks[s] ??= []); if (k.length && t - k[k.length - 1][0] < 1000) k[k.length - 1] = [t, p]; else k.push([t, p]);
  if (k.length > 900) k.splice(0, k.length - 900);
  dirty = true;
}
export function start(key: string, symbols: string[]) {
  stop(); const me = ++run; store.set("finnhub", key); emit({ status: "connecting", q: {}, ticks: {} });
  timer = setInterval(() => { if (dirty) { dirty = false; emit({ q: { ...state.q } }); } }, 1000);
  (async () => {            // previous close and last price; about 40 a minute, under the free limit of 60
    for (const s of symbols) {
      if (run !== me) return;
      try {
        const r = await fetch(`https://finnhub.io/api/v1/quote?symbol=${encodeURIComponent(s)}&token=${encodeURIComponent(key)}`);
        if (run !== me) return;
        if (r.status === 401 || r.status === 403) { stop(); emit({ status: "badkey" }); return; }
        if (r.status === 429) await wait(20_000);
        else if (r.ok) { const j = await r.json(), o = state.q[s]; if (j.c > 0 && j.pc > 0) { state.q[s] = o ? { ...o, pc: j.pc } : { p: j.c, pc: j.pc, t: j.t * 1000 }; dirty = true; } }
      } catch { /* the stream still works without it */ }
      await wait(symbols.indexOf(s) < 10 ? 150 : 1500);
    }
  })();
  let tries = 0;
  const open = () => {
    if (run !== me) return;
    const w = (ws = new WebSocket(`wss://ws.finnhub.io?token=${encodeURIComponent(key)}`));
    w.onopen = () => { if (run !== me) return w.close(); tries = 0; symbols.forEach((s) => w.send(JSON.stringify({ type: "subscribe", symbol: s }))); emit({ status: "on" }); };
    w.onmessage = (e) => { try { const m = JSON.parse(e.data); if (m.type === "trade") m.data.forEach((d: any) => trade(d.s, d.p, d.t)); } catch { /* ignore a malformed message */ } };
    w.onclose = () => { if (run !== me) return; emit({ status: "retrying" }); setTimeout(open, Math.min(60_000, 2000 * 2 ** tries++)); };
  };
  open();
}
export function stop() { run++; clearInterval(timer); const w = ws; ws = null; try { w?.close(); } catch { /* already closed */ } dirty = false; emit(off); state = { ...off, q: {}, ticks: {} }; }
export function forget() { stop(); store.set("finnhub", ""); }
export const useLive = () => useSyncExternalStore((f) => { subs.add(f); return () => subs.delete(f); }, () => state, () => off);
export function useAutoStart(symbols: string[] | null) { useEffect(() => { if (symbols && available() && getKey()) { start(getKey(), symbols); return stop; } }, [symbols?.join()]); }
export const clock = (t: number) => { const d = new Date(t), today = new Date().toDateString() === d.toDateString(); return (today ? "" : d.toLocaleDateString("en-GB", { day: "numeric", month: "short" }) + ", ") + d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", second: "2-digit" }); };
export const when = (t: number) => (Date.now() - t < FRESH ? `Live, ${clock(t)}` : `Last trade ${clock(t)}`);
