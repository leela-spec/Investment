# RUN-05: RULES and one indicator source (critical path O4; RL-07, RL-12, RL-13)

Result: **RUN-05 OK 153/153.** RULES runs in the after-close slot (`rules=on` in the service schedule line); the four rules are seeded for NVDA, SAP.DE and ^GDAXI with no event.

## Files (line counts)

| File | Lines | Change |
|---|---|---|
| `ipos/alerts/rules.py` | 333 | new; owns `RuleState`, table `rule_state`, `run_rules`, `evaluate_symbol` |
| `ipos/alerts/lineeval.py` | 500 | numpy duplicates removed; `indicators()` reads `TechnicalEngine`; `bars_frame()`, `ENGINE` added |
| `ipos/alerts/price.py` | 258 | RL-13: `calendar(code, now=None)` uses the explicit end; `calendar_end()` |
| `ipos/alerts/ops.py` | 715 | `calendar_for` delegates to `price.calendar`; `rules` in `default_steps`; `rules_ran` false while a result says `retry`; `rule_state` in `TABLES` |
| `ipos/alerts/digest.py` | 308 | RL-12: dry-run file only after new events, newest 48 kept |
| `ipos/alerts/cli.py` | 170 | `rules-once [--seed]`, RULES line in the step print |
| `ipos/alerts/schema.sql` | 146 | `rule_state` table (no holdings, order, size or cash column) |
| `deploy/chart-alerts/ipos-watch/requirements.txt` | 48 | `ta-lib==0.8.4` |
| `deploy/chart-alerts/ipos-watch/Dockerfile` | 31 | `COPY ipos/indicators/` |
| `deploy/chart-alerts/ipos-watch/Dockerfile.dockerignore` | 13 | `!ipos/indicators/` |
| `tests/alerts/test_rules.py` | 476 | new, 24 test cases |
| `tests/alerts/test_lineeval.py` | 495 | TA-Lib comparison test added |
| `tests/alerts/test_price.py` | 260 | RL-13 test |
| `tests/alerts/test_digest.py` | 330 | 2 RL-12 tests |

## 1. pytest

Command: `uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt pytest tests/alerts`

```
153 passed in 16.91s
```

RUN-04 ended at 125 tests; no existing test was changed or weakened. `tests/test_m14_technical_engine.py` still passes (4 passed). No test skipped (the Postgres tests ran).

`ta-lib==0.8.4`: `uv pip install --dry-run --only-binary :all:` resolved it for Python 3.12 (Linux wheel), and the image installs it.

## 2. TA-Lib comparison (RL-07)

`test_lineeval_indicators_equal_talib_on_the_real_nvda_fixture` ran first against the old numpy functions: ATR14, MA200 and RSI14 matched TA-Lib at relative 1e-6 on every prefix of the real NVDA fixture from 200 bars to the end (every 25th prefix plus the full series, 14 checks). It passed, so the duplicates were removed. The same test stays as the regression test: it now compares `lineeval.indicators` (which reads `TechnicalEngine.compute_indicators`) with direct TA-Lib calls, and checks equality with the engine row.

## 3. Image, init-db, rules-once

`docker compose build ipos-watch` built `ipos-alerts/ipos-watch:2026-12-09`; `init-db` printed `init-db: schema applied`. First `rules-once` run (seeds, no event):

```
[RULES] status=OK failure_ids=- evaluated=12 seeded=12 transitions=0 skipped=0 events_inserted=0 events_ignored=0 retry=False
```

| Symbol | RULE-MA200 | RULE-MA50-200 | RULE-STOCH-ZONE (weekly) | RULE-RSI-WEEKLY |
|---|---|---|---|---|
| NVDA | NEGATIVE (2026-12-08) | WEAKER (2026-12-08) | OVERSOLD (week ending 2026-12-04) | BETWEEN (week ending 2026-12-04) |
| SAP.DE | POSITIVE (2026-12-09) | SUPPORTIVE (2026-12-09) | NEUTRAL (week ending 2026-12-04) | BETWEEN (week ending 2026-12-04) |
| ^GDAXI | POSITIVE (2026-12-09) | SUPPORTIVE (2026-12-09) | NEUTRAL (week ending 2026-12-04) | BETWEEN (week ending 2026-12-04) |

NVDA's newest complete bar is 2026-12-08 (Nasdaq had not closed at run time). The weekly rules show the last completed week because 2026-12-09 is a Wednesday (DF3). A second `rules-once` and a `rules-once --seed` both wrote 0 rows and 0 events.

## 4. Service

`docker compose up -d ipos-watch`, then `docker compose ps`: `ipos-alerts-ipos-watch-1  ipos-alerts/ipos-watch:2026-12-09  Up` and `tickview` healthy. The schedule line reads `rules=on sending=dry-run`. The start-up run logged `DIGEST_DRY_RUN_UNCHANGED` (RL-12 live): no new dry-run file because no event arrived since the last one.

## What each requested item does

