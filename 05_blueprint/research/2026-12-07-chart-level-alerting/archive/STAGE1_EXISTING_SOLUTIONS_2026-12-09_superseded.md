# Stage 1: existing solutions for "drawn line to alert" (2026-12-09)

Status: research note, nothing built. Visual roadmap: https://claude.ai/artifact/45EkMavfWh1fJ4GBBo4BVu (private).

## Owner decisions recorded 2026-12-09
- Cadence: start hourly, not every 10 minutes. All signals of one hour go out as one grouped Telegram message.
- Host: the Kubuntu server with Forgejo (see MasterOfArts ops plan, module M09). Not the Windows PC.
- No automated trading: written into `AGENTS.md` invariants.
- Focus: chart lines first. Other signal families later, but the event shape must not need a rebuild.

## Why "drawn line to alert" is not solved for free (verified)
| Reason | Evidence |
|---|---|
| Platforms keep hand-drawn lines unreadable by scripts | Pine docs: scripts cannot interact with drawing tools from the chart UI (tradingview.com/pine-script-docs, Lines and boxes). NinjaTrader support says the same for its platform. |
| Native drawing alerts are unreliable on log scale | TradingView support 43000690942: on log scale, alerts "may not accurately reflect the exact position of a drawing"; it recommends switching to linear. The NVDA channel only fits in log scale (see `chat_record.md`). |
| Intraday data and always-on checking cost money | Free plan: 3 price alerts, 0 technical alerts, no webhooks (secondary 2026 guides). Essential and Plus alerts pause after 2 months; open-ended alerts need Premium or higher (TradingView alerts intro page). |

## What exists
| Option | What it does | Fit for log-scale Fib channels | Cost / limits |
|---|---|---|---|
| TradingView native drawing alerts | Alerts on trend lines, channels, Fibonacci, rectangles | No (support page above) | 1 alert per drawing; Premium for 400 open-ended |
| TradingView indicator with click-placed anchors | `input.time`/`input.price` with `confirm=true` lets the user click points on the chart; the script draws the line and computes it | Yes, the script does the log math | All `alert()` calls in one script count as one alert, so 1 alert per symbol; webhook needs a paid plan |
| Open-source Pine bases | Neblok "Trendlines, S/R & Fibonacci Alerts", LuxAlgo "Fibonacci Ranges", "Linear and Logarithmic Fibonacci Levels" | Partial; none combines log channel, click anchors and alerts | Free, need adaptation |
| stock3 / Guidants (DE) | Alarms on horizontal lines, trend lines, trend channels via right-click | Unverified | ~€11.99/month store page; source article from 2023; no webhook named |
| thinkorswim, TradeStation | Native drawing alerts | Unverified | US brokers; no XETRA for thinkorswim |
| TradingView webhook to Telegram bots | fabston/TradingView-Webhook-Bot (MIT, ~1.8k stars), TonySchneider/tradingview_telegram | n/a (delivery only) | Self-hosted, free |
| Local Python watcher with a level file (M17 plan) | Standard "levels as data" workaround | Yes | Free data; line entry still unsolved |

## Stage 1 ranking
1. TradingView indicator with click-placed anchors, webhook to the Kubuntu server, hourly grouped Telegram message. Tests first: click workflow on NVDA; plan and alert count.
2. Local watcher with a level file. Free, but anchors still need a way in.
3. Native drawing alerts only for horizontal levels and linear lines.
4. Script-proposed lines (research report pick): parked until 1 or 2 runs.

## Signal families (design the shared shape now, build chart lines only)
| Family | Lives today | Scope | Cadence |
|---|---|---|---|
| CHART_LINE | nowhere | symbol | hourly |
| SYMBOL_RULE | `04_playbook/modules/TECH_*`, `TREND_BREAKS_TRANSITIONS`, `TRAILING_STOP_POLICIES` (markdown specs) | symbol | daily |
| MACRO_RULE | `ipos/advisor/rule_engine.py`: 126 rules in 8 rulebooks (EQUITY, RATES, MACRO, CREDIT, LIQUIDITY, FX, COMMODITIES, POSITIONING), unwired | market | weekly |
| RESEARCH | evidence register (email intake) | topic | on arrival |
| SYSTEM | nothing | pipeline | daily heartbeat |

Shared event fields: family, subject, condition_id, state, observed_at, text, source. Matches the planned M02 message classes and the M16 `MARKET_ALERT` JSON.

## Sources
- https://in.tradingview.com/support/solutions/43000690942-i-cannot-set-alerts-with-log-scale-enabled/
- https://www.tradingview.com/support/solutions/43000520149-introduction-to-tradingview-alerts/
- https://www.tradingview.com/pine-script-docs/concepts/inputs/
- https://www.tradingview.com/pine-script-docs/faq/alerts/
- https://www.tradingview.com/blog/en/pine-scripts-are-now-interactive-27147
- https://in.tradingview.com/support/solutions/43000739708-watchlist-alerts
- https://in.tradingview.com/support/solutions/43000688759
- https://fxnewsgroup.com/forex-news/platforms/tradingview-introduces-alerts-on-fibonacci-drawings/
- https://stock3.com/news/10-wege-zum-kursalarm-auf-dem-stock3-terminal-stock3-app-11736096
- https://stock3.com/store/stock3-core-300
- https://github.com/fabston/TradingView-Webhook-Bot
- https://www.tradingview.com/script/J506KDo2/
- https://in.tradingview.com/script/td8l5rTE-Fibonacci-Ranges-Real-Time-LuxAlgo
- https://www.tradingview.com/script/agn2eUWo-Linear-and-Logarithmic-Fibonacci-Levels-and-Price-Time-Fans/
- https://chartwisehub.com/tradingview-alert-limits/
- https://forum.ninjatrader.com/forum/ninjatrader-8/indicator-development/1157027-access-a-drawing-object-that-is-hand-drawn-in-ninjascript
