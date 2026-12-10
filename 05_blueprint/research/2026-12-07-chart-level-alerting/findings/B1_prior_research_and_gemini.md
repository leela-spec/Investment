# B1 - Prior research and "the big Gemini research" (retrieval findings, 2026-12-09)

Paths are repo-relative to `C:\GitDev\Investment` unless stated. `R` = `05_blueprint/research/2026-12-07-chart-level-alerting` ; `MR` = `05_blueprint/research/2026-08-28-modular-rebuild`. Read-only retrieval; nothing else modified.

## 1. "The big Gemini research"

### 1.1 Candidates (path, size, date)

| # | Path | Size | Date | Gemini link | Topic |
|---|---|---|---|---|---|
| 1 | `R/deepresearch_report/Automated Chart-Structure Detection to Alert Pipeline.md` | 86,944 B, 514 lines | 2026-12-08 10:45 | **Not stated anywhere.** No "Gemini" string in `R/` (grep, section 5). Written to a standalone prompt for "a Pro / deep-research agent with web access" (`R/deep_research_bundle/00_DEEP_RESEARCH_PROMPT_STANDALONE.md:14-16`). | Chart levels to alerts (the topic in question) |
| 2 | `Transcript2Knowledge/Research4Options/Gemini Deep Research Prompt - Proven Source-to-Investment-Claim Toolchain.md` (em dash in real name) | 54,101 B | 2026-10-01 | Named Gemini (`Transcript2Knowledge/Research4Options/CriticCodex_Pipeline.md:1,5`) | Research-to-claim toolchain; a prompt, no chart content |
| 3 | `orchestration/prompts/RI-11_GEMINI_DEEP_RESEARCH.md` | n/a (prompt) | n/a | Named Gemini (`:1`) | Same RI-11 toolchain prompt; prompt, not a report |
| 4 | `Transcript2Knowledge/Research4Options/Research2Advice_gem_tooMuchCustom.md` (24,949 B), `Research2Advice_gem2_standalone.md` (9,504 B) | | 2026-10-01 | "gem" in file name | Research-to-advice stack, no chart alerting |
| 5 | `DR Finance Update through elephant in the room.md` | 15,438 B, 308 lines | 2026-07-28 | Links carry `utm_source=chatgpt.com` (lines 5, 9), so likely ChatGPT, not Gemini | Macro regime read; no chart levels |
| 6 | `07_NewPipelineAnalysis/StatusInTheRepo.md` | 10,273 B | 2026-10-01 | Only links RI-11 (`:149`) | Repo status |
| 7 | `docs/architecture/openclaw_research/` (5 files, 9-19 KB each) | | 2026-08-25 | Zero "gemini" hits (grep) | OpenClaw agent research |
| 8 | `ExternalAddonsResearch/` (README + prompts) | 589 B README | 2026-08-23 | Prompt R3 mentions Gemini (`ExternalAddonsResearch/prompts/R3_General_Financial_Evidence_Knowledge_Base.md`) | Prompts only |

### 1.2 Most likely candidate

**Candidate 1**, `R/deepresearch_report/Automated Chart-Structure Detection to Alert Pipeline.md`. Reasons: it is the only large (87 KB) deep-research-style report on chart levels, trendlines and alerts; it is the largest non-generated markdown in the repo besides the chat exports (`find -size +60k`, section 5); every Gemini-named file in the repo is a prompt or concerns a different topic. **Caveat: the report itself never names its model. That the owner means this file is inference; ask the owner to confirm.**

### 1.3 What candidate 1 says

