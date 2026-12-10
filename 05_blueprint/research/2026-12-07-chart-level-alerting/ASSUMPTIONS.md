---
okf_version: "0.2"
type: Register
id: IPOS-CHART-ALERTS-ASSUMPTIONS
title: "Chart-line alerts: owner decisions, verified facts, open assumptions"
status: current
as_of: 2026-12-09
tags: [ipos, chart-alerting, assumptions, current-truth]
---

# Chart-line alerts: what we decided, what we know, what we assume

This file is the current truth for the chart-line alert work. The critical path (`CRITICAL_PATH_CHART_ALERTS.md`) links here and holds no decisions of its own. Older files in this folder (research report, placement proposal, chat record) are history: where they disagree with this file, this file wins.

## 1. Owner decisions (owner chat, 2026-12-09)

| ID | Decision |
|---|---|
| D1 | Normal (linear) daily price charts only. No log scale anywhere. |
| D2 | No TradingView account and TradingView is not an option. It was only an example that line alerts are possible. This overrides the August plans that called TradingView an "existing paid asset" (`05_blueprint/research/2026-08-28-modular-rebuild/00_README.md:21`). |
| D3 | A line is one price per stock per day: a horizontal level, or a straight line through two (date, price) points. Any drawing tool is acceptable. |
| D4 | Check hourly to start, not every 10 minutes. Everything that fired in one hour goes out as one grouped Telegram message. |
| D5 | Final host: the Kubuntu server with Forgejo. Build host: see D9. |
| D6 | IPOS never buys or sells. Only the owner trades, by hand (also in `AGENTS.md`). |
| D7 | Chart lines first. Other signal types later, through the same message. |
| D8 | Prefer existing, working tools over code we write. Our own code only for verified gaps. |
| D9 | Build first on this PC inside the shared Docker environment in WSL2 (Hermes, shared Postgres, Valkey, OpenProject already run there). A server engineer moves it to the Kubuntu server later. The Kubuntu server is always on. |
| D10 | Prices also feed per-symbol playbook rule checks (MA200, RSI, swing breaks, trailing stops, volume) in the same digest. The 126 market-wide macro rules stay in the weekly IPOS report. |
| D11 | TickView is used as the drawing tool only. IPOS reads the drawn lines and checks them itself with its own hourly price download, so lines and playbook rules share one price source. Reasons: TickView keeps alert state in memory, ignores Yahoo outages, polls each symbol every 60 s and computes sloped lines in calendar time (`findings/C2_tickview_integration_surface.md`). |
| D12 | Telegram goes through IPOS's own sender (`ipos/export/telegram.py`, send only, no polling) with its own IPOS bot. The existing bot belongs to the community stack (`lika-community/.env`, community persona); the private Hermes token stays blank on purpose to avoid Telegram 409 polling conflicts (`apexai-os-meta/ki-basis/docs/DUAL_INSTANCE_RUNBOOK.md:473-479`, `BOT_WIRING_AND_PERSONA_HANDOVER.md:32`). A send-only bot cannot cause that conflict. |
| D13 | Before building: one master verification prompt for Gemini Deep Research, with the spec bundle attached. |
| D14 | The 2026-12-08 deep-research report is the "big Gemini research". |
| D15 | Long-term goal: every playbook rule runs for every stock and index in the universe and feeds the IPOS data dashboard. The first build covers the four exactly stated rules (`rule-evaluator.md`); the rest follow once their thresholds are defined. |
| D16 | D11 confirmed by the owner (2026-12-09): TickView is the drawing tool; IPOS evaluates lines itself. |
| D18 | (2026-12-09) Messages have three urgency levels. **Immediate:** one message right away, outside the hourly bundle. **Hourly bundle:** the existing digest. **Summary:** daily after the US close for single-stock rule changes; weekly (Saturday) for macro indicators and the 126 market rules. The owner wants immediate messages for extreme moves of major indices. DEFAULT immediate triggers, to be checked against a historical replay before going live (each must fire rarely):
- a major index daily move of at least 3%;
- VIX closing above 30, or up 30% or more in a day;
- a major index crossing its MA200 on the daily close;
- the 10y-2y curve changing sign;
- high-yield spreads widening by 50 bp or more within 5 sessions;
- the data feed or service down for more than 2 hours.

