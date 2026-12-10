---
type: Specification
id: IPOS-SPEC-ALERT-TRACK-001
title: "TRACK and ADVISE: registry indicator tracking and the 126 market rules"
description: "Tracks every indicator of configs/registry.yaml with the playbook rules that fit each series, runs the 126 market rules once per week inside the weekly pipeline, turns state changes into INDICATOR_RULE and MACRO_RULE events for the Telegram digest, and writes one JSON snapshot for the IPOS report dashboard."
tags: [ipos, spec, chart-alerts, indicators, macro-rules, dashboard]
status: draft
version: "0.1.0"
as_of: 2026-12-09
upstream: [IPOS-SPEC-ALERT-RULES-001, IPOS-SPEC-ALERT-PRICE-001, IPOS-SPEC-ALERT-OPS-001, IPOS-SPEC-ALERT-RULECAT-001]
downstream: [IPOS-SPEC-ALERT-EVENTS-001, IPOS-SPEC-ALERT-DIGEST-001]
---

# TRACK and ADVISE: registry indicator tracking and the 126 market rules

**Bottom line:** Owner decision D17 (`ASSUMPTIONS.md:35`) widens the alert pipeline from the watch universe to the 22 registry indicators and to the 126 market rules of `ipos/advisor/rule_engine.py`. Two modules carry it. `ADVISE` is a new stage of the weekly pipeline: it builds `AdvisorState` from the pipeline's own DuckDB scores, evaluates the 126 rules once per week and writes `macro_rules.json`. `TRACK` runs once per day inside `ipos-watch`: it fetches the indicator series, runs the existing RULES evaluator on them, ingests `macro_rules.json`, emits `INDICATOR_RULE` and `MACRO_RULE` events and writes `rule_states.json` for the report. No scoring logic is duplicated, no LLM computes a number, and nothing here is an order, a size or a cash field. Today 13 of the 22 indicators have fresh data without a FRED key (10 Yahoo, 3 Treasury); 9 stay frozen until the key exists and are gated, not alerted. Of the 126 rules, 37 can evaluate on the 22 registry indicators and 15 of those on fresh data; the other 89 must show as "not evaluable", never as calm.

Evidence and the Q1-Q5 reasoning: [I1_indicator_tracking_design.md](../../research/2026-12-07-chart-level-alerting/findings/I1_indicator_tracking_design.md).

## 1. Requirements [P0]

Terms: a *series* is one registry `series_id`. A *covered* series is a Yahoo-fed series whose Yahoo symbol is already in `configs/alert_universe.yaml`. A *stale* series is one the weekly pipeline flags `stale` in `fact_score`.

### Scope and universe

- **R-TRACK-01** [P0] When TRACK starts a run, it MUST load every active entry of `configs/registry.yaml` and MUST require one row per `series_id` in `configs/indicator_universe.yaml`. A registry series without a row, or a row without a registry series, MUST abort the TRACK step with F-TRACK-01. No indicator is dropped silently.
- **R-TRACK-02** [P0] TRACK MUST read name, frequency, Yahoo symbol and observation sources from the registry and MUST NOT copy them into `indicator_universe.yaml` (one source of truth).
- **R-TRACK-03** [P0] If a series is covered, then TRACK MUST NOT fetch or evaluate it again. The symbol keeps its `SYMBOL_RULE` evaluation, and TRACK only adds the `IND-SCORE-BAND` state under the same symbol key.
- **R-TRACK-04** [P0] TRACK MUST apply a catalogue rule to a series if and only if the rule's `needs` tag (section 3.7) is a subset of the series' `data` field and the rule is not listed in the series' `exclude_rules` or in the exclusions of its `kind` (section 3.7).

### Data

- **R-TRACK-05** [P0] When the daily job runs, TRACK MUST fetch the `1d` bars of all non-covered Yahoo indicator symbols in one batched `yfinance` call through `ipos.alerts.price` (R-PRICE-03) and MUST NOT fetch `1h` for them.
- **R-TRACK-06** [P0] TRACK MUST NOT add indicator entries to `ctx.entries`. LINES, LINEEVAL and the hourly RULES step keep reading the owner's universe only.
- **R-TRACK-07** [P0] For a series without a Yahoo symbol, TRACK MUST try the registry source chain in order and MUST use only the connectors `ustreasury` and `fred` of `ipos.etl`. TRACK MUST skip `stooq`, `dbnomics` and `manual_csv`, MUST NOT call `run_fallback`, and MUST NOT write `data/archive`.
- **R-TRACK-08** [P0] TRACK MUST store each observation once per `(series_id, obs_date)` in `indicator_obs` with its source. A later value for the same date MUST replace the earlier one (revisions).
- **R-TRACK-09** [P0] If no connector of a series can deliver (for example `FRED_API_KEY` is unset and the chain has no keyless leg), then TRACK MUST evaluate no rule for it, MUST keep its `rule_state`, MUST NOT use synthetic, fixture or archive-replayed values, and MUST report F-TRACK-02.

### Evaluation

- **R-TRACK-10** [P0] TRACK MUST evaluate indicator rules with `ipos.alerts.rules.evaluate_symbol` and the existing `classify`, `rule_text` and `emits`. It MUST NOT reimplement a rule. For observation series it MUST supply an `ObservationCalendar` built from the stored observation dates (section 5).
- **R-TRACK-11** [P0] RULES requirements R-RULES-04 to R-RULES-10 (warm-up, seed, one event per change, completed weeks, idempotence) MUST hold unchanged for indicator series.
- **R-TRACK-12** [P0] TRACK MUST evaluate technical rules only for series with frequency `D`. For series with frequency `W` or `M` it MUST evaluate only `IND-SCORE-BAND` (section 3.3).
- **R-TRACK-13** [P0] When a series gets a new observation date, TRACK MUST evaluate the pending dates in ascending order. A `W` or `M` series therefore changes state at most once per observation.

### Macro rules (ADVISE, weekly pipeline)

- **R-ADVISE-01** [P0] After the `aggregate` stage and before the `export` stage of `run_weekly`, the weekly pipeline MUST call ADVISE once. ADVISE MUST NOT run for a synthetic (`--seed-offline`) run and MUST NOT fail the weekly run (F-ADVISE-01).
- **R-ADVISE-02** [P0] ADVISE MUST build `AdvisorState` only from DuckDB tables of the weekly pipeline: `agg_module`, `agg_regime`, `fact_score`, `fact_weekly`, `dim_series`. It MUST NOT fetch data, MUST set `portfolio_weights = None` and MUST NOT read holdings or positions.
- **R-ADVISE-03** [P0] ADVISE MUST obtain per-rule results from one public function `evaluate_rules(state)` in `ipos/advisor/rule_engine.py`, and `advise()` MUST call the same function. Rule predicates MUST NOT be copied.
- **R-ADVISE-04** [P0] ADVISE MUST record which inputs each rule reads (indicator scores, values, module scores, module spreads) and MUST classify the rule as exactly one of `FIRED`, `CLEAR`, `SKIPPED`, `STALE_INPUT`:
  - `SKIPPED` if the predicate returns `None`, or reads a key absent from the state (default-masked read);
  - `STALE_INPUT` if it reads a stale series, or a module with at least one stale member (policy `module_stale_policy: any`);
  - otherwise `FIRED` or `CLEAR` from the predicate.
