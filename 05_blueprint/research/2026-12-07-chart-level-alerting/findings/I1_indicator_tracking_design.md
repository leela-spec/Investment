---
okf_version: "0.2"
type: Finding
id: IPOS-FINDING-I1-INDICATOR-TRACKING
title: "I1: how the alert pipeline tracks the 22 registry indicators and the 126 market rules (D17)"
description: "Evidence and decisions for Q1-Q5 of RUN-12: indicator classification, rule_engine wiring, event families, dashboard feed and universe choice. Feeds the spec indicator-and-macro-tracking.md."
tags: [ipos, chart-alerts, indicators, macro-rules, rule-engine, dashboard, finding]
status: draft
as_of: 2026-12-09
---

# I1: indicator and macro-rule tracking design

## Bottom line

- **Q1.** Of 22 registry indicators, 10 are Yahoo-fed price or level series with daily OHLC (class a), 7 are close-only daily series (class b), 5 are weekly or monthly (class c). Without a FRED key, 13 of 22 have a fresh value today (10 Yahoo, 3 Treasury); 9 do not.
- **Q2.** `rule_engine` cannot run on data the alert service fetches itself: it needs module scores, which exist only in the weekly DuckDB. Recommendation: option (i), the weekly pipeline runs the rules and hands the result to the alert service as a file, family `MACRO_RULE`. Only 37 of 126 rules can evaluate on the 22 registry indicators, and 15 on fresh data. The other 89 must show as "not evaluable".
- **Q3.** Two new families. `INDICATOR_RULE` (per series and rule) and `MACRO_RULE` (per rule R001..R126, symbol null). Dedupe key is the existing one. A weekly rule produces at most one event per as-of week. The digest gets two short sections that list state changes only.
- **Q4.** The smallest feed is two JSON files in `data/exports/alerts/` (`macro_rules.json` by the weekly pipeline, `rule_states.json` by the alert service) that `ipos/report/html.py` renders as one section of `report.html`/`latest.html`. A Postgres view is rejected because the Windows report cannot reach the database.
- **Q5.** A separate `configs/indicator_universe.yaml`. The Yahoo calls of the daily job are one batched call for nine symbols. The weekly pipeline and the alert service do not share a fetch.

Design only. No code, service or database was changed. Spec: [indicator-and-macro-tracking.md](../../../specs/chart-alerts/indicator-and-macro-tracking.md).

## Method and evidence log

Every count below names its command. All commands ran read-only from `/mnt/c/GitDev/Investment` in WSL, 2026-12-09.

| Id | Command or source | Result used |
|---|---|---|
| M1 | read `configs/registry.yaml` (yaml load, `indicators[]`) | 22 series, 14 FRED-first, 8 market series |
| M2 | `/tmp/probe3.py` (Appendix A): random-state probe of every `RULES` entry with the 22 registry ids and the 8 module ids, reads recorded per key | 126 rules; 47 evaluate; 10 of 47 read an absent key; 37 strict; 15 or 17 on fresh data |
| M3 | `/tmp/probe_net.py` (Appendix B): Yahoo chart endpoint, 15 days, 10 symbols, about 23:45 Berlin | last bar dated 2026-12-09 for all ten |
| M4 | Treasury par-yield CSV and NY Fed EFFR API, plain HTTPS GET (Appendix B) | row 12/09/2026 present (10Y 4.92, 2Y 4.78, 3M 4.38); EFFR 3.89 on 2026-12-08 |
| M5 | FRED `fredgraph.csv` for 10 series ids, 20 s and 40 s timeouts | `TimeoutError` for all ten from WSL: unverified, not used as a basis |
| M6 | `api.stlouisfed.org` without a key | HTTP 400 |
| M7 | `grep -n` and `sed -n` on the files cited per claim | path:line |

Typical publication times in the table (column "Update") come from the registry frequency and general knowledge of the sources. They are marked `typical; not verified`. Only the M3-M5 probes verify freshness.

## Q1. Classification of the 22 indicators

**Classes.**

- (a) Yahoo daily OHLCV price series: indices, futures, FX pair, VIX, 10-year yield index. The registry already names the Yahoo leg (`registry.yaml:252` SPX, `:291` DAX, `:164` VIXCLS, `:201` WTI, `:340` US10Y_STOOQ).
- (b) Close-only daily series: Treasury yields and spreads, Fed funds, dollar index, credit spreads. They arrive as one value per day, no high or low.
- (c) Weekly or monthly series: registry frequency `W` (NFCI, WALCL, WRESBAL, ICSA) or `M` (UMCSENT). Staleness limits D 10, W 14, M 45 days (`configs/scoring_defaults.yaml:21-24`).

**Volume is never usable.** Yahoo volume probe (M3): `^GSPC` and `^NDX` non-zero; `^RUT` repeats the `^GSPC` volume; `^GDAXI` shows an index volume whose last bar is 0; `^VIX`, `EURUSD=X`, `^TNX` all 0; futures non-zero but `HG=F` odd. So every volume rule (`VOL-BREAKOUT`, `VOL-IMPULSE`, `LIQ-ADTV`) is off for all indicators.

