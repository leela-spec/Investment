---
type: Specification
id: IPOS-SPEC-ALERT-RULES-001
title: "RULES: per-symbol playbook rule evaluator"
description: "Reads daily bars from Postgres, evaluates the exact per-symbol playbook conditions once per session close, writes RuleState and SYMBOL_RULE events on state change."
tags: [ipos, spec, chart-alerts, rules]
status: draft
version: "0.1.0"
as_of: 2026-12-09
upstream: [IPOS-SPEC-ALERT-PRICE-001, IPOS-SPEC-ALERT-OPS-001]
downstream: [IPOS-SPEC-ALERT-EVENTS-001]
---

# RULES: per-symbol playbook rule evaluator

**Bottom line:** RULES reads stored `1d` bars, computes indicators with `TechnicalEngine`, and evaluates four playbook conditions per symbol after each session close. It writes `RuleState` and one `SYMBOL_RULE` event per state change. It states a condition, never a recommendation, never reads holdings and never touches the 126 macro rules (weekly report, out of scope).

## 1. Requirements [P0]

- **R-RULES-01** [P0] When OPS triggers a run (E12) and an exchange has a completed session `D` without a `RuleState` evaluation for `D`, RULES MUST evaluate every rule of section 3 for each symbol of that exchange, once per `(symbol, rule_id, D)`.
- **R-RULES-02** [P0] RULES MUST read only `Bar` rows with `interval = 1d` and `complete = true` (E06) and MUST NOT call the network.
- **R-RULES-03** [P0] RULES MUST compute every indicator with `TechnicalEngine.compute_indicators(df_ohlcv, timeframe)` and MUST NOT reimplement SMA, RSI, ATR or Stochastic ([B2 Q1]).
- **R-RULES-04** [P0] If a symbol has fewer than `min_history_sessions` daily bars, or the engine reports `insufficient_warmup` for an input of the rule, then RULES MUST write no `RuleState`, MUST emit no event and MUST report F-RULES-01.
- **R-RULES-05** [P0] When a `(symbol, rule_id)` has no `RuleState`, RULES MUST store the first computed state silently and MUST NOT emit an event (seed).
- **R-RULES-06** [P0] When the computed state differs from the stored state, RULES MUST update `RuleState` and MUST emit exactly one event with `state_from` and `state_to` (E08), both in one transaction (R-EVENTS-05). RULES MUST NOT emit an event while the state is unchanged.
- **R-RULES-07** [P0] A rule with timeframe `weekly` MUST evaluate only on the last session of its week, using the completed weekly bar. RULES MUST resample the daily bars to weeks by grouping the exchange-calendar sessions (`sessions_in_range(start, end)`) by ISO week (`to_period("W-SUN")`); the last session of a week is the group maximum (`exchange_calendars` has no week lookup). Weekly bar: open = first open, high = max, low = min, close = last close, volume = sum. RULES MUST NOT use a partial week (DEFAULT, owner review pending, ASSUMPTIONS DF3: completed weeks only).
- **R-RULES-08** [P0] If the `1d` bar of session `D` is missing, incomplete or stale, then RULES MUST skip that symbol for `D`, MUST NOT advance `last_session_date` and MUST report F-RULES-02.
- **R-RULES-09** [P0] When several sessions are pending for a symbol, RULES MUST evaluate them in ascending `session_date` order so no state change is lost.
- **R-RULES-10** [P0] RULES MUST be idempotent: a second run for the same `D` MUST write no row and no event.
- **R-RULES-11** [P0] RULES MUST build the event `text` from the templates in section 3, MUST NOT use an LLM, and MUST NOT use words that recommend an action (buy, sell, reduce, add, stop).
- **R-RULES-12** [P0] RULES MUST NOT read `in_holdings`, positions, cash or broker data and MUST NOT write them into `RuleState` or an event.
- **R-RULES-13** [P1] If an indicator value is NaN at the evaluated row, then RULES MUST treat the rule as not evaluable for `D` and report F-RULES-03.

## 2. Input contract [P0]

`Bar` and `UniverseEntry` are owned by [price-feed.md](price-feed.md) (fields, types and units: sections 2 and 3). RULES reads only these fields:

| Object | Fields read |
|---|---|
| `UniverseEntry` | `symbol`, `calendar` |
| `Bar` (`interval = 1d`, `complete = true`) | `symbol`, `session_date`, `open`, `high`, `low`, `close`, `volume` |
| PRICE report to OPS (F-PRICE-07) | short-history list |

## 3. Output contract [P0]

`RuleState` is owned here. Table `rule_state`, Postgres `priv_ipos_alerts`. Key: `(symbol, rule_id)`. Idempotent: yes. Max age: one completed session behind for `daily` rules, one completed week for `weekly` rules; older is F-RULES-02.