- **R-ADVISE-05** [P0] ADVISE MUST export rule results only. It MUST NOT export tilts, posture, confidence, process steps or contradiction triggers.
- **R-ADVISE-06** [P0] ADVISE MUST write `macro_rules.json` (section 3.1) atomically (temporary file, then rename) after validating it against the schema, and MUST write no file when validation fails (F-ADVISE-02).

### Events

- **R-TRACK-14** [P0] TRACK MUST read `macro_rules.json` once per daily job. It MUST ingest the file only if it validates, `synthetic_data` is false and `as_of` is strictly newer than the stored `macro_rule_state.as_of`.
- **R-TRACK-15** [P0] When a rule has no stored state, TRACK MUST store the first `FIRED` or `CLEAR` result silently (seed). When the stored state is `FIRED` or `CLEAR` and the new result is the other one, TRACK MUST emit exactly one `MACRO_RULE` event and update `macro_rule_state` in one transaction (R-EVENTS-05).
- **R-TRACK-16** [P0] TRACK MUST emit a `FIRED` to `CLEAR` event only for severities listed in `macro_emit_cleared_for` (default `high`) and MUST emit `CLEAR` to `FIRED` for all severities.
- **R-TRACK-17** [P0] A result `SKIPPED` or `STALE_INPUT` MUST NOT change `macro_rule_state.state`, MUST NOT emit an event, and MUST be counted in the coverage event (R-TRACK-18).
- **R-TRACK-18** [P0] On every ingest TRACK MUST emit one `MACRO_RULE` coverage event (`subject_id` `COVERAGE`) with rules total, evaluable, evaluable on fresh data and stale series count, so a week with few evaluable rules cannot look calm.
- **R-TRACK-19** [P0] If the file has the same `as_of` as the stored one but a different `content_sha`, then TRACK MUST update `macro_rule_state` silently and emit one `SYSTEM` event naming the number of changed states. A weekly rule MUST NOT emit two events in one week.
- **R-TRACK-20** [P0] TRACK MUST derive `IND-SCORE-BAND` states from the `indicators[]` rows of the same file, with the same seed and change rules, and MUST NOT emit for a row with `stale = true` (state kept, shown stale).
- **R-TRACK-21** [P0] Event `text` MUST come from the templates of section 3.4 and the label override table (section 8). It MUST NOT contain buy, sell, reduce, add, stop, enter, exit or size, and MUST NOT print a tilt, posture or weight.

### Digest, dashboard, privacy

- **R-TRACK-22** [P1] DIGEST MUST render two additional sections after `SYMBOL RULES`: `INDICATORS` (family `INDICATOR_RULE`, one heading per `series_id`) and `MACRO RULES` (family `MACRO_RULE`, one heading per rulebook). A section with no event MUST be omitted. Each section MUST cap its lines at `max_lines` and replace the surplus by one line `+N more changes (see dashboard)`; the surplus events are still marked sent.
- **R-TRACK-23** [P1] At the end of every daily job TRACK MUST write `rule_states.json` (section 3.5) atomically. It holds states and freshness only, no event text and no delivery status.
- **R-TRACK-24** [P1] The report generator MUST read `macro_rules.json` and `rule_states.json` read-only when present, MUST show their age, and MUST show an explicit "no file" or "stale" banner instead of an empty section.
- **R-TRACK-25** [P0] No object of this spec (table, event, file, digest line) MUST carry an order, position size, cash, holding or broker field, and no `in_holdings` value. `rule_states.json` and `macro_rules.json` MUST be scanned for such keys before write (INV-01, R-EVENTS-09).
- **R-TRACK-26** [P2] OPS MUST run the job `daily` every day at 07:05 Europe/Berlin, including weekends, as a new `job` value next to `hourly`, `heartbeat` and `startup`.

## 2. Input contract [P0]

### 2.1 `IndicatorEntry` (owner TRACK)

File `configs/indicator_universe.yaml`, top-level `indicators:` list, one row per registry series. Strict keys: unknown keys abort the load (F-TRACK-01), as `configs/alert_universe.yaml` does (`ipos/alerts/config.py:50-52`).

| Field | Type | Values | Meaning | Example |
|---|---|---|---|---|
| `series_id` | text | registry `series_id` | key into `configs/registry.yaml` | `T10Y2Y` |
| `kind` | text | `price`, `level`, `rate`, `spread`, `index` | decides rule exclusions (section 3.7) | `spread` |
| `data` | text | `ohlc`, `close` | bars available to the alert service: `ohlc` for Yahoo-fed, `close` for observation series (`volume` is never assumed, section 3.7) | `close` |
| `calendar` | text or null | `XNYS`, `XETR`, null | session calendar of a Yahoo-fed series; null for observation series | `XNYS` |
| `exclude_rules` | list of text | catalogue `rule_id` | per-series exclusion, may be empty | `[]` |

Derived at load from the registry (never written in the YAML): `name`, `frequency` (`D`, `W`, `M`), `yahoo_symbol` (locator of the first `type: yahoo` source, or null), `obs_sources` (ordered `ustreasury` and `fred` legs), `state_key`, `covered`, `family`.

| Derived field | Rule | Example |
|---|---|---|
| `state_key` | the Yahoo symbol when present, else `ind:<series_id>` (the prefix cannot collide with a Yahoo ticker) | `^GSPC`, `ind:T10Y2Y` |
| `covered` | `yahoo_symbol` is in `alert_universe.yaml` | `DAX` to `^GDAXI`: true |
| `family` | `SYMBOL_RULE` if covered, else `INDICATOR_RULE` | `INDICATOR_RULE` |