**Freshness without a FRED key.** The 2026-12-04 snapshot flags `stale=True` for exactly DFF, DTWEXBGS, HY_OAS, ICSA, IG_OAS, NFCI, UMCSENT, WALCL, WRESBAL (snapshot.json; H1 rank 2). `ipos/etl/fred.py:24-26` raises `FRED_API_KEY not set`, and `run_fallback` (`ipos/etl/base.py:95`) replays the archive, which yields frozen synthetic values. These nine have only a FRED leg in the registry. T10Y2Y, T10Y3M and DGS10 have a FRED leg plus a Treasury leg, so they are fresh keyless (M4).

### The 22-row table

"Fresh today" = a real observation dated 2026-12-09 (or the latest publication date) reachable without a FRED key, per the probes in the Method table.

| # | series_id | Name | Class | Freq | Alert-service source leg | Update (typical; not verified) | Fresh today, no key | Evidence |
|---|---|---|---|---|---|---|---|---|
| 1 | SPX | S&P 500 | a | D | Yahoo `^GSPC` 1d | after NYSE close | yes (last bar 2026-12-09, 7258.07) | M3 |
| 2 | NDX | Nasdaq 100 | a | D | Yahoo `^NDX` 1d | after NYSE close | yes (2026-12-09) | M3 |
| 3 | RUT | Russell 2000 | a | D | Yahoo `^RUT` 1d | after NYSE close | yes (2026-12-09); volume is a copy of `^GSPC` | M3 |
| 4 | DAX | DAX | a | D | Yahoo `^GDAXI` 1d (covered by `alert_universe.yaml`) | after Xetra close | yes (2026-12-09, 25975.26) | M3 |
| 5 | GOLD | Gold future | a | D | Yahoo `GC=F` 1d | nearly 24 h, daily bar | yes (2026-12-09) | M3 |
| 6 | COPPER | Copper future | a | D | Yahoo `HG=F` 1d | nearly 24 h | yes (2026-12-09) | M3 |
| 7 | WTI | WTI crude future | a | D | Yahoo `CL=F` 1d (registry also has FRED `DCOILWTICO`, not used) | nearly 24 h | yes (2026-12-09, 82.35) | M3 |
| 8 | VIXCLS | VIX | a (kind level) | D | Yahoo `^VIX` 1d (FRED `VIXCLS` not used) | after CBOE close | yes (2026-12-09, 20.73) | M3 |
| 9 | EURUSD | EUR/USD | a (kind level) | D | Yahoo `EURUSD=X` 1d | 24 h FX, daily bar | yes (2026-12-09) | M3 |
| 10 | US10Y_STOOQ | US 10Y yield index | a (kind level) | D | Yahoo `^TNX` 1d | after US close | yes (2026-12-09, 4.937) | M3 |
| 11 | T10Y2Y | 10Y minus 2Y spread | b | D | Treasury CSV legs `BC_10YEAR` and `BC_2YEAR` | evening US time, previous business day or same day | yes (12/09/2026 row: 4.92 and 4.78) | M4 |
| 12 | T10Y3M | 10Y minus 3M spread | b | D | Treasury CSV legs `BC_10YEAR` and `BC_3MONTH` | same | yes (3M 4.38) | M4 |
| 13 | DGS10 | 10Y Treasury yield | b | D | Treasury CSV leg `BC_10YEAR` | same | yes (4.92) | M4 |
| 14 | DFF | Effective fed funds rate | b | D | FRED only in the registry; candidate NY Fed EFFR API | NY Fed publishes next business morning | **no** in the registry today; candidate leg verified (EFFR 3.89 on 2026-12-08), not wired | M4, M5 |
| 15 | DTWEXBGS | Broad dollar index | b | D | FRED only | FRED, a few days lag | no | M5, snapshot stale |
| 16 | HY_OAS | High-yield OAS | b | D | FRED only (3-year history cap, `registry.yaml:113-136`) | FRED, 1 business day lag | no | snapshot stale |
| 17 | IG_OAS | Investment-grade OAS | b | D | FRED only (same cap) | same | no | snapshot stale |
| 18 | NFCI | Chicago Fed NFCI | c | W | FRED only (`registry.yaml:97`) | weekly, Wednesday | no | snapshot stale |
| 19 | WALCL | Fed balance sheet | c | W | FRED only | weekly, Thursday | no | snapshot stale |
| 20 | WRESBAL | Reserve balances | c | W | FRED only | weekly, Thursday | no | snapshot stale |
| 21 | ICSA | Initial jobless claims | c | W | FRED only | weekly, Thursday | no | snapshot stale |
| 22 | UMCSENT | Michigan sentiment | c | M | FRED only (`registry.yaml:189`) | monthly, preliminary mid-month | no | snapshot stale |

