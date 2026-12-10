---
type: Specification
id: IPOS-SPEC-ALERT-LINEEVAL-001
title: "LINEEVAL: line value and line state evaluation"
description: "Reads Line records and Bar rows, computes the line value per trading day, runs the approach, touch and cross state machine, and writes LineState and CHART_LINE events."
tags: [ipos, spec, chart-alerts, lineeval]
status: draft
version: "0.1.0"
as_of: 2026-12-09
upstream: [IPOS-SPEC-ALERT-LINES-001, IPOS-SPEC-ALERT-PRICE-001]
downstream: [IPOS-SPEC-ALERT-EVENTS-001]
---

# LINEEVAL: line value and line state evaluation

**Bottom line:** For each active line, LINEEVAL computes the line value for the current trading day, compares it with the hourly high, low and close, and moves the line through six states. A state change writes one `CHART_LINE` event. Stale or unusable inputs write no event and change no state. LINEEVAL never places an order.

## 1. Requirements [P0]

- **R-LINEEVAL-01** [P0] When OPS triggers a run (E12), LINEEVAL MUST evaluate every active `Line` (E04) of every symbol that has fresh bars.
- **R-LINEEVAL-02** [P0] LINEEVAL MUST compute the line value with the trading-day index formula in section 3 and MUST NOT use calendar seconds or log prices (INV-04, [DB9]).
- **R-LINEEVAL-03** [P0] LINEEVAL MUST map each anchor to a session index with the symbol's exchange calendar and MUST skip the line with F-LINEEVAL-02 only if an anchor inside the stored bar range is not a session. An anchor outside the stored bar range gets index `(n-1) + (anchor_time - last_bar_time)/86400`, with `n` = number of stored daily bars (mirror at the left edge: `(anchor_time - first_bar_time)/86400`), as TickView draws it. The symbol's calendar carries the explicit `end` of R-OPS-03 (RULINGS RL-13).
- **R-LINEEVAL-04** [P0] LINEEVAL MUST detect a touch from the high and low of `1h` bars since the line's cursor, including the forming bar. Rows 2, 3 and 5 of the state machine (touch and approach) may run on the forming bar; without a new complete `1h` close since `last_bar_ts`, only those rows run, so an identical re-run changes nothing (RULINGS RL-08; RUN-03c #4).
- **R-LINEEVAL-05** [P0] LINEEVAL MUST detect a cross only from the close of the newest `complete` `1h` bar beyond the break tolerance. A wick beyond the line with a close back inside MUST NOT cross.
- **R-LINEEVAL-06** [P0] If a symbol's bars exceed `max_age_1h` or its `Line` rows exceed `lines_max_age`, or PRICE reports it restated, then LINEEVAL MUST skip the symbol, MUST NOT change any state and MUST NOT emit a `CHART_LINE` event (F-LINEEVAL-01).
- **R-LINEEVAL-07** [P0] LINEEVAL MUST write the new `LineState` and insert the `Event` in one Postgres transaction.
- **R-LINEEVAL-08** [P0] LINEEVAL MUST apply at most one transition per line per run and MUST NOT synthesize intermediate events for skipped states.
- **R-LINEEVAL-09** [P0] On the first evaluation of a line, LINEEVAL MUST seed the state without an event (row `seed` in section 3).
- **R-LINEEVAL-10** [P1] If `geometry_hash` of a line changes, then LINEEVAL MUST reseed that line silently.
- **R-LINEEVAL-11** [P1] LINEEVAL MUST take ATR14, MA200 and RSI14 from `TechnicalEngine.compute_indicators(df_ohlcv, "daily")` over complete daily bars ([DB11]; `ipos/indicators/technical_engine.py`). One indicator source only: no second implementation of these indicators remains; the regression test compares `lineeval.indicators` with TA-Lib on the real NVDA fixture (RULINGS RL-07; RUN-05 §2).
- **R-LINEEVAL-12** [P1] If ATR14 is unavailable (warm-up short or NaN), then LINEEVAL MUST skip the symbol (F-LINEEVAL-05).
- **R-LINEEVAL-13** [P1] LINEEVAL MUST skip a line whose value is not finite or not above zero (F-LINEEVAL-04).
- **R-LINEEVAL-14** [P1] LINEEVAL MUST read thresholds from config and MUST fail at start-up unless `touch <= break < approach` holds for both the percent and ATR parts.
- **R-LINEEVAL-15** [P0] LINEEVAL MUST return the skipped symbols and lines with reasons to OPS in process. OPS writes the SYSTEM events.
- **R-LINEEVAL-16** [P0] LINEEVAL MUST produce at most one event per line, state and session ([event-store.md](event-store.md) R-EVENTS-15). A repeated transition to the same state within one session MUST update `LineState` silently and MUST increment the duplicate counter. This is intended: it stops repeat messages.
- **R-LINEEVAL-17** [P0] If a sloped line has `i1 = i2`, then LINEEVAL MUST reject the line, MUST NOT write a `LineState` or an event for it, and MUST return it to OPS for a SYSTEM event (F-LINEEVAL-03).