Lines stay in the hourly bundle. The dashboard always shows the current state of every rule; messages carry only changes. |
| D17 | (2026-12-09, replaces the weekly-only part of D10) The pipeline also tracks every indicator of the active registry (`configs/registry.yaml`: liquidity, rates, major indices and the rest). It applies the playbook rules that fit each series, and the 126 market-wide rules of `ipos/advisor/rule_engine.py`. Their state changes go out as messages and as reports for the dashboard. All build work runs through Goose on the API credits. |

### Defaults pending owner review (set by the orchestrator 2026-12-09 so the build is not blocked; the owner may change any row)

| ID | Question | Default | Why this default |
|---|---|---|---|
| DF1 | MA200 rule on daily or weekly bars (`tech_ma_200w` in the playbook) | Daily MA200; the weekly reading stays an open owner question | Standard reading; reversible in config |
| DF2 | Stochastic zone on %K or %D | Slow %K | Zone tests usually use %K; %D kept for crosses later |
| DF3 | Weekly RSI on completed weeks only | Yes, completed weeks only | Avoids repainting mid-week |
| DF4 | MA200 two-close confirmation | No, single daily close | Playbook gives no count |
| DF5 | Line extension by TickView kind | `trend` extends right beyond p2; `ray` from p1 rightward; `extended` both ways; `hray` flat from p1; `hline` flat everywhere | Alerts must cover future sessions |
| DF6 | Approach band basis | Percent of line value, `max(2.0%, 0.75*ATR14)` as in `line-evaluator.md` | Spec default |
| DF7 | Bounce and far-side retest events | Not reported in the first build | Keeps the digest short |
| DF8 | Staleness | `1h` bars older than 90 minutes during a session are stale; `1d` bar of the last closed session must exist before the next session opens | Yahoo delay about 20 minutes (F1, V2 C22) |
| DF9 | Stock split | Split detected → SYSTEM event "check lines for <symbol>", no line rescaling | Owner redraws if needed |
| DF10 | Backups | Daily `pg_dump` of `priv_ipos_alerts`, keep 14; weekly copy of the TickView volume, keep 4 | House has no shared backup yet (C3 §2) |
| DF11 | Compose location | `deploy/chart-alerts/compose.yaml` in this repo | One repo for code and deployment |
| DF12 | Universe file | Top-level `universe:` list; PRICE reads entries with `needs_owner_check: true` as skipped and reports them in one SYSTEM line | Lets the pipeline run on confirmed symbols only |
| DF13 | Env file | `~/.config/ipos-alerts/ipos-alerts.env` in WSL, written by `orchestration/chart-alerts-runs/setup/fill-ipos-env.sh` | Outside Git; password copied, never shown |
| DF14 | Digest without a Telegram token | DIGEST writes the message to `data/exports/alert-digests/<UTC time>.md` and marks it `DRY_RUN`; sending starts when the token exists | Owner creates the bot later |

### Later to-dos (owner, 2026-12-09; not on the current critical path)

- Explain the 126 market-wide macro rules (`ipos/advisor/rule_engine.py`, 8 rulebooks) to the owner in plain words, so he can decide their place.
- Create a Telegram bot for the private Hermes. The digest may move to it once it exists; until then D12 holds.
- Feed alert and rule states into the IPOS data dashboard (D15).

## 2. Verified facts (with evidence)

