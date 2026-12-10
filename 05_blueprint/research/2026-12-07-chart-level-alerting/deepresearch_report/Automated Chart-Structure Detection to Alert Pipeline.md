# Automated Chart-Structure Detection to Alert Pipeline: Research Dossier and Architecture Decision Basis

## 1. Executive Answer

The most reliable, low-cost architecture for turning raw OHLCV data into mathematically defined sloped structures and deduplicated 10-minute alerts across 40–50 US and European (`.DE`) symbols—without per-alert fees or an LLM in the polling loop—is **Architecture (c): a Hybrid Local Auto-Proposal, Weekly Operator Approval, and Deterministic DuckDB Watchdog** (weighted score **90.9/100**). Fully unsupervised open-source pattern detectors suffer from shifting slopes and alert fatigue as new pivots confirm, whereas purely manual drawing across 50 symbols consumes excessive weekly operator time and relies on unseasoned self-hosted chart clones. Decoupling **weekly candidate generation** (deterministic Python scripts proposing causal log-space trendlines, parallel/Fibonacci channels, and clustered horizontal zones) from **10-minute live monitoring** (evaluating frozen, operator-approved anchors against batched intraday prices) eliminates repainting, enforces exact log-scale bar-index geometry, integrates natively with your existing IPOS playbook (`TECH_MOVING_AVERAGES`, `TECH_OSCILLATORS`, `TECH_VOLUME_CONFIRMATION`), and keeps recurring software costs at €0–$30/month.

No single open-source repository delivers production-grade log-scale sloped channels, non-repainting structure logic, and stateful alerting out of the box. Instead, quantitative practitioners compose battle-proven scientific primitives—**SciPy**, **scikit-learn**, **TA-Lib**, **DuckDB**, and **exchange_calendars**—connected by roughly 600–900 lines of deterministic Python glue. The table below summarizes the top three verified tools per pipeline layer as of `2026-12-08`.

|**Pipeline Layer**|**#1 Recommended Tool (Grade)**|**#2 Alternative (Grade)**|**#3 Alternative / Baseline (Grade)**|
|---|---|---|---|
|**1. Pivot & Swing Detection**|Custom Causal ZigZag / Fractal on `NumPy` (`PROVEN` method)|`scipy.signal.find_peaks` with prominence (`PROVEN` library; non-causal unless lagged)|`deepcharles/ruptures` change-point detection (`PROVEN` library)|
|**2. Sloped Lines & Channels**|`scipy.stats.theilslopes` + log-space residual quantiles (`PROVEN`)|`sklearn.linear_model.RANSACRegressor` on log pivots (`PROVEN`)|`scipy.spatial.ConvexHull` tangent envelope (`PROVEN`; core math behind `trendln`)|
|**3. Horizontal S/R & Structure**|`sklearn.cluster.DBSCAN` on log-price pivots (`PROVEN`)|`sklearn.neighbors.KernelDensity` (KDE) pivot clustering (`PROVEN`)|Deterministic causal HH/HL state tracker (`PROVEN` logic; replaces repainting SMC wrappers)|
|**4. Indicators & Calendars**|`TA-Lib` v0.8.3 (existing IPOS asset; bundled Windows wheels) (`PROVEN`)|`exchange_calendars` (supports `XNYS`, `XNAS`, `XETR`) (`PROVEN`)|`pandas_market_calendars` (mirrors `exchange_calendars`) (`PROVEN`)|
|**5. Visual Review / Approval UI**|`tradingview/lightweight-charts` v5 (Apache-2.0, local approval page) (`PROVEN`)|`louisnw01/lightweight-charts-python` Toolbox (`PLAUSIBLE`)|`open-chart-desk` (MIT, Docker, JSON storage; `PLAUSIBLE` / `NEW/UNSEASONED`)|
|**6. Market Data (40–50 US/EU)**|`yfinance` 1.8.0 ($0 primary via `curl_cffi`, batched intraday) (`PLAUSIBLE`)|`EODHD` EOD + Intraday ($29.99/mo paid fallback, XETRA + US) (`PROVEN`)|`Twelve Data` (free US 800 credits/day; paid EU Cboe add-on) (`PROVEN`)|
|**7. Commercial Baseline**|TradingView Premium ($59.95/mo ann.; 400 price + 400 tech alerts) (`PROVEN`)|TrendSpider Enhanced/Adv. ($95.76–$233/mo ann.; auto trendlines/Fibs) (`PROVEN`)|Sierra Chart Pkg 10 ($36/mo; native C++ trendline alerts, steep UX) (`PROVEN`)|

Three honest operational limits frame this build decision. First, **a triggered alert means only that a mathematically defined chart structure was reached—not a directional price forecast**; academic evidence shows that while horizontal support/resistance and certain nonlinear patterns exhibit statistical structure, standalone Fibonacci retracements lack reliable predictive power over random benchmarks in equity indices. Second, automated Elliott Wave libraries (`ElliottWaveAnalyzer`) remain strictly research-grade due to retroactive relabeling and combinatorial ambiguity and should be excluded from live alerts. Third, **Stooq's automated historical CSV endpoint broke for automated scripts starting April 2026** (returning empty responses while manual downloads still worked), invalidating the prior session's zero-cost backup assumption. You should **reuse** your existing TA-Lib engine, Telegram sender, DuckDB database, and technical playbook rules, **adopt** `SciPy`, `scikit-learn`, `exchange_calendars`, and `Lightweight Charts v5`, and **build** only the deterministic geometry module, causal proposal generator, DuckDB state machine, and lightweight weekly approval UI.

## 2. Process Charts

The six process flows below specify the exact operational architecture, data contracts, internal detection pipeline, alert state transitions, weekly human governance loop, and failure-recovery paths. Each flow includes a Mermaid chart and a structured plain-text fallback.

### 2(a) End-to-End Pipeline: Raw Market Data to Deduplicated Alert

Mermaid

```mermaid
flowchart LR
    A[Market Data Fetcher\nyfinance primary / EODHD fallback] --> B{Freshness &\nCalendar Gate}
    B -->|Market Closed| Z1[No-Op Exit]
    B -->|Stale / Outage| W[Emit SYSTEM Stale Warning]
    B -->|Fresh OHLCV| C[DuckDB Bar Store\nDaily + Intraday 5m/10m]
    C --> D[Indicator Engine\nExisting TA-Lib Wrapper]
    C --> E[Structure Geometry Engine\nLog/Linear + Bar Index]
    R[(DuckDB Structure Registry\nAPPROVED Structures Only)] --> E
    D --> F[Rule & State Evaluator\nAPPROACHING/TOUCHED/CROSSED/CLEARED]
    E --> F
    S[(DuckDB Alert State Store)] <--> F
    F -->|No State Change| Z2[Silent Exit]
    F -->|Valid Transition| G[Playbook Filter\nMA200 / RSI / Volume / IPOS Regime]
    G --> H[Telegram Sender +\nIPOS Action/Watch Register]
```

**Plain-Text Fallback (End-to-End Sequence):**

1. **Calendar Gate:** Windows Task Scheduler invokes `ipos watch` every 10 minutes (Mon–Fri, 08:00–22:30 CET). `exchange_calendars` filters the 40–50 symbol universe to venues currently open (`XETR` for `.DE`, `XNYS`/`XNAS` for US). Closed markets exit silently.
    
2. **Batched Price Acquisition:** Active symbols are pulled in a single batched intraday request (`5m` candles since the previous checkpoint, capturing interim high/low spikes) from `yfinance`, failing over to `EODHD` upon HTTP 429 or empty payloads.
    