Totals (command: count of the table rows by class, cross-checked with M1): a = 10, b = 7, c = 5. Fresh without key: 10 + 3 = 13. Not fresh: 9 (DFF, DTWEXBGS, HY_OAS, IG_OAS, NFCI, WALCL, WRESBAL, ICSA, UMCSENT). Possible keyless gain: DFF through NY Fed (one leg). The other eight need the FRED key or a new keyless source, which is a weekly-pipeline registry change outside this design.

DAX overlap: `^GDAXI` is in `configs/alert_universe.yaml` today, so DAX is evaluated as `SYMBOL_RULE` there and is excluded from the indicator fetch (Q5).

### Which rules apply to each class

The 37 per-symbol rules of `rule-catalogue-full.md` get a `needs` tag derived from the catalogue "inputs" column. 13 are built in `ipos/alerts/rules.py` (`evaluate_symbol` line 406).

| `needs` | Rules | Count |
|---|---|---|
| close | MA200, MA50-200, MA200-SLOPE, MA200-WHIPSAW, RSI-WEEKLY, SYM-OVERLAP, DD-SYMBOL, LIQ-PRICE | 8 |
| ohlc | MA-CONTRACTION, STOCH-ZONE, STOCH-CROSS, SYM-ATR-ACCEL, SYM-RETRACE, TREND-STRUCT, TREND-BREAK, TREND-ALIGN, TREND-CORRECTION, TRL-RELHILO, TRL-DON14, TRL-DON10, TRL-POLICY | 13 |
| volume | VOL-BREAKOUT, VOL-IMPULSE, LIQ-ADTV | 3 |
| market | MKT-REGIME, MKT-CX-TRENDY-RETRACE, MKT-CX-MOM-OVERLAP | 3 |
| composite | the 10 RULE-CX-* | 10 |

Per class, with the 13 built rules:

| Class | Rules that apply | Per series |
|---|---|---|
| a, kind price (SPX, NDX, RUT, GOLD, COPPER, WTI; DAX as SYMBOL_RULE) | all 13 built minus LIQ-ADTV and LIQ-PRICE (equity-only gates) | 11 |
| a, kind level (VIXCLS, EURUSD, US10Y_STOOQ) | 13 minus 2 LIQ minus DD-SYMBOL (no peak-drawdown meaning for a level) | 10 |
| b, spread (T10Y2Y, T10Y3M, HY_OAS, IG_OAS) | MA200, MA50-200, MA200-SLOPE, RSI-WEEKLY, SYM-OVERLAP; WHIPSAW dropped because the series can be zero or negative so `abs(C/MA200-1)` is meaningless | 5 |
| b, rate or index (DGS10, DFF, DTWEXBGS) | the five above plus MA200-WHIPSAW | 6 |
| c (NFCI, WALCL, WRESBAL, ICSA, UMCSENT) | no technical rule; only `IND-SCORE-BAND` on the weekly pipeline's `fact_score` (SUPPORTIVE at 65 or above, STRESSED at 35 or below, hysteresis 3; defaults proposed) | 1 band rule each |

New `rule_state` rows: 66 + 30 + 20 + 18 = 134 technical, plus 22 `IND-SCORE-BAND` (one per series; the 22 includes the 17 non-weekly series so score-band state is also kept for every daily indicator) = 156. DAX keeps its 13 existing `SYMBOL_RULE` rows. Counts follow the arithmetic of the table; spec test T-TRACK-01 verifies them once built.

Reuse: indicators run through the existing `rules.evaluate_symbol` unchanged. Class (a) uses a Yahoo `ohlc` batch; class (b) uses an `indicator_obs` table behind an `ObservationCalendar` adapter that implements the four calendar methods that `rules.py` calls (`sessions_in_range`, `date_to_session`, `session_close`, `previous_session`). `bars.source` is CHECKed to `'yfinance'` in `schema.sql`, so Treasury values need their own table.

## Q2. Can `rule_engine` run on data the alert service fetches itself?

### Facts

- `ipos/advisor/rule_engine.py`: `AdvisorState` at line 47 holds `module_scores`, `module_confidence`, `module_spread`, `indicator_scores`, `indicator_values`, `regime`, `regime_confidence`, `portfolio_weights`, `contradictions`. `_rule(...)` at 124. `RULES` asserts `len == 126` at line 557. `advise()` at 678 returns `fired_rules`, `skipped_rules`, `tilts`, `posture`.
- Eight rulebooks: EQUITY 18, RATES 18, CREDIT 16, FX 14, COMMODITIES 12, POSITIONING 14, MACRO 18, LIQUIDITY 16 (sum 126). Severities low 71, med 40, high 15. 44 `PROCESS_STEPS`, 37 of them `lambda s: True`.
- Nothing builds `AdvisorState`: `rg -n AdvisorState --glob '*.py'` finds the class (`rule_engine.py:47`), type annotations inside `rule_engine.py` and a docstring mention (`ipos/backtest/engine.py:20`), and no constructor call. The weekly run (`ipos/run.py:75` `run_weekly`) never calls the advisor (`PROJECT_STATE.md:10`, `COMPONENT_LEDGER.md:34`).
- Module scores come from `agg_module` and indicator scores from `fact_score` in DuckDB (`ipos/warehouse/migrations/001_init.sql`). They are percentile or z-score outputs over up to 1371 weeks of history (scoring windows in `configs/scoring_defaults.yaml`). The alert service has 1d bars and no weekly history.
- The `ipos-watch` image copies `ipos/etl`, `ipos/config`, `ipos/aggregate`, `ipos/indicators`, `ipos/export` but not `ipos/advisor` (`deploy/chart-alerts/ipos-watch/Dockerfile`).