| Subject | Content | Cite |
|---|---|---|
| Verdict | Architecture (c), score 90.9/100: weekly local auto-proposal of log-space trendlines, channels and horizontal zones; weekly operator approval; deterministic DuckDB watchdog every 10 min; no LLM in the loop; EUR 0-30/month | `R/deepresearch_report/...md:3` |
| Chart levels, trendlines | Causal pivots, `theilslopes` / RANSAC / ConvexHull in log space for lines; DBSCAN or KDE for horizontal zones; Fib channels as parallel rails; NVDA log Fib channel reproduced (P0 = 3.397, W = 1.955797) | `:9-14`, `:206-286`, proposal `:84` |
| Alerts | State machine APPROACHING/TOUCHED/CROSSED/CLEARED with hysteresis and dedup via `event_id`; stale-data `SYSTEM` warning; "a touch is a trigger, not a forecast"; Elliott waves excluded | `:25-56`, `:117`, `:19` |
| Technical signals per symbol | Reuse IPOS TA-Lib wrapper: SMA50/200, RSI14, Slow Stochastic, ATR14, relative volume; touches gated by `TECH_MOVING_AVERAGES`, `TECH_OSCILLATORS`, `TECH_VOLUME_CONFIRMATION` so a raw touch is `WATCH`, `BUY_ZONE` needs alignment | `:52-56`, `:524` |
| Data sources | `yfinance` 1.8.0 primary ($0, 5m bars, about 15 min delay, batched); EODHD $29.99/mo paid fallback (US + XETRA); Twelve Data secondary US; Stooq demoted: automated CSV broke April 2026 (claimed); retire Stooq | `:14-15`, `:374-384`, `:529-531` |
| Telegram / notification | Reuse `ipos/export/telegram.py` sender with compact `MARKET_ALERT` / `SYSTEM` messages; daily 18:00 CET heartbeat; no new infrastructure | `:480`, `:522` |
| TradingView | Commercial baseline only. Premium $59.95/mo ann. (400 price + 400 tech alerts), about $719/yr; Plus/Essential alerts expire after 2 months; no official drawing-export API. Recommends downgrading to Basic or Essential as a visual workbench, keeping 3-5 native alerts | `:361-363`, `:412`, `:535` |
| Recommended tools | SciPy, scikit-learn, TA-Lib 0.8.3, DuckDB, exchange_calendars (XNYS/XNAS/XETR), Lightweight Charts v5 approval page; open-chart-desk only as unseasoned option; about 600-900 lines of glue; 5-6 build days Phase 1 | `:9-19`, proposal `:20` |
| Host | Windows 11 Task Scheduler if the PC stays awake, else EUR 5/mo VPS or mini-PC | `:522`, `:533` |
| Known gaps | Live-market benchmark UNEXECUTED; numbers are "the research agent's claims", spot-check before relying | `:523`, `R/PROPOSAL_PLACEMENT_IN_CRITICAL_PATHS.md:16,76-84` |

## 2. Prior chart-alert plans: decisions and open points

