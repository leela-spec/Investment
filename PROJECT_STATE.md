# PROJECT_STATE — IPOS (Investment Process OS)

> **READ THIS FIRST** (a brand-new AI agent should read [`HANDOVER.md`](HANDOVER.md) first, then this).
> This file is the single entry point for any new session (human or AI).
> It answers: What is this? Where are we? Which plan is active? What happens next? Where is everything?
> **Hard rule:** update this file at the end of every working session (checklist at the bottom). It supersedes `For next chat.md` (old handover, kept for history).

**Last updated:** 2026-12-10 · **Updated by:** Machine A review (documents only; earlier sections below date from 2026-11-05) · **Branch of record:** `main` (direct commits only — no long-lived work branches)

**BMAD verification checkpoint (2026-11-05):** Stage 1 and Stage 2 workflows validated by the operator; their data-freshness and accounting gaps remain open in `logs/BMAD_STAGE_01_2026-11-04.txt` and `logs/BMAD_STAGE_02_2026-11-05.json`. Stage 3 confirms active numeric scoring and module aggregation, but the weekly pipeline does not call the standalone 126-rule advisor. Its 44-step checklist contains 37 unconditional passes; an empty-input diagnostic passes 39 steps. Explicit mappings to canonical seminar rule/process IDs and empirical confidence calibration are not established. Existing scoring tests: 11 passed; golden snapshot test: 1 passed. Evidence: `logs/BMAD_STAGE_03_2026-11-05.json`. Stage 3 operator validation is pending; stages 4–8 remain unverified. No product implementation or OpenProject mutation performed.

