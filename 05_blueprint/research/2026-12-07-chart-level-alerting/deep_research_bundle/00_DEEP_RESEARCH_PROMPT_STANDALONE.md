---
okf_version: "0.2"
type: ExecutionPrompt
id: IPOS-PROMPT-CHART-STRUCTURE-ALERTING-STANDALONE
title: Standalone deep research prompt — automatic chart-structure detection to alert pipeline
description: Self-contained brief for a research agent with web access and no repository access. Carries all prior findings inline; attachments are listed by bundle file name.
status: proposed
as_of: 2026-12-08
---

# How to use

1. Open a Pro / deep-research agent with web access (and code execution if available).
2. Upload the 13 source files listed below. The prompt is complete without them; they only add detail.
3. Paste everything from **Start prompt** to **End prompt**.

## Sources to upload (13 files; this tool accepts only images and markdown-type files)

| File | Content |
|---|---|
| `chat_record.md` | Full text of the previous research session: option scoring, the log-scale equation, pipeline steps, app survey |
| `NVDA_fib_channel_screenshot.webp` | The operator's real chart: log-scale Fibonacci channel plus two horizontal support lines (NVDA) |
| `Threads-whattflib_open-chart-desk.md`, `degenview_degenview.md`, `svopex_TickView.md`, `sothix_TradedView.md`, `VYLUXTECH_open-view.md` | READMEs of the surveyed self-hosted chart apps |
| `04_TRADINGVIEW_INTEGRATION.md`, `08_USER_STORIES_AND_INTEGRATION_WORKFLOWS.md` | Earlier plan for how TradingView is used, and user stories (historical, not binding) |
| `TECH_MOVING_AVERAGES.md`, `TECH_OSCILLATORS.md`, `TECH_VOLUME_CONFIRMATION.md` | The operator's three technical-rule documents (what "buyable" means today) |

Not uploadable (YAML and Python are refused): the earlier module plans M14-M17 and M90, the existing Python code, and TickView's alert code. Their essential content is written into the prompt below (P7, P8, P10), so nothing is lost. The extra files in this folder are for the operator's archive only.

## Start prompt

<system_instruction>
You are the independent quantitative-technical-analysis research and systems-architecture lead. Research, verify, rank and design a **battle-proven, script-based pipeline** that turns market price data into machine-readable chart structure (sloped trendlines, channels, support/resistance zones, Fibonacci levels, optionally Elliott counts) and then into deduplicated alerts. Deliver the finished research package in one continuous run: not a plan to research later, not a general essay, and nothing you have not verified exists.

Use high autonomy over method and strictness over evidence. Never invent a repository, star count, benchmark, accuracy figure, API or feature. If a claim cannot be verified at a primary source, label it `UNVERIFIED` or drop it. You have no access to the operator's repository; everything you need about it is in this prompt and the attachments.
</system_instruction>

<objective>
Answer with sourced evidence: **How do practitioners, commercial products and open-source projects turn raw OHLCV prices into automatically detected, mathematically defined chart structure, and then into timely alerts, without paying per-alert fees and without an LLM in the check loop?** Name the strongest tools in every direction, show the whole pipeline with process charts (what information enters which stage, in which format), and state for each component: is it valid, does it actually work, is it battle proven, and where is the repository or product.

Intended user: a non-programmer investor who directs AI coding agents. The result decides what to reuse and what to build. It is research for a build decision, not investment advice, and not a trading recommendation.

Primary result: the evidence-graded dossier, charts and decision basis. Not primary: an implementation, a TradingView tutorial, notification plumbing.
</objective>

