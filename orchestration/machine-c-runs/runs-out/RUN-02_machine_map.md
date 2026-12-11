# RUN-02: Machine A, Machine B and the report as RECEIVERS of research

Read-only discovery, 2026-12-10. Newest snapshot read: `data/exports/snapshots/2026-12-04/`. Paths are repo-relative. "Inference" marks what I concluded, not what a file says.

Disclosure rule applied: the repo is public. This file quotes macro numbers and report text only. It quotes no holdings, instrument names, amounts or e-mail contents. Where a report panel holds those, I describe the panel and cite the line.

## Bottom line

1. The pipeline has 14 stages in `ipos/run.py`. Research enters at one point only, `evidence_ingest` (`run.py:179-204`), and lands in `data/action_watch_register.json` as text plus an optional (metric, threshold) pair.
2. Machine A (stages 1-6) never reads the register. Its inputs are the 22 registry series and nothing else (`docs/machine-a/spec.md:27`: "receives nothing from B or C").
3. Machine B reads the register in two places, and both are weak. A numeric-free 0.80x sector penalty applies only to OPEN **ACTION** items (`decision.py:352-356`). One gate adds explanation text only (`decision.py:213-218`). WATCH items reach no number at all.
4. Sector targets never reach instrument targets. `build_action_matrix` reads only the sector's name, tailwind label and alert list (`action_matrix.py:195-198`). Instrument targets come from risk-parity weights times the risk budget (`action_matrix.py:204-205`).
5. The best receiving slot for a research highlight is the report, not the numbers: the Watch Register panel, the Events panel and the Contradictions panel exist today. A "market vs analysts vs IPOS" comparison line needs a new series, a new comparison function and a new panel.

## 1. Pipeline, in run order

Source of order: `ipos/run.py` `run_weekly`, lines 75-374. Each stage writes a `run_log` row (`_log_stage`, `run.py:64-72`). Latest `run_log` for 2026-12-04, read from `data/warehouse.duckdb` (read-only), shows all stages OK except the 9 stale series noted at pull.

| # | Stage (run_log name) | Inputs | Outputs (tables, files, keys) | path:line |
|---|---|---|---|---|
| 0 | Setup | `configs/registry.yaml`, weights, modules (`load_registry`) | DuckDB schema (`init_db`) | `run.py:85-90` |
| 1 | `pull` | 22 registry series, source chain per series (FRED, Yahoo, UST, Stooq, archive replay) | `fact_observation`; `RunResult.stale/missing/critical_missing` | `run.py:96-109`; `ipos/etl/pull.py:148` |
| 1b | Fail-safe | `critical_missing` | `FAILED_ATTEMPT` row; return, no export, last-good snapshot kept | `run.py:111-118` |
| 2 | `canonical` | `fact_observation` | `fact_weekly` (last value on or before each Friday) | `run.py:120-123`; `ipos/transforms/run.py:41-58` |
| 3 | `score` | `fact_weekly`, registry scoring params | `fact_feature` (delta_1w/4w/12w, pctile_156w, z_104w, trend), `fact_score` (score_0_100, confidence_0_100, stale) | `run.py:125-128`; `transforms/run.py:63-200` |
| 4 | OHLC pull (unlogged, best effort) | SPX daily OHLC | `fact_ohlc` | `run.py:130-137` |
| 5 | `regime` | SPX weekly OHLC (else closes) | `RegimeResult`: label, confidence, risk_scaler, policy, features | `run.py:139-147`; `ipos/aggregate/regime.py:262-273` |
| 6 | `aggregate` | `fact_score`, `weights.yaml`, regime | `agg_module` (module_score, module_confidence, stance_value), `agg_regime` (risk_budget_0_100, confidence_0_100, regime_label, risk_scaler, policy_json, params_json) | `run.py:149-153`; `aggregate/modules.py:25-125` |
| 7 | `portfolio` | broker CSV in `data/inbox/` (optional), `configs/portfolio_mapping.yaml` | `fact_portfolio_weight`; in-memory `portfolio_block` | `run.py:155-177` |
| 8 | `evidence_ingest` | `data/inbox/research/*` claim drops (json/yaml with quoted transcript) | `data/action_watch_register.json` items; receipts in `data/inbox/research/.ingested/` | `run.py:179-204`; `ipos/evidence/ingest.py:197-327` |
| 9 | `macro_decision` | `agg_regime`, `agg_module` stance vector, positions, OPEN ACTION register items | `MacroPortfolioDecision`: gating verdict, `sector_allocations`, `sector_target_weights` | `run.py:206-254`; `portfolio/decision.py:401-439` |
| 10 | `action_matrix` | positions, regime_info, overall_info, mapping, risk-parity diagnostics, stage-9 decision | `am` dict: `summary` + `items` (one row per holding) | `run.py:256-293`; `portfolio/action_matrix.py:41-310` |
| 11 | `order_staging` | `am` items | tickets: `batch_1_tickets`, `batch_2_tickets`, `gated_holdings`, `summary` (logged only; export recomputes, see note) | `run.py:295-314`; `portfolio/order_staging.py:89-301` |
| 12 | `forecast` | `agg_module` tilts, `configs/forecast_targets.yaml`, `fact_weekly` | `log_forecast` rows (append-only, 4/13/26-week horizons) | `run.py:317-332`; `ipos/forecast.py:91` |
| 13 | `contradictions` | `agg_module`, `fact_score`, regime, `configs/contradictions.yaml` | `log_contradiction` rows | `run.py:334-341`; `aggregate/contradictions.py:1-30` |
| 14 | `export` | everything above | `snapshot.json` + `snapshot.min.json` (`snapshot.py:445-456`), `prompt_bundle.md` (`ai/bundle.py`), `report.md` (`export/report.py:245`), `report.html` + `data/exports/latest.html` (`report/html.py:1075-1088`); optional LLM `interpretation` (`run.py:347-362`) | `run.py:343-370` |