### Probe: how many of the 126 rules can evaluate on the 22 registry ids

Command: `/tmp/probe3.py` (Appendix A). It builds a random `AdvisorState` (60 seeds) holding only the 22 ids plus 8 modules, wraps the dicts to record every key a rule reads, and calls each rule's `when` through `_safe_call`.

| Measure | Count | Note |
|---|---|---|
| rules | 126 | matches the assert |
| evaluate to non-None | 47 | skipped 79, matches `COMPONENT_LEDGER.md:34` |
| of 47, read a key absent from the 22-registry and run on a default | 10 | R067 R068 R070 R073 R074 R075 R092 R102 R110 R125 |
| strictly evaluable (all reads are present keys) | 37 | the honest count |
| can fire at all (some seed returns True) | 39 of the 47 | |
| can fire from module scores alone | 12 | |
| strict and untainted by frozen series, `module_stale_policy: any` | 15 | |
| same, policy `all` | 17 | |

Strict by rulebook: RATES 8, CREDIT 7, EQUITY 6, FX 6, COMMODITIES 4, MACRO 3, LIQUIDITY 3 (sum 37). Strict on fresh data (policy any): EQUITY 6, COMMODITIES 4, RATES 4, FX 1 (sum 15). POSITIONING (14 rules) and MACRO beyond 3 have no strictly evaluable rule on the 22 ids.

Modules with any frozen member: Credit, FX, Fundamentals, Liquidity, RatesLiquidity. All-frozen modules: Credit, Fundamentals, Liquidity. Fully fresh: GrowthRisk, EquityRisk, Commodities.

Why the 10 masked rules matter: a naive probe reports 47, and 10 of those evaluate on a default value (for example `d.get(key, 50)`) and would alert on data that does not exist. The design classifies reads of absent keys as `SKIPPED`, not `CLEAR`.

70 distinct indicator ids referenced by the rules are not in the 22-registry. `configs/registry_120.yaml` holds 120 series and covers all but 3 (DE10Y, HYG, LQD) of the 77 literal ids the rules name (Appendix A, command `rg`/yaml cross-check). Promoting the registry is the real route to more than 37 rules. It is a registry decision, not part of this design.

### Options

| Option | Description | Verdict |
|---|---|---|
| (i) | Run the rules in the weekly pipeline; hand the fired rules to the alert service; family `MACRO_RULE` | **Recommended**, in file hand-off form |
| (ii) | Compute module scores inside the alert service | Rejected |
| (iii) | Container reads the weekly DuckDB file directly | Rejected |
| (iv) | Weekly pipeline writes straight to Postgres through a published port | Rejected |

**Recommendation: (i) as a file hand-off.**

1. A new stage `ADVISE` runs in `run_weekly` between `aggregate` and `export`. It builds `AdvisorState` from `agg_module`, `agg_regime`, `fact_score` and `fact_observation`, calls a new public `evaluate_rules(state)` extracted from `advise()` (no change to rule logic), and writes `macro_rules.json`.
2. A read-recording wrapper classifies each rule `FIRED`, `CLEAR`, `SKIPPED` (reads an absent key) or `STALE_INPUT` (reads a frozen series, or a module with a frozen member). `SKIPPED` and `STALE_INPUT` never change state and never emit an event. A weekly coverage record (`rules_total`, `evaluable`, `fresh_evaluable`, `stale_series_count`) keeps a low-coverage week from looking calm.
3. The alert service ingests the file once per new `as_of`, diffs it against `macro_rule_state` and emits `MACRO_RULE` events. There is one owner of change detection (the alert service), and one owner of scoring (the weekly pipeline).

Why (i): no scoring logic is duplicated; "code computes, LLM narrates" holds because no LLM touches a number; the only new code in the weekly pipeline is a stage plus a pure function extraction. Why a file and not a Postgres write: Postgres has no host port (`C3_shared_infrastructure.md:194`), and the weekly pipeline runs on Windows outside Docker.

**Why not (ii).** The alert service would need 1371 weeks of every indicator, the FRED key and the archive, and a second scoring implementation. Two sources of truth would drift. It also cannot compute 9 of 22 series without the key.

**Why not (iii).** Locking between a Windows writer and a Linux reader on a `/mnt/c` DuckDB file, a Windows path in the container, and a `duckdb` coupling in a service that today needs only Postgres.