Rows (22; today's registry, `configs/registry.yaml`):

| series_id | kind | data | calendar | Yahoo symbol (registry leg) | Observation legs |
|---|---|---|---|---|---|
| `SPX` | price | ohlc | XNYS | `^GSPC` (`registry.yaml:252`) | none |
| `NDX` | price | ohlc | XNYS | `^NDX` | none |
| `RUT` | price | ohlc | XNYS | `^RUT` | none |
| `DAX` | price | ohlc | XETR | `^GDAXI` (`registry.yaml:291`), covered | none |
| `GOLD` | price | ohlc | XNYS | `GC=F` | none |
| `COPPER` | price | ohlc | XNYS | `HG=F` | none |
| `WTI` | price | ohlc | XNYS | `CL=F` (`registry.yaml:201`) | `fred` `DCOILWTICO` (not used: Yahoo leg wins, R-TRACK-05) |
| `VIXCLS` | level | ohlc | XNYS | `^VIX` (`registry.yaml:164`) | `fred` `VIXCLS` (not used) |
| `EURUSD` | level | ohlc | XNYS | `EURUSD=X` | none |
| `US10Y_STOOQ` | level | ohlc | XNYS | `^TNX` (`registry.yaml:340`) | none |
| `T10Y2Y` | spread | close | null | none | `ustreasury` `BC_10YEAR-BC_2YEAR`, `fred` |
| `T10Y3M` | spread | close | null | none | `ustreasury` `BC_10YEAR-BC_3MONTH`, `fred` |
| `DGS10` | rate | close | null | none | `ustreasury` `BC_10YEAR`, `fred` |
| `DFF` | rate | close | null | none | `fred` only |
| `DTWEXBGS` | index | close | null | none | `fred` only |
| `HY_OAS` | spread | close | null | none | `fred` only (3-year history cap, `registry.yaml:113-136`) |
| `IG_OAS` | spread | close | null | none | `fred` only (same cap) |
| `NFCI` | index | close | null | none | `fred` only; frequency `W` |
| `WALCL` | level | close | null | none | `fred` only; frequency `W` |
| `WRESBAL` | level | close | null | none | `fred` only; frequency `W` |
| `ICSA` | level | close | null | none | `fred` only; frequency `W` |
| `UMCSENT` | index | close | null | none | `fred` only; frequency `M` |

Order of preference for a series with both legs (`WTI`, `VIXCLS`): the Yahoo leg, because it works without a key and carries OHLC. The report labels the leg (section 3.5, `source`).

### 2.2 Weekly pipeline tables (owner: weekly pipeline)

Fields and types: `ipos/warehouse/migrations/001_init.sql:17-100`, `002_regime.sql`. ADVISE reads: `agg_module(module_id, module_score, module_confidence)`, `agg_regime(regime_label, regime_confidence)`, `fact_score(series_id, score_0_100, stale)`, `fact_weekly(series_id, value, obs_date)`, `dim_series(series_id, module_id)`, all at `as_of_date`.

| `AdvisorState` field (`rule_engine.py:47-69`) | Built from |
|---|---|
| `module_scores`, `module_confidence` | `agg_module.module_score`, `module_confidence` |
| `module_spread` | `max(score_0_100) - min(score_0_100)` over the members of each module in `fact_score` joined to `dim_series` |
| `indicator_scores` | `fact_score.score_0_100` |
| `indicator_values` | `fact_weekly.value` |
| `regime`, `regime_confidence` | `agg_regime.regime_label`, `regime_confidence` |
| `portfolio_weights`, `contradictions` | `None`, `[]` (R-ADVISE-02) |

### 2.3 Other inputs

- `Bar` rows (`interval = 1d`, `complete = true`) of Yahoo indicator symbols: owner PRICE ([price-feed.md](price-feed.md)).
- `rule_state`, `events`: owners RULES and EVENTS.
- Environment key name `FRED_API_KEY` (value never printed). Absent: R-TRACK-09 applies.
- Staleness limits per frequency: `configs/scoring_defaults.yaml:21-24` (`D` 10, `W` 14, `M` 45 days).

## 3. Output contract [P0]

### 3.1 `macro_rules.json` (owner ADVISE)

Path `data/exports/alerts/macro_rules.json` (exchange directory, section 9). Written once per weekly run. Idempotent: yes (same input gives the same bytes; no wall-clock inside except `generated_at`, which `content_sha` excludes).

| Field | Type | Unit | Derivation | Example |
|---|---|---|---|---|
| `schema_version` | text | - | constant | `"1.0"` |
| `as_of` | date | Friday of the weekly run | run `as_of` | `2026-12-04` (latest snapshot dir) |
| `generated_at` | timestamp | UTC | write time | sample missing |
| `content_sha` | text | sha256 hex | hash of the file with `generated_at` removed, keys sorted | sample missing |
| `synthetic_data` | bool | - | `snapshot.data_quality.synthetic_data` | `false` |
| `stale_series` | list of text | `series_id` | `fact_score.stale` is true | `["DFF","DTWEXBGS","HY_OAS","ICSA","IG_OAS","NFCI","UMCSENT","WALCL","WRESBAL"]` (snapshot 2026-12-04) |
| `regime` | object | label, confidence | `agg_regime` | sample missing |
| `coverage` | object | counts | `rules_total`, `evaluable`, `fresh_evaluable`, `skipped`, `stale_input`, `masked_default` | sample missing (probe: 126, 37, 15, 89 skipped plus masked) |
| `rules[]` | list, 126 rows | - | one row per rule | below |
| `indicators[]` | list, one per registry series | - | one row per series | below |

`rules[]` row: `rule_id` (`R001`..`R126`), `rulebook` (`EQUITY`, `RATES`, `CREDIT`, `FX`, `COMMODITIES`, `POSITIONING`, `MACRO`, `LIQUIDITY`), `severity` (`low`, `med`, `high`), `name` (engine label), `result` (`FIRED`, `CLEAR`, `SKIPPED`, `STALE_INPUT`), `reads` (object: `ind`, `mod` lists of keys read), `reason` (text for `SKIPPED` or `STALE_INPUT`: the absent or stale key).

`indicators[]` row: `series_id`, `score` (0 to 100, `fact_score`), `value` (`fact_weekly.value`), `obs_date`, `stale` (bool), `module`.

### 3.2 `macro_rule_state` (owner TRACK)

Table in Postgres `priv_ipos_alerts`. Key: `rule_id`. Idempotent: yes. Max age: one weekly `as_of` (older than `macro_stale_after_days` is F-TRACK-05).

| Column | Type | Derivation |
|---|---|---|
| `rule_id` | text | `R001`..`R126` |
| `rulebook`, `severity`, `name` | text | from the file |
| `state` | text, `FIRED` or `CLEAR` | last evaluable result; never set from `SKIPPED` or `STALE_INPUT` |
| `eval_status` | text, `OK`, `SKIPPED`, `STALE_INPUT` | result class of the latest file |
| `state_since` | date | `as_of` of the last `state` change (seed date at first write) |
| `as_of` | date | `as_of` of the latest ingested file |
| `content_sha` | text | of that file |
| `updated_at`, `run_id` | timestamptz, uuid | write time, current run |

No holdings, order, size or cash column.

### 3.3 `rule_state` extension (owner RULES, extended here)

`rule_state` keeps its definition ([rule-evaluator.md](rule-evaluator.md) section 3). TRACK adds the `symbol` values `ind:<series_id>` and one `rule_id`:

| rule_id | Source | Condition | States | Emits on |
|---|---|---|---|---|
| `IND-SCORE-BAND` | `fact_score.score_0_100` via `macro_rules.json` `indicators[]`; thresholds follow `R001`/`R002` (`rule_engine.py:136-141`: 65 and 35) | `score >= 65` is `SUPPORTIVE`; `score <= 35` is `STRESSED`; otherwise `NEUTRAL`. A change needs a crossing of `edge +/- score_band_hysteresis` | `SUPPORTIVE`, `NEUTRAL`, `STRESSED` | any change |

The score already encodes direction (`higher_is_better`, percentile or z-score: `configs/registry.yaml`, `ipos/transforms/`), so `SUPPORTIVE` means supportive for risk, not "high value". `rule_state.rule_id` CHECK (`schema.sql`, R-CAT-10) MUST list `IND-SCORE-BAND`.

### 3.4 Events (owner EVENTS; families added here)

Fields: [event-store.md](event-store.md) section 3. This spec only adds family values, producer fields and templates.

| Family | `symbol` | `subject_id` | `state_from`, `state_to` | `session_date` for the dedupe key | `source_ref` |
|---|---|---|---|---|---|
| `INDICATOR_RULE` | `state_key` of the series | `rule_id` | rule states ([rule-catalogue-full.md](rule-catalogue-full.md)), `SUPPORTIVE`/`NEUTRAL`/`STRESSED` | observation or session date; `as_of` for `IND-SCORE-BAND` | `rules:<rule_id>` |
| `MACRO_RULE` | null | `R001`..`R126`, or `COVERAGE` | `CLEAR`, `FIRED`; coverage: null and `COVERAGE` | `as_of` of the file | `macro:<rule_id>` |

Schema change: `events.family` CHECK adds both values; the `symbol` CHECK becomes `(family IN ('SYSTEM','MACRO_RULE')) = (symbol IS NULL)`; `events.py` `FAMILIES`, `CONTEXT_KEYS` and `validate` follow.

Dedupe: `[family, symbol, subject_id, state_to, session_date]` ([event-store.md](event-store.md) R-EVENTS-01). A weekly rule therefore has at most one event per state per week, and R-TRACK-14/19 prevent a second state flip in the same week.

Allowed `context` keys: `INDICATOR_RULE`: the `SYMBOL_RULE` set plus `series_id`, `score`; `MACRO_RULE`: `rulebook`, `severity`, `as_of`, `rules_total`, `evaluable`, `fresh_evaluable`, `stale_series_count`.

Text templates (UTF-8, one line; `V` = value with 2 decimals):

| Event | `text` |
|---|---|
| `INDICATOR_RULE` technical rule | the RULES template of that rule (`rules.rule_text`), unchanged |
| `INDICATOR_RULE` `IND-SCORE-BAND` | `Score band SUPPORTIVE: score V (65 or above)` / `Score band STRESSED: score V (35 or below)` / `Score band NEUTRAL: score V (between 35 and 65)` |
| `MACRO_RULE` `CLEAR` to `FIRED` | `R020 Curve inverted (recession signal): fired, severity high` |
| `MACRO_RULE` `FIRED` to `CLEAR` | `R020 Curve inverted (recession signal): cleared, severity high` |
| `MACRO_RULE` `COVERAGE` | `Week 2026-12-04: 37 of 126 rules evaluable, 15 on fresh data, 9 series stale` |

### 3.5 `rule_states.json` (owner TRACK)

Path `data/exports/alerts/rule_states.json`. Written at the end of every `daily` job and by the 18:00 heartbeat. Idempotent: yes. Max age for the report: 2 days.

| Field | Type | Derivation | Example |
|---|---|---|---|
| `schema_version`, `generated_at` | text, timestamp UTC | constant, write time | `"1.0"` |
| `macro` | object | latest `macro_rule_state`: `as_of`, `coverage`, `fired[]` (rule id, rulebook, severity, name, `state_since`), `not_evaluable_count`, `stale_series[]` | sample missing |
| `indicators[]` | list, one per registry series | `series_id`, `name`, `kind`, `frequency`, `source` (`yahoo`, `ustreasury`, `fred`, `none`), `last_obs_date`, `fresh` (bool, by staleness limits), `score_band` (state, since), `rules[]` (rule id, state, `state_since`, `last_session_date`) | sample missing |
| `symbols[]` | list, universe symbols | `symbol`, `rules[]` as above. No `in_holdings`, no name of a holding | sample missing |
| `counts` | object | rows tracked, rows with data, rows stale | sample missing |

### 3.6 `indicator_obs` (owner TRACK)

Table in Postgres `priv_ipos_alerts`. Key: `(series_id, obs_date)`. Idempotent: yes (upsert). Max age: by `staleness_days` of the series frequency.

| Column | Type | Unit | Derivation |
|---|---|---|---|
| `series_id` | text | registry id | `IndicatorEntry.series_id` |
| `obs_date` | date | observation date | connector `obs_date` |
| `value` | numeric | registry `unit` | connector `value` |
| `source` | text, `ustreasury` or `fred` | connector type | the leg that delivered |
| `fetched_at` | timestamptz | UTC | fetch time |

### 3.7 Rule applicability: the `needs` tag (owner TRACK; rule definitions stay in the catalogue)

`needs`: `close` = close series only; `ohlc` = needs high and low; `volume` = needs volume; `market` = needs the benchmark regime or other rules (composites). Volume is never assumed for indicators: Yahoo returns 0 for `^VIX`, `EURUSD=X` and `^TNX`, and a copy of the `^GSPC` volume for `^RUT` (I1 section Q1), so `volume` rules are off for every indicator.

| `needs` | Catalogue rules (37 in [rule-catalogue-full.md](rule-catalogue-full.md)) | Count |
|---|---|---|
| `close` | `RULE-MA200`, `RULE-MA50-200`, `RULE-MA200-SLOPE`, `RULE-MA200-WHIPSAW`, `RULE-RSI-WEEKLY`, `RULE-SYM-OVERLAP`, `RULE-DD-SYMBOL`, `RULE-LIQ-PRICE` | 8 |
| `ohlc` | `RULE-MA-CONTRACTION`, `RULE-STOCH-ZONE`, `RULE-STOCH-CROSS`, `RULE-SYM-ATR-ACCEL`, `RULE-SYM-RETRACE`, `RULE-TREND-STRUCT`, `RULE-TREND-BREAK`, `RULE-TREND-ALIGN`, `RULE-TREND-CORRECTION`, `RULE-TRL-RELHILO`, `RULE-TRL-DON14`, `RULE-TRL-DON10`, `RULE-TRL-POLICY` | 13 |
| `volume` | `RULE-VOL-BREAKOUT`, `RULE-VOL-IMPULSE`, `RULE-LIQ-ADTV` | 3 |
| `market` | `RULE-MKT-REGIME`, `RULE-MKT-CX-TRENDY-RETRACE`, `RULE-MKT-CX-MOM-OVERLAP` | 3 |
| composite | the 10 `RULE-CX-*`: apply when every parent applies | 10 |

Exclusions by `kind`:

| `kind` | Excluded rules | Reason |
|---|---|---|
| `price` | `RULE-LIQ-PRICE`, `RULE-LIQ-ADTV` | nominal "price at least 10" and share volume are equity-only (`LIQ:46`) |
| `level`, `rate`, `index` | `RULE-DD-SYMBOL`, `RULE-LIQ-*` | drawdown from a peak and a nominal price gate do not describe a level series |
| `spread` | `RULE-DD-SYMBOL`, `RULE-LIQ-*`, `RULE-MA200-WHIPSAW` | the series can be zero or negative (`T10Y2Y`), so `abs(C/MA200 - 1)` has no meaning |

Resulting rule rows per series with the 13 built rules (counts follow from the table; VERIFY by test T-TRACK-01):

| Group | Series | Rules each | Rows |
|---|---|---|---|
| `price`, Yahoo, not covered | `SPX`, `NDX`, `RUT`, `GOLD`, `COPPER`, `WTI` | 11 (13 built minus 2 LIQ) | 66 |
| `level`, Yahoo | `VIXCLS`, `EURUSD`, `US10Y_STOOQ` | 10 | 30 |
| `spread`, `D` | `T10Y2Y`, `T10Y3M`, `HY_OAS`, `IG_OAS` | 5 | 20 |
| `rate` or `index`, `D` | `DGS10`, `DFF`, `DTWEXBGS` | 6 | 18 |
| `W`, `M` | `NFCI`, `WALCL`, `WRESBAL`, `ICSA`, `UMCSENT` | 0 technical | 0 |
| all 22 | `IND-SCORE-BAND` | 1 | 22 |
| covered | `DAX` | its 13 stay `SYMBOL_RULE` | 0 new |
| Total new | | | 156 |

As catalogue waves 2 and 3 are built, the same tags apply them to every `ohlc` series with no change to this spec (R-TRACK-04).

## 4. Failure modes [P0]

| ID | Condition | Detection | Action | Operator-visible |
|---|---|---|---|---|
| F-TRACK-01 | `indicator_universe.yaml` invalid, unknown key, or not 1:1 with the registry | loader check | abort the TRACK step; no fetch; no state change | SYSTEM event; `daily` run `DEGRADED` |
| F-TRACK-02 | A series has no deliverable source (key unset, no keyless leg, connector error) | all legs failed or none usable | skip the series; keep `rule_state`; retry next day | one SYSTEM line per series per ISO week: `no fresh data since <date> (<reason>)` |
| F-TRACK-03 | Observation history shorter than the rule warm-up (300 sessions for daily rules, `min_history_sessions`) | row count | no state, no event (R-RULES-04) | skip report to OPS, one SYSTEM line per series per day |
| F-TRACK-04 | Latest observation older than the staleness limit of its frequency | `last_obs_date` against `staleness_days` | keep state; mark `fresh = false` in `rule_states.json` | SYSTEM line once per series per week; red dot in the report |
| F-TRACK-05 | `macro_rules.json` missing, or `as_of` older than `macro_stale_after_days` at the first daily job after Monday 12:00 Berlin | file stat and `as_of` | ingest nothing | one SYSTEM line per missing week: `no macro rules for week <as_of>` |
| F-TRACK-06 | `macro_rules.json` invalid, `synthetic_data` true, or contains a forbidden key | schema and key scan | reject the whole file; write nothing | SYSTEM event with the first failing field |
| F-TRACK-07 | A rule label contains a forbidden word, or text exceeds one line | template test and runtime check | use `<rule_id> fired` without the label | SYSTEM line `label blocked: <rule_id>` |
| F-TRACK-08 | Writing `rule_states.json` fails (directory missing or read-only) | `OSError` | events unaffected; retry next job | SYSTEM line once per day |
| F-ADVISE-01 | ADVISE raises or the DuckDB read fails | exception in the stage | log `SKIPPED` in `run_log`; weekly run continues; no file | weekly `run_log` row; Monday SYSTEM line via F-TRACK-05 |
| F-ADVISE-02 | `macro_rules.json` fails schema validation or the forbidden-key scan | validator | write nothing; keep the previous file | `run_log` detail; F-TRACK-05 |
| F-ADVISE-03 | Rule reads an absent key (default-masked) | read recorder | classify `SKIPPED`, reason names the key | counted in `coverage.masked_default` |

PRICE failure modes F-PRICE-01..07 apply unchanged to indicator symbols; OPS relays them as for the universe.

## 5. Process [P1]

Daily job `daily` (TRACK), 07:05 Berlin:

| Step | Actor | Input | Output | Failure handling |
|---|---|---|---|---|
| 1 | `load_indicators` | `indicator_universe.yaml`, registry, `alert_universe.yaml` | `IndicatorEntry` list with `covered` | F-TRACK-01 |
| 2 | `fetch_yahoo` | non-covered Yahoo symbols | `bars` rows (`1d` only) via `run_price(..., intervals=("1d",))` | F-PRICE-01..07 |
| 3 | `fetch_obs` | observation series | `indicator_obs` rows | F-TRACK-02, F-TRACK-04 |
| 4 | `evaluate_bars` | `bars` of Yahoo indicators, XNYS calendar | `RuleState`, `INDICATOR_RULE` events (E27) | R-RULES failure modes |
| 5 | `evaluate_obs` | `indicator_obs` as bars (open = high = low = close, volume 0), `ObservationCalendar` | same | F-TRACK-03 |
| 6 | `macro_ingest` | `macro_rules.json` | `macro_rule_state`, `MACRO_RULE` and `IND-SCORE-BAND` events | F-TRACK-05, F-TRACK-06, F-TRACK-07 |
| 7 | `export_states` | `rule_state`, `macro_rule_state`, `indicator_obs` | `rule_states.json` | F-TRACK-08 |
| 8 | `digest` | unsent events | one grouped message (existing DIGEST step) | F-DIGEST-01..06 |

`ObservationCalendar(dates)` implements `sessions_in_range`, `date_to_session`, `session_close` and `previous_session` over the stored observation dates (the four calendar calls of `rules.py:312,388-390,444,524`). `session_close(d)` is the end of `d` UTC. Weekly resampling then groups observation dates by ISO week as for exchange sessions.

Weekly stage ADVISE (weekly pipeline, after `aggregate`):

| Step | Actor | Input | Output | Failure handling |
|---|---|---|---|---|
| 1 | `build_state` | DuckDB tables (section 2.2) | `AdvisorState` | F-ADVISE-01 |
| 2 | `evaluate_rules` | state, read recorder | 126 results with `reads` | F-ADVISE-03 |
| 3 | `classify` | results, `fact_score.stale`, registry module membership | `FIRED`, `CLEAR`, `SKIPPED`, `STALE_INPUT` | none |
| 4 | `write_file` | rows, indicator scores | `macro_rules.json` | F-ADVISE-02 |

## 6. Interfaces [P1]

New edges continue after E21 ([INTERACTIONS.md](INTERACTIONS.md)). Edge definitions of this spec; INTERACTIONS.md MUST adopt them in the build run.

| Edge | From | To | Payload | Transport | Frequency | Failure mode |
|---|---|---|---|---|---|---|
| E22 | `indicator_universe.yaml`, `registry.yaml` | TRACK | `IndicatorEntry` list | file read (bind mounts, section 9) | each daily job | F-TRACK-01 |
| E23 | Yahoo Finance | PRICE (for TRACK) | `1d` OHLCV of non-covered indicator symbols | one batched `yfinance` call (extends E01) | daily job | F-PRICE-01..03 |
| E24 | US Treasury CSV, FRED API | TRACK | observation rows | HTTPS via `ipos.etl.ustreasury`, `ipos.etl.fred` | daily job | F-TRACK-02, F-TRACK-04 |
| E25 | TRACK | Postgres | `indicator_obs` rows | SQL upsert | daily job | DB down: step fails loud |
| E26 | Postgres | RULES | indicator frames from `bars` and `indicator_obs` (extends E06) | SQL read | daily job | F-TRACK-03 |
| E27 | RULES | EVENTS | `INDICATOR_RULE` events (extends E08) | SQL insert with dedupe key | daily job | duplicate key: ignored and counted |
| E28 | weekly DuckDB | ADVISE | module, indicator and regime rows | in-process SQL read | weekly | F-ADVISE-01 |
| E29 | ADVISE | `macro_rules.json` | `MacroRulesFile` | atomic file write in the exchange directory | weekly | F-ADVISE-02 |
| E30 | `macro_rules.json` | TRACK | `MacroRulesFile` | file read, read-only bind | daily job, acts on a newer `as_of` | F-TRACK-05, F-TRACK-06 |
| E31 | TRACK | EVENTS | `MACRO_RULE` and `IND-SCORE-BAND` events; `macro_rule_state` upsert | SQL, one transaction | weekly effect | F-TRACK-07; duplicate key: ignored |
| E32 | Postgres | TRACK `export_states` | `rule_state`, `macro_rule_state`, `indicator_obs` | SQL read, then atomic file write | daily job, heartbeat | F-TRACK-08 |
| E33 | `rule_states.json`, `macro_rules.json` | report generator (`write_html`) | files | file read on Windows | each weekly render | R-TRACK-24 banner |
| E34 | OPS | TRACK | run trigger for job `daily` (extends E12) | in-process scheduler | daily 07:05 Berlin | F-OPS-02 |

Edges owned here: E22 to E27 (TRACK side), E28 to E34. Step results go to OPS through E17 with step names `INDICATORS` and `MACRO`.

## 7. Tests [P1]

Status: `proposed_unexecuted`. No indicator bar, `indicator_obs` row, `macro_rules.json` or `macro_rule_state` row exists yet; fixtures are `sample missing` until Wave 1 stores real bars. Run command pattern (never plain `uv run` inside the repo): `uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt pytest tests/alerts`.

| Test | Requirement | Fixture | Action | Semantic oracle | Negative control |
|---|---|---|---|---|---|
| T-TRACK-01 | R-TRACK-01, 02, 04 | real `configs/registry.yaml`, real `configs/indicator_universe.yaml`, `alert_universe.yaml` | load | 22 entries; 156 new rule rows by the table of section 3.7; `DAX` covered | delete one row: F-TRACK-01 |
| T-TRACK-02 | R-TRACK-03 | `alert_universe.yaml` containing `^GSPC` | load | `SPX` covered; not fetched in step 2; no `INDICATOR_RULE` for it | without `^GSPC`: `SPX` evaluated |
| T-TRACK-03 | R-TRACK-05, 06 | sample missing (Yahoo mock) | step 2 | exactly one `1d` batch call; no `1h` call; `ctx.entries` unchanged | adding an indicator to `alert_universe.yaml` is the only way into LINES |
| T-TRACK-04 | R-TRACK-07, 09 | `FRED_API_KEY` unset; Treasury CSV fixture (a real year file) | step 3 | `T10Y2Y`, `T10Y3M`, `DGS10` rows stored; `DFF` reports F-TRACK-02; no row from fixtures or archive | key set: `DFF` stored |
| T-TRACK-05 | R-TRACK-10, 11 | sample missing (300+ observations of one series crossing its MA200) | step 5, twice | one `INDICATOR_RULE` event; second run 0 rows, 0 events | warm-up of 199 rows: F-TRACK-03, no state |
| T-TRACK-06 | R-TRACK-12, 13 | sample missing (weekly `NFCI`) | step 5 | only `IND-SCORE-BAND` evaluated; at most one event per observation | a `D` series gets technical rules |
| T-ADVISE-01 | R-ADVISE-03 | frozen 2026-12-04 snapshot values as `AdvisorState` | `advise()` before and after the extraction | identical `AdvisorVerdict` | none |
| T-ADVISE-02 | R-ADVISE-04 | state with the 22 registry indicators, 9 flagged stale | `classify` | 126 rows; every rule reading a stale series or a module with a stale member is `STALE_INPUT`; rules reading an absent key are `SKIPPED` | all fresh: no `STALE_INPUT` |
| T-ADVISE-03 | R-ADVISE-05, 06 | any state | write file | schema valid; no key named tilt, posture, confidence, weight, order, size, cash, position | inject `tilt`: write refused |
| T-TRACK-07 | R-TRACK-14, 15 | sample missing (file week 1, file week 2 with two flipped rules) | ingest week 1, then 2 | week 1: 0 rule events, 1 coverage event; week 2: 2 events plus coverage | same `as_of` again: 0 events |
| T-TRACK-08 | R-TRACK-16, 17 | file with a `FIRED` to `STALE_INPUT` rule | ingest | `state` stays `FIRED`; no event; counted in coverage | a `high` rule `FIRED` to `CLEAR`: event |
| T-TRACK-09 | R-TRACK-19 | same `as_of`, different `content_sha` | ingest | 0 rule events, 1 SYSTEM event, state updated | a newer `as_of`: events |
| T-TRACK-10 | R-TRACK-21 | all 126 labels, all templates | render | no forbidden word; `R052` and `R126` use the override labels | the raw engine labels contain "buy" and fail |
| T-TRACK-11 | R-TRACK-22 | 40 `INDICATOR_RULE` events | render | one section, 12 lines plus `+28 more changes (see dashboard)`; all 40 marked sent | 5 events: no overflow line |
| T-TRACK-12 | R-TRACK-23, 25 | state tables | export | JSON valid against its schema; key scan finds no forbidden key and no `in_holdings` | inject `in_holdings`: export refused |
| T-TRACK-13 | R-TRACK-24 | report render with no file, a stale file, a fresh file | `write_html` | banner, banner, section | none |
| T-TRACK-14 | R-TRACK-26 | `decide`/`next_job` | list next jobs from a Saturday | a `daily` job at 07:05 Berlin on Saturday and Sunday | none |

## 8. Config and limits [P2]

| Constant | Value | Unit | Owner |
|---|---|---|---|
| `daily_job_time` | 07:05 Europe/Berlin (DEFAULT, owner review pending) | local time | OPS |
| `obs_history_days` | 900 (about 600 sessions; covers 300 sessions plus the MA200 warm-up) | calendar days | TRACK |
| `min_history_sessions` | 300 | daily sessions | PRICE (R-PRICE-05) |
| `macro_stale_after_days` | 10 | days | TRACK |
| `module_stale_policy` | `any` (a module with one stale member taints its rules); `all` is the alternative | enum | ADVISE |
| `score_band_supportive`, `score_band_stressed` | 65, 35 (DEFAULT, from `R001`, `R002`) | score | TRACK |
| `score_band_hysteresis` | 3 (DEFAULT, owner review pending) | score points | TRACK |
| `macro_emit_cleared_for` | `[high]` (DEFAULT) | severities | TRACK |
| `max_lines` per section | `INDICATOR_RULE` 12, `MACRO_RULE` 30 (DEFAULT) | lines per digest | DIGEST |
| Label overrides | `R052` "Credit calm amid equity volatility (dip pattern)"; `R126` "Liquidity supportive despite equity drawdown (dip pattern)" | text | TRACK |
| Staleness limits | `D` 10, `W` 14, `M` 45 | days | `configs/scoring_defaults.yaml:21-24` |
| Env key names | `FRED_API_KEY` (new, optional) | name only | OPS env file (DF13) |

## 9. Platform notes [P2]

- ADVISE runs inside the Windows weekly pipeline (`scripts/run_pipeline_automated.ps1`, Saturday 06:00, `PROJECT_STATE.md:41`); it imports only `ipos.advisor` and DuckDB. The `ipos-watch` image needs `ipos/advisor` only if the label table is shared; v0.1 sends labels in the file and does not copy `ipos/advisor` into the image.
- The exchange directory `data/exports/alerts/` holds exactly two files with one writer each: `macro_rules.json` (weekly pipeline) and `rule_states.json` (`ipos-watch`). Compose binds it into `ipos-watch` at `/exchange`. The existing bind of `alert_universe.yaml` already departs from "no `/mnt/c` path" (`operations.md:191`, `deploy/chart-alerts/compose.yaml:39-42`); this adds one directory bind and an exception that must be recorded as a ruling. Container writes to a `/mnt/c` bind are unverified (VERIFY in Wave 5).
- Postgres has no host port (`C3_shared_infrastructure.md:194`), so the Windows pipeline and report exchange files with the container and never connect to the database.
- If WSL or the container is down, both files simply wait on disk; nothing is lost (R-TRACK-14 acts on the first newer `as_of`).
- On the Kubuntu server the exchange directory needs a sync path to the machine that runs the weekly pipeline and the report; none exists yet (open item).
- `ipos.etl.ustreasury.pull` loops one CSV request per calendar year from `start`; TRACK passes `start = today - obs_history_days`, so three requests per Treasury series per day.

## 10. Open items [P3]

- OPEN (owner): FRED key. Nine series are frozen (`H1_next_quick_wins.md` rank 2). Until it is set, `IND-SCORE-BAND` and 89 of the 126 macro rules cannot run on fresh data, and only 15 evaluate. Owner action.
- OPEN (owner): keyless second legs for FRED-only series. `DFF` has a verified candidate (NY Fed `markets.newyorkfed.org/api/rates/unsecured/effr`, EFFR 3.89 on 2026-12-08, I1 section Q1). The FRED CSV endpoint timed out from this host and stays unverified. Any new leg is a registry change in the weekly pipeline, not part of this spec.
- OPEN (owner): the 126 rules in plain words (`ASSUMPTIONS.md` later to-dos). The owner decides after reading it whether `MACRO RULES` stays in the Telegram digest or only on the dashboard (config switch `macro_digest: on|off`, default `on`).
- OPEN (owner): the dashboard. No dashboard application exists (`pyproject.toml` has no `streamlit`; `ipos/report/explorer.html` is static, generated by `scripts/build_explorer.py:3` to `C:\GitDev\MasterOfArts\...`). This spec treats `ipos/report/html.py` (`report.html`, `latest.html`) as the dashboard of D15. If the owner means another one, `rule_states.json` is the interface.
- DEFAULT (owner review pending): daily job at 07:05 Berlin means an alert up to about 9 hours after the US close. A second slot after the US close is a config change.
- DEFAULT (owner review pending): score-band edges 65 and 35 with hysteresis 3; `FIRED` to `CLEAR` emitted for `high` only; digest caps 12 and 30.
- DEFAULT (owner review pending): `module_stale_policy: any`. Today it taints `Credit`, `FX`, `Fundamentals`, `Liquidity`, `RatesLiquidity`; `all` taints only the first three and leaves 17 instead of 15 rules evaluable on fresh data (I1 probe).
- OPEN: futures and FX use the `XNYS` calendar for session dates. Verify in Wave 1 that the `1d` bar dates of `CL=F`, `GC=F`, `HG=F`, `EURUSD=X`, `^VIX`, `^TNX` match XNYS sessions; a mismatch needs a `WEEKDAYS` calendar code.
- OPEN: the Yahoo leg can differ from the registry's canonical leg (`WTI`: futures `CL=F` against FRED spot `DCOILWTICO`; `GOLD`: futures `GC=F` against `xauusd`). The report labels the leg.
- OPEN: `yfinance` batch for the nine non-covered symbols is verified only through the Yahoo chart endpoint (last bars dated 2026-12-09 for all ten, I1 section Q1), not through `yfinance.download`. Wave 1 step 1 settles it.
- OPEN: revisions (`UMCSENT` preliminary to final, FRED restatements) can flip an `IND-SCORE-BAND` state for the same observation within a week. R-TRACK-19 covers macro rules; indicator bands emit once per new `as_of` only.
- OPEN: `rule_engine.py` defects found, not fixed here: ten rules evaluate on a default instead of skipping when an input is absent (`R067 R068 R070 R073 R074 R075 R092 R102 R110 R125`); two labels contain "buy" (`R052`, `R126`); `RISK_SCALER` is defined twice (`COMPONENT_LEDGER.md:36`); 37 of 44 process steps are constant `True` (`COMPONENT_LEDGER.md:35`; process steps are out of scope here).
- OPEN: spec amendments the build run MUST make in the specs that own the objects (INV-03): [event-store.md](event-store.md) families and context keys; [digest-sender.md](digest-sender.md) section 3 layout; [INTERACTIONS.md](INTERACTIONS.md) edges E22-E34 and objects; [operations.md](operations.md) job `daily`, env key, exchange bind; [price-feed.md](price-feed.md) `intervals` parameter; [rule-catalogue-full.md](rule-catalogue-full.md) `needs` column; [index.md](index.md) member row. This run changed none of them.
- OPEN: registry growth. `configs/registry_120.yaml` holds 120 series and covers all but 3 of the 77 indicator ids that the 126 rules name literally (`DE10Y`, `HYG`, `LQD`; I1 appendix). Promoting it changes no code here: the indicator list follows the registry (R-TRACK-01), but `indicator_universe.yaml` needs rows for the new series (F-TRACK-01 forces this).

## 11. Build plan [P1]

Five waves. Each fits one build run (about 3 to 6 hours, Goose on API credits). Order: value first, then dependencies. Every wave ends with tests run through `uv run --no-project` (never inside `.venv`), a dry-run digest and an update of `LEDGER.md`. No wave starts a service, sends a Telegram message or changes the weekly Windows job except where named. Prerequisites outside the waves: owner sets `FRED_API_KEY` and the Telegram token (`H1_next_quick_wins.md` ranks 1 and 2); the waves run without them.

| Wave | Scope | Depends on | Done when |
|---|---|---|---|
| W1 | Yahoo indicators (class a). `configs/indicator_universe.yaml` (22 rows) and loader with `covered` logic; `intervals` parameter for `run_price`; `daily` job in OPS (`runs.job` CHECK widened) with steps 1, 2, 4; schema widening (`events.family`, `rule_state.rule_id`); `INDICATOR_RULE` family in EVENTS and DIGEST (section `INDICATORS`, cap, header by `series_id`); spec amendments of section 10 for these objects | none | (1) `daily` run against live Yahoo stores 1d bars for the 9 non-covered symbols with at least 300 sessions each; (2) `rule_state` holds 96 new rows (66 + 30) seeded with 0 events; (3) a second run adds 0 rows, 0 events; (4) dry-run digest of a forced state change shows an `INDICATORS` block headed by `series_id`; (5) T-TRACK-01 to 03, 05 pass; (6) `tests/alerts` stays green (153 plus new) |
| W2 | Observation indicators (class b, c). `indicator_obs` table; `ObservationCalendar`; `fetch_obs` with `ustreasury` and `fred` legs; step 5; F-TRACK-02 to 04; staleness per frequency | W1 | (1) `T10Y2Y`, `T10Y3M`, `DGS10` hold at least 300 observations; (2) 16 new `rule_state` rows (5 + 5 + 6) seeded, 0 events; (3) with no key, `DFF`, `DTWEXBGS`, `HY_OAS`, `IG_OAS` and the five `W`/`M` series each produce one F-TRACK-02 line per week and no state, no fixture value; (4) with a test key (owner supplies, never shown) the 4 daily FRED series add 24 rows; (5) T-TRACK-04 to 06 pass |
| W3 | ADVISE in the weekly pipeline. `evaluate_rules` extraction in `rule_engine.py`; `ipos/advisor/state_builder.py`; read recorder; `macro_rules.json` writer and schema; stage between `aggregate` and `export` in `run_weekly`; golden verdict test | none (parallel with W1, W2) | (1) T-ADVISE-01 shows an identical `AdvisorVerdict` before and after the extraction; (2) on a temporary copy of `data/warehouse` for `as_of 2026-12-04` the file holds 126 `rules[]` rows and 22 `indicators[]` rows, `stale_series` equals the 9 frozen ids, `coverage` matches the probe (37 evaluable; 15 on fresh data under policy `any`); (3) T-ADVISE-02 and 03 pass; (4) a synthetic run writes no file; (5) the real Windows warehouse and `data/exports` are untouched by the build run |
| W4 | Macro ingest and digest. `macro_rule_state`; `MACRO_RULE` family with null symbol; step 6 with seed, change, coverage, re-ingest rules; `IND-SCORE-BAND`; label overrides; `MACRO RULES` digest section grouped by rulebook | W1, W3 | (1) a fixture file for week 1 seeds silently and emits 1 coverage event; week 2 with 2 flips emits exactly 2 events plus coverage; re-ingest emits 0; (2) T-TRACK-07 to 11 pass; (3) the dry-run digest for week 2 lists the two events by rulebook with no forbidden word and no tilt; (4) `STALE_INPUT` rules are shown in coverage only |
| W5 | Dashboard feed. Step 7 `export_states` and `rule_states.json`; compose bind of `data/exports/alerts` at `/exchange`; `write_html` reads both files; new report section with age banners; ruling recorded for the bind | W2, W4 | (1) `rule_states.json` validates against its schema and contains 22 indicator rows and the universe symbols; (2) key scan finds no `in_holdings`, order, size, cash or position key; (3) `write_html` on a temporary base dir renders the section with a file, a stale file and no file; (4) T-TRACK-12 to 14 pass; (5) container write to the bind is verified, or the ruling names the fallback (`docker cp` in the weekly script) |

Later, not waves: catalogue waves 2 and 3 (`rule-catalogue-full.md` section 5) reach all `ohlc` indicators through the `needs` tags; the `macro_digest` switch after the owner reads the 126-rule guide; keyless legs and the registry-120 promotion are weekly-pipeline decisions.

## Traceability

[ASM]: [ASSUMPTIONS.md](../../research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md) D10 (line 28), D15 (33), D17 (35), DF1-DF14 (41-54). Evidence and probes: [I1_indicator_tracking_design.md](../../research/2026-12-07-chart-level-alerting/findings/I1_indicator_tracking_design.md). Data freshness: [H1_next_quick_wins.md](../../research/2026-12-07-chart-level-alerting/findings/H1_next_quick_wins.md) rank 2. Code: `ipos/advisor/rule_engine.py` (`AdvisorState` 47, `_rule` 124, `RULES` assert 557, `advise` 678), `ipos/etl/pull.py` (`CONNECTORS` 20, `pull_all` 148), `ipos/run.py` (`run_weekly` 75), `ipos/alerts/rules.py` (`evaluate_symbol` 406, `run_rules` 509), `ipos/alerts/events.py` (`FAMILIES`, `validate`), `ipos/alerts/digest.py` (`SECTIONS` 33, `group` 87), `ipos/alerts/config.py` (`_entry` 48). Catalogue: [rule-catalogue-full.md](rule-catalogue-full.md). Playbook: `04_playbook/modules/`.

## Failure guard

[P0] TRACK and ADVISE MUST NOT let a rule or a series that cannot be evaluated look calm. A series without fresh data, a rule without its inputs and a rule on frozen inputs MUST appear as `no data`, `SKIPPED` or `STALE_INPUT` in the coverage event and in `rule_states.json`, MUST keep their stored state, and MUST NOT emit a state-change event. No synthetic, fixture or replayed value MUST ever reach a rule.