Run-order facts that matter for receivers:

- **Export recomputes Machine B.** `build_snapshot` reloads positions, rebuilds the action matrix and the staged tickets on its own (`snapshot.py:317-358`, `snapshot.py:419-424`) and reads the register again (`snapshot.py:430-441`). Stage 10 and 11 outputs in `run.py` feed only the run log. Inference: a change to a receiver must land in the code that both paths call, or it appears in only one of them.
- **Contradictions run after the decision.** `contradictions` (stage 13, `run.py:336`) runs after `macro_decision` (stage 9). The decision call passes no contradictions (`run.py:238-243`). The snapshot path does the same (`snapshot.py:351-358` passes no `macro_decision`, so `action_matrix.py:137-144` builds its own, again without contradictions). Result: Gate 3 cannot fire. Evidence: snapshot `action_matrix.summary.rebalance_gating.active_contradictions_count = 0` while `snapshot["contradictions"]` holds 3 hits (read-only json load, command 9 below).
- **Axiom check.** Every stage 1-13 is deterministic code. The LLM runs only inside stage 14 (`run.py:356-362`) and writes the `interpretation` text, which `ipos/export/report.py` does not render (the md template has no Interpretation section; `report/html.py:813-819` does).

## 2. Machine A: quantities and external-view slots

### 2a. Every quantity Machine A computes

| Quantity | Formula or rule | path:line |
|---|---|---|
| Weekly canonical value | last observation on or before the Friday | `transforms/run.py:41-58` |
| Features per series | delta 1w/4w/12w, percentile rank (156w), z-score (104w), trend sign | `transforms/run.py:110-118` |
| Indicator score 0-100 | percentile, tanh z-score (centred at 50), or band table; inverted if high is bad | `transforms/run.py:120-131`; `transforms/scoring.py:26-63` |
| Indicator confidence | 0.6 x quality (staleness) + 0.4 x stability; coherence weight 0 | `transforms/run.py:203-236`; `configs/scoring_defaults.yaml:14-17` |
| Module score, confidence | weighted mean of members (weights from `weights.yaml`) | `aggregate/modules.py:53-63`; `configs/weights.yaml:4-34` |
| Stance value (tilt) per module | `(score-50)/50`, clamped to [-1,+1]; 8 stance dims | `aggregate/modules.py:20-22, 61-76`; `configs/modules.yaml:5-44` |
| Base risk budget | weighted mean of module scores, 8 x 0.125 | `aggregate/modules.py:78-85`; `configs/weights.yaml:37-45` |
| Overall confidence | same weights over module confidence | `aggregate/modules.py:86-89` |
| Regime label | rules over SPX weekly features (overlap, ATR change, swings, retracement) plus hysteresis | `aggregate/regime.py:148-165, 186-230` |
| Regime confidence | additive heuristic, floor 0, cap 100; below 40 forces UNCERTAIN | `aggregate/regime.py:168-183, 222-223` |
| Risk scaler and policy | fixed table: CHOPPY 0.50, TRENDY 1.00, MOMENTUM 0.75, UNCERTAIN 0.40 | `aggregate/regime.py:25-36` |
| Risk budget (scaled) | base budget x scaler, stored in `agg_regime` | `aggregate/modules.py:95-116` |
| Contradictions | YAML predicates over module, indicator, regime, tilt, portfolio_weight | `aggregate/contradictions.py:31, 59-109`; `configs/contradictions.yaml` |
| Breadth, top movers, budget attribution | derived in the snapshot | `export/snapshot.py:107-157, 256, 298-304` |
| Forecast log | tilt mapped to probability 0.5 +/- 0.30, only if abs(tilt) >= 0.2 | `forecast.py:58-64`; `configs/forecast_targets.yaml:21-31` |
| Advisor posture and tilts (not wired) | 126 rules plus 44 steps; `advise()` has no caller in `ipos/` | `advisor/rule_engine.py:678-751`; `grep -rn "advise(" ipos` returns only the definition |

