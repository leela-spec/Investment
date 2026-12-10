# RUN-17a report: visible failures and robust runs

Result: 9 of 9 findings done. Pytest 630 passed of 630 (baseline before the run: 609; this run added 21 tests, changed none to a weaker form).

## Findings

| Finding | Done | Where | Evidence |
|---|---|---|---|
| F03 gap events | yes | `ipos/alerts/ops.py` `record_dropped_slot` (:743), `record_reconnect` (:762), `serve` (:783); test `tests/alerts/test_ops.py` `test_serve_drops_a_slot_handled_more_than_90_minutes_late` (:503) | The test now asserts the events `F-OPS-02:slot:2026-12-09T12:25Z` and `...13:25Z` (context check F-OPS-02), their text in the next dry-run digest file, and `digest_id IS NULL` (dry run). New tests: a gated Saturday slot writes no event; a DB outage (2 failed connects) writes `F-OPS-02:db:2026-12-09T12:00Z` that appears in the digest; the loop guard writes `F-OPS-09:loop:ImportError`. Command: `pytest tests/alerts/test_ops.py` all pass. A dropped heartbeat writes `F-OPS-04:<date>`. |
| F04 timeouts and deadline | yes | `db.py:18-39` (`connect_timeout=10`, `statement_timeout=60000`, `idle_in_transaction_session_timeout=120000`, `application_name`, keepalives on every connection); `ops.py:51,70,641` (20 min deadline via SIGALRM, `RunDeadlineExceeded`, DEGRADED + `F-OPS-09:deadline` SYSTEM event); `price.py:33,90` (`timeout=15`) | `test_run17a.py`: `test_every_postgres_connection_gets_timeouts_and_keepalives`, `test_yahoo_download_gets_a_timeout`, `test_run_deadline_ends_a_hanging_step_as_degraded_with_a_system_event` (a step sleeping 30 s ends in under 10 s with state DEGRADED, event with step LINES, no RUNNING record, connection and lock usable afterwards). Healthcheck left for RUN-11. |
| F07 getMe probe | yes | `digest.py:279` `probe_bot`; `ops.py:584` (start-up body); `ops.py:728` (service ctx only) | Tests: ok / 401 / ok=false / network error (token and bot URL never in the text); no call without a token; start-up with a failing probe writes `F-DIGEST-02:getMe` SYSTEM event, dry run never calls the probe. Not run live: no Telegram call was made. |
| F08 TickView guards | yes | `lines.py` `diff_snapshot` (all-foreign guard, F-LINES-05 text), `fib_levels` (options unreadable, F-LINES-06), `parse_validate` | Tests: renamed `source` keeps the snapshot (`F-LINES-05`, 2 lines kept) with a negative control; 5 unreadable-options cases skip the drawing; valid fib and NULL options still work; contract test `test_contract_pinned_tickview_schema_satisfies_check_schema_and_matches_the_test_copy` builds the schema from `05_blueprint/research/2026-12-07-chart-level-alerting/sources/web-2026-12-09/tickview-code/02_storage_schema_cache_py.md` (CREATE TABLE, index, four ALTERs), runs `check_schema` and `run_lines`, and compares the conftest hand copy column by column. `user_version 4` is not in that excerpt (it is in E1 V1 C02, `cache.py:282`); the test sets it from `lines.EXPECTED_USER_VERSION`. |
| F09 LINEEVAL isolation | yes | `lineeval.py:419` `_evaluate_symbol`, `:32` `SYMBOL_ERRORS`, `:490` handler, finding `F-LINEEVAL-06` | `test_one_failing_symbol_does_not_starve_the_others`: NVDA raises, SAP.DE is still evaluated, status DEGRADED. Spec gap: `F-LINEEVAL-06` is not yet in line-evaluator.md. |
| F12 latency | yes | `ops.py:39` `SLOT_MINUTE = 25`; `operations.md:176` (one edit); RULINGS RL-23 | Schedule tests in `test_ops.py` moved to minute 25 (day schedules, half days, weekend projection, `next_job`, missed slots, serve order); `grep -n "minute 25" operations.md` prints line 176. Container log: `next_slots=2026-12-10T10:25Z:IN_SESSION...`. |
| F17 logfmt | yes | `ipos/alerts/logfmt.py`; `ops.py` and `digest.py` import it (`_log` copy deleted) | `test_logfmt_quotes_free_text_and_keeps_plain_values_bare` (round trip of a quoted value with quotes and newline) and `test_ops_and_digest_share_the_one_log_helper`. Container log shows `detail="universe: 3 entries skipped ..."` quoted. |
| F19 excepts | yes | `models.py` `COMPUTE_ERRORS`; `ops.py` `STEP_ERRORS`, `DB_FAILURES`, `_close_quietly`; `digest.py`, `price.py:94`, `rules.py:1328,1349,1362`, `cli.py` | `grep -rn "except Exception" ipos/alerts --include=*.py` prints only the OPS loop guard (`ops.py:840`, plus one docstring mention at :66); `uv tool run ruff check --select BLE001,S110,S112 ipos/alerts` prints `All checks passed!`. The loop guard logs `LOOP_ERROR` and writes an `F-OPS-09:loop:<type>` SYSTEM event (tested). Both try/except/pass blocks now log `CLOSE_FAILED`. |
| F20 outbox retention | yes | `digest.py:41,255` `OUTBOX_KEEP = 5000`, `trim_outbox` (atomic replace), called by `write_outbox` | `test_outbox_keeps_the_newest_5000_lines`: 5,003 lines become 5,000, oldest three dropped. |