| Document | Decisions | Open points | Cite |
|---|---|---|---|
| `MR/implementation-plans/M14_TALIB_TECHNICAL_ENGINE.yaml` | PLANNED. Local TA-Lib engine; narrow registry MA50/200, RSI14, Slow Stoch, ATR, volume; TradingView CSV only as validation fixture | Depends on M10; no run report | `:4,11-15` |
| `.../M15_TRADINGVIEW_EVENT_BRIDGE.yaml` | PLANNED. TV-native alerts only for scarce platform-specific events; route via Activepieces and Hermes; classify `TV_REQUIRED` vs `LOCAL_PREFERRED` | S01 "Record actual account plan and current alert quotas from operator account" not done | `:4,13-18` |
| `.../M16_LOCAL_TECHNICAL_WATCHDOG.yaml` | PLANNED. Deterministic script, no-agent cron or OS scheduler; emits only on state transition (approach/cross/clear); stale data gives SYSTEM warning | Universe from holdings + watchlist; no run | `:4,10-27` |
| `.../M17_MANUAL_CHART_LEVELS.yaml` | PLANNED. Chart-level registry (horizontal, fibonacci, trendline, channel optional); fields include `scale_mode`; test M17-T04 rejects log/linear ambiguity; screenshot-derived geometry needs operator confirmation | Entry path for coordinates (TV Coordinates UI or manual) | `:4,11-20,32-33` |
| `.../M90_TRADINGVIEW_CHART_AUTOMATION_FUTURE.yaml` | FUTURE_RESEARCH_NOT_BLOCKING. No private-layout reverse engineering, no unsupervised screenshot-to-alert | Research report only | `:4,16-27` |
| `MR/04_TRADINGVIEW_INTEGRATION.md` | "Promote the existing TradingView Pro subscription" to workbench and event source; alert capacity scarce; manual S/R, trendlines, Fib are TV-native or M17 local; drawing sync is a POC gate | POC questions; future drawing automation | `:3-5`, `:78-97`, `:100-120` |
| `MR/08_USER_STORIES_AND_INTEGRATION_WORKFLOWS.md` | US-TV-01..04: TV alert via Activepieces to Hermes; watchlist alerts; local scalable alerts; manual chart-level monitoring; drawings not exportable | None new | `:189-244` |
| `R/README.md` | Status "proposal, not approved, nothing built"; open decision: draw in open-chart-desk or stay in TradingView | Same | `:3`, `:15` |
| `R/PROPOSAL_PLACEMENT_IN_CRITICAL_PATHS.md` | Place as macro step 6 behind step 3 (register gate); T0 live harness and T1 NVDA fixture may start now; chart alerts are `WATCH` only; no Epic #223 changes; OpenProject group "Proposed, no work package" | Q1-Q5 unanswered; Stooq check; `yfinance`/`TA-Lib` missing from `pyproject.toml` | `:14`, `:40-46`, `:50`, `:86-92`, `:31` |
| `R/chat_record.md` | Option scoring (D local watchdog 84.8); NVDA channel fits log scale; step-by-step pipeline; self-hosted app survey (open-chart-desk best, none complete); screenshot route accuracy 0.5-1% "my estimate, not measured" | Draw tool choice | `:132`, `:113-122`, `:262-312` |
| `R/deepresearch_report/...md` | See 1.3 | Five operator decisions | `:527-538` |
| `R/STAGE1_EXISTING_SOLUTIONS_2026-12-09.md` (extra) | Owner decisions: hourly grouped digest, Kubuntu host, no automated trading; stage-1 rank: TV indicator with click-placed anchors first; script-proposed lines parked | Tests: click workflow on NVDA, plan and alert count | `:5-9`, `:29-33` |

## 3. Facts settled with evidence

**3a. Does the owner HAVE a TradingView account or plan? Yes, an account; plan tier unproven and the documents conflict.**
- `MR/00_README.md:21`: "TradingView Pro is an existing paid asset and should be exploited where its supported features add value." Also `:47` "Existing TradingView Pro subscription | ADOPT_EXISTING".
- `MR/01_REVISED_DECISION_MATRIX.md:32` "TradingView Pro subscription already owned"; `:75` "because the user already pays for it".
- `MR/03_COST_PRIVACY_DATA_BOUNDARIES.md:25` "TradingView Pro | Existing subscription".
- The exact plan was asked and never answered: `MR/07_OPEN_QUESTIONS.md:40` "Which TradingView plan do you currently have exactly (current plan names/features have changed over time)?" and `MR/implementation-plans/M15_TRADINGVIEW_EVENT_BRIDGE.yaml:13` (record actual plan from the operator account).
- Evidence of use: the NVDA TradingView chart in `R/evidence/NVDA_fib_channel_screenshot.webp` (`R/README.md:11`).
- No owner quote in the chat record about plan or cost; the Aug documents are agent-written and their source for "Pro" is not cited. The Dec report says "Downgrade ... to Basic or Essential" (`:535`) without evidence of the current tier. Treat "Pro" as unverified until the owner shows the plan page.

**3b. Price data source chosen? None chosen for chart alerting.**
- Existing macro pipeline: Yahoo plus Stooq plus FRED; Stooq returned an HTML block page on 2026-07-27, so Yahoo carries the market series (`configs/registry.yaml:12-15`); Yahoo connector file header (`ipos/etl/yahoo.py` copy at `R/deep_research_bundle/yahoo.py:1-8`).
- Planned: OpenBB ODP free sources for M10 (`MR/implementation-plans/M10_OPENBB_ODP.yaml:3`).
- Chart alerting: chat proposal "yfinance ... already installed", Stooq backup (`R/chat_record.md:132,161,170`); report: `yfinance` primary, EODHD fallback, drop Stooq (`R/deepresearch_report/...md:529-531`). Owner decision on these: none recorded (`R/PROPOSAL_PLACEMENT_IN_CRITICAL_PATHS.md:90` Q4 unanswered). `yfinance` is not in `pyproject.toml` (grep, proposal `:31`).