### 2b. Slot table: where an external view can enter without breaking "code computes numbers"

Rating: **EXISTS** = works today and carries data; **UNUSED** = the container exists, no code reads it; **BUILD** = would need building.

| ID | Slot | What an external view would be there | Rating | Evidence (path:line) |
|---|---|---|---|---|
| A1 | Indicator watch threshold | A (metric, threshold) pair on a register item, e.g. "US10Y above 4.50". Code could compare it to the latest `fact_weekly` value. | **UNUSED** | Fields exist: `evidence/schemas.py:70-71`. Three of 7 live items carry a metric (register read: GLOBAL_GDP 2.8, US10Y 4.5, one STOP_LOSS 3.3). Only writers touch them: `ingest.py:265-266, 301-302`, `email_adapter.py:257-258`, `register.py:109-110`. No reader. |
| A2 | Market-implied expectation series | A rate-path series (2-year yield, SOFR, fed-funds futures) beside the policy rate. | **BUILD** | Active registry has DFF, DGS10, T10Y2Y, T10Y3M only (`registry.yaml` series list). `registry_120.yaml` holds DGS1 (281), DGS2 (291), SOFR (445), T5YIE (414) as candidates, not active. `grep -n "ZQ\|FEDFUND\|futures" registry_120.yaml` finds only commodity futures. No fed-funds futures anywhere. |
| A3 | Analyst-expected claim as structured fields | direction, magnitude, horizon, date, source id on a claim | **BUILD** | `WatchItem` has free text plus one threshold; no direction, horizon or expected-by date (`schemas.py:59-71`). |
| A4 | Scenario overlay on the stance vector | a named, owner-approved shift of one stance dim (e.g. duration) shown beside, never replacing, the computed value | **BUILD** | Stance vector is read straight from `agg_module` (`snapshot.py:177`; `run.py:227-235`). No overlay input exists. |
| A5 | Regime prior | an external hint into the regime label | **BUILD** (Inference: not recommended; the regime is the governor and its input is SPX closes only) | `classify_from_db(con, benchmark, as_of)` takes no prior (`regime.py:262`). |
| A6 | Confidence adjustment | lower macro confidence when a sourced view disagrees with the computed stance | **BUILD** | Confidence is staleness plus stability only (`transforms/run.py:203-236`); overall confidence is a weighted mean (`modules.py:86-89`). |
| A7 | Contradiction predicate | "analysts expect X, computed stance says Y" as a YAML rule | **EXISTS** (mechanism); needs a new helper to read the register | New rules need only YAML (`contradictions.yaml`), but the evaluator whitelists 10 helper names (`contradictions.py:31`). None reads the register. Precedent: `EQ_vs_RATES` already fires 8 of 10 weeks (`report.md:214`). |
| A8 | Annotation block in the snapshot | the register copied into `snapshot["action_watch_register"]` with sources | **EXISTS** | `snapshot.py:430-441`; rendered at `report.py:143-155` and `html.py:748-787`. |
| A9 | Event calendar | dated events, user-maintained | **EXISTS** | FOMC dates in `configs/calendar.yaml:35-38` (2026-12-09 listed); `events_for` at `snapshot.py:393`; `report.md:226-231`. |
| A10 | Forecast scorecard of an external claim | log "hike within 13 weeks" with a frozen baseline and score it later | **BUILD** | `log_forecast` is fed from the system's own tilts (`forecast.py:91-134`); horizons 4/13/26 exist (`forecast_targets.yaml:25`), resolution is mechanical (`forecast.py:21-23`). No table or writer for a source's claim. |
| A11 | LLM narration | words about a computed highlight | **EXISTS** | `ai/bundle.py` builds the prompt; narration lands in `interpretation` (`run.py:356-362`); the playbook picker reads only the snapshot (`ai/playbook.py:25-60`). |