| Field | Type | Unit | Derivation | Example |
|---|---|---|---|---|
| `symbol` | text | Yahoo ticker | `UniverseEntry.symbol` | `SAP.DE` |
| `rule_id` | text | catalogue id | table below | `RULE-MA200` |
| `state` | text | state value | table below | `POSITIVE` |
| `state_since` | date | session date | `session_date` of the last change (seed date at first write) | sample missing |
| `last_session_date` | date | session date | last evaluated `D` | sample missing |
| `inputs` | jsonb | indicator values | values read at `D` (`close`, `MA50`, `MA200`, `STOCH_K`, `RSI14`) | sample missing |
| `updated_at`, `run_id` | timestamptz, uuid | UTC, `RunRecord.run_id` | write time, current run | sample missing |

### Rule catalogue

Source paths are under [04_playbook/modules/](../../../04_playbook/modules/). `C` = `close`. Thresholds are strict where the playbook writes `>` or `<`.

| rule_id | Source (path:line) | Condition and timeframe | Inputs (engine names) | States | Emits on |
|---|---|---|---|---|---|
| `RULE-MA200` | `TECH_MOVING_AVERAGES.md:39-46` | daily: `C < MA200` is `NEGATIVE`; `C >= MA200` is `POSITIVE` | `close`, `MA200` | `NEGATIVE`, `POSITIVE` | `POSITIVE` to `NEGATIVE`, `NEGATIVE` to `POSITIVE` |
| `RULE-MA50-200` | `TECH_MOVING_AVERAGES.md:48-50` | daily: `MA50 > MA200` is `SUPPORTIVE`; `MA50 < MA200` is `WEAKER`; equality keeps the stored state | `MA50`, `MA200` | `SUPPORTIVE`, `WEAKER` | any change |
| `RULE-STOCH-ZONE` | `TECH_OSCILLATORS.md:34-36` | weekly, slow stochastic (14,3,3): `K > 80` is `OVERBOUGHT`; `K < 20` is `OVERSOLD`; else `NEUTRAL` | `STOCH_K` | `OVERBOUGHT`, `OVERSOLD`, `NEUTRAL` | any change |
| `RULE-RSI-WEEKLY` | `TECH_OSCILLATORS.md:39-42,86-89` | weekly RSI14: `> 70` is `ABOVE_70`; `< 30` is `BELOW_30`; else `BETWEEN` | `RSI14` | `ABOVE_70`, `BELOW_30`, `BETWEEN` | any change |

Event fields RULES supplies (all other `Event` fields: [event-store.md](event-store.md)):

| Event field | Value from RULES |
|---|---|
| `family`, `symbol`, `subject_id` | `SYMBOL_RULE`, symbol, `rule_id` |
| `state_from`, `state_to`, `price` | stored state, new state, `close` of `D` |
| `level` | `MA200` for `RULE-MA200`, else null |
| `context` | only `close`, `MA200`, `RSI14`, `ATR14` ([event-store.md](event-store.md) section 8), taken from the rule's own timeframe frame; a NaN value is omitted |
| `source_ref` | `rules:<rule_id>` (playbook path:line stays in the catalogue) |
| dedupe `session_date` | `D` |

Event `text` templates (UTF-8, one line, symbol omitted because DIGEST prints it; `V` = value with 2 decimals):

| rule_id and `state_to` | `text` |
|---|---|
| `RULE-MA200` `NEGATIVE` | `MA200 filter negative: close V below MA200 V` |
| `RULE-MA200` `POSITIVE` | `MA200 filter positive: close V at or above MA200 V` |
| `RULE-MA50-200` `SUPPORTIVE` / `WEAKER` | `MA50 V above MA200 V` / `MA50 V below MA200 V` |
| `RULE-STOCH-ZONE` `OVERBOUGHT` / `OVERSOLD` / `NEUTRAL` | `Weekly stochastic K V above 80 (overbought zone)` / `... below 20 (oversold zone)` / `... back between 20 and 80` |
| `RULE-RSI-WEEKLY` `ABOVE_70` / `BELOW_30` / `BETWEEN` | `Weekly RSI14 V above 70 (Power Zone: momentum confirmation)` / `... below 30 (oversold zone)` / `... back between 30 and 70` |

## 4. Failure modes [P0]

