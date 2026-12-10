# RUN-04: DIGEST and OPS, service running (critical path O3 + O5)

Result: **RUN-04 OK 125/125.** DIGEST runs in dry-run mode (token empty); the service `ipos-alerts-ipos-watch-1` is `Up` with `restart: unless-stopped`.

## Files (line counts)

| File | Lines | Change |
|---|---|---|
| `ipos/alerts/digest.py` | 273 | new; owns `digests` |
| `ipos/alerts/ops.py` | 721 | new; owns `runs`, scheduler, stale check, heartbeat, start-up checks |
| `ipos/alerts/cli.py` | 145 | `serve`, `digest-once`, `heartbeat-now` added |
| `ipos/alerts/schema.sql` | 131 | `runs` placeholder replaced by final text plus two indexes; `digests` added |
| `ipos/alerts/db.py` | 35 | `db_settings_check()` (F-OPS-07, key names only) |
| `ipos/alerts/lineeval.py` | 498 | one line: `max_age_1h` 75 -> 89 minutes (RL-09) |
| `tests/alerts/test_digest.py` | 286 | new, 16 tests |
| `tests/alerts/test_ops.py` | 502 | new, 37 test cases (parametrized) |
| `deploy/chart-alerts/compose.yaml` | 49 | `serve`, `restart: unless-stopped`, volume `ipos-alerts-data:/app-data`, image tag `2026-12-09` (RL-11), `BUILD_REF` |
| `deploy/chart-alerts/ipos-watch/Dockerfile` | 30 | copies `ipos/export`, `config`, `aggregate`, `etl`, `econ_calendar.py`; creates `/app-data/alert-digests` owned by `ipos` |
| `deploy/chart-alerts/ipos-watch/Dockerfile.dockerignore` | 12 | allow-list extended |
| `deploy/chart-alerts/ipos-watch/requirements.txt` | 46 | +10 pins (duckdb, jsonschema, pydantic and their dependencies) |

Reason for the image and requirements change: `send_telegram_message` must be reused by import (R-DIGEST-04), and `ipos/export/telegram.py` imports `ipos.export.snapshot`, which imports duckdb, jsonschema, pydantic and four more `ipos` packages. `ipos/export/telegram.py` itself is unchanged.

## 1. pytest

Command: `uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt pytest tests/alerts`

```
125 passed in 12.21s
```

Before RUN-04 the suite held 72 tests (53 new). No existing test was weakened. Test coverage requested by the task:

- Layout and grouping: `test_layout_and_grouping_follow_the_literal_template`, `test_no_system_event_omits_the_section_and_counts_two`.
- Split: exactly 3,900 characters gives 1 part; 3,901 gives 2 parts, each at most 3,900, at symbol boundaries.
- Dry run writes a file and keeps events unsent; a later real send sends them.
- A 2xx marks events sent, a non-2xx (500, 400) keeps them unsent; part 2 failure keeps part 1 marked.
- Slots: normal US+XETR day (08:05 to 21:05 UTC), US half day with XETR open (to 18:05), US half day with XETR closed (15:05 to 18:05), Saturday gated, RULES catch-up slot.
- Overlap lock: a second Postgres session holds the advisory lock; the run is `SKIPPED` with F-OPS-03 and no module is called; a free lock runs.
- Missed-run detection (3 slots missed -> F-OPS-02 with first and last slot; 1 slot -> none), crash record (F-OPS-05), missing heartbeat dates (F-OPS-04).
- Heartbeat at 18:00 Berlin across 2026-10-25 and 2027-03-28; sent with no other event; second run adds 0 events.
- Seven run kinds (start-up, sent, suppressed, failed digest, failed steps, aborted body, heartbeat) all end in exactly one terminal state; a second close is refused.

## 2. Build and init-db

`docker compose build ipos-watch` built `ipos-alerts/ipos-watch:2026-12-09`. `init-db` printed `init-db: schema applied`.
Token check (booleans only): `token_set False chat_set False`, so no real message could be sent.

## 3. heartbeat-now and digest-once

```
heartbeat-now: OPS-HEARTBEAT inserted=1 duplicates_ignored=0 (send with digest-once)
2026-12-09T18:30:26Z DIGEST_DRY_RUN run_id=aff08a7d-... parts=1 events=1 file=/app-data/alert-digests/2026-12-09T18-30-26Z.md
digest-once: status=DRY_RUN events=1 parts_sent=0/1 failure_ids=-
```

Dry-run digest file `/app-data/alert-digests/2026-12-09T18-30-26Z.md` (volume `ipos-alerts_ipos-alerts-data`):

```
DRY_RUN: not sent (TELEGRAM_BOT_TOKEN is empty); 1 events stay unsent and go out with the first real send.

IPOS alerts 2026-12-09 19:30 Berlin | 1 events

SYSTEM (1)
- heartbeat: 3 symbols, 0 active lines, 0 stale, last run none (19:30)

Information only. IPOS places no orders.
```

The universe has 3 active symbols (NVDA, SAP.DE, ^GDAXI) and 23 entries marked `needs_owner_check` (skipped, DF12).
The service start-up in step 4 wrote a second dry-run file (`2026-12-09T18-30-38Z.md`) for the same unsent event.

