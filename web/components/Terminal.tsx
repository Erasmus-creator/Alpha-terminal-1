"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { load, nice, store, type Meta, type Row } from "../lib/data.ts";
import { App, Chg, Seg, useLoad, Wait, type Ctx } from "./ui.tsx";
import { FRESH, useAutoStart, useLive } from "../lib/live.ts";
import { Decide } from "./views-decide.tsx";
import { LiveView } from "./views-live.tsx";
import { Markets, Macro } from "./views-market.tsx";
import { StockView, Report, Live } from "./views-stock.tsx";
import { Signals, Screener, Quant, About } from "./views-research.tsx";
import { Backtest, Valuation, Portfolio, Paper } from "./views-lab.tsx";

const I = (d: string) => <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d={d} /></svg>;
const VIEWS: [string, string, string, React.ReactNode][] = [
  ["markets", "Markets", "1", I("M3 3h8v11H3zM14 3h7v6h-7zM14 12h7v9h-7zM3 17h8v4H3z")], ["livefeed", "Live prices", "l", I("M12 12h.01M8.500 8.500a5 5 0 000 7M15.500 8.500a5 5 0 010 7M5.500 5.500a9 9 0 000 13M18.500 5.500a9 9 0 010 13")],
  ["stock", "Stock research", "2", I("M6 4v16M6 8h0M3.500 7h5v8h-5zM17 3v18M14.500 9h5v7h-5z")], ["decide", "Should I buy?", "b", I("M9 11l3 3 8-8M20 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V6a2 2 0 012-2h11")], ["signals", "Signals", "3", I("M3 12h4l3-8 4 16 3-8h4")], ["screener", "Screener", "4", I("M3 5h18l-7 8v6l-4 2v-8z")],
  ["valuation", "Valuation lab", "5", I("M12 3v18M7 7h7.500a3 3 0 010 6H9.500a3 3 0 000 6H17")], ["quant", "Quant research", "6", I("M4 20V4M4 20h16M8 16l3-5 3 2 5-8")], ["macro", "Macro", "7", I("M12 3a9 9 0 100 18 9 9 0 000-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18")], ["backtest", "Backtest lab", "8", I("M4 12a8 8 0 108-8M4 4v5h5M12 8v5l3 2")],
  ["portfolio", "Portfolio and risk", "9", I("M12 3v9h9A9 9 0 0012 3zM9 5a8.500 8.500 0 1010 10H9z")], ["paper", "Paper trading", "0", I("M5 3h14v18l-3-2-2 2-2-2-2 2-2-2-3 2zM9 8h6M9 12h6")], ["about", "Data and methods", "", I("M12 3a9 9 0 100 18 9 9 0 000-18zM12 11v5M12 8v.01")],
];
const parse = () => { const h = decodeURIComponent(location.hash.slice(1)), i = h.indexOf("-"); return i < 0 ? { view: h || "markets", id: "" } : { view: h.slice(0, i), id: h.slice(i + 1) }; };

export function Terminal() { const [on, set] = useState(false); useEffect(() => set(true), []); return on ? <Desk /> : <div className="load">Opening Alpha Terminal…</div>; }