Caveat for A1/A2: the rate input is stale today. `report.md:244` shows DFF = 4.499, deltas 0.0 / 0.0 / 0.0, `Stale = yes`. `docs/machine-a/spec.md:25` records 9 of 22 inputs as frozen July placeholders. A "market vs analyst" line that uses DFF would compare against a frozen number.

## 3. Machine B: sector tilts, gates, targets, rows, tickets

### 3a. Why sector targets do not reach instrument targets

1. Stage 9 computes a sector `target_weight_pct` and `target_value_eur` (`decision.py:384-395`) and exports `sector_target_weights` (`decision.py:427, 122`). Snapshot value: they sum to 26.93, equal to the risk budget 26.92 (command 9).
2. `build_action_matrix` turns the stage-9 object into a dict `sector_allocs_map` (`action_matrix.py:159-162`).
3. The only reads from that map are three keys: `display_name`, `headwind_tailwind`, `active_register_items` (`action_matrix.py:195-198`). They go into the row as labels (`action_matrix.py:253-256`). `target_weight_pct` and `macro_tilt_multiplier` of the sector are never read in the module (`grep -n "sector_allocs_map\|sec_info" action_matrix.py` returns lines 159, 195-198 only).
4. The instrument target is set in one `if` chain (`action_matrix.py:204-210`):
   - Branch 1: `use_risk_parity and rp_wt is not None and target_risk_pct > 0` gives `target_wt = rp_wt/100 * target_risk_pct` (line 205). Both callers pass `use_risk_parity=True` (`run.py:281`, `snapshot.py:358`). In the 2026-12-04 snapshot, `optimization_mode = RiskParity` and 30 of 32 rows carry a risk-parity weight.
   - Branch 2 (fallback): module share from stance tilt, then the instrument's share of its module (`action_matrix.py:112-132, 206-208`). The stance map names only two modules: `{"EquityRisk": "equity", "Commodities": "commodities"}` (`action_matrix.py:106`).
   - Otherwise 0.0 (line 210).
5. The action then follows from `delta_pct` against a 1.0% band (`action_matrix.py:216-245`).

Inference: sector tilts were built as a display and explanation layer. The target math has two inputs, the risk-parity weight and the stance tilt of the module, and a sector multiplier is neither.

### 3b. Slot table

| ID | Slot | External view would be | Rating | Evidence (path:line) |
|---|---|---|---|---|
| B1 | Sector tilt multiplier from stance | none; macro-only formulas per sector, clamp [0.20, 1.80] | **EXISTS** (no external input) | `decision.py:311-350, 359`. Rates enter through the duration stance: Technology, Healthcare and Financials multipliers include a duration term (`decision.py:314, 326, 344`). |
| B2 | Sector penalty from an OPEN ACTION | a research ACTION on a sector multiplies its tilt by 0.80 | **EXISTS** (only ACTION, only 6 sector clusters) | `decision.py:269-295, 352-356`. Loader keeps only `status == OPEN` and class ACTION (`decision.py:147-161`). WATCH items never reach it. Intake maps topic to a cluster only for ACTION (`ingest.py:293`). The six clusters in `ingest.py:44-65` have no rates or FX cluster. Known: V0 trace says 0.80 on a bullish ACTION is a policy question (`docs/machine-c/evidence/V0_value_trace.md`, open question 2). |
| B3 | Gate 4: register gate | count of OPEN ACTION items as a rationale line | **EXISTS**, text only | `decision.py:213-218` sets `register_action_gate` and a rationale string; it does not touch `allow_adds`. Per V0 trace item 9, nothing reads `register_action_gate`. Report shows "Active Research Alerts: 2" (`report.md:65`). |
| B4 | Gate 3: contradiction gate | blocks adds at 2+ high contradictions | **UNUSED** (dead path) | `decision.py:201-211` needs `contradictions`; no caller passes any (`run.py:238-243`, `action_matrix.py:139-144`, `snapshot.py:351-358`). |
| B5 | A new external gate (e.g. "event-risk hold on adds in rate-sensitive sectors until the FOMC date") | a dated, sourced condition that flips `allow_adds` for named sectors | **BUILD** | `allow_adds` is a single global boolean (`decision.py:177, 182, 186, 206`); `action_matrix.py:231-236` applies it to every BUY. Adds can be gated; trims are never gated by design (`decision.py:10-11`). |
| B6 | Instrument target | a sector target feeding instrument targets | **BUILD** | See 3a. No code path. V0 trace: research changes 0 of 633 order fields. |
| B7 | Action row tag | `active_register_items` list on each row | **EXISTS** (label only) | `action_matrix.py:198, 256`. Populated only through B2. |
| B8 | Staged ticket context | a research reference on a ticket | **BUILD** | `OrderTicket` has no research field; `notes` copies the row's code-built note (`order_staging.py:44-65, 218, 257`). Information only; the module sends nothing (`order_staging.py:6-8`). |
| B9 | Rationale text | sector `rationale`, `gating_rationale`, row `notes` | **EXISTS** (code-built strings) | `decision.py:316-356`, `decision.py:183-216`, `action_matrix.py:229-245`. A research sentence would have to be a code template filled from stored fields. |
| B10 | Advisor rule engine | 126 rules incl. DFF and breakeven rules (R023, R030-R032) produce tilts and a posture | **UNUSED** | Never called from `ipos/` (`grep -rn "advise(" ipos`). Only offline scripts under `docs/machine-a/analysis/` and `orchestration/` import it. Its rules read series not in the 22 (e.g. `T10YIE`, `DFII10`, `SPX_RISK_PREMIUM_ERP`), so many are skipped. |

