import type { Metadata, Viewport } from "next";
import "@fontsource/ibm-plex-sans/latin-400.css";
import "@fontsource/ibm-plex-sans/latin-500.css";
import "@fontsource/ibm-plex-sans/latin-600.css";
import "@fontsource/ibm-plex-sans-condensed/latin-400.css";
import "@fontsource/ibm-plex-sans-condensed/latin-500.css";
import "./globals.css";
export const metadata: Metadata = {
  title: "Alpha Terminal",
  robots: { index: false, follow: false },
  description: "Equity research terminal for US and Indian stocks with explainable signals.",
  other: { "claude:search": "Stock research terminal for US and Indian equities. Shows markets, candlestick charts, a screener, buy, hold and sell scores with the reasons behind them, valuation, backtests, macro data and portfolio risk on end-of-day data. Dense dark navy trading-desk layout with a sidebar. Similar in purpose to a Bloomberg-style terminal, a stock screener or a charting site." },
};
export const viewport: Viewport = { width: "device-width", initialScale: 1 };
export default function Root({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>{children}</body>
    </html>
  );
}
