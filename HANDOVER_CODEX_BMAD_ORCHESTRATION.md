# Handover for Codex: BMAD-Guided Operator Clarity & IPOS Architecture Inventory

> **To Incoming AI / Codex**: Read this document first. The operator is currently overwhelmed by architectural churn, technical jargon ("math pieces", "Node sandboxes"), and shifting tool proposals. Your mission under BMAD is to bring **calm, grounded, step-by-step clarity** to the operator. Do not introduce new frameworks, do not invent extra tools, and do not make abstract claims. Speak in concrete, human-facing workflows: *Who does what, where does the file go, what computes the result, and what does the operator see on Saturday morning?*  
> **Repository Root**: `C:\GitDev\Investment` on branch `main`.  
> **Date**: 2026-11-04 · **OpenProject Authority**: Project 16 (`Investment / IPOS`), Parent Epic #223.  

---

## 1. Executive Orientation: The Grounded Truth (< 2 Minutes)

You are taking over a quantitative investment project that has suffered from **"architectural bloat"**: AI agents kept adding containerized web applications (Karakeep, Activepieces, headless Chrome, duplicate databases) that created memory friction and confusion without adding real investment value.

### The Single Governing Rule of IPOS:
> **"Code computes everything numeric; the LLM only narrates."**
> All arithmetic, portfolio weights, indicator scores, and order tickets are calculated by deterministic Python code running locally on Windows 11 NTFS. The LLM only writes the executive summary.

---

## 2. The Honest Repository Inventory (What Actually Works Today)

The operator feels that *"we have been building for a year and don't have anything that works."* **This is factually untrue, but emotionally understandable because agents obscured the working engine behind broken container sidecars.** 

Here is the verified, hard evidence of what is **100% operational, physically running, and passing 271 unit tests right now**:

```
================================================================================
 IPOS REALITY VERIFICATION BATTERY (Current Live Status)
================================================================================
 [PASS] 1. Riskfolio-Lib 7.3.0: Authentic quadratic programming solver running locally.
 [PASS] 2. Wealthfolio Boundary: Fails closed against fake APIs; 1-click CSV import only.
 [PASS] 3. Broker Ledger: 332 historical Smartbroker trades replayed to exact 24 positions.
 [PASS] 4. Quote Grounding: WhisperX word-level timestamp grounding verified & injection quarantined.
 [PASS] 5. Weekly Execution: Generates static interactive report.html (323 KB) with staged order tickets.
================================================================================
 SUMMARY: 5 PASSED, 0 FAILED (uv run python 06_modular_pipeline_alignment/audit/verify_reality_battery.py)
================================================================================
```

### The Working 6-Stage Core Engine:
1. **Macro Indicators (`ipos/data/`, `ipos/transforms/`)**: Pulls 22 macro series (FRED, Stooq, US Treasury), calculates Z-scores, percentiles, and momentum.
2. **Rule Advisor (`ipos/advisor/rule_engine.py`)**: Deterministically evaluates the 126 seminar rules and 44 process steps from the operator's seminar playbook.
3. **Regime Classifier & Stance (`ipos/portfolio/decision.py`)**: Classifies the market into `CHOPPY`, `TRENDY`, or `MOMENTUM`, producing a Macro Risk Budget (e.g. 30.1% capital exposure).
4. **Portfolio Accounting (`ipos/portfolio/accounting.py`, `pp_adapter.py`)**: Replays 332 real transactions to track exact weighted-average cost basis and PnL.
5. **Portfolio Optimizer (`ipos/portfolio/optimizer.py`)**: Uses Riskfolio-Lib 7.3.0 to calculate convex Risk Parity and Hierarchical Risk Parity allocations.
6. **Order Staging (`ipos/portfolio/order_staging.py`)**: Generates whole-share buy/sell order tickets with 0.5% limit price buffers for manual execution.

**When does this run?** Every Saturday morning at 06:00 via native Windows Task Scheduler (`scripts/register_scheduler.ps1`). It takes **< 15 seconds** to run and **consumes 0 MB of RAM when idle**.

---

## 3. Activepieces Unleashed: The Full Vision vs. What We Have Now

The operator asked: *"What if we used the whole Activepieces with all the value it could provide? What is that value? Give me extended user stories in comparison to what we have now. What kind of value would it derive?"*

### A. The Three Extended User Stories of a "Full Activepieces" Architecture

If Activepieces is NOT restricted and is used to its fullest potential as an event-driven automation platform, here is the exact value and workflow it delivers:

#### Story 1: Autonomous Multi-Source Research Ingestion & AI Triage
* **Input**: You subscribe to 5 macro newsletters on Substack/Gmail, 3 RSS feeds, and a YouTube research channel.
* **Process Inside Activepieces**:
  1. An email or RSS item arrives. Activepieces detects the trigger instantly via its `Gmail` / `RSS` piece.
  2. Activepieces invokes a cloud storage piece (`Google Drive` or `Dropbox`) to auto-save attachments.
  3. Activepieces passes the article text to an `OpenAI` / `Anthropic` / `Gemini` piece with a structured prompt: *"Extract the macro thesis, asset focus, direction, and key risk catalysts as JSON."*
  4. Activepieces checks a `Branch / Condition` piece: If the AI tags it as `HIGH_IMPACT` or mentions a stock you currently own (cross-referenced against a `Google Sheets` or `Airtable` mirror of your portfolio), it routes it forward; if it's generic noise, it auto-archives it.
  5. Activepieces invokes a `Telegram` piece: Sends an interactive card to your phone:  
     *"Lyn Alden Research: Bearish on US Dollar, Bullish on Gold. Impact Score: 8/10. [View PDF] [Add to Watchlist] [Ignore]"*.
* **Output**: A 24/7 curated, real-time research feed on your phone with zero manual file downloads.
* **Value Derived**: You never check email, download PDFs, or organize bookmark folders. The system curates market intelligence continuously.

#### Story 2: Real-Time Event-Driven TradingView & Macro Alert Mitigation
* **Input**: A market shock occurs mid-week. A TradingView cloud alert fires via webhook (e.g., *"10Y Treasury Yield breaks above 4.5%"* or *"VIX spikes above 30"*).
* **Process Inside Activepieces**:
  1. Activepieces receives the cloud webhook on its public HTTPS URL.
  2. It runs a `Code Piece` (JavaScript or Python) to parse the JSON alert payload.
  3. It uses a `PostgreSQL` piece to query the portfolio database: *"What is our current tech/duration exposure?"*
  4. It evaluates an emergency rule: *"If 10Y yield > 4.5% and tech allocation > 25%, trigger immediate risk reduction."*
  5. Activepieces sends an urgent Telegram message: *"CRITICAL ALERT: 10Y Yield broke 4.5%. Risk budget scaled from 50% to 30%. Staged SELL ticket prepared for QQQ."*
* **Output**: Immediate, mid-week dynamic risk scaling without waiting for Saturday.
* **Value Derived**: Real-time intraday risk protection instead of purely weekly batch reactions.

#### Story 3: Mobile Human-in-the-Loop Rebalancing & Approval Loop
* **Input**: Saturday morning pipeline finishes calculating target portfolio weights and staged order tickets.
* **Process Inside Activepieces**:
  1. Activepieces takes the staged tickets and formats an interactive Telegram message with inline buttons: `[Approve All]`, `[Adjust Sizing]`, `[Skip This Week]`.
  2. Activepieces uses its native `Approval / Pause Workflow` piece: execution pauses and waits for your button click.
  3. When you tap `[Approve All]` on your phone, Activepieces logs the human authorization with a cryptographic timestamp into a database or spreadsheet for tax and compliance audits.
* **Output**: Complete executive portfolio governance executed from your mobile phone.
* **Value Derived**: Total mobility. You manage your portfolio from anywhere in 10 seconds without booting your laptop or opening a terminal.

---

### B. Direct Comparison: "Full Activepieces" vs. "What We Have Now"

| Capability | Full Activepieces Stack | What We Have Now (Batch CLI) | The Architectural Trade-Off |
| :--- | :--- | :--- | :--- |
| **Execution Cadence** | **24/7 Real-Time Reactive** (triggers instantly on new emails, RSS, webhooks, or price spikes). | **Weekly Batch** (executes on Saturday at 06:00 via Task Scheduler in < 15 seconds). | Activepieces gives real-time speed; Batch gives peace of mind and zero intraday over-trading. |
| **Mobile Interaction** | **Interactive Telegram Push** (inline buttons to approve, reject, or triage research on your phone). | **Offline HTML Report** (open `report.html` on your laptop; manual broker entry). | Activepieces enables phone management; Batch requires opening your laptop. |
| **Intake Mechanism** | **Automated Webhooks & OAuth** (auto-pulls from Gmail, YouTube, TradingView without manual clicks). | **Single Folder Drop** (you save PDFs or notes into `data/inbox/research/`). | Activepieces eliminates manual saving; Batch eliminates OAuth token management and web servers. |
| **Memory & Containers** | **~700 MB – 1.2 GB RAM 24/7** (Node.js, PostgreSQL 14, Redis, background worker containers). | **0 MB Idle RAM** (runs natively on Windows Python, exits immediately). | Activepieces costs continuous memory; Batch runs with zero resource drag. |
| **Mathematical Authority** | **Split-brain risk**: Logic split between visual canvas blocks, JavaScript snippets, and Python scripts. | **100% Unified**: All math lives in C/Python (`Riskfolio-Lib`, `DuckDB`, `rule_engine.py`). | Batch guarantees mathematical determinism; Activepieces risks scattered business logic. |

