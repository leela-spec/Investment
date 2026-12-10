# RUN-07: spec text aligned with RULINGS RL-01..RL-14; LEDGER measured state

Result: **RUN-07 OK 13/14.** RL-01 to RL-13 placed in full. RL-14 placed for 6 of 7 items; item #2 held (see Not placed). No code changed. Files edited: the 7 spec files named in the task and `LEDGER.md` (all under `05_blueprint/specs/chart-alerts/`). Each change was one replacement whose anchor occurred exactly once (script `/tmp/run07_edit.py`, outside the repo).

## Placement per ruling (file:line after edit)

| Ruling | Placed at |
|---|---|
| RL-01 | `price-feed.md:27` (R-PRICE-08: F-PRICE-03 partial, F-PRICE-02 all-NaN or no complete rows); `price-feed.md:82` (F-PRICE-02 row) |
| RL-02 | `line-source.md:87` and `:88` (domain rows, `trend`/`ray` from p1, `extended` every session); `line-source.md:90` (domain paragraph, replaces DF5 DEFAULT); `line-source.md:162` (§10 bullet, replaces DF5 DEFAULT); `line-evaluator.md:75` (domain of `L`) |
| RL-03 | `line-source.md:54` (`timeframe` `1D`); `line-source.md:142` (`expected_user_version` = 4); `line-source.md:143` (`daily_timeframe_value`); `line-source.md:155` (§10 VERIFY closed, `source` literal still VERIFY); `line-evaluator.md:154` |
| RL-04 | `price-feed.md:28` (R-PRICE-09: `complete` only when `bar_end <= now_utc - data_delay_allowance`); `price-feed.md:62` (`complete` field) |
| RL-05 | `line-source.md:24` (R-LINES-05, RUN-03b #6: other sources skipped, `replay-` excluded silently); `line-source.md:98` (F-LINES-01, #3); `line-source.md:101` (F-LINES-04, #3); `line-source.md:102` (F-LINES-05, #5: all-rows count, unusable-only case); `price-feed.md:83` (F-PRICE-03, #8: bars outside session dropped, reported partial) |
| RL-06 | `operations.md:156` (§7 test command). No spec field names a test command; placed in the OPS test section |
| RL-07 | `line-evaluator.md:30` (R-LINEEVAL-11: one indicator source, regression test); `line-evaluator.md:158` (§9: image pins `ta-lib==0.8.4`); `line-evaluator.md:163` (§10 VERIFY closed); `rule-evaluator.md:150` (§10 VERIFY closed) |
| RL-08 | `line-evaluator.md:23` (R-LINEEVAL-04: rows 2, 3, 5 on the forming bar; identical re-run changes nothing; RUN-03c #4 kept) |
| RL-09 | `price-feed.md:70` (`max_age_1h` 89 minutes); `price-feed.md:124` (`data_delay_allowance` 20 minutes); `line-source.md:145` (`lines_max_age` 6 hours); `line-evaluator.md:46` (`max_age_1h` 89, `data_delay_allowance` 20); `operations.md:136` (`max_age_1h` 89) |
| RL-10 | `event-store.md:28` (R-EVENTS-09: seven allowed `SYSTEM` keys, no others); `event-store.md:135` (§8 row); `operations.md:80` (lead sentence); `operations.md:84` to `:90` (context table: seven keys; `interval`, `failure_id`, `first_slot_utc`/`last_slot_utc`, `symbols_total` group removed) |
| RL-11 | `operations.md:22` (R-OPS-03: explicit `end` = today + 400 days); `operations.md:189` (image tag `ipos-alerts/ipos-watch:YYYY-MM-DD`) |
| RL-12 | `digest-sender.md:31` (R-DIGEST-12: dry-run file only on new events; keep newest 48, delete older) |
| RL-13 | `price-feed.md:28` (R-PRICE-09: calendar carries the OPS `end`); `line-evaluator.md:22` (R-LINEEVAL-03); `operations.md:22` (R-OPS-03: recomputed at start-up) |
| RL-14 | #3: `operations.md:30` (R-OPS-11(a)), `:102` (F-OPS-07, `DB_*` only), `:169` (T-OPS-08). #5: `operations.md:97` (F-OPS-02, two or more missed slots). #8: `event-store.md:94` (F-EVENTS-04, checked only with token), `:133` (`unsent_alarm_age` 3 hours). #9: `digest-sender.md:141` (3 attempts, 30 s). #11: `event-store.md:146` and `operations.md:231` (UTC-day dedupe). #14: `digest-sender.md:23` (R-DIGEST-04, image carries sender imports). **#2: not placed.** |

RL-05 keeps RUN-03b #3, #5, #6, #8 as reported. RL-08 keeps RUN-03c #4. RL-14 keeps RUN-04 #3, #5, #8, #9, #11, #14 as reported.

## Not placed

- **RL-14 #2** (RUN-04 #2, dry-run terminal state, "failure ids -> SKIPPED"): held. RL-15 (appended to `RULINGS.md` after this run's task text) overrides the failure-id case: steps run with failure IDs end `DEGRADED`, also in dry run. Code already follows RL-15 (`ops.py:250-257`). The terminal-state table in `operations.md` section 3 was not changed, so RL-14 is 6 of 7.
- **RL-15** (outside RL-01..RL-14, not in this task's scope): not placed. The `operations.md` section 3 terminal-state rows still say `SKIPPED` for "a step failed and no part was accepted (F-OPS-09)". Needs its own spec run; `FLOWS.md` is outside this run's file list.

## Code now disagrees with the ruling (spec states the ruling; code unchanged)

1. **RL-11 / RL-13 end date.** Ruling: `end` = today + 400 days, recomputed at start-up. Code: `price.py:35-37` `calendar_end()` returns first day of current UTC month + 400 days (RUN-05 gap 10). `ops.py:59` docstring says "rebuilt once per month". Code change needed.
2. **RL-10 SYSTEM context keys.** Ruling: only seven keys. Code: `events.py:94-98` accepts any `SYSTEM` key except forbidden names. Only `ops.py:172-174` (`sys_event`) enforces the seven. Code change needed in `events.py`.

## Unruled report items (not placed, not in scope)

- RUN-03b #9, #10, #11, #12, #13. RUN-03c #2, #5, #7, #8, #10. RUN-04 #1 (DF14 path: spec `data/exports/alert-digests/`, code `/app-data/alert-digests`), #6, #7, #10, #15.
- `to verify` constants with no ruling are unchanged: `max_age_1d`, `restate_tolerance`, `retry_policy`, `redownload_sessions`, `sqlite_busy_timeout`.

## LEDGER.md (dated 2026-12-09)

- Bottom line: line 14. State note: line 16 (tests: `tests/alerts` suite, 153 passed, RUN-05 §1).
- Module rows: `LEDGER.md:22` to `:28` (PRICE, LINES, LINEEVAL, RULES, EVENTS, DIGEST, OPS). TickView row: `LEDGER.md:29` (container healthy, 6 test drawings present, RUN-06 Part B).
- Built: yes for all eight rows. Tests: suite-wide 153 (RUN-05). RUN-08 later measured 153 passed, 1 failed of 154 (`tests/alerts/test_price.py::test_df12_skip_rule_on_real_config`, pre-existing: it expects 3 universe entries, the config now has 23). Reported here as a baseline failure, separate from introduced defects.
- Last real run: the live hourly run 19:05Z (per-step statuses as quoted in `RUN-08.prompt.md`), the startup run 19:08:50Z (`runs-out/RUN-08.md`), and RUN-05/RUN-06 command outputs.
- Commands and reports list: `LEDGER.md:31` to `:37`.
- Evidence gap recorded: `events.py:97-98` does not enforce the RL-10 key set (see above).