function Desk() {
  const meta = useLoad<Meta>("meta"), uni = useLoad<Row[]>("universe");
  const [rt, setRt] = useState(parse), [last, setLast] = useState(() => store.get("last", "MSFT")), [market, setMarket] = useState<"ALL" | "US" | "IN">("ALL"), [watch, setWatch] = useState<string[]>(() => store.get("watch", ["NVDA", "MSFT", "RELIANCE"])), [slim, setSlim] = useState(() => store.get("slim", false)), [mode, setMode] = useState(() => store.get("mode", "dark")), [cvd, setCvd] = useState(() => store.get("cvd", "off"));
  const main = useRef<HTMLElement>(null), box = useRef<HTMLInputElement>(null);
  // Set before children draw: canvas charts read these colours.
  document.documentElement.dataset.mode = mode; document.documentElement.dataset.cvd = cvd;
  useEffect(() => { store.set("mode", mode); store.set("cvd", cvd); store.set("slim", slim); }, [mode, cvd, slim]);
  useEffect(() => { const f = () => { setRt(parse()); main.current?.scrollTo(0, 0); }; addEventListener("hashchange", f); return () => removeEventListener("hashchange", f); }, []);
  const go = (view: string, id?: string) => { location.hash = id ? `${view}-${id}` : view; };
  useEffect(() => { const f = (e: KeyboardEvent) => { if (e.metaKey || e.ctrlKey || e.altKey || (e.target as HTMLElement).closest("input,select,textarea")) return; if (e.key === "/") { e.preventDefault(); box.current?.focus(); } const v = VIEWS.find((x) => x[2] === e.key); if (v) go(v[0]); }; addEventListener("keydown", f); return () => removeEventListener("keydown", f); }, []);
  useEffect(() => { document.querySelector("nav [aria-current=page]")?.scrollIntoView({ block: "nearest", inline: "center" }); }, [rt.view, uni.data]);
  const L = useLive(), base = uni.data; useAutoStart(base ? ["SPY", ...base.filter((r) => r.market === "US").map((r) => r.id)] : null);
  // A live quote replaces the price and the day's change. It must be from the last close's date or later.
  const rows = useMemo(() => base?.map((r) => { const x = r.market === "US" ? L.q[r.id] : undefined; return x && Number.isFinite(x.pc) && new Date(x.t).toISOString().slice(0, 10) >= r.date ? { ...r, last: x.p, r1d: 100 * (x.p / x.pc - 1), live: x.t } : r; }) ?? null, [base, L.q]);
  const known = rows?.some((r) => r.id === rt.id);
  useEffect(() => { if (known && rt.view !== "live") { setLast(rt.id); store.set("last", rt.id); } }, [rt.id, known]);
  const ctx = useMemo<Ctx | null>(() => meta.data && rows ? { meta: meta.data, rows, market, go, watch, mode: mode + cvd, last, toggleWatch: (id) => { const w = watch.includes(id) ? watch.filter((x) => x !== id) : [...watch, id]; setWatch(w); store.set("watch", w); } } : null, [meta.data, rows, market, watch, mode, cvd, last]);
  const id = known ? rt.id : rows?.some((r) => r.id === last) ? last : "MSFT";
  const V = VIEWS.some((v) => v[0] === rt.view) || ["report", "live"].includes(rt.view) ? rt.view : "markets";
  return <div className={`app${slim ? " slim" : ""}`}>
    <header className="top"><button className="btn fold" aria-label={slim ? "Expand sidebar" : "Collapse sidebar"} onClick={() => setSlim(!slim)}>☰</button><button className="brand" onClick={() => go("markets")}>Alpha Terminal</button>
      {rows && <Search rows={rows} go={go} box={box} />}<Seg label="Market" v={market} set={setMarket} opts={[["ALL", "All"], ["US", "US"], ["IN", "India"]]} />
      <span style={{ flex: 1 }} />{!window.claude && <button className="btn" onClick={() => go("livefeed")}>{L.status === "on" ? (Object.values(L.q).some((x) => Date.now() - x.t < FRESH) ? "● Live" : "● Connected") : L.status === "off" || L.status === "badkey" ? "Go live" : "Connecting…"}</button>}<button className="btn" onClick={() => setCvd(cvd === "on" ? "off" : "on")} title="Colour-blind friendly gain and loss colours" aria-pressed={cvd === "on"}>{cvd === "on" ? "Blue/orange" : "Green/red"}</button><button className="btn" onClick={() => setMode(mode === "dark" ? "light" : "dark")}>{mode === "dark" ? "Light" : "Dark"}</button></header>
    <nav aria-label="Dashboards">{VIEWS.map(([k, n, key, ic]) => <button key={k} title={key ? `${n} (${key})` : n} aria-label={n} aria-current={V === k || (V === "report" && k === "stock") ? "page" : undefined} onClick={() => go(k, ["stock", "valuation", "backtest", "decide"].includes(k) ? id : undefined)}>{ic}<span>{n}</span></button>)}</nav>
    <main ref={main}>{!ctx ? <Wait err={meta.err ?? uni.err} /> : <App.Provider value={ctx}><div className="wrap" key={V}>
      {V === "markets" && <Markets />}{V === "stock" && <StockView key={id} id={id} />}{V === "report" && <Report key={id} id={id} />}{V === "live" && <Live key={rt.id} s={rt.id} />}{V === "livefeed" && <LiveView />}{V === "decide" && <Decide id={id} />}{V === "signals" && <Signals />}{V === "screener" && <Screener />}{V === "valuation" && <Valuation key={id} id={id} />}{V === "quant" && <Quant />}{V === "macro" && <Macro />}{V === "backtest" && <Backtest key={id} id={id} />}{V === "portfolio" && <Portfolio />}{V === "paper" && <Paper />}{V === "about" && <About />}
      <p className="dim sm">Research and education only, not investment advice. End-of-day data: US prices to {nice(ctx.meta.sources.find((s) => s.id === "us_px")!.latest)}, NSE prices to {nice(ctx.meta.sources.find((s) => s.id === "nse")!.latest)}. {L.status === "on" ? "US prices update live from Finnhub; scores and charts use the last close." : "Nothing here is real time until you turn on live prices."}</p></div></App.Provider>}</main>
  </div>;
}

