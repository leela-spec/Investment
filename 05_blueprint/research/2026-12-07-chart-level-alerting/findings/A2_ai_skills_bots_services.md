# A2 - AI-age building blocks, workflow templates, Telegram bots, consumer services, DIY tutorials

Measured 2026-12-09. Scope: alert-only, normal linear charts, no TradingView, no auto-trading. Sibling agent covers plain GitHub apps/scripts.
Sources: `05_blueprint/research/2026-12-07-chart-level-alerting/sources/web-2026-12-09/ai-and-services/` (38 files; each holds URL, fetch date, extract). Note: WebFetch returns a model-processed extract, not raw HTML; claims marked UNVERIFIED rest on search snippets or secondary pages only.

## 1. Bottom line

No free, self-hostable, ready-made tool takes two anchor points (date, price) per sloped line, interpolates per day, covers US plus XETRA, and notifies via Telegram. Every AI-age artifact found (Claude skills, MCP servers, OpenClaw skills, n8n/Node-RED/HA/Huginn templates, Telegram bots) handles horizontal price levels only (or percent moves, or MA touches); none handles sloped lines. The only products that alert on drawn sloped lines are charting platforms (stock3, ChartingLens, SlopeCharts, TC2000, cTrader/MT5 indicators): stock3 is the only one with a free account that plausibly covers it (UNVERIFIED for sloped lines), and none exposes Telegram or an export path. Best path: keep the manual stock3 layer as a stop-gap trial, and build the small DIY check (lines file -> daily line value -> compare with price -> one hourly Telegram digest) by adapting an existing skill/bot pattern; the pattern is about 15 lines of Python per public tutorials (category 5).

## 2. Ranked tables

Legend: H = horizontal levels; S = sloped trendlines. Verdict: USE / ADAPT / REJECT.

### Category 1: AI-age building blocks (Claude skills, MCP servers, OpenClaw skills)

| Rank | Candidate (URL) | Free | H | S | Line entry | Coverage / .DE | Notification | Automation | Maturity (measured 2026-12-09) | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | ssurmic price-alert skill, https://github.com/ssurmic/claude-investment-skills (SKILL.md, https://claudskills.com/skills/price-alert/) | Skill free (MIT-style licence field NOASSERTION); chat path calls Anthropic API (paid tokens) | yes (above/below, percent from anchor) | no | Natural language -> `add_alert.py TICKER below PRICE` -> alerts.json in git | "any US-listed stock or ETF" per description; .DE not claimed | Telegram | GitHub Actions cron (every 2 min per SKILL.md; claudskills page says 15 min), Cloudflare Worker option | 4 stars, last push 2026-06-22 | ADAPT: closest architecture match (lines file + checker + Telegram); needs sloped-line type, .DE symbols, hourly digest, and move off GitHub Actions to Linux cron |
| 2 | osamadev financial_mcp_server, https://github.com/osamadev/financial_mcp_server | yes (yfinance; SerpAPI/OpenAI optional) | yes (`set_stock_alert(ticker, above, below)`) | no | MCP tool or config/alerts_config.json | yfinance, .DE not stated | Telegram (off by default) | Evaluated by tool call; scheduler not stated | 1 star, 21 commits, last push 2026-06-06, no licence | REJECT as base (immature), useful as reference for the alert-config shape |
| 3 | tellmefrankie Claude Code stop-loss skill, https://dev.to/tellmefrankie/how-i-automated-stop-loss-monitoring-with-claude-code-and-telegram-no-broker-api-needed-1nfh | article free; promo for paid bundle | yes | no | natural language -> config | Yahoo chart endpoint, US hours only | Telegram | 5-min loop, 30-min dedupe cache | article only | REJECT (promotional, US-hours), pattern evidence only |
| 4 | udiedrichsen stock-analysis (OpenClaw), https://clawhub.ai/udiedrichsen/stock-analysis/ | free, needs OpenClaw app | yes (target/stop) | no | `watchlist.py` | Yahoo, 15-20 min lag | `--notify` formats for Telegram | `watchlist.py check` | v6.2.0, 2026-05-18 | REJECT |
| 5 | Tratto MCP, https://github.com/Taoo425/tratto | yes, MIT | no alerts | can READ user-drawn lines from a Yahoo chart in an open Chrome | drawing on Yahoo chart | Yahoo chart | none | needs open browser + extension | 6 stars, 9 commits | REJECT for alerting (a headless server cannot use it); note: only candidate that reads the owner's own drawn lines |
| 6 | huweihua123 stock-mcp `calculate_support_resistance`, https://glama.ai/mcp/servers/huweihua123/stock-mcp/tools/calculate_support_resistance | yes | computes levels automatically | no | symbol, period | not stated | none | MCP only | docs score 1/5 | REJECT (auto levels, not user lines) |
| 7 | QVeris stock price alert agent, https://qveris.ai/guides/stock-price-alert-agent/ | "Discover and Inspect free"; calls may be billed | yes | no (not mentioned) | agent conditions | not stated | email, Slack, webhook | hosted routing layer | n/a | REJECT (hosted commercial layer, UNVERIFIED costs) |
| 8 | cTrader local MCP price alerts, https://help.ctrader.com/ctrader-ai-agent-connect/local-mcp/price-alerts/ | needs cTrader account | yes | no | prompt | broker-dependent | cTrader | cTrader app | n/a | REJECT |
| - | staskh/trading_skills (430 stars, active 2026-12-07) | MIT | no alert feature | no | - | - | - | - | - | REJECT (analysis only; grep found no alert/trendline) |
| - | TradingView MCP / TradingView alert MCPs | paid | - | - | - | - | - | - | - | EXCLUDED (TradingView-dependent) |