**3c. Where was "log scale" introduced, and by whom? By the assistant, as analysis of the screenshot.**
- Owner turns (`R/chat_record.md:4-26`, `:63`, `:238-240`, `:331-335`) contain no "log" or "log scale" (grep). Owner words: support line, Fibonacci, 10-minute check, Telegram.
- First occurrence is the assistant at `R/chat_record.md:113`: "The level labels on your NVDA Fib channel fit a log-scale channel exactly", with the arithmetic at `:118` (linear would give 13.70 instead of 9.03). The owner confirmed none of it in chat.
- Pre-existing: the August plan already has a `scale_mode` field and test M17-T04 (`MR/implementation-plans/M17_MANUAL_CHART_LEVELS.yaml:20,32`), so the log/linear distinction predates the chat, but not the claim that this chart is log.

**3d. Where is the server/host defined?**
- Windows PC: `R/chat_record.md:132,159` (Task Scheduler every 10 min) and report `:533`; IPOS invariants put IPOS on the local workstation with containers on WSL2 "Apex" (`AGENTS.md` Infrastructure Sovereignty; `.agents/ORIGINAL_REQUEST.md:90-92`).
- Owner decision 2026-12-09: "Host: the Kubuntu server with Forgejo (see MasterOfArts ops plan, module M09). Not the Windows PC." (`R/STAGE1_EXISTING_SOLUTIONS_2026-12-09.md:7`).
- MasterOfArts evidence (`C:\GitDev\MasterOfArts\Business\Legal\datenschutz-betrieb-gesamt\_raw\lieferung-datenschutz-betrieb-run-2026-11-29\`): M09 is the "Kubuntu/Forgejo" maintenance task (unattended-upgrades, Forgejo updates, dump/doctor), `automatisierung.md:9` ("Konzept, nicht installiert", `:2`); `ergebnis-fragen.md:281-290` DB-24 verdict AUSSTEHEND; the server is the self-set-up backup location (`...\data-protection-coaching-movement\entscheidungsvorlagen-datenschutz.md:42`), location and host "offen" (`prozess-landkarte.md:33`; `betrieb\haertungs-checkliste.md:4`). Its role: git (Forgejo) plus backup for the coaching business. The documents do not mention IPOS, investing, Telegram or a 10-minute job (grep "IPOS|Investment" in that folder: no hit). So "IPOS runs on the Kubuntu server" is an owner decision, not a documented plan. It also conflicts with the AGENTS.md sovereignty/Windows-WSL2 setup and with data-protection guidance "no additional remote services without need" (`ergebnis-fragen.md:290`). Whether the box is always on, its location and its Python/Docker readiness are unknown.

**3e. Telegram: what exists; was a real message ever sent? No recorded real send.**
- Code: `ipos/export/telegram.py` (304 lines): `send_telegram_message` (`:215`, env vars `TELEGRAM_BOT_TOKEN/CHAT_ID/THREAD_ID` at `:224-226`), `dispatch_weekly_digest` with `dry_run` (`:267-290`). Only commit: b83b23d. No tests reference it (`grep -rln telegram tests`: none).
- `.env` has no `TELEGRAM*` line (`grep -c TELEGRAM .env` = 0); `.env.example:12-13` holds placeholders.
- `05_blueprint/specs/COMPONENT_LEDGER.md:22` "Dry run ... nothing sent"; `:40` "No send has been recorded"; `:61` open: "one recorded real send, or park".
- Hermes plans: M01 baseline PASS 2026-08-31 on WSL2 (`MR/implementation-runs/M01/RUN_REPORT.md`, no Telegram). M02 (Telegram group + webhook intake) is PLANNED, no run directory (`MR/implementation-plans/M02_HERMES_TELEGRAM_WEBHOOKS.yaml:4`; `ls MR/implementation-runs` = M01 only). Search for `api.telegram.org` in md/json/log outside `.venv`/`external` found no send receipt.

## 4. Contradictions and stale claims
1. "TradingView Pro already owned" (Aug docs) versus open question on the exact plan (`MR/07_OPEN_QUESTIONS.md:40`) and the report's assumption of a downgrade; no plan evidence.
2. Host: Windows Task Scheduler (chat, report) versus Kubuntu server (owner, 2026-12-09) versus AGENTS.md sovereignty text; MoA docs never assign IPOS to Kubuntu.
3. Stooq: chat proposes it as backup (`R/chat_record.md:161`); report and `configs/registry.yaml:12-15` say it is blocked or broken. Report's April 2026 break is "claimed".
4. "Log scale" is an assistant inference; STAGE1 `:15` already treats it as a given ("The NVDA channel only fits in log scale").
5. Report's TradingView alert quotas and prices are mixed `measured`/`claimed`; DegenView stars corrected from 298 to 74-132 (proposal `:83`).
6. "Gemini" label for the Dec report is unproven; no document names its model.
7. Report mentions yfinance "1.8.0" while the chat found 1.7.0 installed (`R/chat_record.md:170`); `yfinance` and `TA-Lib` absent from `pyproject.toml`.
8. Aug plans assume Hermes branch `ipos-modular-rebuild-2026-08-28` (`M01:14`), while the owner rule is `main` only; M01-M02 Hermes/Telegram state is WSL2, not the Kubuntu server.

## 5. Search log
- `qmd collection list` (79 collections, ipos-* present, `moa-*` present)
- `qmd search "Gemini deep research" -n 8` (hits: RI-11 prompt, Apex docs, special-ops prompt)
- `qmd search "Kubuntu Forgejo" -n 10` run from `C:\GitDev\MasterOfArts` (hits: Datenschutz Betrieb files)
- Because the QMD results were not enough: `grep -rli gemini --include=*.md/yaml/txt .` (repo); `grep -n -i gemini` over `R/*.md`, `R/transcript/transcript.jsonl` (only the injected skill text), `07_NewPipelineAnalysis`, RI-11; `find . -size +60k -iname *.md`; `ls -la` of `R/`, `MR/`, `07_NewPipelineAnalysis/`, `ExternalAddonsResearch/`, `docs/architecture/openclaw_research/`, `Transcript2Knowledge/Research4Options/`.
- `grep -rn -i tradingview` (md/yaml/json/txt, excluding external, .venv, sources) filtered for account/subscription/plan terms; `grep -n tradingview` over MR 00-03, `06_modular_pipeline_alignment/00_INDEX.md`, `HANDOVER*.md`, `AGENTS.md`, `PROJECT_STATE.md`.
- `sed`/`cat -n` of M14, M15, M16, M17, M90, MR/04, MR/08, MR/07, R/README, R/STAGE1, R/PROPOSAL, R/chat_record, and slices of the deep research report (lines 1-80, 359-412, 515-540).
- Telegram: `grep` in `ipos/export/telegram.py`, `.env` (key names and counts only, no values), `.env.example`, `05_blueprint/specs/COMPONENT_LEDGER.md`, `tests/`; `ls MR/implementation-runs`; `grep -rln api.telegram.org`.
- Host: `grep -rli kubuntu`/`forgejo`/`M09` in MasterOfArts (excluding `.claude/worktrees`); read `automatisierung.md`, `ergebnis-fragen.md:281-296`, `betrieb/haertungs-checkliste.md:4`; `grep -rn -i "IPOS|Investment"` in that run folder (no hit); `grep -rli kubuntu|forgejo` in Investment (only R/README and STAGE1).
- Fallbacks to grep/Read were used throughout, because the QMD collections report "Updated 33d ago" for `ipos-*` and the newest `R/` files (STAGE1, 2026-12-09) are not guaranteed indexed.