- **Four rules, DF1-DF4:** daily MA200 (`C >= MA200` is POSITIVE), MA50 vs MA200 (equality keeps the stored state), weekly slow %K (14,3,3) from `STOCH_K`, weekly RSI14; strict thresholds; completed weeks only; one close, no confirmation days. Message texts are the catalogue table texts, tested for the action words and markdown characters.
- **Weekly bars:** `week_sessions` groups `sessions_in_range(first, Sunday of the last week)` by `to_period("W-SUN")`; last session = group maximum (proved on Good Friday 2026-04-03, week ends Thursday 04-02). A week whose last session is after the newest evaluated session is dropped.
- **Warm-up:** no state and no event while the symbol has under 300 daily bars or the rule's own timeframe has under its engine warm-up (200 daily, 17 weekly for stochastic, 15 weekly for RSI); F-RULES-01.
- **After-close evaluation:** the newest session counts only when its close is at least 20 minutes old (RL-04). A session still inside the delay sets `retry` and the OPS slot stays open, so the next hourly slot is the catch-up (tested: 21:05 Nasdaq run retries, 22:05 run completes).
- **RL-12 (digest.py):** tests `test_dry_run_writes_a_new_file_only_when_events_arrived_since_the_last_one` and `test_dry_run_keeps_the_newest_48_files_and_deletes_older_ones`.
- **RL-13 (price.py, lineeval.py):** `price.calendar` uses the same explicit end as OPS (`calendar_end`, first of the month plus 400 days); LINEEVAL calls `price.calendar`. Test `test_price_calendar_uses_the_explicit_end_of_ops` (same object as `ops.calendar_for`).
- **Tests (real fixtures):** per-rule state on the last bar against an independent pandas/numpy calculation (3 symbols); one event per transition against independently computed transitions (3 symbols, ^GDAXI has 4 MA200 plus weekly changes); a stepwise per-session replay equals one catch-up run; no event during warm-up; partial week excluded (and a test that the partial week would change the RSI value); weekly rules do not write on a Wednesday and do on the Friday; incomplete bar keeps the cursor (F-RULES-02); re-run writes no row and no event (Postgres); seed-only never emits; the OPS hook.

## Spec gaps (specs not edited)

1. **`rules-once --seed` is not defined in a spec.** Implemented: seed only the rules without a state, evaluate nothing else, emit nothing. Without `--seed` the command is a normal evaluation (it seeds too, which is the "first run seeds" behaviour).
2. **Weekly seed point.** The seed rule (R-RULES-05) and R-RULES-07 conflict on a mid-week first run. Implemented: a weekly rule seeds at the newest completed week-end, so it has a state at once and evaluates again on that week's last session.
3. **Per-rule cursor.** `RuleState.last_session_date` is per `(symbol, rule_id)`, so a weekly rule's cursor is a week-end session and a daily rule's is the newest session. R-RULES-01 says "once per `(symbol, rule_id, D)`" and fits this; the "max age" sentence for weekly rules ("one completed week") is not enforced as a separate check.
4. **`min_history_sessions` scope.** Applied as the symbol's count of complete daily bars up to the newest evaluated session (not the count at an older catch-up point), plus the engine warm-up of the rule's own timeframe.
5. **`inputs` content.** Stored per rule (the inputs of that rule only, 4 decimals), not the five-key set in section 3. Event `price` for weekly rules is the daily close of the evaluated session (equals the weekly close).
6. **F-RULES-02 and the data delay.** The spec does not say what happens in the 20 minutes after a close. Implemented: no finding; the result carries `retry` and OPS sets `rules_ran` false so the catch-up slot (R-OPS-03 c) fires on the next hour. Without this, the 21:05 US run would mark RULES as done on stale data. Retry applies for 6 hours after the close.
7. **Stale set (R-OPS-06).** OPS passes the stale set (it is mainly 1h staleness); RULES skips those symbols silently, as the spec says, even though its own input is the 1d bar. A symbol whose 1h feed is stale for days gets no rule evaluation until it recovers (the cursor catches up in ascending order afterwards).
8. **Missing middle bar.** A missing daily bar for an older pending session stops that rule at the gap (cursor stays, F-RULES-02 every run); the spec has no rule for a permanently missing bar.
9. **F-RULES-02 finding count.** One finding per symbol and session (rules listed in its context), not one per rule.
10. **Calendar end (RL-13) formula.** OPS and PRICE share `first of current month + 400 days`, not literally `today + 400`; the end is never less than 369 days ahead.
11. **TA-Lib version.** The Windows venv holds 0.7.1 and the engine metadata says `talib-0.7.1`; the image pins `ta-lib==0.8.4` (newest wheel for Python 3.12). The `version` string in `compute_indicators` metadata therefore reads `talib-0.7.1` inside the image; the engine file was not changed. The comparison against old numpy code and independent pandas code held at 1e-6.
12. **Test helper note.** `tests/alerts/conftest.py` reads `~/.config/ipos-alerts/ipos-alerts.env` for `DB_*` keys (existing behaviour); this run did not open that file.