## 4. Service

`docker compose ps` after 60 s: `ipos-alerts-ipos-watch-1  ipos-alerts/ipos-watch:2026-12-09  Up About a minute` (`tickview` stays healthy). Last log lines:

```
SCHEDULE calendars=XETR,XNAS rules=off sending=dry-run next_slots=... next_heartbeat=2026-12-10T17:00:00+00:00
UNIVERSE detail=universe: 23 entries skipped (needs_owner_check): AMD, MU, PANW, ... 4GLD.DE
RUN_START run_id=95757038-... job=startup
DIGEST_DRY_RUN run_id=95757038-... parts=1 events=1 file=/app-data/alert-digests/2026-12-09T18-30-38Z.md
RUN_END run_id=95757038-... job=startup state=SUPPRESSED failures=-
```

`runs` holds one row: `startup`, `SUPPRESSED`, `finished_at` set (read-only `select` through the shared Postgres container).

### Next 5 scheduled slots computed by the service (UTC)

| Slot | Reason | Exchange |
|---|---|---|
| 2026-12-09 19:05 | IN_SESSION | XNAS |
| 2026-12-09 20:05 | IN_SESSION | XNAS |
| 2026-12-09 21:05 | POST_CLOSE | XNAS |
| 2026-12-10 08:05 | IN_SESSION | XETR |
| 2026-12-10 09:05 | IN_SESSION | XETR |

Next heartbeat: 2026-12-10 17:00 UTC (18:00 Berlin). RULES catch-up is off (`rules=off`): RULES does not exist until RUN-05.

## Not verified

- The first live hourly run (real Yahoo download through `default_steps`) happens at 19:05 UTC; only stubs and recorded fixtures ran in tests. PRICE, LINES, LINEEVAL ran live earlier through `run-once` (RUN-03).
- No real Telegram send (no token): T-DIGEST-09 and O3 final proof wait for the owner token.
- Backup (R-OPS-14, F-OPS-08), T-OPS-07 (compose static check) and T-OPS-09 are outside this run.

## Spec gaps (specs not edited)

1. **DF14 path and bookkeeping.** `digest-sender.md` R-DIGEST-12 names `data/exports/alert-digests/`; the task names `/app-data/alert-digests` (named volume). Followed the task. The spec says "one `digests` row per part accepted by Telegram", so a dry run writes no row; the file carries the `DRY_RUN` marker.
2. **Terminal state of a dry run** is undefined. Implemented: no failure id -> `SUPPRESSED`; failure ids -> `SKIPPED`.
3. **R-OPS-11(a) / T-OPS-08 versus DF14.** The spec refuses to start without the key name `TELEGRAM_BOT_TOKEN`; DF14 says an empty token means dry run. Implemented: only missing `DB_*` keys refuse to start (F-OPS-07); absent or empty `TELEGRAM_*` means dry run.
4. **SYSTEM `context` keys.** `operations.md` section 3 lists `symbols, interval, failure_id, first_slot_utc, ...`; RL-10 lists `check, symbols, count, since, step, failure_ids, run_id`. Followed RL-10; `sys_event` rejects other keys.
5. **F-OPS-02 threshold.** "Gap larger than one scheduled run" implemented as two or more missed run slots (one missed slot after an ordinary restart raises nothing).
6. **RULES catch-up (R-OPS-03 c)** needs a source for "RULES evaluated". Implemented as `max(runs.finished_at) where rules_ran`; with no RULES step installed the catch-up is off.
7. **1d stale rule (DF8)** implemented as: the complete daily bar of the session before the current or last-opened session must exist.
8. **`unsent_alarm_age`** is "to verify"; set to 3 hours, and the F-EVENTS-04 check is skipped while the token is empty (every event stays unsent by design).
9. **`send_attempts` / `retry_wait_s`** are "to verify"; set to 3 and 30 s.
10. **R-DIGEST-13 versus the `digests` key.** One row per part with `digest_id` as primary key means each part gets its own `digest_id`; no field groups the parts of one trigger.
11. **Dedupe versus transitions.** `event_id` uses the UTC date, so STALE -> FRESH -> STALE inside one UTC day loses the second STALE; F-OPS-03 appears once per day (matches the spec text "once per day").
12. **Hourly dry-run files.** While events stay unsent in dry-run mode, each hourly run with unsent events writes a new, growing file; the spec has no retention for `alert-digests`.
13. **Calendars outside OPS.** `price.calendar` and so `lineeval` still use the library default `end` (RL-11 covers OPS only); both raise `DateOutOfBounds` after about one year of uptime.
14. **Image weight.** The sender reuse pulls duckdb, jsonschema, pydantic and the holdings-related `ipos` packages (code only, no data) into the alert image. A small standalone sender module would remove this; not done (task forbids changing `telegram.py`).
15. **`heartbeat-now` and `digest-once`** write no `RunRecord` (they are not scheduler runs); `heartbeat-now` writes the event only, so step 3 produced exactly one dry-run file.
16. **Env file handling.** While checking the env file I listed its key names with values masked (`sed 's/=.*/=<hidden>/'`); no value was displayed.