## 2. Input contract [P0]

| Field | Type | Unit | Source | Example |
|---|---|---|---|---|
| `Line` (all fields) | record | see [line-source.md](line-source.md) | LINES (E04) | sample missing |
| `Bar` `1h` rows with `ts_utc` after the line's cursor | rows | UTC, linear price | PRICE (E05), [price-feed.md](price-feed.md) | sample missing |
| `Bar` `1d` rows, `complete = true`, 300+ sessions | rows | UTC, linear price | PRICE (E05) | sample missing |
| `UniverseEntry.calendar` | str | `XNYS`, `XNAS`, `XETR` | PRICE | `XETR` |
| `max_age_1h`, `data_delay_allowance` | duration | PRICE config | PRICE | 89 minutes; 20 minutes (RULINGS RL-09) |

## 3. Output contract [P0]

`LineState` is owned here. Table `line_state`. Key: `line_id`. Idempotent: yes; a rerun on identical bars changes nothing. Max age: not applicable (current state; staleness is judged on the inputs, F-LINEEVAL-01).

| Field | Type | Unit | Derivation | Example |
|---|---|---|---|---|
| `line_id` | integer | `Line.line_id` | key | sample missing |
| `symbol` | text | Yahoo ticker | `Line.symbol` | `SAP.DE` |
| `state` | text | `CLEAR_ABOVE`, `CLEAR_BELOW`, `APPROACHING`, `TOUCHED`, `CROSSED_UP`, `CROSSED_DOWN` | state machine | `CLEAR_ABOVE` |
| `side` | text, null unless `APPROACHING` or `TOUCHED` | `ABOVE` or `BELOW` | price side of the line | `ABOVE` |
| `geometry_hash` | text | `Line.geometry_hash` | R-LINEEVAL-10 | sample missing |
| `level` | numeric | linear price | last computed value | sample missing |
| `last_bar_ts` | timestamptz | UTC | `ts_utc` of newest complete `1h` bar consumed (cursor) | sample missing |
| `state_changed_at`, `updated_at` | timestamptz | UTC | write time | sample missing |

Events written (E07): family `CHART_LINE`, `subject_id` = `line_id`, `price` = `C`, `level` = `L`, `context` = `close` (`C`), `MA200`, `RSI14`, `ATR14`. `session_date` = session `d`. Field rules: [event-store.md](event-store.md).

### Line value [P0]

For `d` = session date of the newest `1h` bar in the window, `i(x)` = ordinal of session `x` in the exchange calendar, `i1 = i(p1 session)`, `i2 = i(p2 session)`:

| Extension | Value `L(d)` |
|---|---|
| `FLAT_ALL` | `p1_price` |
| `FLAT_FROM_P1` | `p1_price` if `i(d) >= i1`; else no value, line not yet active |
| `SLOPED_ALL` | `p1_price + (p2_price - p1_price) * (i(d) - i1) / (i2 - i1)`, unclamped ([DB9], [C2 §3]) |

Domain of `L` by kind (RULINGS RL-02): `hline` and `extended` have a value in every session; `hray`, `trend` and `ray` have a value from the `p1` session onward, and `trend` and `ray` also between `p1` and `p2`. The domain follows `kind` (`lines.DOMAIN_DF5`), per [line-source.md](line-source.md) section 3; a session outside the domain has no value and the line is not active.

Anchor session: for `timeframe` = `daily_timeframe_value` the UTC date of the anchor time (daily bars sit at 00:00 UTC, [C2 §5]); `hline` needs no anchor. Window variables: `H` and `Lo` = max high and min low of `1h` bars with `ts_utc > last_bar_ts`; `C` = close of the newest complete `1h` bar.

Worked example. Index fraction only, no prices ([C2 §3] arithmetic): anchors Mon 2026-12-07 and Mon 2026-12-14 are 5 sessions apart. On Fri 2026-12-11 `(i(d) - i1) / (i2 - i1) = 4/5 = 80 %`; TickView's calendar-second math gives 4/7 = 57 %. The week has no exchange holiday: VERIFY against the calendar. Price example with real data: sample missing.

### State machine [P0]

Thresholds `A`, `T`, `B`, `Hy` from section 8, in price units at `L`. Mirror column applies when the price is below the line. First matching row wins, rows in the order shown.

| # | From (side ABOVE) | Condition | To | Emits | Mirror (side BELOW) |
|---|---|---|---|---|---|
| seed | no state | `C > L+A`; else `C < L-A`; else side by `C >= L` | `CLEAR_ABOVE`; `CLEAR_BELOW`; `APPROACHING` | no | same |
| 1 | `CLEAR_ABOVE` | `C < L-B` | `CROSSED_DOWN` | yes | `CLEAR_BELOW`: `C > L+B` to `CROSSED_UP` |
| 2 | `CLEAR_ABOVE` | `Lo <= L+T` and `C >= L-B` | `TOUCHED` | yes | `CLEAR_BELOW`: `H >= L-T` and `C <= L+B` |
| 3 | `CLEAR_ABOVE` | `Lo <= L+A` | `APPROACHING` | yes | `CLEAR_BELOW`: `H >= L-A` |
| 4 | `APPROACHING` | `C < L-B` | `CROSSED_DOWN` | yes | `C > L+B` to `CROSSED_UP` |
| 5 | `APPROACHING` | `Lo <= L+T` and `C >= L-B` | `TOUCHED` | yes | `H >= L-T` and `C <= L+B` |
| 6 | `APPROACHING` | `C > L+A+Hy` | `CLEAR_ABOVE` | no | `C < L-A-Hy` to `CLEAR_BELOW` |
| 7 | `TOUCHED` | `C < L-B` | `CROSSED_DOWN` | yes | `C > L+B` to `CROSSED_UP` |
| 8 | `TOUCHED` | `C > L+A+Hy` | `CLEAR_ABOVE` | no | `C < L-A-Hy` to `CLEAR_BELOW` |
| 9 | `CROSSED_DOWN` | `C > L+B` | `CROSSED_UP` | yes | `CROSSED_UP`: `C < L-B` to `CROSSED_DOWN` |
| 10 | `CROSSED_DOWN` | `C < L-A-Hy` | `CLEAR_BELOW` | no | `CROSSED_UP`: `C > L+A+Hy` to `CLEAR_ABOVE` |
| - | any | no row matches | unchanged | no | same |