**Why not (iv).** Needs a published Postgres port, which the infrastructure design forbids (`C3_shared_infrastructure.md:194`).

### Risks of (i)

| Risk | Mitigation |
|---|---|
| The weekly pipeline runs once per week (Saturday 06:00, `PROJECT_STATE.md:41`); a missed run leaves stale rule states | `as_of` in the file; `rule_states.json` shows the age; coverage event flags a stale file (F-ADVISE in spec) |
| Frozen synthetic data feeds scores and could fire rules | `STALE_INPUT` gate; policy `module_stale_policy any` default, owner to confirm |
| 37 of 126 rules evaluable; owner may read "126 tracked" as "126 watched" | Coverage line in digest and dashboard states "37 of 126 evaluable, 15 on fresh data" |
| New file exchange directory crosses Windows and WSL | Bind `data/exports/alerts` at `/exchange`; one more `/mnt/c` bind exception to `operations.md:191`; fallback `docker cp` |
| Rule text can carry words the event text rules forbid | R052 and R126 contain "buy"; label overrides replace them (side findings) |
| `evaluate_rules` extraction touches `advise()` | Pure refactor; a test compares `advise()` output before and after |

## Q3. Event families, dedupe, cadence, digest

### Families

| Family | symbol | subject_id | states | session_date |
|---|---|---|---|---|
| `INDICATOR_RULE` | `state_key`: the Yahoo symbol, else `ind:<series_id>` | rule id (e.g. `RULE-MA200`, `IND-SCORE-BAND`) | the RULES states of that rule; score band `SUPPORTIVE`, `NEUTRAL`, `STRESSED` | last bar or observation date of the series |
| `MACRO_RULE` | null | `R001`..`R126`, or `COVERAGE` | `CLEAR`, `FIRED` | `as_of` of `macro_rules.json` |

Evidence for the required schema change: `ipos/alerts/events.py` `FAMILIES` is `CHART_LINE`, `SYMBOL_RULE`, `SYSTEM`, and `validate` requires symbol null exactly for `SYSTEM`. `schema.sql` has `events.family` CHECK. Both widen: `symbol IS NULL` for `SYSTEM` and `MACRO_RULE`.

### Dedupe and cadence

- Dedupe key stays `sha256([family, symbol, subject_id, state_to, session_date])` (`events.py` `make_event_id`). No new key is needed.
- A weekly file with a new `as_of` is the only trigger for `MACRO_RULE`. The ingest accepts a file only when `as_of` is strictly newer than the stored one. First ingest is a silent seed (no events for the initial state). A same-`as_of` re-ingest with a different sha updates silently and writes one `SYSTEM` event.
- A weekly rule therefore has at most one event per week. A `FIRED` to `CLEAR` to `FIRED` flip inside the same week cannot happen, because the file holds one state per rule per `as_of`.
- `CLEARED` events are sent only for severity high (15 rules). Low and medium rules emit on `FIRED` only; clear changes the stored state silently. This cuts noise by design.
- Indicator technical rules keep the RULES flip-flop guards unchanged: state hysteresis and the existing `MA200-WHIPSAW` rule. The daily job runs once a day (07:05 Berlin, including weekends), so a symbol produces at most one new bar per run.
- Weekly or monthly series produce `IND-SCORE-BAND` events only when the weekly file brings a new `as_of`, with hysteresis 3 points.

Why a new daily job: `ops.py` `decide_slot` (line 92) gates runs by exchange sessions, so it does not run on Saturday morning when the weekly file arrives, and an hourly slot would hit Yahoo 24 times a day for series that change once.

### Digest