## Pytest

Command: `uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt --with jinja2 pytest tests/alerts -q -rs -p no:cacheprovider`

Result: all 630 tests passed, no skips (the 65+ `pg` tests ran against Postgres), runtime `real 4m36.656s`. (`-q` printed dots without a summary line; the count comes from `--collect-only`: 630.)

## Docker

`docker compose build ipos-watch` built `ipos-alerts/ipos-watch:2026-12-09`; `init-db` printed `init-db: schema applied`; `up -d ipos-watch` recreated the container. Log tail after 40 s:

```
SCHEDULE run_id=- calendars=XETR,XNAS,XNYS rules=on sending=dry-run next_slots=2026-12-10T10:25Z:IN_SESSION:XETR+XNAS+XNYS;2026-12-10T11:25Z:IN_SESSION:XETR;...;2026-12-10T14:25Z:IN_SESSION:XETR next_heartbeat=2026-12-10T17:00:00+00:00
UNIVERSE run_id=- detail="universe: 3 entries skipped (needs_owner_check): NBIS, KPTI, NVO"
RUN_START run_id=cb058a95-7df8-4d26-a37d-2a6e5f645a10 job=startup scheduled_for=- exchanges_due=-
DIGEST_DRY_RUN_UNCHANGED run_id=cb058a95-... events=6 file=/app-data/alert-digests/2026-12-10T09-30-52Z.md
RUN_END run_id=cb058a95-... job=startup state=SUPPRESSED failures=-
```

## Notes and follow-ups (not done, outside the task)

- `operations.md` lines 16, 110 and 127 still say "minute 05" (one exact edit was allowed); align in the batched spec run. `F-LINEEVAL-06` and `F-OPS-09:deadline` need spec rows.
- The post-close window is 30 minutes: with slot :25, an XETR-only day has no slot after the 16:30Z close (17:25 is 55 minutes later). The old :05 slot had the same gap (17:05 = 35 minutes).
- Dropped-slot events are written only for slots that would have run; gated hours stay silent.
- The all-foreign guard also holds the snapshot when the owner deletes every universe drawing but keeps a non-universe one; the SYSTEM line appears once per day until a universe drawing exists.
- The external dead-man ping, the real-token `digest-once`, the healthcheck and compose hardening are RUN-D/RUN-11 items and untouched. No Telegram message or getMe was sent.
