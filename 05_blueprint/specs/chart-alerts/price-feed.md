---
type: Specification
id: IPOS-SPEC-ALERT-PRICE-001
title: "PRICE: price download and bar store"
description: "Reads the watch universe and Yahoo Finance OHLCV through yfinance, writes daily and hourly bars to Postgres table bars."
tags: [ipos, spec, chart-alerts, price]
status: draft
version: "0.1.0"
as_of: 2026-12-09
upstream: [IPOS-SPEC-ALERT-OPS-001]
downstream: [IPOS-SPEC-ALERT-LINEEVAL-001, IPOS-SPEC-ALERT-RULES-001, IPOS-SPEC-ALERT-OPS-001]
---

# PRICE: price download and bar store

**Bottom line:** PRICE reads `configs/alert_universe.yaml` and downloads `1d` and `1h` bars for the whole universe in one batched yfinance call per interval. It upserts `Bar` rows into `bars` and never fabricates a missing bar. It places no order and stores no holdings data.

## 1. Requirements [P0]

- **R-PRICE-01** [P0] When OPS triggers a run (E12), PRICE MUST load and validate `configs/alert_universe.yaml` before any download (E15).
- **R-PRICE-02** [P0] If an entry fails validation or the file is not valid YAML, then PRICE MUST abort the run with F-PRICE-05 and MUST NOT download a partial universe.
- **R-PRICE-03** [P0] PRICE MUST download each interval with one batched `yfinance` call covering all universe symbols, and MUST NOT pass a custom `requests.Session`, because yfinance builds its own `curl_cffi` Session with TLS impersonation and a plain `requests` Session is accepted but Yahoo may block it ([DB7], [RPT L8]).
- **R-PRICE-04** [P0] PRICE MUST request `auto_adjust=False`, so stored prices use the same basis as the TickView charts where the owner draws lines ([C2 §5]: TickView uses `auto_adjust=False`).
- **R-PRICE-05** [P0] PRICE MUST keep at least 300 daily sessions per symbol (MA200 and weekly RSI warm-up, [DB7]) and MUST backfill a symbol that has fewer.
- **R-PRICE-06** [P0] PRICE MUST fetch `1h` bars for the span since the last stored `1h` bar of each symbol, so a missed run does not lose intraday high/low.
- **R-PRICE-07** [P0] PRICE MUST upsert on key `(symbol, interval, ts_utc)` and MUST NOT create a second row for the same key.
- **R-PRICE-08** [P0] If a downloaded frame lacks a symbol, holds all-NaN `Open`, `High`, `Low`, `Close`, `Adj Close` and `Volume` columns for a symbol (the yfinance failure signal), or lacks a bar, then PRICE MUST keep that symbol's stored bars, MUST NOT forward-fill, interpolate or invent a bar, and MUST report the symbol to OPS as partial (F-PRICE-03), or as failed when its columns are all-NaN or it has no complete rows (F-PRICE-02) (RULINGS RL-01).
- **R-PRICE-09** [P0] PRICE MUST write `complete = false` for a bar that the exchange calendar shows as still forming, and MUST overwrite it on the next run. A bar is `complete` only when `bar_end <= now_utc - data_delay_allowance` (RULINGS RL-04). After each batched `1h` download PRICE MUST convert every symbol's timestamps to UTC (`tz_convert("UTC")`), MUST derive the bar end as start + 1 h clipped to the calendar close, and MUST derive `session_date` from the exchange calendar, not from the frame's wall-clock. The calendar MUST carry the explicit `end` of R-OPS-03 (RULINGS RL-13).
- **R-PRICE-10** [P0] PRICE MUST store `ts_utc` in UTC. For `1d` bars it MUST be 00:00 UTC of the session date, the TickView convention ([C2 §5]).
- **R-PRICE-11** [P1] When a re-downloaded overlap differs from stored bars beyond `restate_tolerance`, PRICE MUST overwrite with the new values and report the symbol as restated (F-PRICE-06).
- **R-PRICE-12** [P1] PRICE MUST return, in process to OPS, the lists of symbols updated, failed, restated and short of history, plus the row count. PRICE MUST NOT write `runs`; OPS owns `RunRecord`.
- **R-PRICE-13** [P1] PRICE MUST NOT write `in_holdings`, position, cash or order data into `bars`.
- **R-PRICE-14** [P2] PRICE MUST skip the intraday fetch for an exchange that is closed and past its post-close window, using the exchange calendar.