Evidence: `ipos/alerts/digest.py` `SECTIONS` at line 33, `group` at line 87, `MAX_CHARS` 3900; sanitize replaces `_ * ` [ ` (R-DIGEST-11); event text must not contain buy, sell, reduce, add, stop, enter, exit or size (R-RULES-11, R-CAT-08).

Proposal (spec section 3.4 and 5):

| Section | Content | Cap |
|---|---|---|
| INDICATORS | one heading per `series_id`, one line per state change | 12 lines |
| MACRO RULES | one heading per rulebook, one line per `FIRED` change and per high-severity `CLEARED`; first line of the section is the coverage line `Week 2026-12-04: 37 of 126 rules evaluable, 15 on fresh data, 9 series stale` | 30 lines |

- Surplus beyond the cap: `+N more changes (see dashboard)`. Surplus events are still marked as sent, so they do not return next hour.
- The sections appear only in the digest that follows a daily-job run that produced events; quiet days add no line.
- No tilt, posture or portfolio weight is printed. Those fields exist in `advise()` output but are not part of the event.
- Label overrides for R052 and R126 (names contain "buy"), and sanitize for the COT_* rule names that contain markdown control characters.

## Q4. Dashboard feed (D15)

### What exists

- `pyproject.toml` has no Streamlit or other dashboard dependency (`rg -n -i streamlit pyproject.toml` returns nothing).
- `ipos/report/explorer.html` is static with hard-coded numbers. Its generator `scripts/build_explorer.py:3` writes to `C:\GitDev\MasterOfArts\IPOS\ipos\report\explorer.html`, a path outside this repo. It is not a data-driven dashboard and not a target.
- The data-driven report is `report.html` / `latest.html` from `ipos/report/html.py` `write_html` (line 1075), using `snapshot.json` plus DuckDB. Outputs: `data/exports/snapshots/<date>/` and `data/exports/latest.html`.

Decision: treat `report.html` / `latest.html` as "the existing IPOS dashboard" until the owner names another (open owner question).

### Smallest feed

Two JSON files in `data/exports/alerts/`:

| File | Writer | When | Content |
|---|---|---|---|
| `macro_rules.json` | ADVISE (weekly pipeline) | each weekly run, after aggregate, before export | `as_of`, coverage, one entry per rule with `FIRED`/`CLEAR`/`SKIPPED`/`STALE_INPUT`, rulebook, severity, name, the inputs it read |
| `rule_states.json` | TRACK (alert service, `export_states`) | end of each daily job and the 18:00 heartbeat | latest `macro_rule_state`, one block per registry indicator (kind, freshness, last observation date, score band, rule states with `state_since`), per universe symbol rule states |

`write_html` reads both files (read-only, max age 2 days) and renders one new section: "Market rules and indicators". If a file is missing or older than the limit, it shows the age, never an empty calm state.

What the owner sees:

1. Coverage line: "37 of 126 rules evaluable, 15 on fresh data, 9 series stale".
2. Fired rules grouped by rulebook with severity and `state_since`.
3. A table of the 22 indicators: last observation date, fresh or stale flag, score band, count of active technical states.
4. The not-evaluable list (89 rules) collapsed, with the reason (`SKIPPED` key absent or `STALE_INPUT`).

No order, position size, cash or holding-name field appears in either file (`symbols[]` carries no `in_holdings` field).

### Rejected feed options

| Option | Reason |
|---|---|
| Postgres view read by the report | The Windows report cannot reach Postgres (no host port, `C3_shared_infrastructure.md:194`); would force a published port |
| Report reads DuckDB for rule state | Alert state lives in Postgres, not DuckDB; two stores for one state |
| One file written by the alert service only | The 126-rule detail only exists on the Windows side; an extra container-to-host copy for data that the weekly run already has |
| Update `explorer.html` | Static, hard-coded, wrong output path |

Transport note: container write access to the `/exchange` bind is VERIFY in build wave 5; fallback `docker cp`. A Kubuntu server later needs a sync path (spec open item). `operations.md:191` says no `/mnt/c` bind; `compose.yaml:39-42` already binds `alert_universe.yaml` from `/mnt/c`, so the exception already exists and must be recorded as a ruling.

## Q5. Universe and shared fetches

### Decision: a separate `configs/indicator_universe.yaml`

Evidence:

- The `alert_universe.yaml` loader is strict: `ipos/alerts/config.py:50-52` rejects unknown keys per entry, and `:57-58` limits calendars to `XNYS`, `XNAS`, `XETR`. Observation series have no ticker and no calendar, so they cannot be entries.
- `UniverseEntry` has four fields (`models.py`); adding `kind`, `data` and `series_id` would loosen a loader that protects the owner-curated list.
- The registry stays the single source of truth for locators (Yahoo symbol, Treasury legs). `indicator_universe.yaml` holds only what the registry lacks: `kind`, `data`, `calendar`, `exclude_rules` (spec section 2.1). A series missing from the registry fails the load (F-TRACK-01).
- The alert universe feeds `LINES` scope (TickView drawings). Adding macro indices would pull non-owner symbols into drawing scope.
- `alert_universe.yaml` is mounted read-only as a single bind (`compose.yaml:39-42`); a second file needs one more bind, which the build wave adds.

Overlap rule: when the registry's Yahoo symbol is already in `alert_universe.yaml` (today `^GDAXI`), the indicator is `covered`. It is evaluated only as `SYMBOL_RULE` there, appears in `rule_states.json` under both views, and is excluded from the indicator fetch. If the owner later adds `^GSPC` to the universe, `state_key` is the same symbol, so the state continues without a reset.

### Fetch sharing

| Fetch | Who | How often | Shared? |
|---|---|---|---|
| Yahoo, alert universe symbols | `price.py` `run_price` | 1d and 1h loops (`price.py:234`), one batched call (`download_batch`, R-PRICE-03) | existing, unchanged |
| Yahoo, nine indicator symbols (DAX covered, so nine of ten) | TRACK daily job | one batched 1d call per day, no 1h | does not overlap the universe symbols because covered ones are excluded |
| Treasury CSV, 3 series | TRACK | up to 3 requests per series per day (no connector change) | no |
| Yahoo, weekly pipeline (`ipos/etl/yahoo.py`) | weekly pipeline | 10 symbols per week | not shared with the alert service: different process and host |

Rule: a symbol in both lists is fetched once, by `run_price`. Ten Yahoo calls per week from the weekly pipeline are negligible. A shared cache across Windows and WSL would add coupling for no measurable gain. The weekly pipeline stores OHLC only for `REGIME_BENCHMARK = 'SPX'` (`ipos/run.py:42`), and `yahoo.pull_ohlc` returns OHLC without volume, so it could not feed the alert rules either.

Unverified: `yfinance.download` for the nine symbols was not run (the Yahoo chart endpoint was probed instead, M3). Build wave 1 step 1 settles it.

## Rejected options (all questions)

| Option | Question | Reason |
|---|---|---|
| Compute module scores in the alert service | Q2 | Duplicates weekly scoring; needs 1371 weeks, FRED key and archive; two sources of truth |
| Container reads weekly DuckDB | Q2 | File locking over `/mnt/c`, Windows path, a `duckdb` coupling |
| Weekly pipeline writes to Postgres | Q2 | Postgres has no host port (`C3_shared_infrastructure.md:194`) |
| Count the 47 non-None rules as evaluable | Q2 | 10 of them run on a default for an absent key; 37 is strict |
| Run all 126 rules and show unevaluable ones as calm | Q2 | Hides 89 rules with no input; coverage line instead |
| Alert on frozen synthetic series | Q1 | Nine series replay an archive; a fired rule would be a fake signal |
| Use the FRED CSV route as keyless leg | Q1 | Timed out from WSL for all ten ids (M5); unverified |
| Add volume rules for indicators | Q1 | Volume is 0 or a copy for `^VIX`, `EURUSD=X`, `^TNX`, `^RUT`, `^GDAXI` |
| Technical rules on weekly or monthly series | Q1 | 5 series; the weekly pipeline's score band is the right signal and a 200-day MA has no meaning |
| Store Treasury values in `bars` | Q1 | `bars.source` CHECK is `'yfinance'`; separate `indicator_obs` table |
| Extend `alert_universe.yaml` for indicators | Q5 | Loader rejects unknown keys and calendars (`config.py:50-58`); pollutes owner list and LINES scope |
| Hourly indicator fetch | Q3, Q5 | Daily and weekly data; 24 calls per day for one new value; `decide_slot` would also skip weekends |
| Emit every `CLEAR` change of the 126 rules | Q3 | Noise; high severity only (15 rules) |
| Print tilts or posture in the digest | Q3 | Reads like an instruction; no order or size fields allowed |
| Postgres view for the dashboard | Q4 | Windows report has no DB access |
| Feed through `explorer.html` | Q4 | Static, wrong output path |

## Side findings

1. R052 `Credit calm amid equity volatility (buyable dip)` and R126 `... (dip-buy regime)` contain "buy"; event text may not (R-RULES-11, R-CAT-08). Digest label overrides handle this.
2. Several COT_* rule names hold markdown control characters; digest sanitize (R-DIGEST-11) covers them.
3. 10 rules evaluate on a default for a missing key (R067 R068 R070 R073 R074 R075 R092 R102 R110 R125). The advisor, once wired, would otherwise score them.
4. The registry has no `transform` field (the brief asked for one). Scoring uses `scoring_method` (percentile, zscore, band) instead. Command: `rg -n "transform" configs/registry.yaml` finds no field definition.
5. The weekly pipeline stores OHLC only for SPX and without volume (`run.py:42`; `yahoo.pull_ohlc`).
6. FRED keyless CSV timed out from WSL for 10 of 10 series; the `api.stlouisfed.org` endpoint answers HTTP 400 without a key. The owner key remains the fix for 8 series.
7. NY Fed EFFR works keyless and is a candidate second leg for DFF (a registry change).
8. `registry_120.yaml` has 120 series and covers all but DE10Y, HYG and LQD of the 77 literal ids in the rules.
9. `operations.md:191` says "no /mnt/c bind", already violated by `compose.yaml:39-42`.
10. `scripts/build_explorer.py:3` writes outside the repo.
11. `AdvisorState` is built nowhere; the backtest engine only mentions it in a docstring.

## Open owner questions

1. Provide a FRED key? It frees 8 of the 9 stale series and lifts evaluable-on-fresh rules above 15.
2. Add keyless second legs (DFF through NY Fed first)?
3. Plain-words guide for the 126 rules, and an on/off switch for the macro digest section (earlier to-dos in `ASSUMPTIONS.md`).
4. Which dashboard is meant by D15: `report.html`/`latest.html` (assumed) or a new one?
5. Daily job time: 07:05 Berlin proposed.
6. Score-band edges 65 / 35 and hysteresis 3 (defaults proposed).
7. `module_stale_policy`: `any` (default, 15 rules) or `all` (17 rules).
8. Calendar for futures and FX: `XNYS` proposed.
9. Promote `registry_120.yaml`? It is the only route to more than 37 evaluable rules.

## Appendix A: rule evaluability probe (condensed from `/tmp/probe3.py`)

Run from the repo root with a system python3 that has `pyyaml` (no repo `.venv`, no install). It imports `rule_engine.py` by path, so it needs no package install.

```python
import sys, random, yaml, importlib.util
spec = importlib.util.spec_from_file_location('re_', 'ipos/advisor/rule_engine.py')
m = importlib.util.module_from_spec(spec); sys.modules['re_'] = m; spec.loader.exec_module(m)
reg = yaml.safe_load(open('configs/registry.yaml'))['indicators']
ids = [i['series_id'] for i in reg]; mods = sorted({i['module_id'] for i in reg})
frozen = {'DFF','DTWEXBGS','HY_OAS','ICSA','IG_OAS','NFCI','UMCSENT','WALCL','WRESBAL'}   # snapshot 2026-12-04
modstale_any = {i['module_id'] for i in reg if i['series_id'] in frozen}
modstale_all = {mm for mm in mods if all(i['series_id'] in frozen for i in reg if i['module_id'] == mm)}

class Rec(dict):                       # records every key a rule reads
    def __init__(s, d, log, tag): super().__init__(d); s.log = log; s.tag = tag
    def get(s, k, default=None): s.log.add((s.tag, k)); return super().get(k, default)
    def __getitem__(s, k): s.log.add((s.tag, k)); return super().__getitem__(k)

def mk(seed, log):
    r = random.Random(seed)
    return m.AdvisorState(as_of='x',
        module_scores=Rec({x: r.uniform(0,100) for x in mods}, log, 'mod'),
        module_confidence={x: 70 for x in mods},
        module_spread=Rec({x: r.uniform(0,80) for x in mods}, log, 'mod'),
        indicator_scores=Rec({x: r.uniform(0,100) for x in ids}, log, 'ind'),
        indicator_values=Rec({x: r.uniform(-1,2) for x in ids}, log, 'ind'),
        regime='TRENDY', regime_confidence=70)

reads, ok = {}, set()
for rule in m.RULES:
    acc, ev = set(), False
    for seed in range(60):
        log = set(); res = m._safe_call(rule.when, mk(seed, log))
        acc |= log; ev |= res is not None
    reads[rule.rule_id] = acc
    if ev: ok.add(rule.rule_id)
present = set(ids) | set(mods)
strict = [r for r in ok if all(k in present for _, k in reads[r])]
def tainted(acc, pol):
    bad = modstale_any if pol == 'any' else modstale_all
    return any((t == 'ind' and k in frozen) or (t == 'mod' and k in bad) for t, k in acc)
print(len(m.RULES), len(ok), len(strict), len(ok) - len(strict))          # 126 47 37 10
print({p: len([r for r in strict if not tainted(reads[r], p)]) for p in ('any','all')})  # 15 / 17
```

Output recorded 2026-12-09: modules with any frozen member Credit, FX, Fundamentals, Liquidity, RatesLiquidity; all frozen Credit, Fundamentals, Liquidity; `126 47 37 10`; untainted 15 (any) and 17 (all).

Registry 120 cross-check (same method): collect literal indicator ids used by `rule.when` reads over the probe, compare with `yaml.safe_load(open('configs/registry_120.yaml'))` series ids. Result: 77 literal ids, all but `DE10Y`, `HYG`, `LQD` present.

## Appendix B: freshness probes (condensed from `/tmp/probe_net.py`)

Yahoo (stdlib only, read-only HTTPS GET):

```python
import urllib.request, json, datetime as dt, time
H = {"User-Agent": "Mozilla/5.0 (IPOS design probe)"}
syms = {"SPX":"^GSPC","NDX":"^NDX","RUT":"^RUT","DAX":"^GDAXI","VIXCLS":"^VIX",
        "GOLD":"GC=F","COPPER":"HG=F","WTI":"CL=F","EURUSD":"EURUSD=X","US10Y":"^TNX"}
now = int(time.time())
for sid, s in syms.items():
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?interval=1d&period1={now-15*86400}&period2={now}"
    j = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=20).read())
    r = j['chart']['result'][0]; q = r['indicators']['quote'][0]
    print(sid, s, dt.datetime.utcfromtimestamp(r['timestamp'][-1]).date(), q['close'][-1], q['volume'][-5:])
    time.sleep(0.5)
```

Result 2026-12-09 about 23:45 Berlin: last bar 2026-12-09 for all ten; closes `^GSPC` 7258.07, `^GDAXI` 25975.26, `^VIX` 20.73, `CL=F` 82.35, `^TNX` 4.937; volume as listed in Q1.

Treasury and NY Fed: GET of the Treasury daily par yield curve CSV for 2026 returned a row dated 12/09/2026 (10Y 4.92, 2Y 4.78, 3M 4.38). GET of `https://markets.newyorkfed.org/api/rates/unsecured/effr/last/1.json` returned 2026-12-08, 3.89. FRED `fredgraph.csv?id=<series>` timed out at 20 s and 40 s; `https://api.stlouisfed.org/fred/series/observations` without a key returned HTTP 400. No secret was read or printed in any probe.