## 4. Owner-facing panels

Two report forms exist, both built from the same snapshot: `report.md` (`ipos/export/report.py`, template from line 14) and `report.html` (`ipos/report/html.py`). The "Machine A dashboard" is not a separate product. `docs/machine-a/overview.html` is an explanatory page about Machine A (11 numbered sections, `overview.html:49-282`). The dashboard bundle `docs/machine-a/dashboard/` is a design record (views V1-V9, `03-views-and-axes.md`) of what `report.html` should become. `04-current-state-and-gaps.md:21-31` lists what `report.html` draws today. Inference: no live panel for V6/V9 (rules and contradictions over time) exists yet.

Excerpts below come from `data/exports/snapshots/2026-12-04/report.md`. I skipped rows that name holdings or amounts.

| Panel | md section (report.md line; template line) | html section (html.py line) | Shows | Real excerpt | Can host a research highlight? |
|---|---|---|---|---|---|
| Overall (KPIs, regime, policy) | `report.md:5`; `report.py:34` | KPI row, `html.py:338-345` | risk budget, confidence, regime, policy | `- **Risk budget:** 26.9 / 100 (base 53.8 × regime scaler 0.5)` (`report.md:6`); `- **Regime:** CHOPPY (confidence 55, risk_scaler 0.5)` (`report.md:9`) | Possible: one line under Regime. Do not alter numbers. |
| What moved the budget | `report.md:13` | `html.py:348-367` | module contributions to the base change | `| FX | -0.60 |` (`report.md:18`) | No |
| Stance vector | `report.md:26` | `html.py:372` | 8 tilts | `| duration | -0.44 |` (`report.md:31`) | Best anchor for a rates view: it is the stance the sector math uses. |
| Regime map and timeline | none in md | `html.py:379-393` | regime path over 11 weeks | n/a (graphic) | No |
| Modules | `report.md:38`; `report.py:54` | `html.py:430` | score, tilt, confidence | `| RatesLiquidity | 28.0 | -0.44 | 64.2 |` (`report.md:48`) | Possible: marker on the module a view concerns. |
| Portfolio vs. Stance | `report.md:50` | `html.py:438` | owner weight per module vs tilt | one row per module with an "aligned" or "not participating" read (`report.md:60-61`); weights omitted here | Possible; touches owner holdings, so keep any highlight macro-only. |
| Macro-to-Portfolio Decision Flow | `report.md:64`; `report.py:78` | `html.py:455-498` | gate line, sector tilt multipliers, "Active Research Alerts" column | `_Macro Confidence: **69.1%** (Gate: **PASS**) · Rebalancing Stance: **ADDITIONS PERMITTED** · Active Research Alerts: **2**_` (`report.md:65`); `... 1.43x \| 🟢 **TAILWIND** ... Net interest margin tilt & equity stance (+0.42)` for the financials cluster (`report.md:74`) | Yes for the alert count and the "Active Research Alerts" column (`report.md:67`). Today the column shows "—" for every cluster. |
| Action Matrix | `report.md:76`; `report.py:87` | `html.py:501-552` | one row per holding: target, delta, action, stop policy, notes | generic note text: `Trim … to align with CHOPPY risk budget (26.9%).` (`report.md:81`); counts 14 TRIM, 3 BUY, 15 HOLD (`run_log` action_matrix row) | Weak: the note is a code template; a research tag would be new. |
| Riskfolio diagnostics | `report.md:114` | `html.py:552` | risk parity, HRP weights | n/a | No |
| Staged Broker Order Tickets | `report.md:150`; `report.py:107` | `html.py:598-745` (gated additions `html.py:710`) | Batch 1 and 2 tickets | header states "Zero automated trade execution" (`report.md:153`); 17 tickets (14 + 3) | No. Information only; a research tag here risks reading as an order reason. |
| **Active Research Theses & Watch Register** | `report.md:186`; `report.py:143-155` | `html.py:748-787` | every active register item: id, class, topic, trigger, status, rationale, evidence link | `\| WATCH-IMF-RATE-001 \| WATCH \| US10Y \| US 10-Year yield crosses above 4.50% / sticky inflation repricing \| OPEN \| Upward inflation revision creates vulnerability to sharp yield spikes across asset classes \|` (`report.md:195`); notice: "WATCH items are monitoring-only. They do not change target weights or create staged orders; only an operator-approved open ACTION can affect portfolio policy." (`report.md:189`) | **Best host today.** The list is text only. It shows no live value, no distance to threshold. The notice mentions an "operator-approved" step that has no code (V0 trace item 8). |
| Top movers | `report.md:201` | `html.py:420` | biggest 1w score changes | `| DGS10 | -4.5 |` (`report.md:206`) | No |
| Contradictions | `report.md:213`; `report.py:164` | `html.py:402-413` | fired predicates with recurrence and trigger values | `- **[med]** Equities risk-on while rates/liquidity conditions look tight. _(fired 8 of the last 10 weeks)_` (`report.md:214`) | Yes: a rule "view vs computed" fits this form (A7). |
| Events this / next week | `report.md:226`; `report.py:169` | `html.py:415` | calendar events | `\| 2026-12-09 \| next week \| FOMC decision \| policy \|` (`report.md:231`) | Yes: add "what sources expect" next to a dated event. |
| Indicators and heatmap | `report.md:233`; `report.py:176` | `html.py:790-811` | 22 rows with value, deltas, score, stale flag | `\| DFF \| RatesLiquidity \| 4.499 \| 0.0 \| 0.0 \| 0.0 \| 57 \| +0.25 \| 240 \| flat \| 43.7 \| ... \| 52 \| yes \|` (`report.md:244`) | Possible: market value beside a watch threshold. Stale rows need a mark. |
| Data quality | `report.md:265`; `report.py:188` | banner `html.py:~330-336` | stale and missing counts | `- Stale: 9 (DFF, DTWEXBGS, HY_OAS, ICSA, IG_OAS, NFCI, UMCSENT, WALCL, WRESBAL)` (`report.md:267`) | No, but a highlight must respect it. |
| Interpretation (html only) | not rendered in md | `html.py:813-819` | LLM narration, or "LLM narration disabled (provider: none)" | text on line `html.py:818` | Narration only; may repeat a computed highlight, may not create numbers. |
| Machine A dashboard views V1-V9 | design only (`docs/machine-a/dashboard/03-views-and-axes.md`) | not built: V2, V4, V8, V9 are "gap" | planned module history, rules stance | V9 spec: stance -100..+100, danger flag, coverage (`07-rules-view.md`) | V9 is where fired rules would show; unbuilt. |