## 2. Input contract [P0]

`UniverseEntry` is owned here. One entry per watched instrument; 40-50 entries ([DB8]).

| Field | Type | Unit | Source | Example |
|---|---|---|---|---|
| `symbol` | str | Yahoo ticker | `alert_universe.yaml` | `SAP.DE` |
| `calendar` | str | exchange_calendars code: `XNYS`, `XNAS`, `XETR` | `alert_universe.yaml` | `XETR` |
| `name` | str | display name | `alert_universe.yaml` | `SAP` |
| `in_holdings` | bool | flag only, no amounts | `alert_universe.yaml` | `true` |

DEFAULT (owner review pending, ASSUMPTIONS DF12): `configs/alert_universe.yaml` holds a top-level `universe:` list. PRICE MUST treat an entry with `needs_owner_check: true` as skipped, MUST NOT download it, and MUST report all skipped entries in one SYSTEM line.

External input per symbol and interval: Open, High, Low, Close, Volume from `yfinance` (E01). Frame layout for a multi-ticker call: VERIFY (section 10).

## 3. Output contract [P0]

`Bar` is owned here. Table `bars`, Postgres `priv_ipos_alerts` ([DB6]). Key: `(symbol, interval, ts_utc)`. Idempotent: yes (upsert). Prices are linear (INV-04).

| Field | Type | Unit | Derivation | Example |
|---|---|---|---|---|
| `symbol` | text | Yahoo ticker | `UniverseEntry.symbol` | `SAP.DE` |
| `interval` | text | `1d` or `1h` | request interval | `1h` |
| `ts_utc` | timestamptz | UTC bar start | yfinance index converted to UTC after the batched download (a batched `1h` frame carries one common timezone); `1d`: 00:00 UTC of session date; bar end = start + 1 h clipped to calendar close | `2026-12-09 08:00+00` |
| `session_date` | date | exchange-local session date | exchange calendar, never the frame's wall-clock | `2026-12-09` |
| `open`, `high`, `low`, `close` | numeric | listing currency, unadjusted | yfinance, `auto_adjust=False` | sample missing |
| `volume` | bigint | shares (index: may be 0) | yfinance | sample missing |
| `complete` | boolean | bar closed per calendar and past `data_delay_allowance` (RULINGS RL-04) | R-PRICE-09 | `true` |
| `fetched_at` | timestamptz | UTC | download time | sample missing |
| `source` | text | fixed `yfinance` | constant | `yfinance` |

Max age (consumed by OPS and LINEEVAL):

| Interval | Staleness rule | Max age constant |
|---|---|---|
| `1h` | `lag = end(expected newest bar) - end(newest stored complete bar)`, clamped at 0; stale when `lag > max_age_1h` | `max_age_1h`: 89 minutes (RULINGS RL-09) |
| `1d` | same rule on daily bars after the session close | `max_age_1d`: to verify |

`expected newest bar` is the last bar the calendar shows complete at `now_utc - data_delay_allowance`. Constraint: `max_age_1h` MUST be below 90 minutes ([RPT §8.2] test 7 treats a 90-minute lag in open `XETR` hours as stale).

DEFAULT (owner review pending, ASSUMPTIONS DF8): during a session a `1h` lag of 90 minutes or more is stale (`max_age_1h` stays below 90 minutes, constraint above); a `1d` bar is stale when the complete `1d` bar of the last closed session does not exist before the next session opens (`max_age_1d`).

## 4. Failure modes [P0]