The six states are `CLEAR_ABOVE`, `CLEAR_BELOW`, `APPROACHING`, `TOUCHED`, `CROSSED_UP`, `CROSSED_DOWN` ([DB10]). Rows 6, 8 and 10 return to `CLEAR_*` silently; row 9 is a reversal cross. The mirror of the touch rule from below is inferred from [RPT §2(d)], not stated there.

## 4. Failure modes [P0]

| ID | Condition | Detection | Action | Operator-visible |
|---|---|---|---|---|
| F-LINEEVAL-01 | Bars stale, lines stale, or symbol restated | PRICE max-age rule; `lines_max_age`; PRICE restated list | skip symbol; keep state and cursor; no event | SYSTEM event via OPS |
| F-LINEEVAL-02 | Anchor inside the stored bar range is not an exchange session | calendar lookup fails | skip line | SYSTEM event via OPS with `line_id` |
| F-LINEEVAL-03 | Sloped line with `i1 = i2` | index compare (R-LINEEVAL-17) | reject line | SYSTEM event via OPS |
| F-LINEEVAL-04 | `L` not finite or `L <= 0` (far extrapolation of a falling line) | value check | skip line | SYSTEM event via OPS |
| F-LINEEVAL-05 | ATR14 unavailable | NaN or warm-up flag from `TechnicalEngine` | skip symbol | SYSTEM event via OPS |

## 5. Process [P1]

| Step | Actor | Input | Output | Failure handling |
|---|---|---|---|---|
| 1 | `select_symbols` | lines, PRICE report | symbols to evaluate | F-LINEEVAL-01 |
| 2 | `indicators` | complete `1d` bars | ATR14, MA200, RSI14 | F-LINEEVAL-05 |
| 3 | `map_anchors` | `Line`, calendar | `i1`, `i2`, `i(d)` | F-LINEEVAL-02, 03 |
| 4 | `line_value` | extension, indices | `L` | F-LINEEVAL-04 |
| 5 | `window` | `1h` bars after cursor | `H`, `Lo`, `C` | F-LINEEVAL-01 |
| 6 | `transition` | state, `L`, bands, `H`, `Lo`, `C` | new state, emit flag | none |
| 7 | `commit` | state, event | `line_state`, `events` in one transaction | DB down: run fails loud |

## 6. Interfaces [P1]

Edges owned: E05 (read), E07. Edge E04 is consumed. Definitions: [INTERACTIONS.md](INTERACTIONS.md). Event insert API: [event-store.md](event-store.md).

## 7. Tests [P1]

Status: `proposed_unexecuted`. Adapted from [RPT §8.2], linear prices only; the log-channel, causality and schema-gate tests are not carried over. Real price samples do not exist yet: fixtures are `sample missing`.

| Test | Requirement | Fixture | Action | Semantic oracle | Negative control |
|---|---|---|---|---|---|
| T-LINEEVAL-01 | R-LINEEVAL-02 | `XNYS` sessions 2026-12-07 to 2026-12-14 (calendar), prices: sample missing | `L(2026-12-11)` | index fraction equals 4/5 | calendar-second fraction 4/7 is not accepted |
| T-LINEEVAL-02 | R-LINEEVAL-02 | `XETR` Easter and `XNYS` Thanksgiving spans, prices: sample missing | `L` per session across the holiday | equal `L` step per session, no calendar-day drift | line across a weekend only steps once per session |
| T-LINEEVAL-03 | R-LINEEVAL-09, 08 | sample missing (bars: cross, linger in `TOUCHED` for 5 runs, oscillate inside `Hy`, clear) | replay runs | exactly 1 `APPROACHING`, 1 `TOUCHED`, 1 `CROSSED_DOWN`; 0 on identical rerun | seed run emits 0 events |
| T-LINEEVAL-04 | R-LINEEVAL-04 | sample missing (`1h` close 3 % above the line, one bar low touched it) | run | `TOUCHED` emitted | same bars with low above `L+T` emit no `TOUCHED` |
| T-LINEEVAL-05 | R-LINEEVAL-05 | sample missing (wick below `L-B`, close above `L-B`) | run | no `CROSSED_DOWN` | close below `L-B` emits `CROSSED_DOWN` |
| T-LINEEVAL-06 | R-LINEEVAL-06 | sample missing (`XETR` bars lagged 90 minutes in open hours) | run | 0 `CHART_LINE` events; symbol in the skipped list | fresh bars evaluate |
| T-LINEEVAL-07 | R-LINEEVAL-01 | sample missing (100 symbols x 5 lines stored bars) | run | completes in under 2.0 s ([RPT §8.2] test 7) | none |
| T-LINEEVAL-08 | R-LINEEVAL-13 | sample missing (falling line extrapolated to `L <= 0`) | run | line skipped with F-LINEEVAL-04 | rising line evaluates |
| T-LINEEVAL-09 | R-LINEEVAL-10 | sample missing (`Line` with changed `geometry_hash`) | run | state reseeded, 0 events | unchanged hash keeps state |