function Search({ rows, go, box }: { rows: Row[]; go: Ctx["go"]; box: React.RefObject<HTMLInputElement | null> }) {
  const [t, set] = useState(""), [open, setOpen] = useState(false), [k, setK] = useState(0);
  const q = t.trim().toLowerCase();
  const rank = (r: Row) => (r.sym.toLowerCase() === q ? 0 : r.sym.toLowerCase().startsWith(q) ? 1 : r.name.toLowerCase().startsWith(q) ? 2 : 3);
  const hits = q ? rows.filter((r) => (r.sym + " " + r.name).toLowerCase().includes(q)).sort((a, b) => rank(a) - rank(b)).slice(0, 9) : [];
  const live = !!window.claude?.use && /^[a-z0-9.\-]{1,16}$/i.test(t.trim()) && !hits.some((h) => h.sym.toLowerCase() === q);
  const pick = (v: string, id: string) => { go(v, id); set(""); setOpen(false); box.current?.blur(); };
  return <div className="search" onBlur={(e) => !e.currentTarget.contains(e.relatedTarget) && setOpen(false)}><input ref={box} id="ticker-search" type="search" placeholder="Search a stock  ( / )" aria-label="Search a stock" autoComplete="off" value={t} onFocus={() => setOpen(true)} onChange={(e) => { set(e.target.value); setOpen(true); setK(0); }} onKeyDown={(e) => { if (e.key === "ArrowDown") { e.preventDefault(); setK(Math.min(k + 1, hits.length - 1)); } if (e.key === "ArrowUp") { e.preventDefault(); setK(Math.max(k - 1, 0)); } if (e.key === "Escape") { setOpen(false); box.current?.blur(); } if (e.key === "Enter") { if (hits[k]) pick("stock", hits[k].id); else if (live) pick("live", t.trim().toUpperCase()); } }} />
    {open && q && <div className="pop">{hits.map((r, i) => <button key={r.id} className={i === k ? "on" : ""} onClick={() => pick("stock", r.id)}><span><b>{r.sym}</b> <span className="dim">{r.name}</span></span><Chg v={r.r1d} /></button>)}{live && <button className={hits.length ? "" : "on"} onClick={() => pick("live", t.trim().toUpperCase())}><span>Look up <b>{t.trim().toUpperCase()}</b> with your Alpha Vantage connector</span></button>}{!hits.length && !live && <p className="dim sm" style={{ padding: 10 }}>No match. This build covers 19 US stocks and the Nifty 50.</p>}</div>}</div>;
}