Other Yahoo/yfinance MCP servers surfaced (Alex2Yang97/yahoo-finance-mcp, maxscheijen/mcp-yahoo-finance, narumiruna/yfinance-mcp, Steve-sy/finmcp): data tools only; alerts not seen in listings (UNVERIFIED, not opened). They are the data side of an agent-driven check, not an alert tool. CoTrader MCP (pattern detection incl. trendlines) returned HTTP 403, UNVERIFIED. Several MCP "alert" tools (qubaomingg/ranveer0323 stock-analysis-mcp) are percent-move alerts only (search snippet).

### Category 2: Workflow templates

| Rank | Candidate (URL) | Free | H | S | How lines are entered | Coverage | Notification | Maturity | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| 1 | n8n 19890 portfolio price-move alerts, https://n8n.io/workflows/19890-send-portfolio-price-move-alerts-with-google-sheets-openai-and-telegram/ | n8n self-host free; needs Google Sheets OAuth, SerpAPI, OpenAI | no (1-day % move vs previous close) | no | Google Sheet + Config node | Yahoo Finance quotes, EUR FX, runs 10/14/18 Berlin | Telegram | updated "2 months ago" | ADAPT as scheduler+Telegram skeleton only; level logic must be rewritten |
| 2 | n8n 17650 gold/oil thresholds, https://n8n.io/workflows/17650 | free | yes (above/below in Code node) | no (but Code node could hold any maths) | Code node | commodities via SiftingIO key | Telegram | "2 months ago" | ADAPT (pattern only) |
| 3 | n8n 7701 watchlist upper/lower limits with cooldown | free | yes (per search summary) | no | Google Sheets | Twelve Data, US/India | Telegram | primary page not fetchable (HTTP 404) | UNVERIFIED |
| 4 | Home Assistant iprak/yahoofinance, https://github.com/iprak/yahoofinance | free | via HA automations (not shown) | no | configuration.yaml symbols | README: "will mostly only work in US mainland", GDPR failures | HA notify (Telegram possible, no example found) | 123 stars | REJECT (adds a heavy platform; .DE unverified) |
| 5 | Node-RED "Stock Price Alerts", https://flows.nodered.org/flow/c1e01cae4d81ec52106a | free | simple | no | - | dead Yahoo YQL endpoint | desktop | updated 10+ years ago | REJECT |
| 6 | Activepieces | - | - | - | - | - | - | no stock-alert template found (only crypto-to-Telegram guide https://www.activepieces.com/blog/how-to-send-bitcoin-prices-or-other-cryptocurrencies-to-telegram-a-detailed-guide) | REJECT (absence claim, see search log) |
| 7 | Huginn | free | peak detector only | no | agent JSON | needs scraping selector | - | no TriggerAgent price example found | REJECT |

Sloped lines in all templates: not available out of the box; possible only by writing the interpolation in a Code/Function node (n8n Code node is enough). Hourly grouping is natural in n8n (schedule + aggregate node) but no template does it (UNVERIFIED beyond the snippets).

### Category 3: Self-hostable Telegram bots with chat-entered levels

| Rank | Candidate | Free | Commands | H | S | Data | Maturity (gh api, 2026-12-09) | Verdict |
|---|---|---|---|---|---|---|---|---|
| 1 | inbjork/inbjorkBot, https://github.com/inbjork/inbjorkBot | AGPL-3.0 | `/addal <TICKER> <up/down> <PRICE>`, `/delal`, `/showal`, `/chkal` | yes | no | yfinance, SQLite | 0 stars, last push 2026-11-10; `/chkal` is manual per README (no scheduler stated) | ADAPT: simplest Python base for chat-set levels; add line type and scheduler |
| 2 | skyhe/StockBot, https://github.com/skyhe/StockBot | no licence, "personal use only" | `/add_stock`, `/change_stock`, `/run_check` | yes | no | not stated | 0 stars, 2023-05-22 | REJECT |
| 3 | andrewtryder/telegram-finance-bot, https://github.com/andrewtryder/telegram-finance-bot | MIT | quotes/charts; README lists no `/alert` | alerts UNVERIFIED (changelog mentions "alerts", no alert file in tree) | no | yfinance, Docker | 0 stars, 2026-12-07 | REJECT unless alerts are confirmed |
| 4 | Formyselfonly/invest-alert-bot, https://github.com/Formyselfonly/invest-alert-bot | Apache-2.0 (README) | status | no (MA cluster/200MA touch) | no | Binance WS + Yahoo | 41 stars, 2026-07-31 | REJECT |
| 5 | a0rtega/tickergram-bot, https://github.com/a0rtega/tickergram-bot | MIT | watchlist, quote, chart | no price-level alerts | no | yfinance + Redis | 35 stars, archived 2023 | REJECT |
| 6 | soyart/fngobot, yoonbae81/bot | permissive | `/alert bbl.bk > 120` (search summary) | yes | no | Yahoo (Go) | both archived (2022, 2019) | REJECT |

No bot found that accepts two points for a sloped line (search "telegram bot trendline alert two points": nothing).

### Category 4: Free consumer services and apps

| Rank | Service (URL) | Free tier | H | S (drawn line) | Entry | .DE/US | Push / email / Telegram | Export / automation | Limits | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | stock3 (ex Guidants), https://stock3.com/news/10-wege-zum-kursalarm-auf-dem-stock3-terminal-stock3-app-11736096 | Free account lists "Kursalarme" (https://stock3.com/terminal); alarm count for free not stated | yes | article: right-click a drawn Trendkanal / Aufwaertstrendlinie to attach an alarm, "moving the line also moves the alarm"; the worked example mentions horizontal lines, so sloped-line tracking is UNVERIFIED, and free-tier access to drawn-object alarms is UNVERIFIED | draw in chart, right-click | German-market focus; US coverage UNVERIFIED | channel "Art der Benachrichtigung" setting, options not listed; app push implied by user reviews (UNVERIFIED) | none found | paid tables: price alarms/month Plus 50, Select 150, Ultimate/Core unlimited; "Alarme fuer Werkzeuge & Indikatoren" 50/100/300/300 (https://stock3.com/premium) | ADAPT/TRY: test a free account with one sloped line; manual layer only (no Telegram) |
| 2 | ChartingLens, https://chartinglens.com/features/price-alerts , https://chartinglens.com/faq | Free: 3 price alerts, only while browser open; trendline alerts Premium only ($14.99/mo) | yes | yes, Premium: trigger on intrabar cross or candle close, level adjusts per bar | draw in chart | XETRA listed in FAQ; delay for XETRA not stated | in-app; email on paid; Telegram/push no | none | 20 alerts Premium (10 with email), 5-min server checks | ADAPT only if paying 15 USD/month is acceptable; 20 alerts cap is too low for 40-50 symbols with several lines |
| 3 | Yahoo Finance app/web, https://help.yahoo.com/kb/finance-app-for-ios/set-manage-custom-price-alerts-stocks-yahoo-finance-ios-sln31006.html , https://finance.yahoo.com/plus/compare-plans/ | Free: up to 100 high/low price alerts | yes | no | tap alert, type price | .DE and US quotes (symbol suffix) | push | none | 100 free alerts | USE for horizontals only; weak fallback; no Telegram |
| 4 | onvista Kurssignale, https://www.onvista.de/info/feature/signale | free with my onvista account | yes | no (not mentioned) | bell icon on quote page | German + international | email, push | none | no limit stated | USE for horizontals only |
| 5 | SlopeCharts chart-based alerts, https://slopeofhope.com/chart-based-alerts | no (Gold/Platinum only) | yes | yes | right-click line | US ETFs/stocks in examples | not stated | none | paid | REJECT (paid) |
| 6 | TC2000, https://help.tc2000.com/m/69401/l/793160-how-to-set-a-trendline-alert | no free version stated; Premium 100 concurrent alerts | yes | yes | click line > Set Alert | US product (UNVERIFIED here) | popup, email, text | none | paid | REJECT (paid, US only) |
| 7 | MetaTrader 5 + free indicator "Trend Lines MT5 with Alert", https://www.mql5.com/en/market/product/163937 | indicator free; MT5 free | yes | yes (cross only) | draw trendline in MT5 | only if a broker offers XETRA/US stocks in MT5 (UNVERIFIED) | popup, email, MT5 push | none | needs running MT5 terminal on Windows | REJECT (CFD-broker dependence; fragile) |
| 8 | cTrader "Trend Line Alerts", https://ctrader.com/products/5020 | indicator price "Ask seller" | yes | yes (cross; "touch" listed) | draw | broker-dependent | Telegram optional, email | none | Windows/Mac desktop only | REJECT |
| 9 | ProRealTime, https://www.prorealtime.com/en/complete-version | EOD version "100% free" per search snippet (UNVERIFIED; /en/free-end-of-day returned 404) | yes (multi-condition) | not stated | - | - | platform, optional email/SMS | none | IG says alerts only while platform open | UNVERIFIED, REJECT |
| 10 | Trade Republic / Scalable / comdirect / Smartbroker+ / finanzen.net / ariva / Consorsbank / investing.com | broker apps free | simple price alarm (TR, Scalable: bell icon, secondary sources) | no evidence | - | - | push | none | - | UNVERIFIED (official pages not readable: TR support redirected, Scalable 404; no Smartbroker+, ariva, Consors, investing.com page found); no trendline alert evidence found |

TradingView-based options excluded per brief (one line: TradingView supports sloped-line alerts and Telegram webhooks, but needs a paid plan for webhooks).

### Category 5: DIY pattern evidence (yfinance/Python + level check + Telegram)

| Evidence | URL | What it shows | Notes |
|---|---|---|---|
| DEV n3x1s stock price bot | https://dev.to/n3x1s/building-a-stock-price-bot-with-python-complete-tutorial-2m2 | `yf.Ticker(s).info["regularMarketPrice"]` + threshold + schedule; email not Telegram; ~2026-03 | shows yfinance throttle warning |
| Carles Saez Telegram stock alert | https://carlessaez.substack.com/p/creating-a-simple-telegram-bot-for | whole price-drop-to-Telegram bot in ~15 lines (python-telegram-bot `send_message`); 2024-09-10 | uses `wallstreet` lib |
| tellmefrankie Claude Code stop-loss | https://dev.to/tellmefrankie/how-i-automated-stop-loss-monitoring-with-claude-code-and-telegram-no-broker-api-needed-1nfh | Claude-written SKILL.md loop on Yahoo chart endpoint with 30-min dedupe | promotional |
| ssurmic price-alert skill | https://github.com/ssurmic/claude-investment-skills | full pattern: alerts.json + checker + Telegram + cron | closest reusable code |
| inbjorkBot | https://github.com/inbjork/inbjorkBot | chat-set up/down levels in SQLite | |
| Trendline-specific tutorial | none found | search for "yfinance trendline breakout alert Telegram tutorial" returned RSI/MA crypto tutorials and a promoted $149 bot ad; no two-point-line alert tutorial | absence: see search log |

Conclusion for category 5: level-check-to-Telegram is a commodity pattern (many tutorials, none with two-point sloped lines). The sloped-line part is arithmetic (value = p1 + (p2 - p1) * (d - d1) / (d2 - d1)) and is not covered by any public tutorial found.

## 3. Top 3 overall

### 3.1 DIY thin layer adapting ssurmic price-alert skill + inbjorkBot pattern (ADAPT)
URLs: https://github.com/ssurmic/claude-investment-skills ; https://github.com/inbjork/inbjorkBot
- Week-to-week use: owner marks a line on his chart tool, then writes it into a lines file (horizontal: `SAP.DE level 210`; sloped: `NVDA line 2026-10-01 120.0 2026-12-01 140.0`) or sends it by chat. A Linux cron job (daily after close, plus intraday if wanted) fetches prices, computes each line's value today, and flags approach/touch/cross; one grouped Telegram message per hour.
- Gaps in the references: horizontal only; US-only in the skill description; GitHub Actions runtime (not the owner's Linux server); no hourly digest; inbjorkBot `/chkal` is manual; yfinance is an unofficial endpoint (throttling warning in n8n/DEV sources).
- To add: two-point line type with date interpolation, approach-distance threshold (e.g. within x percent), .DE symbol handling, dedupe/state (cross events), hourly aggregation, systemd/cron on Kubuntu. No LLM required at runtime (consistent with the IPOS axiom: code computes, LLM narrates).

### 3.2 stock3 free account, manual drawn-line alarms (ADAPT/TRY)
URL: https://stock3.com/news/10-wege-zum-kursalarm-auf-dem-stock3-terminal-stock3-app-11736096
- Week-to-week use: owner draws a Trendkanal / Aufwaertstrendlinie in the stock3 chart, right-clicks, attaches an alarm; stock3 notifies through its own channel.
- Gaps: free-tier access to drawn-object alarms, any alarm count limit, and whether an alarm on a sloped line follows the slope are all UNVERIFIED (the paid table shows 50-300 "Werkzeug" alarms per month); no Telegram, no hourly grouping, no export, so it cannot feed IPOS state; the 2023 article may be outdated.
- To add: nothing automatable; verification test needed (create one sloped-line alarm on a free account and watch for a trigger). Use only as a stop-gap or cross-check for the DIY layer.

### 3.3 ChartingLens Premium (near-free, ADAPT only if the cap fits)
URLs: https://chartinglens.com/features/price-alerts ; https://chartinglens.com/faq
- Week-to-week use: draw trendlines in the browser chart; trendline alerts evaluated server-side every 5 minutes, email for up to 10 alerts.
- Gaps: $14.99/month (not free); Premium cap 20 active alerts (10 with email) versus 40-50 symbols with multiple lines; no Telegram/API/export; XETRA delay not stated; Pro at $29.99 removes the cap.
- To add: email-to-Telegram forwarding (UNVERIFIED feasibility) would be a workaround; still a manual drawing workflow outside IPOS.

Fallback for horizontals only: Yahoo Finance free (100 price alerts, push) or onvista Kurssignale (free, email/push).

## 4. Search log (2026-12-09, WebSearch standard unless noted)

Queries and outcome:
1. "MCP server stock price alerts Telegram price level alert" -> osamadev financial_mcp_server; n8n 19199 analyst target tracker.
2. "MCP server trendline alert support resistance stock chart" -> TradingView MCP (excluded), Tratto, CoTrader, glama stock-mcp.
3. "n8n workflow template stock price alert Telegram" -> n8n 7701, 19890, 17650, 16061, others.
4. "Telegram bot self-hosted stock price alert "/alert" github yfinance" -> fngobot, skyhe/StockBot, yoonbae81/bot, tickergram-bot, croketillo/stockalertbot (repo 404 on gh api).
5. "stock3 Guidants Alarm Trendlinie kostenlos Alarm Trendkanal" -> stock3 articles; no direct trendline-alarm statement.
6. "Claude Code skill stock price alert agent skill trendline" -> ssurmic/claudskills price-alert, tellmefrankie article, AlphaGBM alert, staskh trading_skills; no trendline.
7. "Home Assistant stock price alert automation Telegram yahoo finance integration" -> HA threads, iprak; no Telegram example.
8. "Node-RED flow stock price crosses threshold Telegram notification" -> old Node-RED flow, dev.to Webhook2Telegram.
9. "Activepieces template stock price alert Telegram" -> only crypto guide; no stock-alert template found (absence claim: this one query plus none in n8n/Activepieces cross-results; Activepieces template gallery itself was not browsed).
10. "Huginn agent stock price alert trigger agent" -> no Huginn stock example (gist PeakDetector snippet only).
11. "OpenClaw skill price alert stock trendline Telegram clawhub" -> stocklobster, stock-analysis, crypto alert; no trendline skill.
12. "Python yfinance trendline breakout alert Telegram bot tutorial" -> no trendline tutorial.
13. "stock3 Terminal Kursalarm Anzahl kostenlos ..." -> stock3 premium page limits.
14. "ProRealTime free version alerts trendline alert ..." -> Complete-version page; free EOD claim from snippet only.
15. "Yahoo Finance app price alerts limit free ..." -> Yahoo help + plan comparison (100 free alerts).
16. "onvista Kursalarm Chart Trendlinie Alarm kostenlos" -> onvista Kurssignale.
17. "Smartbroker+ Alarm Chart Trendlinie Kursalarm Push" and "Smartbroker+ Preisalarm Kursalarm erstellen Hilfe Alarm Chart" -> no Smartbroker+ page found.
18. "faq.stock3.com Kursalarm Trendlinie ..." and "stock3 Alarm Trendlinie Alarm Aufwaertstrendlinie ..." -> no FAQ on trendline alarms or free-tier scope.
19. "MT5 trendline alert indicator free mql5 ..." -> mql5 market listings.
20. "investing.com alerts price alert free limit trendline alert chart" -> no Investing.com result; direct fetch of investing.com/tools/alerts-feed returned 404.
21. "Trade Republic Preisalarm Scalable Capital ..." and "Trade Republic Preisalarm Hilfe Center ..." -> secondary sources; TR support URL redirected, Scalable pages 404.
22. "comdirect Consorsbank Kursalarm Chart Trendlinie ..." -> comdirect price alerts via broker review; Consorsbank nothing.
23. "ariva.de Alarm Kursalarm Chart Trendlinie finanzen.net ..." -> finanzen.net chartsignale (HTTP 403 on fetch), ariva nothing.
24. "free stock charting site alerts on drawn trendlines ..." -> ChartingLens, StockCharts, Trade Ideas; no data for Barchart/Finviz/TrendSpider/Webull (not verified, left out).
25. "awesome-mcp-servers finance market data stock alert yahoo finance MCP ..." -> Yahoo MCP servers (data only).
26. "telegram bot trendline alert two points ..." -> cTrader indicators, TradingView relays; no chat-entered two-point bot.
27. "Tratto MCP server ..." -> Tratto.
28. "smithery.ai OR mcp.so price alert stock MCP server ..." -> no smithery.ai/mcp.so pages returned by search; registries not browsed directly (UNVERIFIED completeness).
29. "iprak yahoofinance Home Assistant HACS ..." -> iprak README.
30. "Huginn github agent finance stock quote ..." -> nothing definitive.
31. "open source self-hosted Telegram bot "/alert" stocks above below price Yahoo Finance docker 2026" (extended) -> inbjorkBot, telegram-finance-bot, invest-alert-bot, others (samramkumarqa/stock-alert-bot Java 0 stars, arkn-tol bot, leejohn8736, fbqweasd: not opened).
Also: `gh search repos` x5 failed (HTTP 403 rate limit); metadata read with `gh api repos/<owner>/<repo>` instead.
Not done: mcp.so, smithery.ai, glama.ai registry browsing by direct page; Activepieces template gallery; Huginn agent docs; Barchart, Finviz, TrendSpider, Webull, Consorsbank, ariva, Smartbroker+ primary pages. Absence claims above are limited to the queries listed.
