// Reads bars from stdin and prints the same calculations engine/tests/test_parity.py makes in Python.
import { readFileSync } from "node:fs";
import * as q from "../lib/quant.ts";
const { bars: b, bt } = JSON.parse(readFileSync(0, "utf8")), c = b.c;
const m = q.macd(c), a = q.adx(b), bb = q.bollinger(c), k = q.keltner(b), d = q.donchian(b), st = q.supertrend(b), ich = q.ichimoku(b);
const ind = { sma: q.sma(c, 20), ema: q.ema(c, 20), wma: q.wma(c, 20), rsi: q.rsi(c), macd: m.line, macds: m.signal, atr: q.atr(b), adx: a.adx, pdi: a.pdi, bblo: bb.lo, bbhi: bb.hi, klo: k.lo, dlo: d.lo, dhi: d.hi,
  stoch: q.stochRsi(c), roc: q.roc(c), cci: q.cci(b), wr: q.williams(b), obv: q.obv(b), ad: q.accDist(b), mfi: q.mfi(b), st: st.line, stdir: st.dir, psar: q.psar(b), icha: ich.a, ichb: ich.b, hv: q.histVol(c) };
const D = { revenue: 1000, growth: 0.12, margin: 0.3, tax: 0.21, reinvest: 0.3, wacc: 0.1, tg: 0.03, shares: 100, netDebt: 50 };
console.log(JSON.stringify({ ind, bt: bt.map((x: any) => { const r = q.backtest(b, x.s, x.p, 5, 5, x.stop, x.start); return { eq: r.equity, stats: r.stats, trades: r.trades.length, ts: r.ts }; }),
  dcf: q.dcf(D)!.perShare, rev: q.reverseDcf(q.dcf(D)!.perShare, D), ri: q.residualIncome(500, 0.18, 0.1, 0.4, 50), vc: q.varCvar(q.returns(c)) }, (_, v) => (typeof v === "number" && !Number.isFinite(v) ? null : v)));