## 8. Config and limits [P2]

Defaults from [DB10] and [RPT §2(d)]; all configurable; all to verify. Percent terms are percent of `L`; ATR terms are price units; the larger applies.

| Constant | Percent part | ATR14 multiple | Owner |
|---|---|---|---|
| `approach` (`A`) | 2.0 % | 0.75 | LINEEVAL |
| `touch` (`T`) | 0.3 % | 0.15 | LINEEVAL |
| `break` (`B`) | 0.5 % | 0.25 | LINEEVAL |
| `hysteresis` (`Hy`) | none | 0.25 | LINEEVAL |
| `daily_timeframe_value` | `1D` (RULINGS RL-03) | - | [line-source.md](line-source.md) |

## 9. Platform notes [P2]

`exchange_calendars` supplies sessions for `XNYS`, `XNAS`, `XETR` (install: VERIFY). All stored times are UTC; session dates are exchange-local (INV-05). `TechnicalEngine` uses TA-Lib (`talib`); the `ipos-watch` image MUST provide it and pins `ta-lib==0.8.4` (RULINGS RL-07).

## 10. Open items [P3]

- VERIFY: `exchange_calendars` installs on Python 3.12 and exposes `XNYS`, `XNAS`, `XETR` with holiday and early-close data ([DB14] marks the install unverified).
- RULED (RULINGS RL-07): the `ta-lib==0.8.4` wheel resolves for Python 3.12 (Linux wheel, RUN-05 §1) and the image installs it.
- VERIFY: XNYS has sessions on every weekday from 2026-12-07 to 2026-12-14.
- DEFAULT (owner review pending, ASSUMPTIONS DF6): the approach band is `max(2.0 % of L, 0.75 * ATR14)`; percent is percent of `L`.
- DEFAULT (owner review pending, ASSUMPTIONS DF7): a bounce (return from `TOUCHED` to `CLEAR_*`, rows 6, 8) is not reported in the first build.
- DEFAULT (owner review pending, ASSUMPTIONS DF7): a retest of the line from the far side after a cross is not reported in the first build.
- OPEN: a reseeded line (R-LINEEVAL-10) is silent even when the edit moves the line through price. Owner: owner.

## Traceability

[DB9], [DB10], [DB11]: [D0](../../research/2026-12-07-chart-level-alerting/findings/D0_spec_design_brief.md). [C2]: [C2_tickview_integration_surface.md](../../research/2026-12-07-chart-level-alerting/findings/C2_tickview_integration_surface.md). [RPT]: `deepresearch_report/Automated Chart-Structure Detection to Alert Pipeline.md` §2(d), §8.2 under `research/2026-12-07-chart-level-alerting/`.

## Failure guard

[P0] LINEEVAL MUST NOT turn stale, missing or unmappable input into "no event". Every skipped symbol or line MUST reach OPS with a reason, and a state change MUST NOT be committed without its event.