---

## 4. The Single Unified Research Intake (No More "3 Separate Tools")

The operator rightly complained: *"I'm not happy that the replacement stack takes three different tools. I'm very confused by everything."*

Previous agents confused the operator by describing internal Python libraries as if they were three separate programs the operator had to manage. **Collapse this completely into ONE simple human workflow**:

### The Human Operator Experience:
* **The Input**: The operator has **ONE folder** on Windows:
  `C:\GitDev\Investment\data\inbox\research\`
* **The Action**: When you find an interesting PDF, article, or note, you drop it into that folder. (Or, if you use Obsidian, you click clip to save it there).
* **The Processing**: You run one command (or Windows Task Scheduler runs it on Saturday):
  `uv run python -m ipos.cli ingest-evidence`
* **Behind the Scenes (Hidden from the user)**: Python reads the file. If it's a PDF, Python uses the `docling` library to read tables. If it's a web article, Python uses `trafilatura` to read the text. The operator does **not** manage these tools—they are just internal Python packages.
* **The Output**: The claims are verified against the exact text quotes, stored in `data/action_watch_register.json`, and displayed in Saturday's weekly report.

---

## 5. Codex / BMAD Facilitation Guide: How to Guide the Operator

When interacting with the operator, adopt the **BMAD Method** (Product Manager & Solution Architect):

### Step 1: Validate & Ground
- Acknowledge that the core engine works, but the peripheral sidecars (Karakeep & Activepieces) were over-engineered detours.
- Reassure the operator that their 1 year of work produced a genuine, verified 6-stage quantitative engine that executes in seconds.

### Step 2: Use Plain Human Language (No Dev Jargon)
- Never use terms like *"Node V8 sandbox"*, *"MCDA matrix"*, or *"HAL/HATEOAS"* without explaining the practical human impact.
- Frame every feature around the operator's actual Saturday morning routine:
  1. Open laptop.
  2. Read private Telegram summary (Macro Stance, Regime, Order Tickets).
  3. Click `report.html` to inspect interactive charts.
  4. Manually place the staged whole-share buy/sell limit orders in your broker.

### Step 3: Next Concrete Actions Tracked in OpenProject (Project #16)
Guide the operator through the active work packages already created in OpenProject:
* **WP #224**: Cleanly retire Karakeep code and reclaim ~800 MB RAM.
* **WP #225**: Keep Activepieces decommissioned; use native Windows Task Scheduler and `ipos/export/telegram.py`.
* **WP #226**: Implement the single folder drop intake using `docling` internally for PDFs.
* **WP #227**: Complete Mission 2: Wire the weekly private Telegram channel brief.
* **WP #228**: This BMAD clarity and architecture inventory handover.

---

## 6. End-to-End Pipeline Simulation (Every Tool: Input ──► Process ──► Output ──► Value)

The operator explicitly requires this simulation to evaluate whether each component delivers what is actually needed:

```
+-------------------------------------------------------------------------------------------------------------+
|                                    THE COMPLETE 8-TOOL PIPELINE SIMULATION                                  |
+-------------------------------------------------------------------------------------------------------------+
```

### Tool 1: Macro Data Ingestion (`ipos/etl/`)
* **Input**: Free public HTTP endpoints (FRED API series `DFII10`, Stooq CSVs `^SPX`, US Treasury yield XML).
* **Process**: Python connectors fetch historical series, check for missing values, calculate rolling Z-scores, and store data in `data/warehouse.duckdb`.
* **Output**: Immutable DuckDB time-series tables containing 22 macro indicators.
* **Practitioner Value**: $0 institutional macro data with zero recurring SaaS subscription fees.

### Tool 2: Broker Statement Replay (`ipos/portfolio/pp_adapter.py`, `accounting.py`)
* **Input**: Raw Smartbroker/DAB transaction CSV (`3370191001-*.csv`) and official bank statement PDF.
* **Process**: Chronologically replays all 332 historical buy, sell, dividend, and fee transactions, tracking weighted-average economic cost basis and realized PnL.
* **Output**: Canonical Investment Book of Record (IBOR) resolving exactly 24 open stock positions matching the bank statement PDF to 0.001 shares.
* **Practitioner Value**: 100% economic truth of your actual holdings and cash balance—no guesswork, no drift.

### Tool 3: Macro Indicator Scoring & Rule Advisor (`ipos/advisor/rule_engine.py`)
* **Input**: 22 indicator series from DuckDB + the 126 seminar rules and 44 process steps from `04_playbook/`.
* **Process**: Translates raw indicator levels into normalized scores (0 to 100). Evaluates complex rules (e.g. Yield curve inversion, ISM momentum, credit spread widening).
* **Output**: Macro Stance Vector (BULLISH / BEARISH / NEUTRAL) per sector cluster with calibrated confidence scores.
* **Practitioner Value**: Eliminates emotional bias; systematically enforces the exact macroeconomic framework you spent a year studying.

### Tool 4: Market Regime Classifier & Risk Scaler (`ipos/portfolio/decision.py`)
* **Input**: Macro Stance Vector + ATR volatility metrics.
* **Process**: Classifies market into `CHOPPY`, `TRENDY`, or `MOMENTUM`. Calculates the Macro Risk Budget (e.g., 30.1% capital exposure).
* **Output**: Macro Risk Budget scalar (0.0 to 1.0) and sector tilt multipliers bounded in `[0.20, 1.80]`.
* **Practitioner Value**: Prevents capital destruction by automatically taking risk off the table and raising cash during hostile, choppy market regimes.

### Tool 5: Quantitative Portfolio Optimizer (`ipos/portfolio/optimizer.py` / Riskfolio-Lib 7.3.0)
* **Input**: 24 stock holdings + historical returns covariance matrix + Macro Risk Budget.
* **Process**: Solves convex quadratic programming problems (CLARABEL/CVXPY) for Hierarchical Risk Parity (HRP) and Equal Risk Contribution (ERC).
* **Output**: Target portfolio weights and Euler Percentage Risk Contributions ($RC\%$).
* **Practitioner Value**: Mathematically optimal risk diversification across all your stocks—no single stock dominates your portfolio risk.

### Tool 6: Action Matrix & Staged Order Tickets (`ipos/portfolio/order_staging.py`)
* **Input**: Current holdings vs. Target weights + live market prices.
* **Process**: Calculates rebalancing deltas. Applies 0.5% limit price buffer. Separates into Priority Batch 1 (capital release TRIM/SELL) and Priority Batch 2 (BUY).
* **Output**: Ready-to-execute whole-share order tickets formatted for your broker.
* **Practitioner Value**: You don't have to calculate share quantities or limit prices; you just read the tickets and place the trades.

### Tool 7: Qualitative Research Ingestion (`ipos/evidence/`)
* **Input**: Research PDF in `data/inbox/research/` or seminar video in `Sources/`.
* **Process**: `Docling` parses PDF tables; `WhisperX` transcribes audio; `Instructor` extracts atomic claims; `claims.py` deterministically verifies verbatim quotes against word timestamps.
* **Output**: Verified claims in `action_watch_register.json` (triggering an automated 0.8x exposure penalty on thesis invalidation).
* **Practitioner Value**: Bridges qualitative analyst research directly into your quantitative risk sizing without human memory loss.

### Tool 8: Operator Presentation & Digest (`report.html` & `telegram.py`)
* **Input**: Pre-computed `snapshot.json`.
* **Process**: Generates interactive Plotly charts and formats a markdown summary.
* **Output**: Self-contained `report.html` file + concise Telegram weekly brief.
* **Practitioner Value**: Complete weekly transparency in under 2 minutes of reading.

---

## 7. Operator Mandate for Codex & BMAD: Interactive Simulation Protocol

**MANDATORY FOR CODEX**: The operator has requested to **simulate the pipeline before writing new code**. When you begin your session with the operator:
1. Walk through the 8 tools in Section 6 one by one with the operator.
2. For each tool, ask: *"Does this specific input, process, output, and value match what you want?"*
3. If the operator decides that a component (such as automated research ingestion or TradingView webhooks) is not needed, mark it as deferred.
4. Only when the operator explicitly validates each step of the simulation should you proceed with code execution.