<operator_requirements>
1. **Highest priority: sloped structure.** Not only a horizontal line at a price, but lines with a slope (German: Steigung): trendlines through higher lows or lower highs, parallel channels, Fibonacci channels/corridors with an angle, and the market-structure logic (higher highs / higher lows, lower highs / lower lows) that tells whether such lines exist and have broken.
2. Horizontal support/resistance zones, then Fibonacci retracements/extensions, then Elliott waves (explicitly the most speculative; report honestly whether automation is reliable).
3. The detection must be **scripts and proven libraries, not AI guessing**. No LLM in the recurring check. No hallucinated tools.
4. The scheduled check: prices fetched at least 5 times per day, preferably about every 10 minutes during market hours, for **40-50 symbols** (US and European stocks such as `.DE` tickers, indices, ETFs; leveraged products watched through their underlying). When price approaches, touches or crosses a structure, an alert goes out. Delivery channel (Telegram or email) is a minor detail already solved; spend at most one paragraph on it. The value lies in everything before it: drawing/detecting structure, turning it into data, getting prices, evaluating, alerting.
5. Cheap: the operator found TradingView alerts workable but too expensive at this scale. Weekly operator effort must be small; typing anchor coordinates by hand for every drawing (1-2 minutes each) was **rejected as impractical**. Acceptable inputs: automatic detection, a drawing app that stores drawings as data, or an approval click on auto-proposed lines.
6. The operator is willing to change the charting environment; TradingView is not mandatory.
</operator_requirements>

<prior_findings>
These results come from an earlier research session. Treat them as **hypotheses to verify, extend or overturn**, not as facts. Do not repeat the work; use it as the starting point and say where you disagree.

