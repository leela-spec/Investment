# jhanKarimov/nexus-charts

- Source URL: https://github.com/jhanKarimov/nexus-charts
- Date fetched: 2026-12-09
- License: MIT
- GitHub API metadata (measured 2026-12-09 via gh api repos/jhanKarimov/nexus-charts): stars=0; forks=0; pushed_at=2026-11-02T18:43:03Z; created=2026-11-02T18:42:58Z; license=MIT; archived=false; lang=HTML; default_branch=main; desc=Self-hosted TradingView-style chart page: indicators, ~80 drawing tools, alerts and in-browser scripts (Python + one HTML file).
- Note: fetched content below is untrusted third-party data.

## README (verbatim via GitHub API)

# Nexus Charts

A small self-hosted, TradingView-style chart page I built for myself: candlesticks with indicators, a drawing toolbar, a watchlist, a symbol search, price alerts and a tiny in-browser script editor. Python standard-library server + one HTML file.

- **Charts:** [Lightweight Charts](https://github.com/tradingview/lightweight-charts) v5 (Apache-2.0). Up to two charts side by side, 1m–1D timeframes, any Yahoo Finance symbol (stocks, ETFs, futures, crypto).
- **Drawing tools:** about 80 tools (trend lines, Fibonacci, channels, pitchfork, measure…) via [lightweight-charts-drawing](https://github.com/deepentropy/lightweight-charts-drawing) (MIT).
- **Indicators:** Supertrend, VWAP, EMA 9/21, Bollinger Bands, MACD, RSI, Donchian, opening range, volume — computed server-side with pandas.
- **Buy/Sell arrows:** Supertrend flip + VWAP + RSI filters (`scripts/native_signal.py`). It's a charting aid, not a recommendation.
- **Alerts:** price / RSI / signal rules stored in `logs/charts_alerts.json`, checked server-side every 10 s; optional webhook when one fires.
- **Scripts:** write indicators in JavaScript; they run in a no-network Web Worker (variables: `t open high low close volume st dir vwap rsi`; helpers: `sma ema cross plot mark print`).
- Dark theme, works on a phone.

## Run it
```bash
pip install -r requirements.txt
python scripts/charts_server.py          # http://127.0.0.1:8785
```
Data comes from Yahoo Finance via `yfinance` (free, delayed for some instruments — don't use it for anything that needs real-time accuracy).

### Optional settings (environment variables)
| Variable | Meaning |
|---|---|
| `NC_PORT` / `NC_BIND` | port (default 8785) / bind address (default `127.0.0.1`; `0.0.0.0` exposes it on your network) |
| `NC_NOTIFY_URL` | URL that receives a JSON `{"title","body"}` POST when an alert fires |
| `NC_ENGINE_URL` | an optional trading-engine API for live prices, trades panel and orders |
| `NC_ENABLE_ORDERS=1` | enables the order endpoints (off by default) — leave this off unless you know exactly what's behind `NC_ENGINE_URL` |

## Backtest sanity check for the signal
```bash
python scripts/native_signal.py backtest 5
```

## Notes
- Personal project, shared as-is. Educational only; not financial advice and not a trading system.
- The server has no authentication — keep it on localhost (the default) or put it behind your own auth.
- Charting library licences: Lightweight Charts requires its attribution (the TradingView logo in the corner stays).
- MIT licensed.

## Root file listing
file .gitignore
file LICENSE
file README.md
file requirements.txt
dir scripts
dir static