| ID | Fact | Evidence |
|---|---|---|
| F1 | Free Yahoo data works for US and XETRA: 5 symbols (NVDA, SPY, SAP.DE, SIE.DE, ^GDAXI) in 1.7 s, no gaps, XETRA 20 min behind; daily history back to 2021. | Probe run 2026-12-09 11:19 UTC with yfinance 1.7.0 in the IPOS venv |
| F2 | No mature, maintained free tool does horizontal + sloped line alerts with Telegram and a grouped digest. Horizontal-only Telegram bots are common (about 10 found). | `findings/A1_oss_line_alert_tools.md` §1-2, `findings/A2_ai_skills_bots_services.md` §1 |
| F3 | Three young open-source apps do draw-a-line, server-side alert: TickView (Python, yfinance, Telegram, `.DE` in code, 4 stars, pushed 2026-12-07), TradedView (Node, Telegram, XETR to `.DE`, 0 stars), OpenTradeView (Docker, Feishu only). All interpolate by calendar time, not trading days. None groups messages. | `findings/A1_oss_line_alert_tools.md` §3; sources in `sources/web-2026-12-09/oss-tools/` |
| F4 | The earlier rejection of TickView ("-63% error") assumed a log-scale chart. On linear charts its line math is the right kind. | `deepresearch_report/...Pipeline.md` Layer 5 row TickView; D1 |
| F5 | The DIY pattern is small and public: a list of levels, a cron job polling yfinance, a Telegram send, saved state against repeats (e.g. aliraza948/stockwatch, stillrun-lab/pricepulse). A two-point line adds one interpolation formula. | `findings/A1_oss_line_alert_tools.md` §4 |
| F6 | Trading rules were extracted, partly: the playbook modules state exact per-symbol conditions in text (price vs MA200, weekly RSI > 70 Power Zone, swing-low break, REL_HILO and Donchian stops, volume confirmation). None of them is coded per symbol. The seminar rules contain nothing about support lines, trendlines or chart levels. | `findings/B2_playbook_conditions_and_critical_path_spec.md` Q1 |
| F7 | The 126 coded rules in `ipos/advisor/rule_engine.py` are weekly, market-wide macro rules, not per symbol, and the weekly pipeline does not call them. | `findings/B2_...` Q1; `PROJECT_STATE.md:10` |
| F8 | `ipos/indicators/technical_engine.py` computes SMA50/200, RSI14, ATR14, Stochastic and volume SMA20; only its test calls it. | `findings/B2_...` Q1 |
| F9 | No Telegram message has ever been sent from IPOS; `.env` has no Telegram keys. | `findings/B1_prior_research_and_gemini.md` 3e; `05_blueprint/specs/COMPONENT_LEDGER.md:22,40` |
| F10 | The special chart-scale fit was introduced by the assistant from label arithmetic on the NVDA screenshot, never by the owner. | `chat_record.md:113`; `findings/B1_...` 3c |
| F12 | The Leela key works for direct Messages API calls, but `claude -p` started from the Claude desktop session is refused ("Credit balance is too low", twice). Anthropic's rule: runs started by the Claude desktop app count as Claude Code usage "even with `-p`" and are not covered by Team API credits. The desktop session's shell carries `CLAUDE_CODE_ENTRYPOINT=claude-desktop`. | `orchestration/chart-alerts-runs/RUNLOG.md`; `findings/G1_team_api_credit_routes.md` §2, §4 |
| F11 | Infrastructure docs for the shared Docker environment live in `apexai-os-meta/ki-basis/docs/` and are indexed in qmd collection `ki-basis-infra-docs` (created 2026-12-09, 72 files). | `qmd collection add` output 2026-12-09 |

## 3. Open assumptions (each with the test that settles it)

| ID | Assumption | Settled by |
|---|---|---|
| A1 | TickView runs in a container here and charts `.DE` symbols. | O2 trial: draw on NVDA, SAP.DE, ^GDAXI |
| A2 | TickView stores anchors snapped to real bars, so IPOS maps them exactly to a trading-day index and its line values match the drawn line. | O2 trial: IPOS line value vs chart on 3 dates, one after a weekend |
| A3 | Yahoo tolerates hourly polling of 40-50 symbols for weeks. | One real week on the server, counting failed fetches |
| A4 | The Kubuntu server can run the same Docker Compose project unchanged (owner confirmed it is always on). No migration notes exist yet (`findings/C3_shared_infrastructure.md` §7). | Server engineer runs the compose project there |
| A5 | The owner can create a Telegram bot and put its token in the env file. | Owner does it in critical-path step O1 |
| A7 | TickView's web UI has no login and binds to all interfaces by default, so it stays bound to 127.0.0.1 (`findings/C2_tickview_integration_surface.md` §6). | Gemini verification, then a check of the running container |
| A8 | IPOS can read TickView's SQLite file read-only from a second container while TickView writes to it. | Gemini verification, then the O2 trial |
| A9 | The spec bundle `05_blueprint/specs/chart-alerts/` is complete and correct enough to build from. | Gemini verification report |

## 4. Retired assumptions (do not reuse)

| Retired | Why |
|---|---|
| Log-scale lines and channels | D1; F10 |
| TradingView alerts, Pine indicator, TradingView webhooks | D2 |
| 10-minute polling, Windows Task Scheduler | D4, D5 |
| Script-proposed lines with weekly approval as the main route | D8: no tool proves suggested lines match the owner's; parked |
| TickView's own alert engine and Telegram sender | D11 |
| Hermes as Telegram sender for this pipeline (for now) | D12 |
| TickView rejected for wrong log-scale math | F4 |

## 5. Open conflicts

- `PROPOSAL_PLACEMENT_IN_CRITICAL_PATHS.md` and the research report still describe log-scale channels, TradingView options and 10-minute polling. They stay as history; this file overrides them.