## 5. One highlight through every slot

Hypothetical: "A research source says a central-bank rate hike is likely within 3 months."

Reading of the highlight: a dated claim, a direction (up), a horizon (about 13 weeks), a rate (policy rate), and a source. Today only the source and a text sentence are storable.

| Step | Slot | What it would touch | Number code would compute | What the owner sees | Exists? |
|---|---|---|---|---|---|
| 1 | Intake (stage 8) | A claim drop with verbatim quote and timestamps becomes a register item. Default class WATCH; topic free text; no sector (WATCH keeps the raw topic, `ingest.py:293`). | None. Claim verified against the transcript only. | A new row in the Watch Register panel (`html.py:748`). | EXISTS for text. A numeric hike field (A3): BUILD. |
| 2 | A1 watch threshold | Optional (metric, threshold), e.g. metric `DFF`. | Distance = latest `fact_weekly` value minus threshold. | Nothing today: no code reads the pair. | UNUSED. The evaluator would need building. Today's DFF reads 4.499, stale, deltas 0 (`report.md:244`). |
| 3 | A2 market-implied expectation | A rate-path series. | Implied move, e.g. DGS2 minus DFF in percentage points, or futures-implied change. | Nothing today. | BUILD. DGS2 is a registry_120 candidate (`registry_120.yaml:291`). Futures: no source in repo. Without it the highlight cannot say "the market prices X". |
| 4 | Machine A scores (stages 3, 6) | Existing rate series already scored: DGS10 score 10.7, DFF 43.7 (`report.md:244-245`). | Unchanged. | Unchanged. | EXISTS, no input from research. |
| 5 | Regime (stage 5) | Nothing. Input is SPX only. | Unchanged: CHOPPY, scaler 0.5. | Unchanged. | EXISTS, correctly closed. |
| 6 | A4 stance overlay | Would shift the duration stance as a labelled scenario. | Overlay value would be a code constant per owner-approved scenario, shown beside -0.44, never replacing it. | Would show "computed -0.44 / scenario X". | BUILD. Not recommended before the owner decides V0 question 1. |
| 7 | A6 confidence | Nothing. | Unchanged 69.1. | Unchanged. | BUILD if wanted; not needed for display. |
| 8 | A7 contradiction predicate | A rule such as "sourced view says rates up while EquityRisk >= 70". | Boolean from `module('EquityRisk')` and a new `register_view(...)` helper. | A new bullet in Contradictions with recurrence, next to the existing `EQ_vs_RATES` line (`report.md:214`). | Mechanism EXISTS. The helper: BUILD. |
| 9 | Gates (B3, B4, B5) | WATCH is not loaded by the gate (`decision.py:156-157`). An ACTION would raise the count in "Active Research Alerts" and add a rationale line, but not change `allow_adds`. | Count only. | Alert count 2 becomes 3 only for an ACTION. | B3 EXISTS (text). A real rate-event gate (B5): BUILD. Gate 3 is dead (B4). |
| 10 | Sector tilts (B1, B2) | A WATCH changes nothing. An ACTION mapped to a cluster would multiply that cluster by 0.80. A rates view has no cluster to map to. | Existing: multiplier x 0.80, clamp [0.20, 1.80]. | A tilt cell that moves (e.g. 1.43x to 1.14x) and a "—" replaced by the item id in the alerts column. | EXISTS for ACTION on six clusters. A rates or FX cluster: BUILD. |
| 11 | Instrument targets (B6) | Nothing. Sector multiplier never reaches targets (section 3a). | Unchanged. | Unchanged target %, delta, action. | BUILD, and an owner policy call (V0 question 1 option c). |
| 12 | Action row and ticket (B7, B8) | Row gets the item id in `active_register_items` if the sector matches. Ticket: no field. | None. | A label on the row; nothing on tickets. | B7 EXISTS; B8 BUILD. |
| 13 | Forecast scorecard (A10) | A dated record "policy rate higher in 13 weeks" with frozen baseline. | Hit or miss at resolution: rate at `resolve_on` against frozen baseline, per `forecast.py:21-23`. | Nothing today (`log_forecast` is never rendered: `run.py:317-322`). Later: a source scorecard. | BUILD. |
| 14 | Events (A9) | The next meeting date from `calendar.yaml`. | Days until the date. | FOMC row exists today (`report.md:231`). | EXISTS for the date. Linking claim to date: BUILD. |
| 15 | Highlight panel | One line combining: sourced expectation (quote, link), market value or implied move (steps 2-3), IPOS computed stance (duration -0.44, RatesLiquidity 28.0), and the next event date. | Every number comes from steps 2-4 and 14. | e.g. "Source expects a hike within 3 months. Policy rate (stale): 4.499. IPOS RatesLiquidity: 28.0, duration tilt -0.44. FOMC: 2026-12-09." Illustrative wording, not real output. | BUILD (panel, comparison function, stale mark). |
| 16 | Narration (A11) | The LLM may restate the finished highlight. | None. | "Interpretation" section in html (`html.py:813`). | EXISTS; text only. |