> **Active execution frontier:** read
> [`HANDOVER_STAGE_IMPLEMENTATION.md`](HANDOVER_STAGE_IMPLEMENTATION.md) and [`06_modular_pipeline_alignment/00_INDEX.md`](06_modular_pipeline_alignment/00_INDEX.md).
> Cross-stack architecture aligned: World 1 (Rebuild), World 2 (Consolidated WSL2 Apex engine & shared Postgres), and World 3 (Legacy Master Plan IP).
> Active product map: RI-11 supersedes the assumption that M07/Karakeep is required. Research externally established, free or very-cheap source-to-investment-claim tooling before any further custody or intake integration. Prior media/TTK fixtures are evaluation inputs only; existing IPOS outputs are not proof. See [`orchestration/work/RI-11.yaml`](orchestration/work/RI-11.yaml).
> Orchestrator start: read [`orchestration/state.yaml`](orchestration/state.yaml), then only the active work packet referenced there.
> **Machine A (market data to risk budget), 2026-12-11:** open first [`HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md`](HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md) (supersedes the 2026-12-10 file), then [`docs/machine-a/data-integrity-2026-12-11.md`](docs/machine-a/data-integrity-2026-12-11.md) (seed data is stored as real data when live sources fail; 8 holiday-Friday weeks are wrong in the stored history; two draft patches, not applied; owner decisions HVF, ARF, ARQ open). Verified by hand; 9 of 22 inputs are frozen placeholders until real data is connected (all 9 exist on FRED's public CSV without a key; the connector needs the key; owner decision E8R open); the 126 advisor rules are not wired into the weekly run; decisions D1 to D6 (including D3, the sound/neutral/bad bands) are undecided. Index of all Machine A files: [`docs/machine-a/README.md`](docs/machine-a/README.md); critical path in [`docs/machine-a/critical-path/index.md`](docs/machine-a/critical-path/index.md). The "synthetic-leak purged" line in the table below is not true for these 9 inputs; see [`docs/machine-a/findings.md`](docs/machine-a/findings.md).
> **Machine A operator view, 2026-12-10:** history layer (240 weeks), rule map and a dashboard prototype exist under labelled defaults; 16 owner decisions are open (HVF, ARF and ARQ first); a real-data shadow (not used) puts the latest scaled budget at 23.18 against 26.92 with placeholders. Start at [`docs/machine-a/operator/index.md`](docs/machine-a/operator/index.md) and the owner decision sheet [`docs/machine-a/operator/owner-decisions.html`](docs/machine-a/operator/owner-decisions.html) ([`04-owner-decisions.md`](docs/machine-a/operator/04-owner-decisions.md)); input availability in [`docs/machine-a/input-availability.md`](docs/machine-a/input-availability.md); rebuild the page with `.venv\Scripts\python.exe -I -m ipos.history.dashboard` (writes `data/exports/machine-a/dashboard.html`, git-ignored).
> **Machine B (portfolio to BUY/TRIM/HOLD), 2026-12-10:** verified by machine (code quotes, 59 of 59 recomputed values); risk parity is solved over 7 proxy indexes, not over the holdings; sector targets are display only; the contradictions gate never blocks; owner decisions OD-1 to OD-8 are open, the first being private data already public on GitHub. Resume with [`HANDOVER_MACHINE_B_CONTINUATION_2026-12-10.md`](HANDOVER_MACHINE_B_CONTINUATION_2026-12-10.md); local pages under `data/exports/verify_b/` (not in git).
> **Machine C (research to highlights and landings), 2026-12-11:** design and 3-route demonstration done, nothing built into the weekly run and nothing committed. Research is cut into typed highlight records (7 types) and each record is mapped to slots in Machine A, Machine B and the report: 18 records from 3 real sources (article, video transcript, e-mail), 90 landings (38 work today, 3 unused, 49 need building), 18 of 18 quotes verified by code. Today research changes no order number (0 of 633 staged-order fields differ); 8 records are expired at ingest, 10 have no expiry date, none is active with a date; 20 owner decisions are open, the first being the default expiry rule. Top builds: typed claim fields (A3), report block P_HIGHLIGHT, a market-implied rate feed (A2), forecast scorecard (A10). Goose spend $6.46. Resume with [`HANDOVER_MACHINE_C_CONTINUATION_2026-12-11.md`](HANDOVER_MACHINE_C_CONTINUATION_2026-12-11.md); owner page `data/private/machine-c/orchestration/machine-c-runs/runs-out/AGG/research_flow.html`; contract `orchestration/machine-c-runs/CONTRACT.md`. Privacy ruling on e-mail quotes in the new files is needed before any commit (handover section 10).



---

## 1. What is IPOS? (30 seconds)

A **local-first, weekly Investment Process OS** on Windows/WSL: ~60 free-source indicators (→120 candidate) across Equity/Rates/Credit/FX/Commodities are pulled, scored 0–100, and aggregated into **risk budget (0–100) + stance vector + confidence + contradictions**, governed by a regime classifier (CHOPPY/TRENDY/MOMENTUM). Output: a compact `snapshot.json` + static HTML report (`report.html`, `explorer.html`); an LLM only *narrates* the pre-computed numbers (≤ ~9.4k tokens/week, ≈ $0). Knowledge base: rules extracted from a 231-page seminar PDF into modular Playbook files (never re-fed into runs).

## 2. Where are we? (status)

| Workstream | Status |
|---|---|
| **B — Knowledge extraction** (PDF → modules + JSONL) | ✅ **DONE & QA-verified** (204/204 IDs reconciled; 10 modules; 34 indicators, 126 rules, 44 process steps; `scripts/qa_repo.py` green) |
| **A — Implementation planning** | ✅ **DONE**: macro master plan + 9 meso plans + decision analysis + research archive |
| **A — Phase 0 (scaffold) + Phase 1 (walking skeleton)** | ✅ **DONE** (2026-07-23): `ipos/` package, configs (golden-20), DuckDB warehouse, ETL (FRED/Stooq/manual_csv + archive + fallback), transforms+scoring, aggregation, `snapshot.json`+`report.md`, CLI, tests green. |
| **A — Phase 2 (core value)** | ✅ **DONE** — contradictions engine, golden-snapshot harness, regime classifier + risk_scaler + policy selectors, static self-contained HTML report, LLM narration scaffolding ($0 `none`/`manual`). |
| **A — Phase 3 (de-risk + dashboard + calendar)** | 🚧 **MOSTLY DONE** — ✅ keyless sources (DBnomics/US Treasury) so live runs need no FRED key; fallback chains; no single-sourced critical series. ✅ synthetic-leak purged. ✅ real-ATR regime from OHLC. ✅ richer dashboard & glossary. ✅ FRED key integration + Yahoo Finance fallback. ✅ Windows Task Scheduler (`scripts/register_scheduler.ps1`) & Linux runner (`scripts/run_weekly_cron.sh`) added. ⬜ widen to full 60-indicator breadth. |
| **A — Quantitative Advisor Engine (`ipos/advisor/`)** | ✅ **DONE (2026-08-24)** — Quantitative Macro Advisor Engine (`rule_engine.py`, 775 lines) translating the 126 seminar rules and 44 process steps into deterministic rule evaluators and portfolio posture tilts. |
| **A — Backtesting & Simulation Engine (`ipos/backtest/`)** | ✅ **DONE (2026-08-24)** — Backtesting engine (`engine.py`, 347 lines) for regime classification accuracy, risk-budget drawdown suppression, and risk-adjusted return analytics (Sharpe/Sortino/Calmar). |
| **A — Expanded Registry Candidate (`configs/registry_120.yaml`)** | ✅ **ADDED (2026-08-24)** — 120-indicator registry candidate across Equity, Rates, Credit, FX, Commodities, CFTC COT positioning, and ISM subindices. |
| **A — Interactive Risk Explorer (`ipos/report/explorer.html`)** | ✅ **DONE (2026-08-24)** — Interactive standalone Macro Risk Explorer & Scenario Simulator (generated by `scripts/build_explorer.py`). |
| **A / E09 — Action Matrix Engine (`ipos/portfolio/action_matrix.py`)** | ✅ **DONE (2026-09-25)** — WF-07 Stage 5 / US-07 Action Matrix: deterministic macro-to-portfolio reconciliation. Native Smartbroker+ PDF & Zero CSV ingestion (`ipos/etl/portfolio_csv.py`), 32 holdings mapped (€40.2k capital), target weights, deltas, TRIM/BUY/HOLD/SELL actions, and regime stop policies rendered in `report.md` and `report.html`. |
| **A / E07 — Riskfolio-Lib Portfolio Intelligence & Risk Parity (`ipos/portfolio/returns.py`, `optimizer.py`)** | ✅ **DONE (2026-09-25)** — Native convex Risk Parity (`rp.Portfolio.rp_optimization`) & Hierarchical Risk Parity (`rp.HCPortfolio.optimization`), Euler marginal & percentage risk contributions ($RC\%$), Effective Number of Bets (ENC = 2.08), annualized volatility, and risk skew ratio computed across all 32 holdings. Directly scales Action Matrix rebalancing targets and renders in `report.md` and `report.html`. Verified by independent adversarial proof verifier (PASS). |
| **A / E10 — Operational Automation (`scripts/run_pipeline_automated.ps1`, `register_scheduler.ps1`)** | ✅ **DONE (2026-09-26)** — Full weekly pipeline scheduled via Windows Task Scheduler (`IPOS Weekly Pipeline`, Saturdays 06:00, Ready state). Headless runner with BOM-free status JSON export (`data/exports/automation_status.json`), log rotation (`logs/scheduled/`), and quick launcher (`scripts/open_latest_report.ps1`). Verified by independent adversarial proof verifier (PASS). |
| **A / E05 & E06 — Source-Grounded Claim Extraction & Action/Watch Register (`ipos/evidence/`)** | ✅ **DONE (2026-09-26)** — WF-07 Stage 3 / M06 Evidence & Register engine: authentic WhisperX ASR transcript resolution & cryptographic verification (`audio.json`, SHA256 `6c4d790d...`), mathematical word-level timestamp grounding, boundary prompt injection defense, strict FSM status transitions (`OPEN` -> `TRIGGERED` -> `RESOLVED`), single-writer atomic BOM-free JSON persistence (`data/action_watch_register.json`), and weekly pipeline rendering in `report.md` and `report.html`. Verified by independent adversarial proof verifier (PASS). |
| **A / E03 & E04 — Portfolio Performance Ingestion & Multi-Currency Ledger (`ipos/portfolio/pp_adapter.py`, `accounting.py`)** | ✅ **DONE (2026-09-26)** — Native ingestion adapter for Portfolio Performance Buchungen and Vermögensaufstellung exports (German & English locales) and raw Smartbroker/DAB transaction files (`3370191001-*.csv`). Strict chronological multi-currency activity replay (`EUR`, `USD`, `CAD`, `CHF`), weighted-average economic cost basis tracking across partial sales, realized PnL attribution, and audit reconciliation reporting. Replaying 332 confirmed activities resolves exactly 24 open holdings matching the official broker statement PDF with 0 discrepancies (100% MATCH), preserving NDA (1,000) and PSYC (10,000). Verified by independent adversarial proof verifier (PASS). |
| **A / E08 — Macro-to-Portfolio Decision Connection & Systematic Gating (`ipos/portfolio/decision.py`)** | ✅ **DONE (2026-09-26)** — WF-07 Stage 4 / US-06: Macro-to-Portfolio Decision Connection Engine. 6 sector clusters mapped (`configs/portfolio_mapping.yaml`), deterministic sector tilt multipliers bounded in [0.20, 1.80], active thesis-invalidation penalties (0.80x) integrated from `data/action_watch_register.json`, asymmetric rebalancing gating (Confidence Gate < 50% or UNCERTAIN regime converts additions to `HOLD (GATED)` while preserving `TRIM` and `SELL`), Riskfolio-Lib Hierarchical Risk Parity (`rp.HCPortfolio`) cluster allocations, and dual-format decision reporting rendered in `report.md` and `report.html`. Verified by independent adversarial proof verifier (PASS). |
| **A / WF-07 Stage 6 — Staged Order Generation & Broker Order Tickets (`ipos/portfolio/order_staging.py`)** | ✅ **DONE (2026-09-27)** — Full WF-07 Stage 6 Operator Execution Gate. Deterministic broker routing (`configs/portfolio_mapping.yaml` for SMARTBROKER and ZERO), priority batching (Batch 1 capital releases TRIM/SELL execute before Batch 2 rebalance additions BUY), pure-numeric limit pricing with 0.5% buffers, estimated order considerations (€), GFD validity, regime stop attachment, gated isolation, and full snapshot & dual-format report rendering. Verified by independent adversarial proof verifier (PASS). |
| **A / WF-07 Stages 1–3 — Automated Evidence Ingestion (`ipos/evidence/ingest.py`)** | ✅ **DONE (2026-09-27)** — WF-07 Stages 1–3 Automated Qualitative Evidence Ingestion. Inbox scanner (`data/inbox/research/` & `data/inbox/`), WhisperX transcript grounding verification down to word timestamps, prompt injection defensive sanitization/quarantining, 6-cluster canonical sector normalization, tamper-evident SHA-256 receipts (`.receipt.json`), and single-writer atomic register upserting (`data/action_watch_register.json`). Runs early in `ipos.run` weekly pipeline and CLI `ipos ingest-evidence`. Verified by independent adversarial proof verifier (PASS). |
| **RI-01 & RI-04 — Automated WEB.DE Email Research Intake Engine** | ✅ **OPERATIONAL & SCHEDULED (2026-11-05)** — Native Python IMAP poller (`scripts/fetch_research_emails.py`) running headless via Windows Task Scheduler (`IPOS Research Email Poller`, repeats every 30 minutes, 24/7). Connects to `imap.web.de:993` (SSL), discovers approved Onvista Chartzeit research & analyst trading ideas, converts them to clean Markdown with structured YAML frontmatter in `data/inbox/research/`, extracts attachments & raw `.eml` evidence, and enforces strict zero-duplicate idempotency (`data/inbox/research/.ingested/email_receipts.json`). Formal source mandate codified in `configs/research_sources.yaml`. |
| **Research Intake Bootstrap — M04/M05/M07/M08/M09** | 🟡 **RI-01 WEB.DE APPROVED & OPERATIONAL (2026-11-05)** — Reality battery passed 5/5. Operator approved WEB.DE Onvista Chartzeit source mandate (`configs/research_sources.yaml`) with verified positive fixtures. Operational poller active. Karakeep retired per ADR-003. Activepieces on architectural probation. Gmail and public feeds remain for subsequent stages. |
| **RI-10 — Offline Fixture Acceptance** | 🟢 **RUNNABLE (2026-09-28)** — `ipos fixture-acceptance` replays the pinned transcripts, research PDF, Smartbroker activities and statement, ZERO portfolio, and 2026-09-25 macro snapshot in an isolated output tree. It proves grounding, reconciliation, idempotency, deterministic simulated-ACTION effects, and manual-only staged orders without modifying live state. Gmail, WEB.DE, Karakeep, and Activepieces activation remain separate from this offline packet. |
| **RI-11 / ADR-003 — Karakeep Retirement & Lean Intake Handover** | ✅ **RATIFIED & CODIFIED (2026-11-03)** — Per ADR-003, Karakeep is formally retired from the IPOS pipeline (breaks tables, zero claims without manual JSON notes, 800MB RAM, lowest score in R3 MCDA). Replaced by zero-container on-demand stack: IBM Docling for PDFs, Trafilatura for web articles, and Obsidian Web Clipper, feeding existing deterministic quote grounding and SQLite FTS5. Handover codified in `HANDOVER_LEAN_RESEARCH_INTAKE_DOCLING.md`. Activepieces placed on architectural probation. |
| **Chart-Line and Playbook-Rule Alerts** | 🟢 **BUILT, RUNNING IN DRY-RUN (2026-12-10)** — WSL Docker project `ipos-alerts`: drawn lines (TickView, incl. Fibonacci), all 37 playbook rules for 23 symbols plus Yahoo registry indicators, hourly digest (dry-run until the Telegram bot exists), health check, daily backup with proven restore; 685 tests. Server move planned (`05_blueprint/specs/chart-alerts/SERVER_MIGRATION_PLAN.md`, `SYSTEM_DESCRIPTION.md`). ⚠️ Email poller down since 2026-12-09 19:00 (owner fix RL-22). Handover: `HANDOVER_CHART_ALERTS_CONTINUATION_2026-12-09.md`. |
| **OpenProject IPOS Work Package Topology (Project ID: 16)** | ✅ **MAPPED & EXECUTED (2026-11-07)** — 10 enrolled work packages under Epic `[OP-WP#223]`. Created `[OP-WP#230]` (RI-12 FRED Ingestion), `[OP-WP#231]` (RI-13 Email Fetch), `[OP-WP#232]` (RI-14 Unified Cockpit UX), and `[OP-WP#233]` (RI-15 End-to-End Test Harness). Established relations #92–#97. Status of `[OP-WP#224]` set to In progress. Details in `HANDOVER_OPENPROJECT_IPOS_DEPENDENCY_MAPPING.md`. |


---

## 3. What happens next? (in order)

1. **Research Intake Breadth & Fixture Replay (Pending To-Do Tasks):**
   - **Task A (Option 2 — YouTube Channels & Web Feeds):** Expand `configs/research_sources.yaml` with 3–5 approved macro YouTube channel URLs (automated WhisperX transcript ingestion) and financial RSS/article web feeds (Trafilatura/Docling lean scrapers).
   - **Task B (Option 3 — Offline Acceptance Replay):** Run `uv run ipos fixture-acceptance` (RI-10) to verify end-to-end mathematical reproducibility across pinned broker statements, Riskfolio allocations, and macro regimes in an isolated test harness.
2. **Phase 3 (Coverage & Hardening):**
   - Candidate audit from `configs/registry_120.yaml` to widen active `configs/registry.yaml` from 22 to 60 indicators.
   - Dual-sourcing enforcement per series health policy.
   - Pandera schemas per source family (FRED, OHLC, Scrapes).
   - Test harness expansion over the 60-indicator registry.
3. **Phase 4 (Advanced Tooling & Subindices):**
   - Wire native CFTC COT API and ISM subindex processing.
   - Streamlit explorer (optional extension).
   - In-sample backtest reporting overlay.

---

## 4. Key decisions & why

- **Depth-first walking skeleton** before indicator breadth (extraction is done; code is the constraint).
- **DuckDB** single-file warehouse; weekly job = sole writer, readers read-only (D2).
- **Static self-contained HTML report** is the primary UI; interactive explorer as visual overlay (D3).
- **Plain CLI + Task Scheduler / Systemd**, no complex cloud orchestrator (D4).
- **$0 data**: FRED backbone + Stooq/yfinance dual-source + free-key fallbacks + isolated scrapes (D5).
- **LLM = last-mile narrator**, snapshot-first, no RAG (D6).
- **uv + pandas-at-edges + pandera + pytest/golden snapshots** (D7).

---

## 5. File map (where everything lives)

| Path | What it is |
|---|---|
| `HANDOVER.md` | **First read for a brand-new AI agent** — entry contract, rules of engagement |
| `HANDOVER_CODEX_BMAD_ORCHESTRATION.md` | **Codex & BMAD Handover** — Grounded architecture inventory, Activepieces demystification, and operator facilitation guide |
| `HANDOVER_LEAN_RESEARCH_INTAKE_DOCLING.md` | **Lean Research Intake Handover** — IBM Docling, Trafilatura, Obsidian Clipper, quote grounding, 0 MB idle RAM architecture |
| `05_blueprint/decisions/ADR-003_RETIREMENT_OF_KARAKEEP_AND_EVALUATION_OF_ACTIVEPIECES.md` | **ADR-003** — Formal retirement of Karakeep and architectural probation of Activepieces |
| `HANDOVER_INITIAL_PLAN_CONTROL.md` | **Initial Plan Control & Audit** — comprehensive cross-check of implementation vs initial master plan |
| `HANDOVER_RESEARCH_INTAKE_BOOTSTRAP.md` | **Operator-facing intake handover** — reuses M04/M05/M07/M08/M09/M19, reconciles current architecture, names existing acceptance fixtures, and defines practitioner value and OpenProject placement |
| `06_modular_pipeline_alignment/00_INDEX.md` | **Consolidated Pipeline & Cross-Stack Alignment** — definitive 3-world integration hub, network matrix, US-01..US-12 stories |
| `orchestration/state.yaml` | **Machine-readable orchestration entrypoint** — current phase, active packet, dependencies, authority router, and OpenProject projection state |
| `orchestration/work/RI-01.yaml` | **Active bounded packet** — collect and approve the source mandate and existing fixture pack without deploying services or changing product code |
| `PROJECT_STATE.md` | **This file — the living index. Start here.** |
| `AGENTS.md` | Root project context, authority routing, and invariants |
| `05_blueprint/00_MASTER_PLAN.md` | Macro plan: vision, constraints, principles, architecture, feature ranking |
| `05_blueprint/01_DECISION_ANALYSIS.md` | Risk/benefit/cost per decision, alternatives + switch triggers |
| `05_blueprint/02_PHASE1_WORKPLAN.md` | Walking skeleton spec (golden-20 indicators, build order) |
| `05_blueprint/03_PORTFOLIO_MODULE.md` | Portfolio-vs-stance module design + broker parsing research |
| `05_blueprint/meso/C1…C9_*.md` | Per-cluster implementation plans |
| `04_playbook/modules/*.md` (10 files) | Playbook knowledge modules (regime, stops, sentiment, technicals) |
| `03_extract/*.jsonl` | Structured extraction (34 indicators / 126 rules / 44 process steps) |
| `00_runbook/extraction_process.md` | Extraction runbook (workstream B — done) |
| `ipos/` | Implementation package: config, warehouse, etl, transforms, aggregate, export, report, ai, run, cli, backfill, golden |
| `ipos/advisor/` | **Macro Rule Advisor Engine** (`rule_engine.py` — evaluates 126 rules & 44 process steps) |
| `ipos/backtest/` | **Backtesting & Simulation Engine** (`engine.py` — regime accuracy & drawdown suppression) |
| `configs/` | `registry.yaml` (golden-22), `registry_120.yaml` (120-indicator candidate), `research_sources.yaml` (source mandate & allowed email senders), `modules.yaml`, `weights.yaml`, `scoring_defaults.yaml`, `contradictions.yaml`, `ai.yaml`, `glossary.yaml` |
| `scripts/` | `fetch_research_emails.py` (IMAP research email puller), `register_email_scheduler.ps1` (30m Windows task scheduler), `run_email_fetch_automated.ps1` (headless runner), `qa_repo.py`, `build_explorer.py`, `register_scheduler.ps1` (Windows weekly), `run_weekly_cron.sh` (Linux), `purge_synthetic.py` |
| `docs/architecture/openclaw_research/` | **Archived research (April 2026)** — multi-analyst operating model, channel matrix, and OpenClaw tooling |
| `data/` | gitignored runtime: `warehouse.duckdb`, `archive/`, `inbox/`, `exports/` |

---

## 6. Session protocol

**Kickoff (2 minutes):** read `HANDOVER.md` → read `PROJECT_STATE.md` → run `python scripts/qa_repo.py` → start at next step.
**Working rules:** commit small directly to `main` with green tests; plan-repair before code; update `PROJECT_STATE.md` at end of session.