| ID | Condition | Detection | Action | Operator-visible |
|---|---|---|---|---|
| F-RULES-01 | History too short for a rule (warm-up) | `len(daily) < min_history_sessions`, or `insufficient_warmup` true for a rule input | no state, no event; list symbol and rule in the skip report | SYSTEM event from OPS, once per symbol per day |
| F-RULES-02 | `1d` bar for `D` missing, incomplete or stale | no `complete = true` row for `D`, or `last_session_date` older than the max age | skip symbol for `D`; keep `RuleState`; retry next run | SYSTEM event from OPS (stale rule) |
| F-RULES-03 | Indicator NaN at the evaluated row, or engine raises | NaN check; exception from `compute_indicators` | skip that rule for `D`; keep `RuleState` | SYSTEM event from OPS with exception class |
| F-RULES-04 | Postgres unreachable on read or write | driver error | abort the RULES step; no partial `RuleState` write | run fails loud; heartbeat absent |
| F-RULES-05 | Calendar lookup fails for a `calendar` code | exception from the calendar library | skip the exchange; no evaluation | SYSTEM event from OPS |

RULES returns its skip report (symbol, rule, `D`, failure id) to OPS in process; OPS writes the SYSTEM events ([operations.md](operations.md)).

## 5. Process [P1]

| Step | Actor | Input | Output | Failure handling |
|---|---|---|---|---|
| 1 | `pending_sessions` | `RuleState.last_session_date`, calendar | ascending pending `D` per symbol | F-RULES-05 |
| 2 | `load_daily` | `bars` (`1d`, complete) | daily frame per symbol | F-RULES-04, F-RULES-02 |
| 3 | `check_warmup` | frame length, PRICE short list | go or skip | F-RULES-01 |
| 4 | `compute` | daily frame; weekly resample | `TechnicalEngine` frames (`daily`, `weekly`) | F-RULES-03 |
| 5 | `classify` | indicator row at `D` | state per rule (weekly rules only if `D` ends its week) | none |
| 6 | `seed_or_compare` | state, `RuleState` | seed silently, or change | none |
| 7 | `write` | state, event | `rule_state` upsert, E08 insert | F-RULES-04 |
| 8 | `report_to_ops` | skip list, counts | in-process result | none |

## 6. Interfaces [P1]

Edges owned: E06, E08. Definitions: [INTERACTIONS.md](INTERACTIONS.md). Run trigger E12 from OPS. `Bar` from [price-feed.md](price-feed.md). Event delivery: [digest-sender.md](digest-sender.md).

## 7. Tests [P1]

Status: `proposed_unexecuted`. The only indicator fixture in the repo is synthetic (`tests/test_m14_technical_engine.py:12-29`, random seed 42), so every fixture below is `sample missing` until PRICE stores real bars.

| Test | Requirement | Fixture | Action | Semantic oracle | Negative control |
|---|---|---|---|---|---|
| T-RULES-01 | R-RULES-06 | sample missing (real `1d` series of one symbol that crossed MA200) | seed, then evaluate the crossing session | exactly 1 event, `state_from` `POSITIVE`, `state_to` `NEGATIVE`, key `(SYMBOL_RULE, symbol, RULE-MA200, NEGATIVE, D)` | series with close unchanged vs MA200 yields 0 events |
| T-RULES-02 | R-RULES-04 | sample missing (same series cut to 199 bars) | evaluate | no `RuleState`, no event, F-RULES-01 in the skip report | 300 bars writes a `RuleState` |
| T-RULES-03 | R-RULES-05 | sample missing | first evaluation | `RuleState` written, 0 events | second evaluation with a changed state emits 1 event |
| T-RULES-04 | R-RULES-07 | sample missing (daily series, weekly RSI crossing 70 on a Wednesday close, back under by Friday) | evaluate Wednesday, then Friday | weekly rules not evaluated on Wednesday; at most 1 weekly event per week | the same series evaluated on the last session of a week emits the change |
| T-RULES-05 | R-RULES-10 | sample missing | run twice for the same `D` | second run adds 0 rows and 0 events | new `D` adds rows |
| T-RULES-06 | R-RULES-08 | sample missing (`1d` bar for `D` with `complete = false`) | evaluate | symbol skipped, F-RULES-02, `last_session_date` unchanged | `complete = true` evaluates |
| T-RULES-07 | R-RULES-11 | all templates | render every state | no text contains buy, sell, reduce, add or stop; no `_`, `*`, backtick | n/a |
| T-RULES-08 | catalogue | 3 real rule lines in the first digest | owner reads them against the playbook text | owner verdict per line (critical path O4) | n/a |

## 8. Config and limits [P2]

| Constant | Value | Unit | Owner |
|---|---|---|---|
| `min_history_sessions` | 300 ([DB7]; INTERACTIONS E06) | daily sessions | PRICE (R-PRICE-05) |
| MA periods | 50, 200 | bars | playbook (`TECH_MOVING_AVERAGES.md:12`) |
| Stochastic | 14, 3, 3; zones 80, 20 | bars, K | `technical_engine.py:18`, `TECH_OSCILLATORS.md:34-36` |
| RSI | 14; zones 70, 30 | bars, RSI | `technical_engine.py:16`, `TECH_OSCILLATORS.md:39-41` |
| Engine warm-up flags | MA50 under 50, MA200 under 200, RSI14 and ATR14 under 15, STOCH under 17 | bars | `technical_engine.py:62,66,70,74,80` |

