# RUN-03c report: LINEEVAL, EVENTS, ipos-watch container, first real pass

Result: RUN-03c OK 72/72 bars=2412 (1d=2286, 1h=126 stored in Postgres `priv_ipos_alerts`).

## Files (lines)

| File | Lines | Change |
|---|---|---|
| ipos/alerts/lineeval.py | 498 | new |
| ipos/alerts/events.py | 166 | new |
| ipos/alerts/cli.py | 114 | new |
| ipos/alerts/schema.sql | 117 | `line_state` + final `events` + trigger (placeholder replaced) |
| ipos/alerts/lines.py | 246 | RL-03: `EXPECTED_USER_VERSION = 4`, `DAILY_TIMEFRAME = "1D"` |
| ipos/alerts/price.py | 244 | RL-04: `DATA_DELAY_ALLOWANCE` 20 min, `complete` uses `now - allowance` |
| ipos/alerts/models.py | 107 | `StepResult.inserted`, `.ignored` |
| tests/alerts/test_lineeval.py | 467 | new (18 tests) |
| tests/alerts/test_events.py | 144 | new |
| tests/alerts/conftest.py | 159 | `user_version=4` in the TickView DB helper; `pg` fixture (throwaway schema on real Postgres) |
| tests/alerts/test_price.py, test_lines.py | +11, +4 | RL-04 and RL-03 tests |
| deploy/chart-alerts/ipos-watch/Dockerfile | 24 | new |
| deploy/chart-alerts/ipos-watch/Dockerfile.dockerignore | 7 | new (context = repo root; only copied paths are sent) |
| deploy/chart-alerts/compose.yaml | 45 | service `ipos-watch`, external network `shared-db-net` |
| ~/.config/ipos-alerts/ipos-alerts.env | - | created (700/600); DB_PASSWORD copied unseen, TELEGRAM_* empty |

## Pytest

`uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt pytest tests/alerts`

```
72 passed in 5.33s      (0 skipped, 0 failed)
```

Coverage asked for: line value on 3 dates across a weekend (sloped line from two real SAP.DE closes; calendar-day negative control); anchor beyond the last bar (+7 days = index `last+7`, session-based negative control) and before the first bar; every state transition once (APPROACHING, TOUCHED, CROSSED_DOWN, CROSSED_UP; clear silent); identical re-run inserts and changes nothing; same-state repeat in one session is silent and counted (`ignored`); hysteresis (0 changes with spec Hy, >=3 flips with Hy=0); wick touch and wick-below-break without cross; forming bar touches but never crosses; stale symbol (lag 120 min, OPS stale set) writes nothing, fresh control evaluates; geometry change reseeds silently; F-LINEEVAL-02/03/04/05; state-machine table incl. mirrors; EVENTS T-EVENTS-01..08 on real Postgres (trigger, rollback, mark_sent, purge, order).
Real data: all daily and hourly bars come from the existing real fixtures. Scenario tests keep the real bar timestamps and sessions and set OHLC relative to the line level and its bands: those prices are SYNTHETIC (stated in the test module). Drawings are synthetic.

## Container steps

Build: `docker compose build ipos-watch` OK (image `ipos-alerts/ipos-watch:dev`).

Step 3, `init-db`:
```
init-db: schema applied
```

Step 4, `run-once`:
```
universe: 23 entries skipped (needs_owner_check): AMD, MU, PANW, SOFI, PLUG, TEM, KC, CMPS, IREN, LITE, NBIS, KPTI, BE, PBR, KNTK, NVO, BMNR, ALV.DE, MUV2.DE, MUX.DE, KTA.DE, DR0.DE, 4GLD.DE
[PRICE] status=OK failure_ids=- rows=2412 updated=3 failed=0 short=0
[LINES] status=OK failure_ids=- lines=0 skipped=0 removed=0
[LINEEVAL] status=OK failure_ids=- evaluated=0 seeded=0 transitions=0 skipped=0 events_inserted=0 events_ignored=0
bars stored: 1d=2286, 1h=126
```
LINES opened the real TickView volume read-only with `user_version` 4 (RL-03) and found 0 drawings.

Step 5, `check-lines`:
```
no active lines
```

## Bars stored per interval (Postgres, after step 4)

| Symbol | 1d (complete) | 1h (complete) |
|---|---|---|
| ^GDAXI | 765 (765) | 45 (45) |
| NVDA | 756 (755) | 36 (35) |
| SAP.DE | 765 (765) | 45 (45) |
| Total | 2286 | 126 |

Only the 3 confirmed universe entries download; 23 entries are skipped (`needs_owner_check`, DF12). `events` and `line_state` are empty; trigger `events_guard_update` exists; no leftover test schema (`t_*` count 0).

## Spec gaps and deviations (specs not edited)

1. R-LINEEVAL-11: `TechnicalEngine` needs TA-Lib and `ipos/indicators`, absent from the image (copy rule: only `ipos/__init__.py`, `ipos/alerts/`). `lineeval.indicators` reimplements ATR14, MA200, RSI14 with TA-Lib's definitions (Wilder seeded with the simple mean); tested against an independent pandas computation (rel 1e-4/1e-3). Not cross-checked against TA-Lib itself. Decision needed: vendor the indicator code or add TA-Lib to the image.
2. R-LINEEVAL-03: `(n-1)` in the beyond-range formula is implemented as the calendar ordinal of the last stored bar relative to the first; identical when no stored session is missing, correct when one is.
3. Stale constants are "to verify": `max_age_1h` = 75 min (must be < 90, above one missing bar of 60 min), `lines_max_age` = 6 h, `data_delay_allowance` = 20 min. `max_age_1d` is not applied (no 1d stale rule in LINEEVAL; spec lists none).
4. State machine gate (not in the table): without a new complete 1h close only rows 2, 3 and 5 (touch/approach on the forming bar's extremes) run. Without it an identical re-run flips a `TOUCHED` line to `CLEAR_*` and back. This keeps "a rerun on identical bars changes nothing" (section 3) true.
5. The spec has no field for the event `observed_at`; code uses the run time. `session_date` for CHART_LINE = session date of the newest 1h bar.
6. R-EVENTS-09: SYSTEM `context` keys are "defined by OPS" (undefined). EVENTS accepts any key except names matching position/holding/cash/broker/order/size/quantity/shares/amount/balance. OPS must define the list.
7. R-EVENTS-12: `purge_sent` clamps the limit to at least 2 days (current and previous session_date); `retention_days` unset deletes nothing.
8. Dockerfile also copies `configs/alert_universe.yaml` (the universe loader needs it; the task listed only `ipos/`). A `Dockerfile.dockerignore` limits the repo-root build context.
9. `exchange_calendars` default calendar ends 2027-12-09 (`price.calendar`). R-OPS-03 requires an explicit `end` in the OPS run; not set here.
10. `run-once` passes no OPS stale set (OPS is a later run); LINEEVAL applies its own 1h lag rule. SYSTEM events from findings are not written (OPS owns them); findings print to stdout only.
11. Image tag `ipos-alerts/ipos-watch:dev` is a placeholder; pin it with the build ref in the OPS run.
