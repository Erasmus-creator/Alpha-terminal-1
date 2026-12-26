"use client";
import { useState } from "react";
import { fx, sym } from "../lib/data.ts";
import { available, clock, forget, FRESH, getKey, start, useLive } from "../lib/live.ts";
import { Lines } from "./charts.tsx";
import { Chg, Table, useApp } from "./ui.tsx";

export const tvLink = (r: { sym: string; market: string }) => `https://www.tradingview.com/chart/?symbol=${encodeURIComponent((r.market === "IN" ? "NSE:" : "") + r.sym.replace(/[&-]/g, "_"))}`;
/** Trades received since the page was opened. */
export function Ticks({ id, h = 180 }: { id: string; h?: number }) {
  const { ticks } = useLive(), k = ticks[id] ?? [];
  return k.length > 2 ? <Lines label="Live price since you opened this page" x={k.map((x) => x[0])} xf={(t) => clock(t as number)} f={(v) => fx(v)} series={[{ name: "Price", v: k.map((x) => x[1]) }]} h={h} /> : <p className="dim sm">Waiting for trades. US markets are open 9:30 AM to 4:00 PM New York time, Monday to Friday.</p>;
}
export function LiveView() {
  const { rows, go, market } = useApp(), L = useLive(), [k, setK] = useState(""), us = rows.filter((r) => r.market === "US"), ind = rows.filter((r) => r.market === "IN"), on = L.status !== "off" && L.status !== "badkey";
  const fresh = us.filter((r) => L.q[r.id] && Date.now() - L.q[r.id].t < FRESH).length;
  if (!available()) return <><h1>Live prices</h1><section className="panel"><p>This copy of the page cannot open outside connections. Live prices work on the version hosted on GitHub Pages.</p></section></>;
  return <><div className="row between"><div><h1>{!on ? "Live US prices" : fresh ? `${fresh} of ${us.length} US stocks trading live` : L.status === "on" ? "Connected, waiting for trades" : "Connecting…"}</h1><p className="dim">{on ? "Prices also update on Markets, Stock research and Portfolio. Scores and charts still use the last daily close." : "Streams real-time US trades with your own free Finnhub key."}</p></div>{on && <button className="btn" onClick={forget}>Turn off and forget key</button>}</div>
    {!on && <section className="panel"><ol style={{ margin: 0, paddingLeft: 20, display: "grid", gap: 6 }}><li>Create a free key at <a href="https://finnhub.io/register" target="_blank" rel="noreferrer">finnhub.io/register</a>. It should not ask for a card.</li><li>Copy the API key from your Finnhub dashboard.</li><li>Paste it here.</li></ol><form className="row" onSubmit={(e) => { e.preventDefault(); if (k.trim()) start(k.trim(), ["SPY", ...us.map((r) => r.id)]); setK(""); }}><input id="finnhub-key" aria-label="Finnhub API key" type="password" autoComplete="off" placeholder="Finnhub API key" value={k} onChange={(e) => setK(e.target.value)} style={{ width: 300 }} /><button className="btn pri" disabled={!k.trim()}>Go live</button></form>{L.status === "badkey" && <p className="note"><b>Finnhub did not accept that key.</b> Check that you copied all of it.</p>}<p className="dim sm">The key stays in this browser and is sent only to Finnhub. Everyone should use their own: the free plan is for personal use and allows one connection per key.</p></section>}
    {on && L.status === "retrying" && <p className="note">The connection dropped and is being retried. If this key is open in another tab or by a friend, close that one, because each key allows one connection.</p>}
    {on && market !== "IN" && <section className="panel"><Table id={(r) => r.id} rows={us} sort={["c", -1]} cols={[{ k: "s", h: "Stock", v: (r) => r.sym, r: (r) => <><button className="link" onClick={() => go("stock", r.id)}>{r.sym}</button><div className="dim sm">{r.name}</div></> }, { k: "p", h: "Price", num: true, v: (r) => r.last, r: (r) => <b>{sym(r.ccy)}{fx(r.last)}</b> }, { k: "c", h: "Today", num: true, v: (r) => r.r1d, r: (r) => <Chg v={r.r1d} d={2} /> }, { k: "t", h: "Last trade", num: true, v: (r) => L.q[r.id]?.t, r: (r) => { const q = L.q[r.id]; return !q ? <span className="dim">Waiting</span> : <span className={Date.now() - q.t < FRESH ? "" : "dim"}>{Date.now() - q.t < FRESH ? "● " : ""}{clock(q.t)}</span>; } }]} /></section>}
    <section className="panel"><h2>Live Indian prices</h2><p>No free feed allows live NSE prices on a website, so these open the live chart on TradingView. A free TradingView account may be needed for real-time data.</p><div className="row">{ind.map((r) => <a key={r.id} className="btn" style={{ textDecoration: "none", color: "inherit" }} href={tvLink(r)} target="_blank" rel="noreferrer">{r.sym}</a>)}</div></section></>;
}