| ID | Condition | Detection | Action | Operator-visible |
|---|---|---|---|---|
| F-PRICE-01 | HTTP 429, timeout or exception from yfinance | zero-row frame (on HTTP 429 `yfinance.download` returns an empty frame and logs the error to the `yfinance` logger; it does not raise), or exception; PRICE treats a zero-row frame as failure and captures the `yfinance` logger | retry per `retry_policy`; keep stored bars; report all symbols failed | SYSTEM event from OPS once bars exceed max age; missing heartbeat |
| F-PRICE-02 | Empty frame for a symbol | all-NaN `Open`..`Volume` columns for the symbol (yfinance returns the failed symbol as present with all-NaN columns), or no complete rows for the symbol in the session window (RULINGS RL-01) | keep stored bars; report symbol failed | SYSTEM event (stale) |
| F-PRICE-03 | Partial frame: missing symbol, NaN OHLC row, or non-monotonic `ts_utc` | per-symbol row check and per-row NaN test on `Open`..`Volume` (PRICE reads no yfinance error attribute) | write valid rows only; bars outside a calendar session are dropped and reported here as partial (RULINGS RL-05; RUN-03b #8); report symbol partial | SYSTEM event if stale |
| F-PRICE-04 | Postgres unreachable | driver error on upsert | abort run; no partial commit per symbol | run fails loud; heartbeat absent |
| F-PRICE-05 | Universe YAML invalid | parse or field validation error | abort run before download | run fails loud; SYSTEM event if DB reachable |
| F-PRICE-06 | History restated (split or adjustment) | overlap differs beyond `restate_tolerance` | overwrite; report symbol restated; LINEEVAL emits no CHART_LINE event for it this run | SYSTEM event; owner must redraw lines (section 10) |
| F-PRICE-07 | Fewer than 300 daily sessions after backfill | row count per symbol | flag symbol short; RULES skips it | SYSTEM event |

## 5. Process [P1]

| Step | Actor | Input | Output | Failure handling |
|---|---|---|---|---|
| 1 | `load_universe` | YAML | `UniverseEntry` list | F-PRICE-05 |
| 2 | `plan_window` | entries, stored `bars`, calendar | per-symbol `start` for `1d` and `1h` | none |
| 3 | `download_batch` | symbols, interval, `start`, `auto_adjust=False` | frame | F-PRICE-01, F-PRICE-02 |
| 4 | `split_and_clean` | frame | per-symbol rows without NaN | F-PRICE-03 |
| 5 | `check_restatement` | new rows, stored overlap | restated symbol list | F-PRICE-06 |
| 6 | `flag_complete` | rows, calendar, `now_utc` | `complete`, `session_date` | none |
| 7 | `upsert_bars` | rows | `bars` | F-PRICE-04 |
| 8 | `report_to_ops` | lists, counts | in-process result | F-PRICE-07 |

## 6. Interfaces [P1]

Edges owned: E01, E02, E15. Definitions: [INTERACTIONS.md](INTERACTIONS.md). Run trigger E12 comes from OPS ([operations.md](operations.md)). `Bar` consumers: LINEEVAL (E05), RULES (E06), OPS.

## 7. Tests [P1]

Status: `proposed_unexecuted`. No real price sample is stored in the repo; every fixture is `sample missing` until a probe saves one.

| Test | Requirement | Fixture | Action | Semantic oracle | Negative control |
|---|---|---|---|---|---|
| T-PRICE-01 | R-PRICE-03, R-PRICE-07 | sample missing (batched `1d` frame, NVDA, SPY, SAP.DE, SIE.DE, ^GDAXI) | run twice on the same frame | row count equals distinct `(symbol, interval, ts_utc)`; second run adds 0 rows | frame with a duplicated timestamp still yields one row per key |
| T-PRICE-02 | R-PRICE-08 | sample missing (frame without SAP.DE) | run | SAP.DE rows unchanged; SAP.DE in the failed list; no filled bar | frame with all symbols present reports an empty failed list |
| T-PRICE-03 | R-PRICE-09 | sample missing (`1h` frame mid-session) | run, then rerun after close | forming bar stored `complete=false`, then overwritten `complete=true` | bar after session end is never `false` |
| T-PRICE-04 | R-PRICE-10 | sample missing (`SAP.DE` and `NVDA` `1d` frames) | run | each daily `ts_utc` is 00:00 UTC of its `session_date` | an intraday timestamp is not rewritten to midnight |
| T-PRICE-05 | R-PRICE-11 | sample missing (stored bars, then frame scaled by a split factor) | run | symbol in the restated list; stored rows replaced | identical overlap yields an empty restated list |
| T-PRICE-06 | R-PRICE-02 | `alert_universe.yaml` with `calendar: XXXX` | run | run aborts; zero downloads | valid file downloads |

## 8. Config and limits [P2]

| Constant | Value | Unit | Owner |
|---|---|---|---|
| `max_age_1h`, `max_age_1d` | DEFAULT (owner review pending, ASSUMPTIONS DF8): section 3 | duration | PRICE |
| `data_delay_allowance` | 20 (RULINGS RL-09; F1 observed XETR 20 min behind, [ASM F1]; Yahoo's table lists 15 min for XETRA and has no row for NYSE-listed equities) | minutes | PRICE |
| `restate_tolerance` | to verify | relative price difference | PRICE |
| `retry_policy` | to verify | attempts and wait | PRICE |
| `min_daily_sessions` | 300 | sessions | [DB7] |
| `redownload_sessions` (overlap window) | to verify | sessions | PRICE |
| Universe size | 40-50 | entries | [DB8] |

## 9. Platform notes [P2]

Runs inside `ipos-watch` (Python 3.12 container, [DB5]). Postgres at `postgres:5432` on `shared-db-net`, password from an env file outside Git ([C3 §2]). The Windows venv holds yfinance 1.7.0 and no Postgres driver ([C3 §6]); the container image installs one. The older `ipos/etl/yahoo.py` calls the raw Yahoo chart endpoint with `requests`; PRICE does not reuse it, because DB7 fixes `yfinance`.

## 10. Open items [P3]

- VERIFY: `yfinance` with `auto_adjust=False` returns split-adjusted and not dividend-adjusted `Close` ([RPT L8] states "daily bars split-adjusted", not checked).
- VERIFIED: on HTTP 429 `yfinance.download` returns an empty frame and logs the error to the `yfinance` logger only; 429, timeout and connection failure are indistinguishable in the frame. PRICE treats a zero-row frame as failure and captures the `yfinance` logger.
- VERIFY: frame column layout and per-symbol failure reporting of a multi-ticker `yfinance.download` at the pinned `yfinance` version.
- VERIFY: maximum lookback of `interval="1h"`; needed after an outage longer than the limit.
- VERIFY: Yahoo tolerates hourly polling of 40-50 symbols plus TickView chart polling from the same IP ([ASM A3]; [C2 integration table]).
- VERIFY: `1h` bar timestamps and the last partial bar of a session on `XETR`, `XNYS`, `XNAS`.
- OPEN: `yfinance` version to pin (probe used 1.7.0, [ASM F1]; [RPT L8] names 1.8.0). Owner: owner.
- DEFAULT (owner review pending, ASSUMPTIONS DF9): after a split PRICE reports the symbol restated (F-PRICE-06), OPS writes the SYSTEM event "check lines for <symbol>", and no stored line is rescaled; the owner redraws if needed.
- OPEN: Postgres driver choice. Owner: OPS.

## Traceability

[DB7], [DB8], [DB6], [DB5]: [D0](../../research/2026-12-07-chart-level-alerting/findings/D0_spec_design_brief.md). [C2]: [C2_tickview_integration_surface.md](../../research/2026-12-07-chart-level-alerting/findings/C2_tickview_integration_surface.md). [C3]: [C3_shared_infrastructure.md](../../research/2026-12-07-chart-level-alerting/findings/C3_shared_infrastructure.md). [ASM]: [ASSUMPTIONS.md](../../research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md). [RPT]: `deepresearch_report/Automated Chart-Structure Detection to Alert Pipeline.md` under `research/2026-12-07-chart-level-alerting/`.

## Failure guard

[P0] PRICE MUST NOT let a missing, empty or stale download look like "no new price". A symbol without fresh bars MUST reach OPS as failed, so the stale rule produces a visible SYSTEM event.