What stays unchanged if nothing but the existing slots is used: all 633 order fields (V0 trace), the risk budget, the regime, the stance vector, the tickets. What changes: one register row, possibly the alert count, possibly one 0.80x sector multiplier if the claim was filed as a sector ACTION.

Findings outside the task scope, reported and not acted on:

- Gate 3 is dead because contradictions are never passed (section 1 note).
- The report says "operator-approved open ACTION" but no approval step exists (V0 trace item 8).
- `register_action_gate` is read by nothing downstream (V0 trace item 9).
- The register panel in the snapshot lists 7 items, the decision counts 2 (V0 trace item 7).
- The report prints e-mail-derived trade-idea text (register ACTION rows, `report.md:197-198`). `data/` is git-ignored (`AGENTS.md` invariants), so this stays local. Any copy of those rows into a tracked file would breach the public-repo rule.

## Commands log

All read-only. `PY` = `/mnt/c/GitDev/Investment/.venv/Scripts/python.exe -I`.

1. `cat AGENTS.md | head -80; wc -l ipos/run.py; ls ipos ipos/aggregate ipos/portfolio ipos/export ipos/report; ls data/exports/snapshots | tail -3`
2. `cat -n ipos/run.py`
3. `cat -n ipos/aggregate/regime.py`; `cat -n ipos/aggregate/modules.py`; `cat -n ipos/transforms/scoring.py`; `cat -n ipos/transforms/run.py`
4. `cat -n configs/modules.yaml configs/weights.yaml`; `grep -n "series_id:\|module_id\|scoring_method" configs/registry.yaml`
5. `sed -n 1,120p ipos/aggregate/contradictions.py`; `cat configs/contradictions.yaml`; `cat -n ipos/forecast.py | sed -n 1,80p`; `cat configs/forecast_targets.yaml`
6. `cat -n ipos/portfolio/decision.py`; `cat -n ipos/portfolio/action_matrix.py`; `cat -n ipos/portfolio/order_staging.py`
7. `sed -n 1,120p ipos/advisor/rule_engine.py`; `sed -n 651,774p ipos/advisor/rule_engine.py`; `grep -rn "advise(" ipos --include=*.py`; `grep -rn "rule_engine\|ipos.advisor" --include=*.py .`
8. `cat -n ipos/evidence/schemas.py`; `sed -n 197,327p ipos/evidence/ingest.py`; `grep -rn "invalidation_metric\|target_threshold" ipos --include=*.py`; `grep -rln "action_watch_register\|ActionWatchRegister" ipos scripts --include=*.py`; `grep -n "register\|watch" ipos/alerts/*.py`
9. `PY -` (read-only): load `data/action_watch_register.json` and print id, class, status, metric, threshold; load `data/exports/snapshots/2026-12-04/snapshot.json` and print `action_matrix.summary` gating fields, `macro_portfolio_decision.sector_target_weights` sum, item count with risk-parity weight, top-level keys, contradiction count.
10. `PY -` (read-only): `duckdb.connect('data/warehouse.duckdb', read_only=True)`; `show tables`; `select ... from agg_regime order by 1 desc limit 3`; `select stage,status,detail from run_log where as_of_date=(select max(as_of_date) from run_log)`; `select count(*) from log_contradiction`.
11. `grep -n "def \|snap\[" ipos/export/snapshot.py`; `sed -n 160,215p`, `306-362p`, `405-460p ipos/export/snapshot.py`
12. `grep -n "^## \|{% if action_watch_register" ipos/export/report.py`; `grep -n "<h2\|<h3" ipos/report/html.py`; `sed -n 335,350p`, `748-830p ipos/report/html.py`
13. `grep -n "^#" data/exports/snapshots/2026-12-04/report.md`; `sed -n 1,75p`, `76-113p`, `150-160p`, `175-267p` of the same file; `grep -n` for DFF, DGS10, FOMC, Active Research Alerts rows.
14. `cat docs/machine-a/spec.md` (sed ranges), `docs/machine-a/dashboard/{index,03-views-and-axes,04-current-state-and-gaps,07-rules-view}.md`, `grep -n "<h[1-3]" docs/machine-a/overview.html`. No writes.
15. `grep -n "series_id:" configs/registry_120.yaml | grep -i "DGS2\|DGS1\|T5YIE\|T10YIE\|FEDFUND\|SOFR\|ZQ\|IRX"`; `grep -n "ZQ\|FEDFUNDS\|futures" configs/registry_120.yaml`; `grep -n FOMC configs/calendar.yaml`.
16. `tail -25 docs/machine-c/evidence/V0_value_trace.md`.
17. `git check-ignore -v orchestration/machine-c-runs/runs-out/RUN-02_machine_map.md` returned rc=1 (file not ignored), so I excluded holdings, amounts and e-mail text.
18. One `write` of this report. No other file changed. No `python -m ipos`, no fetch, no scheduler, no Docker, no `.env` read.