3. **Freshness Check:** If bar timestamps lag exchange time past the staleness budget (e.g., >30 minutes during regular hours, allowing for Yahoo's ~15-minute intraday delay), market alerts are suppressed and one deduplicated `SYSTEM` warning is emitted.
    
4. **Geometry & Indicator Evaluation:** Fresh OHLCV updates DuckDB. Your existing TA-Lib wrapper updates SMA50/200, RSI14, Slow Stochastic, ATR14, and relative volume. Simultaneously, the Geometry Engine evaluates every `APPROVED` structure at current `bar_index` `b` respecting its explicit `scale` (`log` or `linear`).
    
5. **State Machine & Playbook Enrichment:** Each `(symbol, structure_id, sub_level)` tuple compares current intraday `[Low, High, Close]` against prior persisted state. Only genuine state transitions pass through IPOS regime and playbook rules (`TECH_MOVING_AVERAGES`, `TECH_OSCILLATORS`, `TECH_VOLUME_CONFIRMATION`) to Telegram and `action_watch_register.json`.
    

### 2(b) Data Lineage: Stage Inputs, Formats, and Storage Contracts

Mermaid

```mermaid
flowchart TD
    S1[Stage 1: Raw OHLCV\nJSON from Yahoo/EODHD\nsymbol, ts_utc, O, H, L, C, V, adj_factor] --> S2[Stage 2: Canonical Bar Table\nDuckDB: bars_daily & bars_intraday\n+ monotonic bar_index per symbol/tf]
    S2 --> S3[Stage 3: Indicator Snapshot\nDuckDB: indicators_daily\nsma50, sma200, rsi14, stoch_k/d, atr14, warmup_ok]
    S2 --> S4[Stage 4: Causal Pivots\nDuckDB: swing_pivots\npivot_idx, confirmed_at_idx, type, price, ln_price]
    S4 --> S5[Stage 5: Candidate & Approved Structures\nDuckDB: chart_structures\nJSON anchors, scale, time_basis, slope_k, width_W, status]
    S2 --> S6[Stage 6: Live Level Projection\nIn-Memory DataFrame\nlevel_price_now, dist_pct, dist_atr, wick_touch, close_cross]
    S5 --> S6
    S3 --> S7[Stage 7: Alert State & Events\nDuckDB: alert_state & market_events\nprev_state, curr_state, event_id, payload_json]
    S6 --> S7
```

**Plain-Text Fallback (Data Lineage Table):**

|**Stage**|**Input Format**|**Deterministic Transformation**|**Output Table & Key Fields**|
|---|---|---|---|
|**1. Ingestion**|Yahoo / EODHD JSON|Normalize symbol (`SAP.DE`, `NVDA`), UTC timestamp, split-adjustment factor|Staging DataFrame (`symbol, ts_utc, o, h, l, c, v, source`)|
|**2. Canonical Bars**|Staging frame + `exchange_calendars`|Deduplicate bars, assign contiguous integer `bar_index` (`0..N`) per `(symbol, timeframe)`|DuckDB `bars_daily`, `bars_intraday`|
|**3. Indicators**|`bars_daily` / `bars_weekly`|Existing M14 TA-Lib engine with explicit `warmup_ok` boolean (never invent nulls)|DuckDB `indicators_snapshot` (`sma50, sma200, rsi14, atr14, rel_vol`)|
|**4. Causal Pivots**|`bars_daily` (`High, Low, Close`)|Causal ZigZag or `(L, R)` fractal; pivot recorded only when `current_bar >= pivot_idx + lag`|DuckDB `swing_pivots` (`pivot_idx, confirmed_idx, kind, price, ln_price`)|
|**5. Structure Registry**|`swing_pivots` + Weekly Approval UI|Fit lines/channels/zones/Fibs; store frozen anchors with explicit `scale` & `approval_status`|DuckDB `chart_structures` (`PROPOSED \| APPROVED \| REJECTED \| EXPIRED`)|
|**6. Level Projection**|`chart_structures (APPROVED)` + latest bars|Evaluate `P(r, b_now)` via log/linear formula; compute distance in `%` and `ATR14`|In-memory evaluation frame (`level_now, high_since_last, low_since_last`)|
|**7. Alert State & Log**|Evaluation frame + `indicators_snapshot`|Run hysteresis state machine, deduplicate via `event_id`, emit normalized `MARKET_ALERT`|DuckDB `alert_state`, `market_events`, Telegram JSON|

### 2(c) Structure-Detection Internals (Weekly Proposal Engine)

Mermaid

```mermaid
flowchart TD
    I[Daily/Weekly OHLCV\nLog-Transformed: y = ln Price\nX = Contiguous bar_index] --> P1[Causal Pivot Extraction\nFractal L=5..10, R=5..10\n+ Causal ATR/Pct ZigZag]
    P1 --> MS[Market Structure Classifier\nHH/HL Uptrend vs LH/LL Downtrend\nBOS & CHoCH Flags]
    P1 --> SL[Sloped Line Fitting\nTheil-Sen / RANSAC / Lower-Upper Convex Hull\non Confirmed Lows & Highs]
    SL --> CH[Parallel & Fib Channel Builder\nFix Slope k, Fit Opposite Rail Width W\nAttach Optional Fib Ratios r]
    P1 --> HZ[Horizontal S/R Clustering\nDBSCAN eps=1.5-2.5% log\n+ KDE Peak Density]
    P1 --> FB[Auto-Fibonacci Retracement\nDominant Confirmed Swing Pair\nLog-Spaced Ratios]
    MS --> VF
    CH --> VF
    HZ --> VF
    FB --> VF
    VF[Validity & Quality Filter Gate\nMin Touches >= 3 / Min Span >= 30 bars\nMax Violation Tolerance <= 0.5 ATR\nProximity to Current Price <= 4 ATR] --> OUT[Rank Top 2-3 Candidates/Symbol\nWrite as status=PROPOSED]
```

**Plain-Text Fallback (Detection Internals):**

1. **Coordinate Normalization:** Daily and weekly OHLCV series are mapped to `(b, ln P)` coordinates (contiguous trading-bar index against natural log of price) before any line fitting.
    
2. **Causal Pivot Extraction:** Two causal extractors run in parallel: a symmetric fractal detector `(L, R)` confirming pivots strictly at bar `i + R`, and a causal log-percentage/ATR ZigZag that excludes the active unconfirmed final leg.
    
3. **Structure Fitting Branches:** Confirmed alternating pivots feed four deterministic branches: (i) a **Market Structure** tracker classifying `HH/HL` vs. `LH/LL` regimes and flagging `BOS` (Break of Structure) or `CHoCH` (Change of Character) strictly upon bar close beyond prior confirmed swings; (ii) **Sloped Trendlines and Channels** fitted to confirmed lows and highs via `Theil-Sen` (primary), `RANSAC`, and `ConvexHull` outer tangents, with opposite parallel rails set by the 95th-percentile or outer-pivot log-residual `W` and optional Fibonacci ratios `r`; (iii) **Horizontal S/R Zones** clustered via `DBSCAN` (`eps = 0.015–0.025` in natural log space, `min_samples = 3`) and scored by touch count and recency decay; and (iv) **Auto-Fibonacci Retracements** anchored to the dominant confirmed impulse swing with log-spaced ratios.
    
4. **Validity Filtering:** Candidates failing minimum quality rules (fewer than 3 non-overlapping touches separated by at least 15 bars, span under 30 bars, interior close violations above `0.5 * ATR14`, or distance beyond `4 * ATR14` from current price—mirroring TrendSpider's ATR proximity pruning) are rejected. Surviving candidates enter DuckDB with `approval_status = 'PROPOSED'`.
    

### 2(d) Alert State Machine: Transitions, Hysteresis, and Re-Arm Rules

Mermaid

```mermaid
stateDiagram-v2
    [*] --> CLEAR_ABOVE : Price > Level + Approach_Band
    [*] --> CLEAR_BELOW : Price < Level - Approach_Band
    CLEAR_ABOVE --> APPROACHING_FROM_ABOVE : Low <= Level + Approach_Band\n(Emit APPROACHING)
    APPROACHING_FROM_ABOVE --> CLEAR_ABOVE : Close > Level + Approach_Band + Hysteresis\n(Re-arm, Silent)
    APPROACHING_FROM_ABOVE --> TOUCHED : Low <= Level + Touch_Tol\nand Close >= Level - Break_Tol\n(Emit TOUCHED)
    APPROACHING_FROM_ABOVE --> CROSSED_BELOW : Close < Level - Break_Tol\n(Emit CROSSED_DOWN)
    TOUCHED --> CROSSED_BELOW : Close < Level - Break_Tol\n(Emit CROSSED_DOWN)
    TOUCHED --> CLEAR_ABOVE : Close > Level + Approach_Band + Hysteresis\n(Emit REJECTED/BOUNCE & Re-arm)
    CROSSED_BELOW --> CLEAR_BELOW : Close < Level - Approach_Band - Hysteresis\n(Role Flips to Resistance, Silent)
    CROSSED_BELOW --> RECLAIMED_ABOVE : Close > Level + Break_Tol\n(Emit RECLAIMED_UP)
    CLEAR_BELOW --> APPROACHING_FROM_BELOW : High >= Level - Approach_Band\n(Emit APPROACHING)
    APPROACHING_FROM_BELOW --> CROSSED_ABOVE : Close > Level + Break_Tol\n(Emit CROSSED_UP)
    CROSSED_ABOVE --> CLEAR_ABOVE : Close > Level + Approach_Band + Hysteresis\n(Role Flips to Support, Silent)
```

**Plain-Text Fallback (State Machine & TradingView Semantic Comparison):**

1. **Volatility-Scaled Thresholds:** Each active level `L(b)` defines four bands: `Touch_Tol = max(0.3%, 0.15 * ATR14)`, `Break_Tol = max(0.5%, 0.25 * ATR14)`, `Approach_Band = max(2.0%, 0.75 * ATR14)`, and `Hysteresis = 0.25 * ATR14`.
    
2. **Intraday Spike & Wick vs. Close Rules:** Every 10-minute poll scans the 5-minute `[High_since_last, Low_since_last]` envelope so transient mid-interval spikes trigger `TOUCHED`, whereas `CROSSED_BELOW` and `CROSSED_ABOVE` require a confirmed bar close past `Break_Tol` (configurable as 10-minute or daily close, matching TradingView's _"Once Per Bar Close"_ vs. _"Crossing"_ options).
    
3. **Deduplication, Re-Arm, and Role Flip:** Notifications fire exclusively on edge transitions keyed by `(structure_id, sub_level, bar_bucket, transition_type)`. Remaining inside `TOUCHED` across repeated polls emits zero duplicates. Re-arming `APPROACHING` requires price to clear `Approach_Band + Hysteresis`, avoiding boundary chatter (and preventing the alert-storm auto-stops seen on TradingView when conditions fire >15 times in 3 minutes). Support vs. resistance is derived dynamically from price side and flips automatically once price clears the opposite band.
    

### 2(e) Weekly Human-Approval Loop

Mermaid

```mermaid
flowchart LR
    W1[Saturday Batch Job\nRun Causal Detector on 40-50 Symbols] --> W2[Generate Static Chart Cards\nor Local Lightweight-Charts Review Page]
    W2 --> W3[Operator Weekly Review\n15-25 min total]
    W3 --> D1{Review Proposed\n& Active Lines}
    D1 -->|Approve Proposal| A1[Status: APPROVED\nAnchors Frozen in DuckDB]
    D1 -->|Adjust Anchor / Draw Manual| A2[Drag Anchor in Local UI\nSave provenance=operator, APPROVED]
    D1 -->|Reject / Archive Broken| A3[Status: REJECTED / EXPIRED\nExcluded from Polling]
    A1 --> V[Run Sanity Check\nipos watch --check --dry-run]
    A2 --> V
    A3 --> V
    V --> L[Live 10-Minute Watchdog\nMon-Fri Monitoring]
```

**Plain-Text Fallback (Weekly Governance Loop):**

1. **Weekend Proposal Generation:** Alongside Saturday's IPOS review run, `propose.py` scans all 40–50 tickers, leaves intact `APPROVED` structures untouched, flags broken lines as `NEEDS_REVIEW`, and inserts up to 2–3 ranked `PROPOSED` structures per symbol into DuckDB.
    
2. **Rapid Visual Triage (~15–25 min/week):** You review log-scale charts in a local `Lightweight Charts v5` browser page (or static PNG review cards in Phase 1), where active lines appear solid and proposals appear dashed. Clicking **Approve** freezes the anchor coordinates (`approval_status = 'APPROVED'`), clicking **Reject** dismisses the candidate, and dragging an anchor saves a manual override (`provenance = 'operator'`).
    
3. **Pre-Market Validation Gate:** `PROPOSED`, `REJECTED`, or `scale = null` records are strictly blocked from live alerting. Running `ipos watch --check --dry-run` prints Monday's exact projected line values for spot verification.
    

### 2(f) Failure, Staleness, and Recovery Flow

Mermaid

```mermaid
flowchart TD
    T[Task Scheduler Trigger\nEvery 10 min Mon-Fri] --> LCK{Lockfile Active?}
    LCK -->|Yes, Age < 8m| SKIP[Abort Overlapping Run]
    LCK -->|No / Stale Lock| RUN[Start Watchdog Run]
    RUN --> F1[Fetch Primary: yfinance]
    F1 -->|HTTP 429 / Empty| F2[Backoff & Fetch Fallback: EODHD]
    F1 -->|OK| CHK
    F2 -->|Fail| SYS1[Suppress Market Alerts\nEmit Deduped SYSTEM Outage Alert]
    F2 -->|OK| CHK
    CHK{Timestamp Fresh &\nValid OHLC?} -->|Stale / NaN / Split Jump| SYS2[Suppress Symbol Alerts\nEmit SYSTEM Stale-Data Warning]
    CHK -->|Valid| EVAL[Evaluate Structures & Emit Alerts]
    EVAL --> HB[Update last_success_ts in DuckDB]
    HB --> DLY{18:00 CET Daily\nHeartbeat Due?}
    DLY -->|Yes| SENDHB[Send Daily Still-Running Summary\nSymbols / Active Lines / Stale Count]
    DLY -->|No| END[Clean Exit]
    WAKE[PC Sleep / Reboot Recovery] -.->|Task Scheduler: Run ASAP After Missed Start| T
```

**Plain-Text Fallback (Resilience & Recovery Sequence):**

1. **Overlap & Idempotency Guard:** A PID lockfile aborts overlapping executions if a network request hangs. Alert states commit to DuckDB only after delivery confirmation, guaranteeing reruns on identical bars emit zero duplicate notifications.
    
2. **Source Failover & Staleness Suppression:** When `yfinance` returns HTTP 429 or empty frames, the loader backs off and queries `EODHD`. If both fail or returned timestamps exceed venue staleness thresholds (or exhibit an unrecorded split jump), market alerts for affected tickers are suppressed and a single deduplicated `SYSTEM` warning is dispatched.
    
3. **Sleep Recovery & Silent-Failure Detection:** Windows Task Scheduler enables _"Run task as soon as possible after a scheduled start is missed"_, complemented by a mandatory 18:00 CET daily **"Still Running" heartbeat** summarizing watched symbols, active structures, and stale-data count—making any silent PC sleep or crash immediately visible.
    

## 3. Machine-Readable Data Schema and NVDA Worked Example

### 3.1 Canonical Structure Schema (DuckDB / JSON)

Every monitored structure conforms to a single validated schema in DuckDB. Missing or ambiguous price scales (`scale = null`) or unapproved statuses (`approval_status != 'APPROVED'`) raise a hard validation error at load time, enforcing prior IPOS constraints P7 and M17.

|**Field**|**Type / Enum**|**Required**|**Description & Validation Rule**|
|---|---|---|---|
|`structure_id`|`STRING` (UUID/slug)|Yes|Immutable unique identifier (e.g., `NVDA-FIBCH-01`).|
|`symbol`|`STRING`|Yes|Canonical ticker (`NVDA`, `SAP.DE`, `^GSPC`).|
|`exchange_mic`|`STRING`|Yes|ISO 10383 MIC (`XNAS`, `XNYS`, `XETR`) mapped to `exchange_calendars`.|
|`timeframe`|`ENUM('1D','1W','1H')`|Yes|Explicit bar resolution; daily and weekly series are never mixed silently.|
|`structure_type`|`ENUM`|Yes|`horizontal_zone`, `sloped_trendline`, `parallel_channel`, `fib_channel`, `fib_retracement`, `elliott_count`.|
|`scale`|`ENUM('log','linear')`|Yes|Mandatory explicit scale mode. Ambiguous/null values are rejected.|
|`time_basis`|`ENUM('bar_index','calendar')`|Yes|Default `'bar_index'` (trading bars skipping weekends/holidays to match TradingView).|
|`anchors`|`JSON Array`|Yes|Ordered `{role, date, bar_index, price}` points (1 for horizontal, 2 for trendline/Fib retracement, 3 for parallel/Fib channel, 4–6 for Elliott).|
|`geometry_params`|`JSON Object`|Yes|Derived deterministic math: `slope_k` (per bar in `ln P` or linear `P`), `width_W` (channel height in `ln P` or linear `P`), `zone_half_width`, `ratios` array, `extend_right` (`bool`).|
|`quality_metrics`|`JSON Object`|Yes|`touches` (`int`), `span_bars` (`int`), `max_violation_atr` (`float`), `confidence` (`0.0–1.0`).|
|`provenance`|`ENUM('auto','operator','hybrid')`|Yes|`'auto'` = script proposed; `'operator'` = manually drawn; `'hybrid'` = auto-proposed and operator-adjusted.|
|`approval_status`|`ENUM`|Yes|`'PROPOSED'`, `'APPROVED'`, `'REJECTED'`, `'EXPIRED'`, `'NEEDS_REVIEW'`. Only `'APPROVED'` is live-monitored.|
|`alert_policy`|`JSON Object`|Yes|`approach_atr`, `touch_atr`, `break_atr`, `hysteresis_atr`, `confirm_on_close` (`bool`), `playbooks` list.|
|`audit_meta`|`JSON Object`|Yes|`created_at`, `approved_at`, `detector_version`, `adj_basis`, `source_note`.|

### 3.2 Structure-Type Geometry Specifications

|**Structure Type**|**Anchors Required**|**Deterministic Evaluation at Target Bar b (scale='log', time_basis='bar_index')**|**Operational Notes**|
|---|---|---|---|
|**`horizontal_zone`**|1 center (`price_c`) + bounds `[P_lo, P_hi]`|Constant price band `[P_lo, P_hi]`; log half-width `0.5 * ln(P_hi / P_lo)`|`slope_k = 0`; clustered via `DBSCAN`/`KDE` or drawn manually.|
|**`sloped_trendline`**|2 points `(b0, P0)`, `(b1, P1)`|`ln P(b) = ln P0 + k * (b - b0)`, where `k = (ln P1 - ln P0) / (b1 - b0)`|Requires `b1 > b0`; linear mode evaluates `P(b) = P0 + m * (b - b0)`.|
|**`parallel_channel`**|3 points: baseline `(b0, P0), (b1, P1)` + opposite rail `(b2, P2)`|Base rail `r = 0`, outer rail `r = 1`: `ln P(r, b) = ln P0 + k * (b - b0) + r * W`, where `W = ln P2 - [ln P0 + k * (b2 - b0)]`|Midline evaluated at `r = 0.5`.|
|**`fib_channel`**|3 points (same as parallel channel) + `ratios` array|Evaluates every ratio `r`: `P(r, b) = P0 * exp(k * (b - b0) + r * W)`|Exact generalization reproducing NVDA P1.|
|**`fib_retracement`**|2 swing points `(b_start, P_start)`, `(b_end, P_end)` + `ratios`|Horizontal post-swing levels: `ln P(r) = ln P_end - r * (ln P_end - ln P_start)`|Enforces log-ratio spacing when `scale='log'`, avoiding `open-chart-desk`'s linear-Fib defect.|
|**`elliott_count`**|4–6 labeled swing pivots `(W0..W5)` or `(A,B,C)`|Non-alerting record storing wave rule flags (`w2_no_retrace_100`, `w3_not_shortest`, `w4_no_overlap_w1`) and invalidation level|**Research-grade only; locked from automated alert emission**.|

### 3.3 Worked Example: Reproducing the NVDA Log-Scale Fibonacci Channel (P1)

Running an ordinary least-squares fit in natural-log space across all nine price labels visible on the uploaded `NVDA_fib_channel_screenshot.webp` (`0.0` at `3.40` through `2.618` at `568.77`) confirms the log-scale channel equation (**measured**, `2026-12-08`):

$$\ln P(r, b) = \ln P_0 + k \cdot (b - b_0) + r \cdot W$$

At the left anchor (`b = b_0`), the measured fit yields `P0 = 3.3970` and `W = 1.955797` with `R^2 = 0.9999999315`, reproducing every displayed chart label within `±0.09%` (two-decimal chart rounding). Linear interpolation fails severely: at ratio `0.5`, linear scaling predicts `$13.70` versus the observed `$9.03` (`+51.7%` error), and at ratio `2.618`, it predicts `$57.36` versus `$568.77` (`-89.9%` error).

Because the uploaded NVDA screenshot crops the date axis, the trading-day slope `k` cannot be extracted from the image. Once three confirmed anchor bars are stored (using measured `P0 = 3.397` and `W = 1.955797`, alongside illustrative placeholder dates and `slope_k` below), the canonical DuckDB JSON entry is:

JSON

```json
{
  "structure_id": "NVDA-FIBCH-01",
  "symbol": "NVDA",
  "exchange_mic": "XNAS",
  "timeframe": "1D",
  "structure_type": "fib_channel",
  "scale": "log",
  "time_basis": "bar_index",
  "anchors": [
    {"role": "base_start", "date": "2019-06-03", "bar_index": 0, "price": 3.397},
    {"role": "base_end", "date": "2022-10-14", "bar_index": 850, "price": 11.23},
    {"role": "parallel_rail", "date": "2019-06-03", "bar_index": 0, "price": 24.01}
  ],
  "geometry_params": {
    "slope_k": 0.0014066,
    "width_W": 1.955797,
    "ratios": [0.0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0, 1.618, 2.618],
    "extend_right": true
  },
  "quality_metrics": {"touches": 5, "span_bars": 850, "max_violation_atr": 0.35, "confidence": 0.86},
  "provenance": "operator",
  "approval_status": "APPROVED",
  "alert_policy": {
    "approach_atr": 0.75, "touch_atr": 0.15, "break_atr": 0.25, "hysteresis_atr": 0.25,
    "confirm_on_close": true, "playbooks": ["TECH_MA200_GOV", "TECH_OSC_PULLBACK"]
  },
  "audit_meta": {
    "created_at": "2026-12-08T09:00:00Z", "approved_at": "2026-12-08T09:05:00Z",
    "detector_version": "manual-anchor-v1", "adj_basis": "split_adjusted",
    "source_note": "P0 and W measured from screenshot; dates and slope_k illustrative"
  }
}
```

## 4. Evidence-Graded Tool Dossier

Every tool below was audited against primary repositories, registries, or vendor documentation as of `2026-12-08`. Each datum is labeled **measured** (verified at primary source or executed in code), **claimed** (vendor, third-party tracker, or README assertion without independent reproduction), or **inferred** (deduced from architecture or API design). Projects younger than 3 months or under 100 stars are flagged **`NEW/UNSEASONED`**.

### Layer 1: Pivot and Swing Detection

|**Tool / Library**|**Primary URL**|**License / Lang**|**Activity, Release & Stars (Date)**|**Log Scale & Bar Index**|**Repainting & Look-Ahead Behavior**|**Windows Install / Known Defects**|**Grade**|
|---|---|---|---|---|---|---|---|
|**SciPy `signal.find_peaks`**|[scipy.org](https://scipy.org/)|BSD-3 / Python-C|Core scientific stack; `v1.13.1` executed in benchmark (`measured`, `2026-12-08`)|Caller passes `ln(P)` & `bar_index` (`measured`)|**Non-causal by default**: prominence depends on future right-side troughs; must lag confirmation or freeze|Zero friction (`pip` wheel). Prominence requires asset-volatility scaling (`ATR` or log width).|**`PROVEN`**|
|**Causal Fractal / Causal ZigZag (Custom NumPy)**|Algorithmic primitive (benchmarked in Sec. 7)|MIT (in-house) / Python|~35 LOC pure `NumPy 2.1.3` (`measured`, `2026-12-08`)|Native `ln(P)` & `bar_index` (`measured`)|**Strictly causal (`0.0 bps` repaint)** when unconfirmed active leg is excluded and fractals wait `R` bars|Zero friction. Inherent confirmation lag of `R` bars (fractals) or `pct_thresh` reversal (ZigZag).|**`PROVEN`** (method)|
|**`deepcharles/ruptures`**|[github.com/deepcharles/ruptures](https://github.com/deepcharles/ruptures)|BSD-2-Clause / Python-C|~1.9k stars (`claimed`, OpenReview dataset), `v1.1.9` (`measured`, Jan 2025 citation)|Caller passes `ln(P)` & `bar_index` (`inferred`)|**Offline/retrospective by default** (PELT/Dynp re-segment prior regimes as new bars arrive)|Easy `pip` install. Built for regime shifts rather than clean swing wicks.|**`PROVEN`**|
|**`erdogant/findpeaks`**|[github.com/erdogant/findpeaks](https://github.com/erdogant/findpeaks)|Custom / LICENSE present (`UNVERIFIED` SPDX) / Python|~292 stars, 39 forks (`claimed`, ecosyste.ms); persistence homology + topology|Caller passes `ln(P)` (`inferred`)|**Non-causal**: persistence scores of recent peaks mutate when deeper troughs form later|Easy `pip` install. Heavily oriented toward 2D image peaks; thin financial validation.|**`PLAUSIBLE`**|
|**`jbn/ZigZag`**|[github.com/jbn/ZigZag](https://github.com/jbn/ZigZag)|`LICENSE.txt` (`UNVERIFIED` SPDX) / Python-Cython|Legacy repo (`LICENSE.txt` 13 yrs old; sparse modern maintenance) (`measured`)|1D price array; linear pct thresholds (`inferred`)|**Repaints final leg** unless caller explicitly strips final pivot|Cython build friction on modern Windows Python 3.12/3.13; superseded by 20-line pure NumPy.|**`REJECTED`** (stale)|

### Layer 2: Sloped Trendlines, Parallel Channels, and Market Structure

|**Tool / Library**|**Primary URL**|**License / Lang**|**Activity, Release & Stars (Date)**|**Log Scale & Bar Index**|**Repainting & Look-Ahead Behavior**|**Windows Install / Known Defects**|**Grade**|
|---|---|---|---|---|---|---|---|
|**`scipy.stats.theilslopes` + Residual Quantiles**|[scipy.org](https://scipy.org/)|BSD-3 / Python|Core SciPy stack (`v1.13.1` tested, `measured`, `2026-12-08`)|Native on `(bar_index, ln P)` (`measured`)|**`0.0 bps` repaint** on 1-bar append & `-11.3%` crash shock when fed causal ZigZag pivots|Zero friction. Deterministic median-slope estimator (no random seed); resists outlier wicks.|**`PROVEN`**|
|**`sklearn.linear_model.RANSACRegressor`**|[scikit-learn.org](https://scikit-learn.org/)|BSD-3 / Python|Core scikit-learn stack (`v1.0.2` tested, `measured`, `2026-12-08`)|Native on `(bar_index, ln P)` (`measured`)|Causal on causal pivots, but **stochastic sampling** drifted `81.9 bps` on flat ETF test when one pivot joined|Zero friction. Needs fixed `random_state` and deterministic touch-count tie-breaker.|**`PROVEN`**|
|**`scipy.spatial.ConvexHull` (Tangent Envelope)**|[scipy.org](https://scipy.org/)|BSD-3 / Python-Qhull|Core SciPy stack (`measured`, `2026-12-08`)|Native on `(bar_index, ln P)` (`measured`)|`0.0 bps` repaint on tested series; vulnerable to sudden snap if a single extreme wick pierces lower hull|Zero friction. Single-wick sensitivity caused `-5.46%` slope error (`-11.70%` price error) on NVDA-like test.|**`PROVEN`**|
|**`GregoryMorse/trendln`**|[github.com/GregoryMorse/trendln](https://github.com/GregoryMorse/trendln)|MIT / Python|Updated ~Apr 2026 (PR #38, #42; PyPI attested `2026-04-09`); stars `UNVERIFIED` (direct repo scrape blocked)|Uses `bar_index` internally; **linear price by default** (must pass `np.log(price)` manually) (`inferred`)|Issue #19 confirmed **boundary lag** on recent bars; `include_edge` merged Apr 2026 (`measured`)|Optional `findiff` / `scikit-image` (Hough) deps. Good Hough/tangent reference, but direct SciPy is cleaner.|**`PLAUSIBLE`**|
|**`joshyattridge/smart-money-concepts`**|[github.com/joshyattridge/smart-money-concepts](https://github.com/joshyattridge/smart-money-concepts)|MIT / Python|`v0.0.26`; active issue tracker 2026; exact stars/forks `UNVERIFIED`|Bar-index based; **linear price only** (`inferred`)|**Confirmed look-ahead defect**: Issue #114 flags `bos_choch` is often _not known yet_ on its `BrokenIndex` candle (`measured`)|Easy `pip` install. Marketing-driven ICT terminology; **unsafe for live alerting** without causality rewrite.|**`REJECTED`** (look-ahead)|
|**`JTAmos/Trendy`**|[github.com/JTAmos/Trendy](https://github.com/JTAmos/Trendy)|MIT / Python|Initial commit ~12 yrs ago; unmaintained (`measured`)|Linear price & bar index (`inferred`)|Retrospective window extrema|Legacy code; superseded by NumPy/SciPy.|**`REJECTED`** (abandoned)|

### Layer 3: Horizontal S/R Zones, Chart Patterns, Harmonics, and Elliott Waves

|**Tool / Library**|**Primary URL**|**License / Lang**|**Activity, Release & Stars (Date)**|**Log Scale & Bar Index**|**Repainting & Look-Ahead Behavior**|**Windows Install / Known Defects**|**Grade**|
|---|---|---|---|---|---|---|---|
|**`sklearn.cluster.DBSCAN` & `KernelDensity`**|[scikit-learn.org](https://scikit-learn.org/)|BSD-3 / Python|Core scikit-learn stack (`measured`, `2026-12-08`)|Native when clustering `ln(pivot_price)` (`measured`)|Strictly causal when fed confirmed causal pivots|Zero friction. `eps = 0.02` in natural log space maps directly to ~2% horizontal zone width.|**`PROVEN`**|
|**`BennyThadikaran/stock-pattern`**|[github.com/BennyThadikaran/stock-pattern](https://github.com/BennyThadikaran/stock-pattern)|GPL-3.0 / Python|`421 stars`, `90 forks`, `v4.1.0` (`measured`, `2026-12-08`; author pivoted to `Precise-Patterns` Dec 2025)|Bar-index pivots; **linear price** (`inferred`)|Batch pivot scanner; maintainer cited batch limitations as motivation for incremental rewrite (`measured`)|Windows fix v3.0.3; CLI built around Indian NSE/BSE EOD CSVs. GPL-3.0.|**`PLAUSIBLE`** (reference)|
|**`niall-oc/pyharmonics`**|[github.com/niall-oc/pyharmonics](https://github.com/niall-oc/pyharmonics)|MIT / Python|Active PyPI dependency; exact stars `UNVERIFIED`|Linear price harmonic ratios (`inferred`)|Uses peak/ZigZag detection (active XABCD leg repaint risk)|Easy `pip` install. Gartley/Bat/Butterfly patterns; thin independent empirical validation.|**`UNPROVEN`**|
|**`white07S/TradingPatternScanner`**|[github.com/white07S/TradingPatternScanner](https://github.com/white07S/TradingPatternScanner)|CC-BY / Python|~88 stars (`claimed`, last update ~2023)|Linear price (`inferred`)|Offline pattern scan|`NEW/UNSEASONED` (<100 stars), stale, non-standard software license (CC-BY).|**`REJECTED`**|
|**`Raj1984` / `drstevendev` `ElliottWaveAnalyzer`**|[github.com/Raj1984/ElliottWaveAnalyzer](https://github.com/Raj1984/ElliottWaveAnalyzer)|Unlicensed / Python|Niche repos; explicitly states _"No separate open-source license"_ (`measured`)|Linear ratio heuristics (`inferred`)|**Severe repainting & multi-count ambiguity**: counts relabel retroactively on wave invalidation|Unlicensed; combinatorial count explosion; **strictly research-grade only**.|**`REJECTED`** (live alerts)|

_(Note: Standalone `tradingpatterns` and `peerchemist/finta` could not be verified at primary maintenance pages in this audit (`UNVERIFIED`) and are redundant alongside `TA-Lib` and `SciPy`/`scikit-learn`.)_

### Layer 4: Indicators, Calendars, and Open-Source Trading Frameworks

|**Tool / Library**|**Primary URL**|**License / Lang**|**Activity, Release & Stars (Date)**|**Log Scale & Bar Index**|**Repainting & Look-Ahead Behavior**|**Windows Install / Known Defects**|**Grade**|
|---|---|---|---|---|---|---|---|
|**`TA-Lib/ta-lib-python`**|[github.com/TA-Lib/ta-lib-python](https://github.com/TA-Lib/ta-lib-python)|BSD-2 / C + Python|`v0.8.3` (2026); official Windows/macOS/Linux binary wheels bundling C lib since `v0.6.5` (`measured`)|Bar-series indicators & candlestick patterns only (no sloped geometry)|Strictly causal (explicit warmup periods)|**Zero Windows friction since v0.6.5** (IPOS already has `0.7.1`).|**`PROVEN`**|
|**`gerrymanoim/exchange_calendars`**|[github.com/gerrymanoim/exchange_calendars](https://github.com/gerrymanoim/exchange_calendars)|Apache-2.0 / Python|`587 stars`, `163 forks`, `23 open issues` (`claimed`, pythonfix)|Authoritative `bar_index` & session calendar; supports `XNYS`, `XNAS`, `XETR` (`measured`)|Deterministic calendar|Zero friction (`pip` / conda-forge). Core building block for bar-index anchoring.|**`PROVEN`**|
|**`rsheftel/pandas_market_calendars`**|[github.com/rsheftel/pandas_market_calendars](https://github.com/rsheftel/pandas_market_calendars)|MIT / Python|Active; mirrors `exchange_calendars` (`measured`)|Same session mapping|Deterministic calendar|Easy `pip` install; thicker wrapper over `exchange_calendars`.|**`PROVEN`**|
|**`pandas-ta` forks (`pandas-ta-classic` / `pandas-ta-openbb`)**|[pypi.org/project/pandas-ta-openbb](https://pypi.org/project/pandas-ta-openbb/)|MIT / Python|Original `twopirllc/pandas-ta` went 404/paywalled in 2025; community fork `pandas-ta-classic` `v0.6.52` (`2026-06-24`) & `pandas-ta-openbb` `v0.4.25` (`2026-09-28`) (`measured`)|Bar-series indicators only|Documented look-ahead in `dpo` and `ichimoku` unless `lookahead=False` (`measured`)|Upstream fragmentation; redundant when `TA-Lib` is installed.|**`PLAUSIBLE`** (forks)|
|**`polakowo/vectorbt`**|[github.com/polakowo/vectorbt](https://github.com/polakowo/vectorbt)|OSS/Pro (`UNVERIFIED` SPDX in snippet) / Python|`9,978 stars`, `v1.2.0` (`claimed`, `2026-11-02`)|Array backtester; no native sloped Fib channel detector|Depends on caller|Heavy backtesting abstraction; poor fit for lightweight 50-symbol polling.|**`PROVEN`** (wrong fit)|
|**`QuantConnect/Lean`**|[github.com/QuantConnect/Lean](https://github.com/QuantConnect/Lean)|Apache-2.0 / C# + Python|Lean CLI `336 stars`, `21.4K dl/mo`, `v1.0.233` (`claimed`, 2026); core multi-thousand stars (`exact 2026 UNVERIFIED`)|Event-driven engine; no built-in auto-Fib-channel detector|Strictly causal event-driven|Heavy `.NET`/Docker stack; overkill for 50-ticker watchlist alerts.|**`PROVEN`** (wrong fit)|
|**`kernc/backtesting.py`**|[pypi.org/project/backtesting](https://pypi.org/project/backtesting/)|AGPL-3.0 / Python|`~9,200 stars`, release `2026-07-22` (`claimed`)|Backtester only; no live alert daemon|Causal backtesting|AGPL-3.0; not a live alerting architecture.|**`PROVEN`** (wrong fit)|
|**`freqtrade` / `jesse-ai/jesse`**|[github.com/freqtrade/freqtrade](https://github.com/freqtrade/freqtrade) / [jesse](https://github.com/jesse-ai/jesse)|GPL-3.0 / MIT / Python|`~53.6k stars` (Freqtrade), `~8.4k–8.9k stars` (Jesse) (`claimed`, 2026)|**Crypto-only exchanges** (no US/XETRA equities) (`measured`)|Causal live bots|Inapplicable to US/EU equities and ETFs.|**`REJECTED`** (crypto)|
|**`OpenBB-finance/OpenBB`**|[docs.openbb.co](https://docs.openbb.co/odp/python/faqs/license)|Apache-2.0 (V5) / Python|V5 migrated from AGPL to Apache-2.0 (`measured`, 2026)|Data-aggregation layer (no chart-structure detector)|N/A (data wrapper)|Already installed in IPOS; useful as provider router only.|**`PROVEN`** (data)|

### Layer 5: Self-Hosted Drawing Apps and Charting Libraries

|**Tool / App**|**Primary URL**|**License / Lang**|**Activity, Release & Stars (Date)**|**Drawing Storage & Log/Bar-Index Math**|**Alerts & European .DE Fit**|**Known Defects / Flags**|**Grade**|
|---|---|---|---|---|---|---|---|
|**`tradingview/lightweight-charts`**|[github.com/tradingview/lightweight-charts](https://github.com/tradingview/lightweight-charts)|Apache-2.0 / TypeScript|`v5.2.1` (2026); multi-pane + Pane Primitives plugin API (`measured`)|Native log price scale & contiguous bar index; drawing persistence via Primitives JSON (`measured`)|Display/approval canvas; alerting stays in IPOS Python|Needs ~300 LOC local web wrapper for Approve/Reject UI; **strongest long-term foundation**.|**`PROVEN`**|
|**`louisnw01/lightweight-charts-python`**|[github.com/louisnw01/lightweight-charts-python](https://github.com/louisnw01/lightweight-charts-python)|MIT / Python + TS|`~2.2k stars`, `442 forks`; last major update Sep 2024 (`claimed`)|`Toolbox` saves trendlines/rays/horizontals to JSON|Python-native window; no built-in Fib channel tool|Slow upstream maintenance since Sep 2024; lags Lightweight Charts v5.|**`PLAUSIBLE`**|
|**`Threads-whattflib/open-chart-desk`**|[github.com/Threads-whattflib/open-chart-desk](https://github.com/Threads-whattflib/open-chart-desk)|MIT / Python + TS|**`NEW/UNSEASONED`** (<100 stars); README warns _"snapshot, not a maintained product"_ (`measured`)|Per-symbol JSON (max 400/symbol), log scale, bar-index lines, parallel channel & Fib tools; **Fib levels spaced linearly even on log chart** (`measured`)|Horizontal alerts only; Traditional Chinese UI; US/TW/crypto (`.DE` unverified)|Unmaintained snapshot; Chinese interface; linear-Fib display mismatch on log charts.|**`PLAUSIBLE`** (`NEW/UNSEASONED`)|
|**`degenview/degenview`**|[github.com/degenview/degenview](https://github.com/degenview/degenview)|GPL-3.0-only / Rust|`74–132 stars`, `33–34 forks` (`measured` across late-2026 GitHub views; corrects prior 298★ claim)|80+ drawing tools; **local MCP server** reads/edits drawings & indicators; local Pine v6 engine; log scale confirmed only in Compare view (`measured`)|Price & Pine alerts + webhooks; background alerts macOS-only; US stocks via Yahoo/Alpaca (`.DE` unverified)|GPL-3.0; no Windows background alerts; main-chart log scale & storage schema unverified.|**`PLAUSIBLE`**|
|**`svopex/TickView`**|[github.com/svopex/TickView](https://github.com/svopex/TickView)|Apache-2.0 / Python|**`NEW/UNSEASONED`** (`0 stars`, `0 forks`, `measured`, `2026-12-08`)|SQLite (`data/tickview.db`); prior-session code audit reported **linear-price + calendar-day alert math** (`claimed` prior session)|Trendline alerts + Telegram; Yahoo/IBKR/Alpaca|Zero adoption; linear extrapolation causes **`-63.36%` error** on multi-year NVDA-like log channels.|**`REJECTED`** (`NEW/UNSEASONED`)|
|**`sothix/TradedView`**|[github.com/sothix/TradedView](https://github.com/sothix/TradedView)|MIT / JS (SvelteKit)|**`NEW/UNSEASONED`** (<100 stars)|SQLite; **trend, horizontal, and vertical lines only** (no channels or Fibs) (`measured`)|Trend & horizontal alerts + Telegram; Yahoo + IBKR|Missing parallel channels and Fibonacci tools.|**`REJECTED`** (`NEW/UNSEASONED`)|
|**`VYLUXTECH/open-view`**|[github.com/VYLUXTECH/open-view](https://github.com/VYLUXTECH/open-view)|`UNVERIFIED` / TS|**`NEW/UNSEASONED`** (<100 stars)|README Status admits **only Phase 1 charting core exists**; OTScript & alert server are Phase 2 roadmap (`measured`)|Alerts not production-ready|Classic README-overstates-code discrepancy.|**`REJECTED`** (`NEW/UNSEASONED`)|

### Layer 6: External Pine Script Runtimes and Image Digitization Fallbacks

|**Tool / Library**|**Primary URL**|**License / Lang**|**Activity & Stars (Date)**|**Capabilities & Log/Bar-Index Fit**|**Known Defects / Limitations**|**Grade**|
|---|---|---|---|---|---|---|
|**`PyneSys/pynecore`**|[github.com/PyneSys/pynecore](https://github.com/PyneSys/pynecore)|Apache-2.0 / Python|`289 stars`, `v6.16.3` (`2026-12-07`), active CI/PyPI (`measured`)|Pine Script-compatible Python runtime validated against TradingView (`claimed`)|Community Pine auto-trendline scripts mostly compute linear slopes and lack DuckDB schema output; adds extra runtime complexity vs. direct SciPy.|**`PLAUSIBLE`**|
|**`be-thomas/OpenPineScript`**|[github.com/be-thomas/OpenPineScript](https://github.com/be-thomas/OpenPineScript)|OSS / JS + Python|`93 stars` (JS), `0 stars` Python wrapper (`measured`, 2026)|Runs Pine v1–v6 subset (`claimed`)|`NEW/UNSEASONED` (<100 stars); immature Python bridge.|**`UNPROVEN`** (`NEW/UNSEASONED`)|
|**`elbakramer/pynescript` / `pinecoders/pynescript`**|[github.com/elbakramer/pynescript](https://github.com/elbakramer/pynescript)|LGPL-3.0 / Python|`55 stars` (`measured`)|AST parser only—no execution runtime|`NEW/UNSEASONED`; cannot run indicators or alerts.|**`REJECTED`**|
|**Automeris `WebPlotDigitizer`**|[automeris.io/docs/digitize](https://automeris.io/docs/digitize/)|GPL-3.0 (v3.4+) / Web-JS|Mature scientific digitizer cited in peer-reviewed studies (`measured`)|Explicit **log Y-axis calibration** via 4 axis points + color-based extraction|Requires manual axis calibration per image; documented log-axis decimal issues. **Fallback only.**|**`PROVEN`** (manual fallback)|

### Layer 7: Commercial Automated-Structure and Alerting Benchmarks (Verified Nov–Dec 2026)

|**Product**|**Primary URL**|**Auto-Detection & Trendline Capabilities**|**Pricing Tiers (Date Verified)**|**Alert Quotas & API / Webhook**|**Fit for 40–50 US + .DE Equities**|**Grade**|
|---|---|---|---|---|---|---|
|**TradingView**|[tradingview.com/pricing](https://www.tradingview.com/pricing/)|Manual Fib channels, log scale, bar index; community Pine indicators (no official drawing export API)|Basic $0; Essential $12.95/mo ann. ($14.95 mo); Plus $29.95/mo ann. ($34.95 mo); Premium $59.95/mo ann. ($69.95 mo); Ultimate $199.95/mo ann. ($239.95 mo) (`claimed` via Nov–Dec 2026 pricing checks)|Separate Price/Tech quotas: Premium **400/400 + 2 Watchlist** (open-ended), Ultimate **1,000/1,000** (`measured`, primary support); Basic 3/0, Essential 20/20 (2-mo exp.), Plus 100/100 (2-mo exp.) (`claimed`, 2026 guides; 2-mo expiry `measured` primary). Webhooks supported.|Best global coverage (incl. XETRA), but **~$719/yr (Premium)** required for 200+ non-expiring drawing alerts, with no local IPOS state integration.|**`PROVEN`**|
|**TrendSpider**|[trendspider.com/pricing](https://trendspider.com/pricing/)|Automated trendlines (log & linear, customizable ATR gap & scoring formulas, line locking), auto-Fib retracements, MTF overlays, Raindrop charts|Retail monthly (`measured`, primary): Std $89, Prem $149, Enh $199, Adv $349. Annual (`claimed`, Oct–Dec 2026 audits): Std ~$54–$59/mo, Prem ~$71–$99/mo, Enh ~$96–$133/mo, Adv ~$168–$233/mo; paid trial ($19–$49)|**100 alerts (180d)** on Enhanced (`measured`, primary); 10 (30d) Std, 50 (90d) Prem, 400 (365d) Adv (`claimed`). Dynamic trendline alerts + webhooks; JS custom indicators.|Strongest commercial proof that automated trendline alerting works, but **$1,150–$2,800/yr** for 100–400 alerts and US-equity centric (XETRA weaker).|**`PROVEN`**|
|**Autochartist**|[autochartist.com/developer-apis](https://www.autochartist.com/developer-apis/)|Automated chart patterns, Fibonacci patterns, horizontal S/R, volatility ranges|Free via partner CFD/FX brokers (IG, OANDA, Pepperstone); standalone ~$29/mo (`claimed`)|B2B broker REST APIs (Technical Analysis, Key Levels, Market Snapshot); no self-serve retail Python API|Closed broker plugin; cannot evaluate custom log channels or IPOS rules.|**`PROVEN`** (broker)|
|**Trading Central**|[tradingcentral.com](https://www.tradingcentral.com/tc-products/tc-technical-insight)|US-patented `Technical Insight` automated pattern & S/R recognition (incl. 15m North American equities)|Broker-bundled (e.g., IBKR) or B2B API license (`measured`)|Enterprise B2B API only|Closed black box with no custom alert state machine.|**`PROVEN`** (broker)|
|**Sierra Chart**|[sierrachart.com](https://www.sierrachart.com/index.php?page=doc/Packages.php)|Native C++ charts; alerts on drawn trendlines/channels, log scale, spreadsheets, C++ ACSIL studies|Pkg 3 **$26/mo**, Pkg 10 (external feeds) **$36/mo**; 35% off 12-mo prepay ($16.90–$23.40/mo) + exchange data (`measured`, Nov 2026)|Local Windows desktop alerts; DTC/FIX protocols; no mobile app|Ultra-reliable C++ engine, but steep UI/C++ barrier for a non-programmer directing Python AI agents.|**`PROVEN`**|
|**NinjaTrader**|[ninjatrader.com](https://www.traderoom.live/articles/ninjatrader-review-2026)|Drawing-based alerts (trendlines, Fibs) + C# NinjaScript|**$0/mo** Free platform, $99/mo, or $1,499 lifetime (`claimed`, Sep–Nov 2026)|Local .NET C# desktop runtime|Futures-brokerage focus; weak native `.DE` equity feed without external connections.|**`PROVEN`** (futures)|
|**MetaTrader 5 / cTrader**|[mql5.com](https://www.mql5.com/de/market/product/135673)|Drawn-object (`OBJ_TREND`) alert scripts via MQL5 / C# cBots|Free via broker (`claimed`)|Terminal-local scripts; cTrader Open API focused on FX/metals/CFDs|CFD/FX ecosystem; poor fit for cash US + `.DE` equities & DuckDB.|**`PROVEN`** (FX/CFD)|
|**StockCharts / Finviz Elite / Barchart**|[stockcharts.com/pricing](https://stockcharts.com/pricing/), [finviz](https://www.stockbrokers.com/review/tools/finviz), [barchart.com](https://www.barchart.com/my/alerts)|Scans, pattern screeners, alert templates; no custom log Fib-channel alerting|StockCharts $19.95–$49.95/mo (+ $9.95/exchange); Finviz Elite $39.50/mo ($299.50/yr); Barchart Premier $29.95/mo (`measured`/`claimed`, 2026)|Email/SMS/web alerts; Finviz CSV/API export on Elite|US-centric (Finviz US only; StockCharts US/CA/UK); lacks `.DE` intraday sloped alerts.|**`PROVEN`** (screeners)|
|**thinkorswim (Schwab)**|[international.schwab.com](https://international.schwab.com/compare-trading-platforms)|Drawing alerts & `thinkScript`|Free with Schwab International account (German residents eligible via Schwab One / 2026 CySEC expansion, `claimed`)|Platform alerts only; US stocks/ETFs/options focus|Strong for US equities, but **no XETRA `.DE` equities** or DuckDB integration.|**`PROVEN`** (US only)|
|**Investing.com / InvestingPro**|[investing.com/pro](https://www.investing.com/pro/)|Auto Chart Patterns + Vision AI chart reader|Tiered subscription (`claimed`)|Web/app price alerts only; no geometry API|AI-guessed chart reads fail operator requirement #3 (deterministic scripts).|**`UNPROVEN`** (pipeline)|

### Layer 8: Market-Data Layer for 40–50 US + `.DE` Symbols (10-Minute Cadence)

Keeping data-vendor analysis concise within the 10% background budget, the verified primary-and-fallback recommendation as of December 2026 is:

|**Provider**|**Primary URL**|**US + .DE (XETRA) Coverage**|**Intraday Cadence & Delay**|**Pricing & Rate Limits (2026)**|**Operational Risk & Verdict**|
|---|---|---|---|---|---|
|**`yfinance` (v1.8.0)**|[github.com/ranaroussi/yfinance](https://github.com/ranaroussi/yfinance/discussions/2431)|US + XETRA (`.DE`) + indices/ETFs|`5m` bars (~60d lookback); `~15 min` delayed intraday|**$0**; ~2,000 req/hr per IP (`claimed` community summary); `curl_cffi` Chrome TLS (`measured`, Nov 2026)|**Primary ($0).** Unofficial scraper (personal research only); **never pass a custom `requests.Session`** or Yahoo triggers instant 429. Daily bars split-adjusted.|
|**`EODHD`**|[eodhd.com](https://eodhd.com/)|**60+ global exchanges incl. XETRA** (`.XETRA`) + US|EOD + Intraday on Extended tier|Free: 20 calls/day; EOD **$19.99/mo**; **EOD + Intraday $29.99/mo** (100k calls/day, 1,000/min) (`measured`, Oct–Dec 2026)|**Recommended Paid Fallback.** Best single-API fallback covering both US and `.DE`; verify exchange-specific intraday delay before subscribing.|
|**`Twelve Data`**|[twelvedata.com](https://twelvedata.com/exchanges/xetr)|US + 85 global markets; **XETRA is EOD only** unless Cboe EU add-on ($250–$300/yr)|Real-time US (~5% tape); Cboe EU delayed/RT add-on|Free: 8 credits/min, 800/day (US/FX/crypto); Grow **$79/mo** (or $29/mo lower-credit tier noted in comparison) (`measured`, Oct 2026)|**Secondary US Fallback.** Credit-metered; strong free US backup, weak free `.DE`.|
|**`Massive` (ex-Polygon) / `Finnhub` / `Tiingo` / `Alpaca`**|[massive.com](https://massive.com/compare/massive-vs-twelve-data), [finnhub.io](https://finnhub.io/docs/api/pattern-recognition), [tiingo.com](https://www.tiingo.com/blog/best-stock-price-api/)|**US-centric** (Finnhub EU requires paid entitlement; Massive/Tiingo/Alpaca US equities)|US real-time WS (Finnhub free 60/min; Massive $29–$199/mo; Tiingo $0/$30/mo)|Generous US feeds, but **do not cover `.DE` intraday cleanly**|**US-Only Backup.** Use Finnhub free tier only as a US backup.|
|**`Stooq` (CSV)**|`stooq.com`|US + EU EOD CSV|EOD only|Free|**Demoted / Unreliable.** Automated historical servers returned empty responses starting **April 2026** (`claimed`, Oct 2026).|

## 5. Architecture Bake-Off

### 5.1 Criteria Weights and Rationale

Ten criteria sum to `100%`, prioritizing the operator's non-negotiable constraints: sloped log-scale mathematical accuracy (`16%`) and low recurring cost at 40–50 symbols (`16%`) carry the highest weights, followed by non-repainting determinism (`12%`) and battle-proven maturity (`10%`). Empirical validity, data-source robustness, maintenance health, Python/DuckDB integration, and weekly operator effort each receive `8%`, and local Windows operability receives `6%`.

### 5.2 Weighted Scoring Matrix (Re-Scoring Prior Options A, B, and D Alongside New Candidates)

|**Architecture Candidate**|**Sloped / Log Math (16%)**|**Validity (8%)**|**Battle-Proven (10%)**|**Non-Repaint (12%)**|**Cost 50 Sym (16%)**|**Data Robust (8%)**|**Win / Local (6%)**|**Maint. Health (8%)**|**IPOS / DuckDB (8%)**|**Weekly Effort (8%)**|**Total (/100)**|**Primary Failure Mode**|
|---|---|---|---|---|---|---|---|---|---|---|---|---|
|**(c) Hybrid: Local Auto-Proposals + Weekly Approval + DuckDB Watchdog**|95|85|90|95|95|75|95|90|95|85|**90.9**|PC sleeps or Yahoo 429s silently without fallback/heartbeat; operator skips weekly approval|
|**(a) Pure Unsupervised Auto-Detection + Local Watchdog (No Approval)**|90|65|80|70|95|75|95|85|95|95|**84.9**|Alert fatigue and phantom crosses when newly confirmed pivots shift unpinned slopes|
|**(b) / Prior Opt D: Self-Hosted Drawing App (`open-chart-desk`) + Local Watchdog**|90|75|55|95|95|75|85|55|85|60|**79.6**|Unmaintained single-dev drawing app breaks or lacks `.DE` tickers; manual drawing scales poorly|
|**(f2) / Prior Opt A: TradingView Premium Native Drawing Alerts**|95|75|95|95|30|95|90|95|30|55|**74.3**|High recurring cost (~$719/yr + EU data) and isolated silos (no IPOS risk-budget or DuckDB access)|
|**(f4) Commercial Desktop Pro (Sierra Chart Pkg 10 / NinjaTrader)**|85|75|95|90|45|70|75|95|35|55|**72.0**|Steep C++/C# customization barrier for a non-programmer directing Python AI agents|
|**(f1) Commercial Auto-TA SaaS (TrendSpider Enhanced / Advanced)**|85|75|90|85|20|60|90|90|45|85|**69.8**|Steep recurring bill ($1,150–$2,800/yr for 100–400 alerts) and weak European `.DE` coverage|
|**(f3) / Prior Opt B: TradingView Plus + 1 Pine Script Alert/Symbol**|70|65|90|80|50|95|85|85|40|50|**69.7**|Mandatory 2-month alert expiration on Plus forces recurring renewals; public webhook upkeep|
|**(d) External Pine Script Runtime (`PyneCore` / `DegenView`) + Local Engine**|65|55|55|60|95|75|80|60|65|75|**69.5**|Community Pine scripts hardcode linear geometry/repainting and fail on runtime edge cases|
|**(e) Open-Source Backtesters / Screeners (`LEAN`, `vectorbt`, `stock-pattern`)**|50|60|80|75|90|70|65|80|45|70|**69.3**|Fighting heavy backtest frameworks that lack log-scale Fib channels and stateful live alerting|

### 5.3 Ranked Verdict and Select / Avoid Triggers

**Architecture (c) Hybrid Local Auto-Proposals + Weekly Approval + DuckDB Watchdog (90.9)** ranks first because it closes the core trade-off between mathematical rigor and human effort. _Select_ Architecture (c) if you want exact log-scale sloped channels across 40–50 US and `.DE` tickers at €0–$30/month, zero per-check LLM calls, zero repainting, native IPOS playbook filtering, and ~15–25 minutes of weekly triage. _Avoid_ Architecture (c) if your Windows PC is regularly powered off during 08:00–22:30 CET without a cheap always-on VPS/mini-PC, or if you require sub-second tick execution.

**Architecture (a) Pure Unsupervised Auto-Detection (84.9)** ranks second and is best used strictly as a secondary discovery scanner for watchlist symbols you have not manually reviewed; _avoid_ it for primary portfolio alerting because unpinned slopes shift whenever newly confirmed swings enter the regression window, triggering phantom crosses. **Architecture (b) / Prior Option D (79.6)** drops behind the hybrid approach because every surveyed self-hosted drawing clone except DegenView is `NEW/UNSEASONED` or explicitly unmaintained, while manually drawing lines across 50 tickers every week does not scale gracefully.

Among commercial baselines, **TradingView Premium (74.3)** and **Sierra Chart / NinjaTrader (72.0)** are battle-proven engines but lose decisively on recurring cost (~$719/yr for TradingView Premium) or C++/C# ecosystem friction, whereas **TrendSpider (69.8)** proves automated trendline alerting is commercially viable but charges $1,150–$2,800/yr for 100–400 alerts with weaker European `.DE` coverage. **TradingView Plus + Pine (69.7)** suffers from mandatory 2-month alert expirations, and **External Pine Runtimes (69.5)** plus **OSS Backtesters (69.3)** introduce unnecessary translation or framework overhead without solving log-scale Fibonacci channels. _Select_ TradingView selectively—keeping 3–5 native alerts inside an existing free/Essential plan solely for urgent intraday levels when your PC is asleep.

## 6. Scientific and Practitioner Validity Assessment

Rigorous quantitative design requires separating **geometric detection reliability** (can a deterministic script locate a structure reproducibly without look-ahead?) from **predictive profitability** (does touching or breaking that structure generate excess risk-adjusted returns after transaction costs and multiple-testing corrections?). **A triggered alert certifies only that price reached a defined geometric boundary—never that future returns are forecasted.**

|**Structure Type**|**Detects Reliably? (Geometry & Determinism)**|**Predicts Profitably? (Empirical Evidence)**|**Peer-Reviewed Evidence (Including Null / Negative Results)**|**Operational Role in Pipeline**|
|---|---|---|---|---|
|**Horizontal Support & Resistance Zones**|**High** (causal pivots + log-space `DBSCAN`/`KDE`; 3 clean zones extracted on synthetic test)|**Modest / Context-Dependent** (documented microstructure clustering in FX; weaker net equity alpha after costs)|**Osler (2000, NY Fed)** examined published technical support and resistance levels on intraday FX exchange rates. **Zapranis & Tsinaslanidis (2012)** formalized rule-based S/R identification while noting subjectivity in template-matching rules.|**Core Tier 1.** High-reliability attention zones paired with IPOS volume and MA200 filters.|
|**Sloped Trendlines & Parallel Channels**|**High** (causal ZigZag + `Theil-Sen` or frozen anchors in `(bar_index, ln P)`)|**Mixed / Regime-Dependent** (channel breakouts align with momentum in trends; whipsaw in ranges)|**Park & Irwin (2007)** reviewed technical-analysis literature and warned that apparent profitability is heavily sensitive to data-snooping bias, rule selection, and transaction costs. Empirical equity studies incorporating **Bajgrowicz & Scaillet (2012)** and **Hsu et al. (2016)** (testing thousands of rules including 2,040 channel-breakout rules) emphasize false-discovery controls and find weaker persistent predictability in mature developed equities than in emerging or FX markets.|**Core Tier 1.** Structural invalidation and trend-boundary markers gated by `TECH_MOVING_AVERAGES` (MA200 governor) and `TECH_VOLUME_CONFIRMATION`.|
|**Market Structure (HH/HL, LH/LL, BOS/CHoCH)**|**High** (strictly causal on confirmed pivots; _compromised_ in repainting SMC packages)|**Low Standalone / Useful Regime Filter** (discrete Dow Theory trend framing)|Branded "Smart Money Concepts" terminology lacks independent peer-reviewed validation; the underlying higher-high/higher-low regime logic tracks classic Dow trend persistence while generating whipsaws in overlapping `CHOPPY` ranges.|**Core Tier 1 (Regime Input).** Feeds IPOS `TRENDY` vs. `CHOPPY` oscillator gating.|
|**Fibonacci Retracements & Angled Fib Channels**|**High** once anchors are fixed (`R^2 = 0.99999993` on NVDA); **Low** for fully automatic anchor choice|**Null / Negative** in rigorous equity-index benchmarks|**Batchelor & Ramyar (2002/2006, Cass Business School)** tested Fibonacci retracements in equity indices (Dow) and found they **did not outperform random benchmarks at conventional significance levels**. Secondary asset-specific studies report mixed descriptive fit (e.g., energy equities vs. cryptocurrencies, still accompanied by frequent level violations), and broad reviews conclude Fibonacci ratios lack robust theoretical or empirical basis.|**Tier 2 (Operator-Approved Only).** Monitor reliably once you approve the anchors (e.g., NVDA channel), treating ratios as disciplined pullback checkpoints rather than predictive ratios.|
|**Classical Chart Patterns (H&S, Triangles, Wedges)**|**Medium** (kernel-regression and multi-pivot rules are sensitive to smoothing bandwidth)|**Statistically Informative Shapes, Contested Trading Profit**|**Lo, Mamaysky & Wang (2000, _Journal of Finance_)** applied kernel regression to automate detection of nonlinear chart patterns including head-and-shoulders and evaluated their statistical properties. Subsequent evaluations such as **Savin, Weller & Zvingelis (2006/2007, _Journal of Financial Econometrics_)** specifically scrutinized head-and-shoulders predictive power in U.S. equities, underscoring how narrow any net trading edge is once risk and costs are controlled.|**Tier 3 (Optional Screener).** Do not use automated H&S/wedge detections as primary triggers.|
|**Elliott Wave Counts**|**Very Low** (multiple valid counts simultaneously; retroactive relabeling)|**Null / Unvalidated**|Retrospective reviews of Elliott Wave Theory highlight high analyst subjectivity and rely on null Fibonacci benchmark results (Batchelor & Ramyar 2006) alongside isolated emerging-market claims (e.g., Subedi 2022 on NEPSE) without broad out-of-sample equity validation.|**Excluded from Alerting.** Strictly research-grade metadata only.|

## 7. Benchmark Experiment Report

### 7.1 Executed Experiment: Synthetic Ground-Truth Log-Channel Benchmark (**MEASURED**, `2026-12-08`)

Because third-party PyPI TA wrappers (`trendln`, `smartmoneyconcepts`, `stock-pattern`) and live market APIs were unavailable inside the offline compute sandbox, we executed a deterministic ground-truth benchmark in `Python 3.11.8` (`NumPy 2.1.3`, `Pandas 2.2.3`, `SciPy 1.13.1`, `scikit-learn 1.0.2`; **measured**, `2026-12-08`). Three synthetic daily OHLCV series with exact known log-scale slopes (`k_true`) and widths (`W_true`) were tested: a standard 500-bar channel (`SYNTH_LOG_CH`), a multi-order-of-magnitude 750-bar NVDA-like channel (`SYNTH_NVDA_LIKE`, lower rail rising from `$3.40` to `$58.56` and upper rail to `~$144`), and a low-slope 500-bar ETF-like channel (`SYNTH_ETF_LIKE`), alongside a 500-bar range-to-uptrend series (`SYNTH_DE_RANGE`) for horizontal S/R clustering. Each method was evaluated for slope recovery, projected price error at bar `N-2`, touch count, runtime, single-bar-append repainting (`repaint_1bar`), and single-bar `-11.3%` crash-shock repainting (`repaint_shock`).

|**Dataset (k_true, W_true)**|**Detection Method**|**Detected Slope k_hat**|**Slope Err (%)**|**Projected Price Err (%)**|**Touches**|**Runtime (ms)**|**1-Bar Repaint (bps)**|**Shock Repaint (bps)**|
|---|---|---|---|---|---|---|---|---|
|**SYNTH_LOG_CH** (500b, `0.00250`, `0.35`)|`find_peaks` + ConvexHull (`trendln`-style)|`0.00242`|`-3.30%`|`-6.47%`|6|`1.35 ms`|**`0.0 bps`**|**`0.0 bps`**|
|**SYNTH_LOG_CH**|**Causal ZigZag + Theil-Sen**|**`0.00250`**|**`-0.02%`**|`-2.88%`|9|`1.14 ms`|**`0.0 bps`**|**`0.0 bps`**|
|**SYNTH_LOG_CH**|Causal Fractal(10,10) + RANSAC|`0.00254`|`+1.53%`|`-2.18%`|9|`11.46 ms`|**`0.0 bps`**|**`0.0 bps`**|
|**SYNTH_LOG_CH**|Full-Series OLS Log-Reg + 5% Quantile|`0.00251`|`+0.25%`|`-0.17%`|10|`0.95 ms`|`14.3 bps`|`21.3 bps`|
|**SYNTH_NVDA_LIKE** (750b, `0.00380`, `0.90`)|`find_peaks` + ConvexHull|`0.00359`|`-5.46%`|`-11.70%`|5|`0.57 ms`|**`0.0 bps`**|**`0.0 bps`**|
|**SYNTH_NVDA_LIKE**|**Causal ZigZag + Theil-Sen**|**`0.00382`**|**`+0.63%`**|**`-1.40%`**|9|`0.77 ms`|**`0.0 bps`**|**`0.0 bps`**|
|**SYNTH_NVDA_LIKE**|Causal Fractal(10,10) + RANSAC|`0.00379`|`-0.33%`|`-2.47%`|9|`10.68 ms`|**`0.0 bps`**|**`0.0 bps`**|
|**SYNTH_NVDA_LIKE**|Full-Series OLS Log-Reg + 5% Quantile|`0.00381`|`+0.25%`|`+0.89%`|10|`0.45 ms`|`12.8 bps`|`19.0 bps`|
|**SYNTH_ETF_LIKE** (500b, `0.00045`, `0.10`)|`find_peaks` + ConvexHull|`0.00049`|`+8.13%`|`-2.11%`|12|`0.59 ms`|**`0.0 bps`**|**`0.0 bps`**|
|**SYNTH_ETF_LIKE**|Causal ZigZag + Theil-Sen|`0.00049`|`+9.97%`|`-0.51%`|16|`0.67 ms`|**`0.0 bps`**|**`0.0 bps`**|
|**SYNTH_ETF_LIKE**|Causal Fractal(10,10) + RANSAC|`0.00042`|`-5.99%`|`-2.50%`|15|`9.02 ms`|`81.9 bps`|`0.0 bps`|
|**SYNTH_ETF_LIKE**|Full-Series OLS Log-Reg + 5% Quantile|`0.00045`|`+0.27%`|`+0.02%`|19|`0.55 ms`|`2.4 bps`|`11.7 bps`|

(All benchmark table figures: **measured**, `2026-12-08`.)

Three quantitative insights emerge directly from the execution. First, **Causal ZigZag + Theil-Sen** delivered sub-millisecond execution (`0.67–1.14 ms/symbol`, scaling to under `0.1 s` for 50 symbols), tight slope recovery on strong log channels (`-0.02%` and `+0.63%`), and **`0.0 bps` repainting** even under an `-11.3%` crash bar—whereas ConvexHull (`trendln`-style) drifted `-11.70%` in projected price on the NVDA-like channel due to single-wick sensitivity, unpinned OLS repainted `11.7–21.3 bps` on every shock bar, and stochastic RANSAC jumped `81.9 bps` on the flat ETF when one new causal pivot joined the sample. Second, on the 750-bar NVDA-like channel anchored at bars `0` and `300`, true log-scale bar-index extrapolation reaches **`58.56`** at bar `749`, whereas **linear-price extrapolation outputs `21.45` (`-63.36%` error)** and log-price calendar-day extrapolation outputs `58.62` (`+0.11%` error across uniform business days). Third, on `SYNTH_DE_RANGE` (27 causal fractal pivots), `DBSCAN(eps=0.02, min_samples=3)` in natural-log space cleanly isolated 3 high-touch horizontal S/R zones: Zone 0 (`136.28`, range `[134.55, 137.69]`, 8 touches), Zone 1 (`157.09`, range `[156.69, 158.15]`, 3 touches), and Zone 2 (`165.01`, range `[163.40, 166.92]`, 7 touches).

### 7.2 Live-Market Validation Harness (**UNEXECUTED**)

Live-market execution on real equities and third-party PyPI wrappers is marked **`UNEXECUTED`** (no live Yahoo/EODHD network access or external package installation was available in this environment). Direct your AI coding agent to run this exact Day-1 harness on your Windows Python environment before building the UI:

1. **Test Fixtures (2021-01-01 to 2026-12-08 daily OHLCV):** Identical DuckDB/CSV series for `NVDA` (US secular log uptrend), `SPY` (broad index ETF), `SAP.DE` or `SIE.DE` (XETRA `.DE` equity validating European holiday alignment and split adjustment), and `SYNTH_LOG_CH` (ground truth from Sec. 7.1).
    
2. **Candidate Packages:** (a) In-house `Causal ZigZag + Theil-Sen` (`SciPy`/`NumPy`), (b) `trendln` (`calc_support_resistance` fed `np.log(Low)` with `include_edge=False` vs. `True`), (c) `smartmoneyconcepts` (`smc.swing_highs_lows` + `smc.bos_choch`, logging Issue #114 look-ahead failures), and (d) `stock-pattern` pivot extraction.
    
3. **Pass Criteria:** Execute at bar `T-1` and again after appending bar `T`. Verify: per-symbol runtime `<100 ms`, projected NVDA channel accuracy within `0.5%` of known TradingView coordinates, `0.0 bps` historical repainting on confirmed pivots/approved lines, and zero `NaN` calendar mismatches across `XETR` holidays.
    

## 8. Build-Versus-Reuse Map for the Python, DuckDB, and Windows Stack

### 8.1 Reuse vs. Build Allocation

Your existing Windows 11, DuckDB, TA-Lib, and Telegram stack already covers roughly half of the pipeline. The table below maps what to keep untouched, what to adopt from mature open-source packages, and what small deterministic modules to build via AI coding agents.

|**Component**|**Decision**|**Asset / Library**|**Glue Code Needed & Effort in Plain Terms**|
|---|---|---|---|
|**Indicator Engine (`M14`)**|**REUSE AS-IS**|Existing `ipos/indicators/technical_engine.py` (`TA-Lib 0.7.1`, SMA50/200, RSI14, Slow Stoch, ATR14, warmup flags)|Pin `TA-Lib>=0.8.3` (official Windows wheel) in `pyproject.toml`. Effort: **<1 hour**.|
|**Playbook Buyable Rules**|**REUSE & CODIFY**|`TECH_MOVING_AVERAGES.md`, `TECH_OSCILLATORS.md`, `TECH_VOLUME_CONFIRMATION.md`|Encode the MA200 risk governor, regime-gated RSI Power Zone (`>70` in `TRENDY`/`MOMENTUM` vs. Stochastic `<20` in `CHOPPY`), and relative-volume confirmation modifier into `configs/setups.yaml`. Effort: **0.5 day**.|
|**Market-Data Loaders**|**REUSE + HARDEN**|Existing `yahoo.py` + `yfinance 1.8.0` (`curl_cffi`); **replace Stooq** with `EODHD` fallback|Strip any custom `requests.Session` passed to `yfinance`, add batched `5m` window pulls, and wire `EODHD` failover + freshness checks. Effort: **1 day**.|
|**Exchange Calendars**|**ADOPT (REUSE)**|`exchange_calendars` (Apache-2.0; `XNAS`, `XNYS`, `XETR`)|~60 LOC wrapper for `is_market_open()` and `date_to_bar_index()`. Effort: **0.5 day**.|
|**Geometry Evaluator (`M17`)**|**BUILD (SMALL)**|Pure Python + `NumPy` / `math`|~180 LOC (`ipos/watch/geometry.py`) enforcing the Sec. 3 schema, rejecting `scale=None` and non-`APPROVED` rows, and evaluating exact log/linear bar-index levels. Effort: **0.5–1 day**.|
|**Causal Structure Proposer**|**BUILD (SMALL)**|`NumPy`, `SciPy` (`theilslopes`, `ConvexHull`), `scikit-learn` (`DBSCAN`, `RANSAC`)|~250 LOC (`ipos/watch/propose.py`) running weekly: causal ZigZag + fractals -> Theil-Sen channels -> DBSCAN S/R zones -> ATR proximity filter -> DuckDB `PROPOSED`. Effort: **1.5–2 days**.|
|**Alert State Machine (`M16`)**|**BUILD (SMALL)**|`DuckDB` + pure Python state machine|~200 LOC (`ipos/watch/watchdog.py`) implementing hysteresis, wick-vs.-close transitions, deduplication, PID lockfile, daily heartbeat, and `action_watch_register.json` export. Effort: **1.5 days**.|
|**Weekly Approval UI**|**BUILD (LIGHT)**|`tradingview/lightweight-charts` v5 (Apache-2.0) served locally via FastAPI|~300 LOC single-page local web tool rendering log-scale candles, solid approved lines, dashed proposals, and 1-click **Approve / Reject / Drag-Anchor** controls writing to DuckDB. Effort: **2–3 days** (Phase 2; Phase 1 uses static PNG cards + CLI approve).|

Notification delivery requires no new infrastructure: reuse your existing `ipos/export/telegram.py` sender (credentials from `.env`) by feeding it a compact normalized `MARKET_ALERT` or `SYSTEM` message containing ticker, structure label, current price, projected line value, and indicator/regime context—strictly excluding private position sizes, portfolio balances, or broker actions. Total AI-assisted build effort is roughly **5–6 focused days** for a fully tested Phase 1 watchdog (CLI/PNG weekly approval) plus **2–3 days** in Phase 2 for the interactive browser approval page.

### 8.2 Mandatory Automated Fixture Tests (Proof of Correctness)

Before live deployment, your AI coding agent must pass seven offline `pytest` fixtures:

1. **Known-Answer NVDA Log-Scale Channel (`test_nvda_log_fib_channel`):** Feed `P0 = 3.397`, `W = 1.955797`, and three known anchor indices; assert all nine Fibonacci ratios match observed screenshot labels within `0.1%` and verify linear vs. log divergence exceeds `50%` at `r = 0.5`.
    
2. **Holiday & Weekend Bar-Index Immunity (`test_bar_index_skips_holidays`):** Extrapolate a sloped line across `XETR` Easter holidays and `XNYS` Thanksgiving; confirm identical per-bar slope with zero calendar-day drift.
    
3. **Zero-Repaint Causality Gate (`test_causal_detector_no_repaint`):** Run `propose.py` on bars `0..N-2`, append both a normal bar and an `-11.3%` shock bar at `N-1`, and verify `0.0 bps` drift on all already-confirmed pivots and frozen `APPROVED` structures.
    
4. **Hard Schema Gates (`test_schema_hard_gates`):** Confirm that loading any record with `scale=None` or `approval_status='PROPOSED'` raises a hard rejection and never reaches the live alert evaluator.
    
5. **Single-Fire Transition & Hysteresis Deduplication (`test_state_machine_dedupe`):** Replay a synthetic series crossing support, lingering inside `TOUCHED` for five consecutive polls, oscillating inside the hysteresis band, and clearing; verify exactly one `APPROACHING`, one `TOUCHED`, one `CROSSED_BELOW`, and zero duplicates on identical reruns.
    
6. **Intraday Spike Capture (`test_intraday_wick_touch`):** Supply a 10-minute poll whose close sits `3%` above support while an intervening 5-minute low touched the line; assert `TOUCHED` fires.
    
7. **Stale-Data Suppression & Scale Budget (`test_stale_and_scale`):** Supply timestamps lagged 90 minutes during open `XETR` trading hours; verify `0` market alerts and `1` `SYSTEM` warning. Evaluate 100 synthetic symbols with 5 structures each within `<2.0 seconds`.
    

## 9. Corrections and Verification of Prior Findings (P1–P9)

|**Prior Finding**|**Verdict**|**Evidence-Backed Audit & Update (as of 2026-12-08)**|
|---|---|---|
|**P1: NVDA Log-Scale Channel Equation**|**CONFIRMED & REFINED**|Direct OLS log fit across all 9 visible NVDA chart labels yields `P0 = 3.3970`, `W = 1.955797`, `R^2 = 0.9999999315` (`±0.09%` max error), whereas linear math errs up to `-89.9%` (`measured`, `2026-12-08`). Linear extrapolation across 750 NVDA-like bars causes a `-63.36%` error (`measured`).|
|**P2: Earlier Bake-Off & TradingView Limits**|**RANKING CONFIRMED; QUOTAS CORRECTED**|Primary TradingView support confirms alerts split into **Price**, **Technical** (incl. drawings/trendlines/channels), and **Watchlist** pools, with 2-month max duration below Premium. Premium ($59.95/mo ann.) provides 400+400+2 watchlist alerts; Plus ($29.95/mo ann., `claimed` 2026 checks) provides **100+100** (higher than P2 implied for Option B, though still expiring every 2 months). Local watchdog still wins on cost and IPOS integration.|
|**P3: Rejected Bots & `tradingview-mcp`**|**CONFIRMED**|Single-purpose crypto/Indian bots remain unsuitable, and reverse-engineering TradingView internals remains brittle and prohibited by M90.|
|**P4: Self-Hosted Chart Apps Survey**|**CORRECTED ON 3 APPS**|(1) **`DegenView` stars corrected:** late-2026 GitHub snapshots show **74–132 stars** (not 298★; 292★ belonged to `dylanpersonguy/OpenCharts`), while its README confirms local Pine v6 and a local MCP server. (2) **`OPEN-VIEW` rejected:** README Status admits only Phase 1 charting exists; OTScript and alert backend are Phase 2 roadmap. (3) **`open-chart-desk` risk raised:** README explicitly warns it is an _"unmaintained snapshot"_ with a Traditional Chinese UI and unverified `.DE` support. (4) **`TickView` confirmed `0 stars / 0 forks`** (`NEW/UNSEASONED`).|
|**P5: Earlier Recommended Pipeline**|**UPGRADED TO HYBRID**|The 10-minute batched polling + DuckDB state machine is sound, but feeding it through **causal auto-proposals + weekly approval** eliminates both 50-symbol manual drawing fatigue and reliance on fragile unmaintained web apps.|
|**P6: Screenshot-to-Geometry Fallback**|**CONFIRMED AS FALLBACK ONLY**|`WebPlotDigitizer` confirms log Y-axis calibration works interactively, and recent digitization literature confirms manual axis calibration remains required for accuracy. Prior `0.5–1%` accuracy estimate remains **`UNVERIFIED`** / unmeasured.|
|**P7: Earlier Design Constraints**|**CONFIRMED & EXTENDED**|Explicit `scale`, state transitions, deduplication, stale-data warnings, operator confirmation, zero LLM in polling, and zero order routing are retained and strengthened with mandatory **causal confirmation lag** and **`bar_index` anchoring**.|
|**P8: Existing IPOS Assets & Data Layer**|**PARTIALLY OVERTURNED (STOOQ BROKEN)**|`TA-Lib` v0.8.3 now ships official Windows wheels bundling C libs, and `yfinance` 1.8.0 uses `curl_cffi` Chrome TLS. **Critical correction:** **Stooq automated historical CSV access broke starting April 2026** (empty responses); Stooq is no longer a viable automated fallback. Budget `EODHD` ($29.99/mo) or `Twelve Data` (US) instead.|
|**P9: Open Gap (Automatic Detection)**|**RESOLVED**|Commercial platforms (TrendSpider, Autochartist, Trading Central) confirm automated detection works as a candidate generator; in Python, **Causal ZigZag + Theil-Sen** and **log-space DBSCAN** deliver fast, zero-repaint candidate proposals for weekly human approval.|

## 10. Risk and Gaps Ledger and Operator Decisions

### 10.1 Risk and Gaps Ledger

|**Risk / Gap**|**Severity**|**Impact**|**Concrete Mitigation**|
|---|---|---|---|
|**1. Yahoo Finance (`yfinance`) Throttling or ToS Changes**|High|10-minute checks fail across 40–50 tickers.|Batch pulls (`yf.download`), never pass a custom `requests.Session`, keep `yfinance` + `curl_cffi` updated, and wire `EODHD` ($29.99/mo) as automated fallback.|
|**2. Windows PC Asleep During 08:00–22:30 CET**|High|Silent monitoring outage across EU/US market hours.|Enable Task Scheduler missed-start recovery + daily 18:00 CET Telegram heartbeat; if PC sleeps frequently, host the lightweight Python/DuckDB container on an always-on €4–6/mo European VPS or mini-PC.|
|**3. Stock Split Adjustment Drift Against Frozen Anchors**|Medium|A split (e.g., 10:1) shifts adjusted prices, invalidating stored anchors.|Record `adj_basis = 'split_adjusted'` and last split factor per structure; run a daily pre-market split check that flags `NEEDS_REVIEW` and rescales anchors deterministically.|
|**4. Live-Market Benchmark Gap (`UNEXECUTED`)**|Medium|Real `.DE` tick gaps, Yahoo intraday wick artifacts, and dividends were not executed live here.|Run the Sec. 7.2 live harness on `NVDA`, `SPY`, and `SAP.DE` on Day 1 before building the approval UI.|
|**5. Treating Structural Touches as Directional Forecasts**|Medium|Over-trading low-edge levels (e.g., standalone Fibonacci touches).|Require IPOS playbook gating (`TECH_MOVING_AVERAGES` MA200 governor + `TECH_OSCILLATORS` + `TECH_VOLUME_CONFIRMATION`) so raw touches emit `WATCH` while `BUY_ZONE` requires full alignment.|

### 10.2 Five Operator Decisions (With Recommendations)

1. **Select the Phase 1 Structure Input Workflow (Hybrid Auto-Proposals vs. Manual Drawing Clone):** _Recommendation:_ **Adopt Architecture (c) — Hybrid Auto-Proposals + Weekly Approval.** Ship Phase 1 with automated PNG review cards and 1-line CLI approval to go live within one week, then add the `Lightweight Charts v5` click-to-approve local web page in Phase 2 instead of relying on unmaintained clones like `open-chart-desk`.
    
2. **Decide on Paid Data Fallback vs. Free Best-Effort Polling:** _Recommendation:_ **Run `yfinance 1.8.0` ($0) with strict staleness warnings for a 30-day trial**, keeping **`EODHD` EOD + Intraday ($29.99/mo)** pre-wired as the drop-in US + XETRA fallback if Yahoo rate-limits more than twice per month. Retire Stooq as an automated fallback.
    
3. **Choose the Runtime Host for 08:00–22:30 CET Uptime:** _Recommendation:_ Use **Windows 11 Task Scheduler** if your machine stays awake during EU/US sessions; otherwise deploy the same Python/DuckDB container on an always-on €5/mo Linux VPS or mini-PC so alerts never pause while your PC sleeps.
    
4. **Right-Size Your TradingView Subscription:** _Recommendation:_ Downgrade TradingView to **Basic ($0) or Essential ($12.95/mo annual)** purely as an interactive visual workbench (optionally keeping 3–5 native alerts for ultra-time-critical levels), shifting 95%+ of your 40–50 symbol monitoring to the local DuckDB watchdog.
    
5. **Lock Phase 1 Structure Scope (Exclude Elliott Waves & Classical Multi-Pivot Patterns):** _Recommendation:_ **Restrict Phase 1 strictly to Sloped Trendlines, Parallel/Fibonacci Channels, Horizontal S/R Zones, and Causal Market Structure (HH/HL, BOS/CHoCH).** Exclude automated Elliott Wave counts permanently from alerting and defer classical pattern scanners (`stock-pattern`) until core sloped alerting passes 30 days of clean live operation.
    

## 11. Source List (Accessed 2026-12-08)

### Uploaded IPOS Artifacts and Executed Calculations

1. `NVDA_fib_channel_screenshot.webp` & Python log-space regression verification (`2026-12-08`)
    
2. Synthetic Ground-Truth Log-Channel Benchmark (`Python 3.11.8`, `NumPy 2.1.3`, `SciPy 1.13.1`, `scikit-learn 1.0.2`, `2026-12-08`)
    
3. `chat_record.md` (prior research session, `2026-12-07`)
    
4. `04_TRADINGVIEW_INTEGRATION.md`, `08_USER_STORIES_AND_INTEGRATION_WORKFLOWS.md`
    
5. `M14_TALIB_TECHNICAL_ENGINE.yaml`, `M15_TRADINGVIEW_EVENT_BRIDGE.yaml`, `M16_LOCAL_TECHNICAL_WATCHDOG.yaml`, `M17_MANUAL_CHART_LEVELS.yaml`, `M90_TRADINGVIEW_CHART_AUTOMATION_FUTURE.yaml`
    
6. `TECH_MOVING_AVERAGES.md`, `TECH_OSCILLATORS.md`, `TECH_VOLUME_CONFIRMATION.md`
    
7. Uploaded READMEs: `open-chart-desk`, `degenview`, `TickView`, `TradedView`, `OPEN-VIEW`
    

### Open-Source Repositories and Technical Documentation (Verified `2026-12-08`)

8. `TA-Lib/ta-lib-python` releases & Windows binary wheels: https://github.com/TA-Lib/ta-lib-python/releases
    
9. `gerrymanoim/exchange_calendars`: https://github.com/gerrymanoim/exchange_calendars
    
10. `rsheftel/pandas_market_calendars`: https://github.com/rsheftel/pandas_market_calendars
    
11. `tradingview/lightweight-charts` v5 & Pane Primitives: https://github.com/tradingview/lightweight-charts and https://www.tradingview.com/blog/en/tradingview-lightweight-charts-version-5-50837/
    
12. `louisnw01/lightweight-charts-python`: https://github.com/louisnw01/lightweight-charts-python (via GitHub topics/mirrors)
    
13. `GregoryMorse/trendln` & Issue #19: https://github.com/GregoryMorse/trendln, https://github.com/GregoryMorse/trendln/issues/19, https://pypi.org/project/trendln/
    
14. `joshyattridge/smart-money-concepts` & Issue #114: https://github.com/joshyattridge/smart-money-concepts/issues
    
15. `BennyThadikaran/stock-pattern` & Discussion #128: https://github.com/BennyThadikaran/stock-pattern, https://github.com/BennyThadikaran/stock-pattern/discussions/128
    
16. `deepcharles/ruptures`: https://github.com/deepcharles/ruptures
    
17. `erdogant/findpeaks`: https://github.com/erdogant/findpeaks
    
18. `jbn/ZigZag`: https://github.com/jbn/ZigZag
    
19. `niall-oc/pyharmonics`: https://pypi.org/project/pyharmonics/, https://github.com/niall-oc/pyharmonics
    
20. `Raj1984/ElliottWaveAnalyzer` & `drstevendev/ElliottWaveAnalyzer`: https://github.com/Raj1984/ElliottWaveAnalyzer, https://github.com/drstevendev/ElliottWaveAnalyzer
    
21. `PyneSys/pynecore`: https://github.com/pynesys/pynecore, https://pypi.org/project/pynesys-pynecore/
    
22. `be-thomas/OpenPineScript` & `elbakramer/pynescript`: https://github.com/be-thomas/OpenPineScript, https://github.com/elbakramer/pynescript
    
23. `degenview/degenview` & `svopex/TickView`: https://github.com/degenview/degenview, https://github.com/svopex/TickView
    
24. `polakowo/vectorbt`, `kernc/backtesting.py`, `QuantConnect/Lean`, `freqtrade`, `jesse`, `OpenBB`: https://github.com/polakowo/vectorbt, https://pypi.org/project/backtesting/, https://docs.openbb.co/odp/python/faqs/license
    
25. `pandas-ta` forks (`pandas-ta-classic`, `pandas-ta-openbb`): https://pypi.org/project/pandas-ta-openbb/, https://github.com/TradeMaster-NTU/TradeMaster/issues/236
    
26. Automeris `WebPlotDigitizer` & log-axis Issue #67: https://automeris.io/docs/digitize/, https://github.com/ankitrohatgi/WebPlotDigitizer/issues/67
    

### Commercial Platforms and Market-Data Providers (Verified `2026-12-08`)

27. TradingView Pricing & Support Docs (Quotas, Separation, Expiration, Watchlist Alerts, Rate Limits): https://www.tradingview.com/pricing/, https://www.tradingview.com/support/solutions/43000696403-alerts-separation-by-type/, https://www.tradingview.com/support/solutions/43000690941-how-to-get-more-active-alerts-per-subscription/, https://www.tradingview.com/support/solutions/43000688759-i-upgraded-to-the-premium-plan-but-my-alerts-still-expiring-in-2-months/, https://www.tradingview.com/support/solutions/43000739708-watchlist-alerts-your-trading-edge/, https://www.tradingview.com/support/solutions/43000690939-alert-was-triggered-too-often-and-stopped/
    
28. TrendSpider Pricing, Automated Trendline Docs & Market Data: https://trendspider.com/pricing/, https://help.trendspider.com/kb/automated-technical-analysis/automated-trendline-detection, https://help.trendspider.com/kb/data-feeds/market-data-sources
    
29. Autochartist APIs & Trading Central Technical Insight: https://www.autochartist.com/developer-apis/, https://www.tradingcentral.com/tc-products/tc-technical-insight, https://www.tradingcentral.com/solutions/api-solutions
    
30. Sierra Chart Service Packages & NinjaTrader / MQL5 / StockCharts / Finviz / Barchart / Schwab / Investing.com: https://www.sierrachart.com/index.php?page=doc/Packages.php, https://www.traderoom.live/articles/ninjatrader-review-2026, https://www.mql5.com/de/market/product/135673, https://stockcharts.com/pricing/, https://www.stockbrokers.com/review/tools/finviz, https://www.barchart.com/my/alerts, https://international.schwab.com/compare-trading-platforms, https://www.investing.com/pro/
    
31. Market Data APIs (`yfinance`, `Stooq`, `EODHD`, `Twelve Data`, `Massive`, `Finnhub`, `Tiingo`): https://pythonandfinancehub.com/yfinance-rate-limit/, https://dev.to/kevin_menesesgonzlez/yahoo-finance-historical-data-download-is-now-paid-7-alternatives-3958, https://eodhd.com/, https://eodhd.com/exchange/XETRA, https://twelvedata.com/exchanges/xetr, https://massive.com/compare/massive-vs-twelve-data, https://finnhub.io/docs/api/pattern-recognition, https://www.tiingo.com/blog/best-stock-price-api/
    

### Peer-Reviewed and Academic Validity Literature (Accessed `2026-12-08`)

32. Lo, A. W., Mamaysky, H., & Wang, J. (2000). _Foundations of Technical Analysis: Computational Algorithms, Statistical Inference, and Empirical Implementation_. Journal of Finance. https://www.researchgate.net/publication/4913083_Foundations_of_Technical_Analysis_Computational_Algorithms_Statistical_Inference_and_Empirical_Implementation
    
33. Osler, C. L. (2000). _Support for Resistance: Technical Analysis and Intraday Exchange Rates_. Federal Reserve Bank of New York Economic Policy Review, 6(2), 53–68. https://www.newyorkfed.org/research/epr/00v06n2/0007osle.html
    
34. Batchelor, R., & Ramyar, R. (2002/2006). _Magic Numbers in the Dow_. Cass Business School, City University of London. https://www.researchgate.net/publication/228713810_Magic_numbers_in_the_Dow
    
35. Savin, G., Weller, P., & Zvingelis, J. (2006/2007). _The Predictive Power of "Head-and-Shoulders" Price Patterns in the U.S. Stock Market_. Journal of Financial Econometrics. https://www.researchgate.net/publication/262387725_Volume_Information_and_the_Profitability_of_Technical_Trading
    
36. Park, C.-H., & Irwin, S. H. (2007). _What Do We Know About the Profitability of Technical Analysis?_ Journal of Economic Surveys. https://www.researchgate.net/publication/4765054_What_do_we_know_about_profitability_of_technical_analysis
    
37. Bajgrowicz, P., & Scaillet, O. (2012) & Hsu et al. (2016) (cited via empirical technical-trading reviews): https://www.researchgate.net/publication/374779667_The_predictive_ability_of_technical_trading_rules_an_empirical_analysis_of_developed_and_emerging_equity_markets
    
38. Zapranis, A., & Tsinaslanidis, P. E. (2012). _A Novel, Rule-Based Technical Pattern Identification Mechanism_. https://www.researchgate.net/publication/233852768_A_novel_rule-based_technical_pattern_identification_mechanism_Identifying_and_evaluating_saucers_and_resistant_levels_in_the_US_stock_market
    
39. Retrospective Review of Elliott Wave Theory (2025/2026): https://www.researchgate.net/publication/403528355_Efficacy_of_Elliott_Wave_Theory_to_Forecast_Stock_Price_Movement_A_Retrospective_Review