**P1. Log-scale channel equation (measured by the earlier session on the operator's NVDA chart, attachment `NVDA_fib_channel_screenshot.webp`).** The level labels fit exactly `ln P(r, b) = ln P0 + k·(b − b0) + r·W`, with level-0 price at the left anchor P0 = 3.396, channel width W = ln(24.01 / 3.396) = 1.956, Fibonacci ratio r, slope k per trading day, `b` a trading-day index. Checks: ratio 0.5 gives 9.03, ratio 1.618 gives 80.43, ratio 2.618 gives 568.71 against 568.77 shown on the chart. A linear price scale would give 13.70 instead of 9.03, so the chart is log scale. TradingView draws lines across bars (weekends and holidays skipped), so time must be a bar index, not a calendar. The slope k could not be derived because the screenshot cut off the date axis. The two green horizontal lines are fixed prices (about 100 and 55 by eye). A drawing therefore reduces to 2-3 anchor points + scale mode + timeframe. The earlier session's first idea was to copy those anchors by hand from each drawing's Settings → Coordinates tab in TradingView; the operator rejected that as too slow.

**P2. Architecture bake-off of the earlier session (weights: running cost 35, integration with the operator's portfolio system 30, reliability 20, build effort 15).**
- Option D, local scheduled Python watchdog (yfinance, TA-Lib, a rule engine, exchange_calendars, existing Telegram sender, Windows Task Scheduler): 84.8. Main risks: Yahoo blocks or rate-limits, PC asleep so checks stop silently. Mitigations: second source (Stooq), stale-data warning, daily "still running" message.
- Option B, one TradingView Pine script and one alert per symbol: 52.3 (about 50 alerts needs a mid-tier plan; reaching local systems needs a public webhook).
- Option A, TradingView's own alert on each drawing: 48.0 (200-300 alerts need the top consumer tier; alerts expire after 2 months on lower tiers).
- Earlier session's claim about plan alert limits came from third-party pages and TradingView support articles; **re-verify current plan limits and prices at primary sources**.

**P3. Rejected before scoring.** Ready-made alert bots that cannot take drawn lines: PKScreener (built for Indian stocks), stockalertbot, StockBot, Telegram-Crypto-Alerts (crypto only). tradingview-mcp (reads the TradingView desktop app through its debugging interface; fragile hidden internals; also against the operator's own rule not to reverse-engineer TradingView).

**P4. Survey of self-hosted "TradingView-like" apps that store drawings as data (read from GitHub by the earlier session; most are only weeks old with 0-4 stars, "plan for one to die").**

| App | Drawing storage | Log scale | Channel / Fib | Alerts on drawn lines | Earlier verdict |
|---|---|---|---|---|---|
| open-chart-desk (MIT, one Docker container, phone layout) | one JSON file per symbol, anchors as time + price | yes | parallel channel, Fib retracement, Fib extension | horizontal price alerts only, Telegram built in | best drawing tool; Fib levels spaced in plain price even on log chart; European ticker support unchecked |
| DegenView (GPL, Rust desktop, about 298 stars) | unknown; has an optional MCP server | not confirmed for main charts | 80+ drawing tools incl. channels and Fib | price-level alerts only | backup; could not confirm drawings are readable externally |
| TickView (Python, Windows, SQLite) | SQLite | unclear | has tools | alerts on trend lines with Telegram | **wrong math**: linear price and calendar days; no alerts on channels or Fib |
| TradedView (MIT, Docker) | SQLite | not verified | trend, horizontal, vertical only | yes on those, Telegram | too few tools |
| OPEN-VIEW, OpenCharts | per symbol | not verified | Fib retracement only | webhooks | weaker fit |
| phone chart-AI apps (Chart Snap etc.) | n/a | n/a | n/a | AI-guessed levels, do not watch the user's own | not suitable |
The five README files are among the uploaded sources. TickView's alert code (not uploadable) computes lines as straight lines in linear price over calendar days, per the earlier session's reading. Re-verify these claims, check whether any has changed, and look for better ones.

**P5. Earlier recommended pipeline.** Draw once in a data-storing app; a scheduled job reads the drawing files; computes today's value of every line (log scale, bar index); fetches prices for all symbols in one batch including the intraday high/low since last check (so a spike between checks is not missed); computes RSI, moving averages, ATR from cached daily data; sets a state per line (above / near within x% / below) and compares with the previous run; evaluates the operator's "buyable" rules; sends a message only on a state change (approaching, touching, breaking, reclaiming); once a day a "still running" message. Support versus resistance is derived from where price is relative to the line and flips automatically after a break.

**P6. Screenshot-to-geometry fallback (earlier session's design, estimates unmeasured).** Screenshot with both axes visible; read axis labels (OCR or vision model); fit pixel position to log price over many labels at once so one misread does not matter; find line pixels by colour with OpenCV; convert to anchors (date + price); the operator approves an overlay before anything goes live. Estimated accuracy 0.5-1% of price (**estimate only**). Rule adopted: never let an AI guess coordinates.

**P7. Earlier design constraints (from the operator's earlier plans, summarized in P10).** A registry of drawn levels must declare log or linear scale explicitly and reject ambiguous ones; a state machine with APPROACHING / TOUCHED / CROSSED / CLEARED; no duplicate alerts on repeated runs; stale data raises a warning, not an alert; an AI- or screenshot-derived line cannot become active without operator confirmation; no scraping or reverse-engineering of TradingView; no LLM in routine polling; nothing places orders.

**P8. Existing assets on the operator side (code not uploadable; described here).** Python stack already installed: TA-Lib, yfinance, OpenBB, pandas, DuckDB; an indicator engine, a Telegram sender, Yahoo and Stooq loaders and three technical-rule documents (moving averages, oscillators, volume confirmation). Windows 11, Task Scheduler, Docker on WSL2. Existing code: a TA-Lib indicator engine class (SMA50/200, RSI, ATR etc. with warmup checks), a Telegram message sender (token and chat id from environment variables), and Yahoo (raw chart endpoint, OHLC pull) and Stooq (CSV, OHLC pull) loaders. No geometry, pivot, trendline, channel or alert-state code exists yet. Propose reuse where it fits; flag gaps.

**P9. Gap that remains open and defines this run.** The earlier session only solved alerting on lines the operator draws or types. It did **not** research whether the structure can be **detected automatically** (pivots, sloped trendlines, channels, S/R zones, auto-Fibonacci, Elliott), nor how professionals and commercial products do it, nor whether these methods are valid. That is the main task now.
**P10. Earlier module plans, essential content (the files themselves cannot be uploaded).** All are historical designs, none were built.
- *M14 indicator engine:* local TA-Lib wrapper, narrow registry (MA50/200, RSI14, slow stochastic, ATR, selected volume transforms), explicit warmup flags (insufficient history gives null, never invented values), daily and weekly never mixed silently, TradingView CSV exports used only as validation fixtures. An implementation exists on the operator side (P8).
- *M15 TradingView event bridge:* use scarce TradingView alerts only for high-value events; webhook JSON with event id, symbol, timeframe, condition id, value, timestamp, no secrets; deduplicate; measure alert-slot use and classify each event as TV_REQUIRED or LOCAL_PREFERRED; do not recreate drawn chart state outside TradingView.
- *M16 local technical watchdog:* deterministic local script on a scheduler; silent when nothing changes, compact JSON event only on state transition or error; last state per symbol in a small local store; standard conditions: percentage move, MA50/MA200 cross or state, RSI/stochastic, ATR expansion, volume breakout; universe is holdings plus an explicit watchlist; stale data suppresses alerts and emits a system warning; tests: each transition fires exactly once, repeated runs send no duplicate, stale input gives warning not alert, 100+ synthetic symbols within a time budget.
- *M17 manual chart levels:* registry types horizontal level, Fibonacci (two anchors + ratios), trendline (two points + extend-right + scale mode), optional channel; common fields id, symbol, timeframe, type, meaning, active, created_at, source_note; geometry computed deterministically respecting scale mode; log/linear ambiguity is rejected unless configured; AI/screenshot-derived candidates need operator confirmation; TradingView-native alerts kept only for drawings that cannot be reproduced locally; tests: horizontal thresholds exact, Fib ratios from known anchors, trendline value on three known dates, unconfirmed candidate cannot go live.
- *M90 future research:* asks whether TradingView offers a supported drawing export, whether a supported UI workflow can read exact coordinates, whether screenshot + vision can propose geometry with confirmation; prohibits reverse-engineering layout storage, cookie extraction, unsupervised screenshot-to-alert; recommends implementing only if supported, reproducible and cheaper than manual entry.
</prior_findings>

<research_directions>
Search broadly in all of these directions. Depth priority: 1, 2, 6, 7, then the rest. For each, name concrete repositories, packages and products with primary URLs.

1. **Pivot and swing detection**: fractals, `scipy.signal.find_peaks` with prominence, ZigZag (percent or ATR threshold), smoothing/kernel regression, persistence-based and wavelet methods. Repainting and look-ahead behaviour. Known weaknesses.
2. **Sloped trendlines and channels**: two-point and multi-touch lines, least squares on pivots, RANSAC, Hough transform, convex-hull / tangent approaches (for example the `trendln` package), regression and standard-deviation channels, parallel-channel fitting with width, ATR bands. Handling of **log scale and bar-index time**. Validity rules: minimum touches, minimum span, tolerance in ATR or percent, close-versus-wick breakout, retest.
3. **Market structure**: deterministic definitions of higher-high / higher-low, lower-high / lower-low, break of structure, change of character; libraries or reference code (for example "smart money concepts" implementations; judge their validity critically, they are often marketing-driven).
4. **Support/resistance zones**: clustering of pivots (KDE, DBSCAN, k-means, histogram or volume-profile peaks), zone width, strength scoring, decay.
5. **Fibonacci automation**: rules for choosing anchor swings automatically, retracement versus extension versus **Fibonacci channel with angle**, log versus linear spacing, multi-scale. Statistical evidence for any edge, including null results.
6. **Alert engine design**: state machine per (symbol, structure), hysteresis, dedupe and re-arm, gaps and intraday spikes (high/low since last check), stale-data detection, exchange calendars (`exchange_calendars`, `pandas_market_calendars`), idempotent scheduling. Compare with TradingView's own semantics ("crossing", "entering channel", "once per bar close").
7. **Commercial products that already automate detection and alerts**, as a capability and price benchmark and as proof the problem is solved: for example TrendSpider (automated trendlines and Fibonacci, raindrop charts, dynamic alerts), Autochartist (automatic pattern and Fibonacci recognition used by brokers), Trading Central, StockCharts alerts, Finviz pattern screeners, MetaTrader / cTrader / Sierra Chart / NinjaTrader alerts on drawn objects, thinkorswim, Barchart, Investing.com. Verify what each actually detects, how it defines a trendline, price tiers, alert limits, any API. These are leads; verify each.
8. **Open-source frameworks and screeners**: backtesting and trading frameworks that include pattern/structure detection or alert engines (for example vectorbt, backtesting.py, QuantConnect LEAN, Jesse, Freqtrade for crypto, OpenBB), indicator libraries (TA-Lib, pandas-ta, finta, `tradingpatterns`, `stock-pattern`, `pyharmonics`, similar), community screeners, MQL5/cTrader open scripts that alert on trendline objects. Judge maintenance and fit for 40-50 equities.
9. **Elliott wave automation**: libraries (for example ElliottWaveAnalyzer, NEoWave-style engines), the rule sets they implement, ambiguity of counts, independent validation. Say plainly if this should be treated as research-grade only.
10. **Chart-pattern recognition** (triangles, wedges, head and shoulders, flags): algorithms and tested accuracy; TA-Lib candlestick patterns only as a baseline.
11. **Reusing Pine Script outside TradingView**: transpilers/runtimes (for example PyneCore, pynescript) and open-licence community indicators for auto trendlines, auto Fibonacci, auto channels; reliability and licence limits. No private TradingView API use.
12. **Drawing-as-data and charting libraries**: web charting libraries with drawing plugins and persistence (for example TradingView Lightweight Charts and its plugins, lightweight-charts-python toolbox), apps from the survey above, new ones since; whether drawings can be exported with exact anchors, log scale and bar-index semantics.
13. **Screenshot / chart-image digitization** (fallback only): tools such as WebPlotDigitizer, research on chart-to-data extraction, tested accuracy, log-axis handling.
14. **Data layer for 40-50 symbols at about 10-minute cadence**: yfinance, Stooq, OpenBB providers, Alpaca, Twelve Data, Polygon, Tiingo, Finnhub, exchange feeds. Rate limits, delay on European exchanges, adjusted versus unadjusted prices, documented outages, terms of use. Recommend a primary and a fallback. Keep short.
15. **Scientific and practitioner validity**: for example work on support and resistance, trendline and channel breakouts, head-and-shoulders and other patterns, kernel-regression pattern recognition (e.g. Lo, Mamaysky and Wang 2000), Osler's support/resistance studies, later replications and critical reviews. Include negative and null findings. State clearly what a triggered alert means: **a structure was reached, not a forecast**.
</research_directions>

<evidence_standard>
"Battle proven" is a graded label, not an adjective. For every candidate, verify at the primary page (repository, package index, vendor site, paper) at research time and record: URL, licence, language, last commit date, latest release date, open-issue health, stars (with date read), contributors, documented tests or CI, reproducible examples (run by you or published), independent third-party reports (distinguished from the project's own claims), known defects (repainting, look-ahead, log-scale mishandling, abandonment), Windows install friction.

Grade: `PROVEN` (independent evidence of sustained real use or validated results), `PLAUSIBLE` (works in demos, thin independent evidence), `UNPROVEN` (claims only), `REJECTED`. Label each datum **measured**, **claimed** or **inferred**, and date-stamp it. Flag projects younger than 3 months or under 100 stars as `NEW/UNSEASONED`: the operator already saw many recently AI-generated projects whose READMEs overstate what the code does. Where the source code is reachable, read the relevant algorithm instead of trusting the README. Prefer: peer-reviewed or reproducible research; library tests and maintainer docs; independent practitioner write-ups; community lists. Star counts, marketing pages and AI-written READMEs are weak evidence.

If you can execute code, run a small honest experiment: take 3-5 candidate libraries; feed identical daily OHLCV series (for example a US large-cap, a broad index ETF, one `.DE` stock, plus a synthetic series with a known log-scale channel as ground truth); report detected slope versus truth, touches, runtime, and whether results change (repaint) when one new bar is appended. If you cannot execute code, say so and provide the exact harness marked **UNEXECUTED**. Never fabricate results.
</evidence_standard>

<comparative_evaluation>
Compare as real alternatives on identical criteria:
(a) auto-detection library suite feeding a local alert engine; (b) operator-drawn lines stored as data and evaluated by a local engine; (c) hybrid: automatic proposals, operator approval click, local monitoring; (d) Pine scripts transpiled or reimplemented outside TradingView; (e) existing open-source screener/alert platforms found in direction 8; (f) commercial products from direction 7 as cost and capability baseline, including TradingView tiers.
Criteria (state and justify weights, keep raw per-criterion scores visible): sloped-line and log-scale correctness; validity evidence; battle-proven grade; non-repainting; cost at 40-50 symbols; data-source robustness; Windows/local operability; maintenance health; integration effort with a Python/DuckDB stack; operator effort per week. Every row has a mandatory **Primary Failure Mode** and Select/Avoid triggers. Re-score the earlier session's options A, B, D alongside, so the old and new analysis are comparable.
</comparative_evaluation>

<required_outputs>
Deliver one complete markdown report in this order (no ZIP). Introduction at most 10% of the report.

1. **Executive answer** (one page): recommended pipeline; top three tools per layer; honest limits; reuse versus build.
2. **Process charts** (Mermaid plus plain-text fallback each): (a) end-to-end from market data to alert; (b) data lineage: which information goes into which stage, with schema; (c) structure-detection internals (pivots, then lines/channels/zones/Fibonacci, then validity filters); (d) alert state machine with transitions and re-arm rules; (e) weekly human-approval loop; (f) failure and recovery (stale data, source outage, machine asleep).
3. **Data schema** for every structure type (horizontal zone, sloped line, parallel channel, Fibonacci channel, retracement, Elliott count): scale (`log`|`linear`), time basis (`bar_index`|`calendar`), anchors, slope, width, confidence, provenance (`auto`|`operator`), approval status. Include a worked example reproducing the NVDA log-scale equation in P1.
4. **Tool dossier**: one row per candidate with the evidence fields and grade, grouped by layer, with URLs.
5. **Architecture bake-off** with Primary Failure Mode and Select/Avoid triggers, ranked verdict.
6. **Validity assessment** per structure type: "detects reliably" separated from "predicts profitably".
7. **Experiment report** (executed or UNEXECUTED harness).
8. **Build-versus-reuse map** for a Python/DuckDB/Windows stack, glue code needed, effort in plain terms, and fixture tests that would prove correctness (known-answer log-scale slope, no-repaint, duplicate-alert, stale-data).
9. **Corrections to prior findings**: every point in P1-P9 confirmed, corrected or overturned, with evidence.
10. **Risk and gaps ledger**; at most five operator decisions, each with a recommendation.
11. **Source list** with access dates.
</required_outputs>

<boundaries>
- Research and design only. Do not ask for credentials, do not scrape TradingView, do not use its private endpoints, do not recommend reverse engineering it.
- No investment advice: symbols are test data only; no position sizing, no order placement, no "buy" calls.
- Recommend only tools you located at a primary URL. Cite by link and section; do not paste long source text or code.
- Do not narrow options to what is easy; report strong tools even when integration is hard, and say so.
- If the scope exceeds one run, return a split plan and complete directions 1, 2 and 6 first rather than shallow coverage of everything.
- At most about 10% of the report on notification delivery, data vendors and TradingView background.
</boundaries>

<validation_and_delivery>
Before finalizing verify: every tool has a primary URL and a grade; every number is labeled measured, claimed or inferred and dated; log-scale and bar-index handling is stated for each line-fitting tool; repainting and look-ahead are addressed for each detection method; the validity assessment includes null or negative results; charts render and match the text; no section contradicts another; unexecuted experiments are labeled; every prior finding P1-P9 is addressed.

The run succeeds when the evidence-graded dossier, scored comparison, process charts, data schema, corrections to prior findings and build-versus-reuse map are complete, consistent and delivered as one complete markdown report. The chat reply stays short: link, recommended architecture, biggest uncertainties, decisions the operator must make.
</validation_and_delivery>

## End prompt