## 9. Platform notes [P2]

Runs inside `ipos-watch`. The engine imports `talib` (`technical_engine.py:10`); the Windows venv holds `ta_lib` 0.7.1 but `pyproject.toml` does not declare it, so the image installs and pins it. Dates use the exchange-local `session_date`; timestamps stay UTC.

## 10. Open items [P3]

- VERIFIED (RULINGS RL-07; RUN-05 §1): `ta-lib==0.8.4` resolves to a Python 3.12 Linux wheel and the image installs it.
- VERIFIED: `exchange_calendars` 4.13.4 offers `XNYS`, `XNAS` (alias of `XNYS`), `XETR`; it has no "last session of the week" lookup, so R-RULES-07 groups sessions by ISO week (2026-11-20, 2026-11-27, 2026-12-04 are the last sessions of their weeks).
- VERIFY: a daily bar flagged `complete = true` after the close is final (F1 saw XETRA 20 minutes behind, [ASM F1]).
- DEFAULT (owner review pending, ASSUMPTIONS DF1): `RULE-MA200` uses daily bars (MA200 on 200 sessions, [DB7]); the weekly reading (`tech_ma_200w`, `03_extract/indicators.jsonl:4-5`) stays an open owner question. Owner: owner.
- DEFAULT (owner review pending, ASSUMPTIONS DF2): the stochastic zone uses slow %K (`STOCH_K`); %D is kept for crosses later.
- DEFAULT (owner review pending, ASSUMPTIONS DF3): weekly rules, including weekly RSI, evaluate completed weeks only (R-RULES-07).
- DEFAULT (owner review pending, ASSUMPTIONS DF4): the MA200 filter uses a single daily close; the optional two-close confirmation (`TECH_MOVING_AVERAGES.md:92`) is off.
- OPEN: stochastic crossover: "near or after oversold/overbought" has no number (`TECH_OSCILLATORS.md:77-81`). Missing: distance from the zone.
- OPEN: MA contraction: "flat slope + compressed range" (`TECH_MOVING_AVERAGES.md:57-67`). Missing: slope and range thresholds.
- OPEN: volume breakout CONFIRMED/WEAK: "relative volume high/low" (`TECH_VOLUME_CONFIRMATION.md:51-58`). Missing: baseline and ratio; also no breakout definition.
- OPEN: impulse vs correction volume (`TECH_VOLUME_CONFIRMATION.md:43-45`). Missing: ratio.
- OPEN: swing-low and swing-high break (`TREND_BREAKS_TRANSITIONS.md:43-52`). Missing: pivot rule (the 3-bar fractal at `TRAILING_STOP_POLICIES.md:128,138` is an example, `regime.py` uses a close-only pivot), timeframe, confirmation.
- OPEN: trailing stops REL_HILO and Donchian N=10/14 (`TRAILING_STOP_POLICIES.md:136-173`) and CRV floor 1.3 (`TREND_BREAKS_TRANSITIONS.md:99-108`) are per position or per trade. They need holdings and are excluded by R-RULES-12.
- OPEN: liquidity gate (ADTV 400k, price 10 "example", `EXECUTION_LIQUIDITY_FILTERS.md:43,47`): example values, not a signal. Excluded.
- OPEN: `Bar` close is unadjusted ([R-PRICE-04](price-feed.md)); a split restates history and MA200 (PRICE F-PRICE-06). RULES behavior after a restatement is not specified. Owner: PRICE.
- OPEN: event `text` omits the symbol; LINEEVAL text must do the same (DIGEST prints the symbol). Owner: LINEEVAL.

## Traceability

[B2 Q1]: [B2_playbook_conditions_and_critical_path_spec.md](../../research/2026-12-07-chart-level-alerting/findings/B2_playbook_conditions_and_critical_path_spec.md). [DB7], [DB11]: [D0](../../research/2026-12-07-chart-level-alerting/findings/D0_spec_design_brief.md). [ASM]: [ASSUMPTIONS.md](../../research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md). Engine: [technical_engine.py](../../../ipos/indicators/technical_engine.py), [test_m14_technical_engine.py](../../../tests/test_m14_technical_engine.py).

## Failure guard

[P0] RULES MUST NOT let an unevaluable rule look like a calm one. A symbol skipped for warm-up, missing bars or NaN MUST appear in the skip report that OPS turns into a SYSTEM event, and MUST NOT change its stored state.
