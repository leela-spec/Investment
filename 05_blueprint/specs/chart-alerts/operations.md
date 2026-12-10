---
type: Specification
id: IPOS-SPEC-ALERT-OPS-001
title: "OPS: schedule, calendar gate, stale detection, heartbeat, deployment"
description: "Runs the hourly chain PRICE, LINES, LINEEVAL, RULES, DIGEST inside ipos-watch, records every run, raises SYSTEM events for faults, and defines the ipos-alerts compose deployment."
tags: [ipos, spec, chart-alerts, operations]
status: draft
version: "0.1.0"
as_of: 2026-12-09
upstream: [IPOS-SPEC-ALERT-PRICE-001]
downstream: [IPOS-SPEC-ALERT-PRICE-001, IPOS-SPEC-ALERT-LINES-001, IPOS-SPEC-ALERT-LINEEVAL-001, IPOS-SPEC-ALERT-RULES-001, IPOS-SPEC-ALERT-DIGEST-001]
---

# OPS: schedule, calendar gate, stale detection, heartbeat, deployment

**Bottom line:** OPS triggers one run per hour at minute 05 while a market needs it, takes a lock, records one `RunRecord` per run, turns every module fault and every stale symbol into a `SYSTEM` event, and sends a heartbeat at 18:00 Europe/Berlin. It deploys as compose project `ipos-alerts` with two services. It never places an order and never reads holdings.

## 1. Requirements [P0]

- **R-OPS-01** [P0] OPS MUST run its scheduler inside the `ipos-watch` process, with one job worker, and MUST NOT depend on a host scheduler for the hourly chain.
- **R-OPS-02** [P0] At every minute-05 slot the `hourly` job MUST call PRICE, run the stale check (R-OPS-06), then call LINES, LINEEVAL, RULES (only when due) and DIGEST in this order (E12).
- **R-OPS-03** [P0] The `hourly` job MUST run a slot only if, per `UniverseEntry.calendar`, (a) a universe exchange is in session at the slot time, or (b) a session closed at most 30 minutes before the slot, or (c) a completed session has no RULES evaluation yet and the exchange has not opened again. A gated-out slot MUST write no `RunRecord` and MUST log `SLOT_GATED`. OPS MUST create each calendar with an explicit `end` date of today + 400 days, recomputed at start-up (RULINGS RL-11, RL-13), because the `exchange_calendars` default end is about one year after import and later dates raise `DateOutOfBounds`.
- **R-OPS-04** [P0] Before a run, OPS MUST take the run lock with `pg_try_advisory_lock` on a connection whose connection string sets `keepalives_idle` and `keepalives_interval`, so the server frees a lock held by a dead session. If it cannot, then OPS MUST write a `RunRecord` with `terminal_state` `SKIPPED` and F-OPS-03, MUST NOT call any module, and MUST NOT wait.
- **R-OPS-05** [P0] OPS MUST write the `RunRecord` with `RUNNING` at start and MUST close it with exactly one terminal state in section 3. A `RUNNING` record at start-up is a crash (F-OPS-05).
- **R-OPS-06** [P0] Immediately after PRICE and before LINES and LINEEVAL, OPS MUST apply the PRICE staleness rule and constants ([price-feed.md](price-feed.md) section 3) to every symbol and interval, and MUST pass the stale set to LINEEVAL and RULES so they emit no market event for those symbols.
- **R-OPS-07** [P0] For each stale symbol OPS MUST write one `SYSTEM` event (`OPS-STALE:<symbol>`, `state_to` `STALE`), and one with `state_to` `FRESH` on recovery. If every universe symbol is stale, then OPS MUST write one event `OPS-STALE:ALL` instead.
- **R-OPS-08** [P0] OPS MUST write one `SYSTEM` event for each failure id in the reports of PRICE, LINES, LINEEVAL, RULES, DIGEST and EVENTS (F-EVENTS-04 from `oldest_unsent_age()`, E19) (E09). `subject_id` is `<failure id>` or `<failure id>:<key>`; `state_to` is `RAISED`. OPS MUST NOT let a module write `SYSTEM` events. DEFAULT (owner review pending, ASSUMPTIONS DF9): for each symbol PRICE reports restated (F-PRICE-06) the `SYSTEM` event text is "check lines for <symbol>", and no stored line is rescaled.
- **R-OPS-09** [P0] A module fault MUST NOT stop DIGEST in the same run, so its `SYSTEM` event is sent. Only an unreachable Postgres (F-OPS-06) may end the run before DIGEST.
- **R-OPS-10** [P0] Every day at 18:00 Europe/Berlin OPS MUST write a `SYSTEM` event `OPS-HEARTBEAT` (`state_to` `ALIVE`) and MUST trigger DIGEST, on trading and non-trading days. The text MUST name the symbol count, the active line count, the stale count and the last run state, and nothing about holdings.
- **R-OPS-11** [P0] At start-up, before the scheduler starts, OPS MUST (a) check the tables and the env key names: a missing `DB_*` key refuses to start (F-OPS-07), and an absent or empty `TELEGRAM_*` key starts DIGEST in dry-run mode (RULINGS RL-14; RUN-04 #3), (b) close every `RUNNING` record as `SKIPPED` with F-OPS-05, (c) compare the gated slots since the last `hourly` `RunRecord` with the stored records and raise F-OPS-02 for a gap, (d) raise F-OPS-04 for each 18:00 heartbeat date without a heartbeat event, then trigger DIGEST. On the first start without any `RunRecord`, OPS MUST skip (b) to (d).
- **R-OPS-12** [P0] OPS MUST write all logs to stdout and stderr with the `run_id`, and MUST NOT log a secret value; env keys appear by name only.
- **R-OPS-13** [P0] The deployment MUST follow section 8: one compose project, no new database container, `127.0.0.1` binding only, env file outside Git, no secret in compose, image or Git.
- **R-OPS-14** [P1] A backup of the database `priv_ipos_alerts` and of the TickView volume MUST exist before the service counts as running for the owner. DEFAULT (owner review pending, ASSUMPTIONS DF10): a daily `pg_dump` of `priv_ipos_alerts` keeping 14 dumps, and a weekly copy of the TickView volume keeping 4.
- **R-OPS-15** [P1] A `RunRecord` MUST NOT carry holdings, position, cash or order data.
- **R-OPS-16** [P0] If a step returns no result or raises, then OPS MUST record that step as `FAILED` in `RunRecord.step_results`, MUST write one `SYSTEM` event for F-OPS-09, MUST continue with the later steps that do not depend on it, and MUST close the run `DEGRADED` or `SKIPPED` (section 3).

## 2. Input contract [P0]

| Field | Type | Unit | Source | Example |
|---|---|---|---|---|
| `calendar` | text | exchange_calendars code | `UniverseEntry.calendar` ([price-feed.md](price-feed.md)) | `XETR` |
| step result (E17) | in-process record | step name; status `OK`, `DEGRADED` or `FAILED`; counts; failure ids | PRICE R-PRICE-12, LINES, LINEEVAL, RULES, DIGEST | sample missing |
| newest stored bar per symbol and interval (E20) | timestamptz | UTC | `Bar.ts_utc`, `Bar.complete` | sample missing |
| newest `Line` snapshot per symbol (E20) | timestamptz, timestamptz | UTC | `Line.read_at`, `Line.removed_at` | sample missing |
| oldest unsent event age (E19) | duration or none | seconds | `oldest_unsent_age()` ([event-store.md](event-store.md)) | sample missing |
| env key names | names only | - | `ipos-alerts.env` (section 8) | `TELEGRAM_BOT_TOKEN` |

## 3. Output contract [P0]

`RunRecord` is owned here. Table `runs`, Postgres `priv_ipos_alerts`. Key: `run_id`. Idempotent: no (one record per run). Max age: the newest `hourly` record MUST NOT be older than the slot gap checked at start-up.

| Field | Type | Unit | Derivation | Example |
|---|---|---|---|---|
| `run_id` | uuid | - | generated at start | sample missing |
| `job` | text | `hourly`, `heartbeat`, `startup` | trigger | `hourly` |
| `scheduled_for` | timestamptz, null for `startup` | UTC | slot time | sample missing |
| `started_at`, `finished_at` | timestamptz, `finished_at` null while `RUNNING` | UTC | clock | sample missing |
| `terminal_state` | text | `RUNNING`, `SENT`, `SUPPRESSED`, `DEGRADED`, `SKIPPED` | table below | `SENT` |
| `exchanges_due` | text[] | calendar codes | R-OPS-03 | `{XETR,XNYS}` |
| `rules_ran` | boolean | - | RULES called | `false` |
| `symbols_total`, `symbols_stale` | integer | symbols | universe, R-OPS-06 | sample missing |
| `events_written` | jsonb | counts per family plus `duplicates_ignored` | EVENTS return | sample missing |
| `digest_parts_sent` | integer | parts | DIGEST return | `1` |
| `step_results` | jsonb | step name to status `OK`, `DEGRADED` or `FAILED` | E17 step results, R-OPS-16 | sample missing |
| `failure_ids` | text[] | `F-...` ids | E17 step results | `{F-PRICE-03}` |
| `error_summary` | text | redacted text | exception class and message without secrets | null |
| `build_ref` | text | image tag or git SHA | build argument | sample missing |

| Terminal state | Set when |
|---|---|
| `SENT` | at least one part accepted and `failure_ids` empty |
| `DEGRADED` | at least one part accepted and `failure_ids` not empty; in dry-run mode, the steps ran and `failure_ids` is not empty (RULINGS RL-15) |
| `SUPPRESSED` | nothing unsent after dedupe |
| `SKIPPED` | lock not taken, run aborted, crash found at start-up, DIGEST failed (F-DIGEST-01), or a step failed and no part was accepted (F-OPS-09) |

`HEARTBEAT-MISS` ([FLOWS.md](FLOWS.md)) is an absence, not a stored state. OPS records it at the next start-up as F-OPS-04.

`SYSTEM` check ids written by OPS (`subject_id`): `OPS-STALE:<symbol>`, `OPS-STALE:ALL`, `OPS-HEARTBEAT`, `F-OPS-02`, `F-OPS-03`, `F-OPS-04:<date>`, `F-OPS-05`, `F-OPS-09:<step name>`, and relayed module failure ids. Event fields and dedupe: [event-store.md](event-store.md). OPS sets `source_ref` to `ops:<subject_id>`, `symbol` null, and `session_date` to the UTC date of `observed_at`.

`SYSTEM` event `context` keys, the only keys allowed (RULINGS RL-10; EVENTS enforces the set per [event-store.md](event-store.md) section 8):

| Key | Used by | Meaning |
|---|---|---|
| `check` | every OPS `SYSTEM` event | check id that raised the event (`OPS-STALE`, `OPS-HEARTBEAT`, `F-OPS-02`, ...) |
| `symbols` | stale, relayed faults | list of Yahoo tickers |
| `count` | heartbeat, F-OPS-02, F-OPS-05, DIGEST faults | symbol count (heartbeat), missed slots, crashed runs, send attempts |
| `since` | F-OPS-02, F-OPS-04 | UTC time of the first missed slot (F-OPS-02) or the missed heartbeat date (F-OPS-04) |
| `step` | relayed module faults, F-OPS-09 | step name: PRICE, LINES, LINEEVAL, RULES or DIGEST |
| `failure_ids` | relayed module faults | list of `F-...` ids of one step |
| `run_id` | relayed module faults | `RunRecord.run_id` |

## 4. Failure modes [P0]

| ID | Condition | Detection | Action | Operator-visible |
|---|---|---|---|---|
| F-OPS-01 | Bars older than the PRICE max age for a symbol | R-OPS-06 per symbol, interval | suppress market events for the symbol; write `OPS-STALE` event | SYSTEM line; `FRESH` line on recovery |
| F-OPS-02 | Two or more missed run slots; one missed slot raises nothing (RULINGS RL-14; RUN-04 #5) | R-OPS-11(c) | write one event with the first and last missed slot | SYSTEM line at start-up |
| F-OPS-03 | A run is still active when the next slot fires | lock not taken | `SKIPPED` record; no module call; no wait | SYSTEM line, once per day |
| F-OPS-04 | Service down at 18:00 | R-OPS-11(d) | write one event per missed date | missing daily message, then a SYSTEM line |
| F-OPS-05 | `RUNNING` record left by a crash | R-OPS-11(b) | close as `SKIPPED`; write an event | SYSTEM line at start-up |
| F-OPS-06 | Postgres unreachable or tables missing | driver error at start or in a run | end the run; log `DB_DOWN` to stdout; retry next slot | no heartbeat; container log |
| F-OPS-07 | Required `DB_*` env key name missing | R-OPS-11(a) | refuse to start the chain; log the key name | no message, no heartbeat; container log |
| F-OPS-08 | Backup not made or failed | exit code of the backup job | none yet (section 10) | OPEN |
| F-OPS-09 | A step returns no result or raises | exception, or missing E17 result | record the step `FAILED` in `RunRecord`; write one `SYSTEM` event; continue with later steps that do not depend on it; close the run `DEGRADED` or `SKIPPED` | SYSTEM line in the digest of the same run |

## 5. Process [P1]

| Step | Actor | Input | Output | Failure handling |
|---|---|---|---|---|
| 1 | scheduler | clock, minute 05 | slot | F-OPS-02 at start-up |
| 2 | `gate` | calendars, slot, RULES pending | run or `SLOT_GATED` | none |
| 3 | `lock_and_record` | lock key, `runs` | `RunRecord` `RUNNING` | F-OPS-03, F-OPS-06 |
| 4 | PRICE | E12 | bars | module failure ids, F-OPS-09 |
| 5 | `stale_check` | newest bars (E20), PRICE rule | stale set, `OPS-STALE` events | F-OPS-01 |
| 6 | LINES, LINEEVAL | E12, stale set | lines, `CHART_LINE` events | module failure ids, F-OPS-09 |
| 7 | RULES (when due) | E12, stale set | `SYMBOL_RULE` events | module failure ids, F-OPS-09 |
| 8 | `relay_faults` | E17 step results | `SYSTEM` events | F-OPS-06 |
| 9 | DIGEST | E12 | message or `SUPPRESSED` | F-DIGEST-01, F-OPS-09 |
| 10 | `close_record` | results | terminal state, `finished_at` | F-OPS-06 |

Heartbeat job: steps 3, 8 (write `OPS-HEARTBEAT`), 9, 10. Start-up job: R-OPS-11, then DIGEST.

Schedule:

| Job | Trigger | Calendar gate | Calls (E12) |
|---|---|---|---|
| `hourly` | every hour at minute 05 | R-OPS-03 | PRICE, LINES, LINEEVAL, RULES (when due), DIGEST |
| `heartbeat` | daily 18:00 Europe/Berlin | none, every calendar day | OPS writes the event, then DIGEST |
| `startup` | process start, before the scheduler | none | OPS checks, then DIGEST |
| `backup` | host timer, frequency per R-OPS-14 DEFAULT (daily dump, weekly volume copy) | none | none; `pg_dump` and volume archive (section 8) |

Stale detection uses the PRICE rule and constants (owner PRICE; not duplicated here):

| Interval | Rule | Constant | Constraint |
|---|---|---|---|
| `1h` | lag of the newest complete bar behind the expected newest bar | `max_age_1h`, 89 minutes (RULINGS RL-09) | below 90 minutes ([RPT §8.2] test 7); above the observed XETRA delay of 20 minutes ([ASM F1]) |
| `1d` | same rule on daily bars after the close | `max_age_1d`, to verify | none yet |

One-time owner setup (no secret value goes into Git, chat or this repo):

1. Confirm the shared Postgres container `ki-basis-shared-postgres` runs and the network `shared-db-net` exists ([C3 §2]).
2. Create role and database as superuser with `docker exec -i ki-basis-shared-postgres psql -U postgres -v ON_ERROR_STOP=1`, following `leela-op178/setup-priv-roles.sh:27-40`:
   `CREATE ROLE priv_ipos_alerts_app LOGIN PASSWORD '<generated hex>' CONNECTION LIMIT <n>;` then `CREATE DATABASE priv_ipos_alerts OWNER priv_ipos_alerts_app;` then `REVOKE CONNECT ON DATABASE priv_ipos_alerts FROM PUBLIC;` then `GRANT CONNECT ON DATABASE priv_ipos_alerts TO priv_ipos_alerts_app;`. Generate the password with `openssl rand -hex 24` and write it straight into the env file, never to the screen.
3. Create a new Telegram bot with `@BotFather` ([C3 §3.2]), copy its token, open a chat with the bot, and find the numeric chat id of that private chat. Do not reuse the community bot.
4. Create `ipos-alerts.env` outside the Git work tree, readable by the owner only, with the keys of section 8. Type the values there only.
5. Check `git status`: no env file and no secret in the work tree (critical path O1).
6. Write `configs/alert_universe.yaml` with the symbols ([DB8]); start the stack; run the DIGEST dry run (R-DIGEST-12); then enable sending.
7. Open `http://127.0.0.1:8095` and draw the first lines ([line-source.md](line-source.md)).

## 6. Interfaces [P1]

Edges owned: E09, E12. Edges read: E17 (step results from PRICE, LINES, LINEEVAL, RULES, DIGEST), E19 (oldest unsent event age), E20 (bar and line freshness). Definitions: [INTERACTIONS.md](INTERACTIONS.md). Runtime scenarios: [FLOWS.md](FLOWS.md) S1 to S4. `tickview` requirements stay in [line-source.md](line-source.md) (R-LINES-20 to R-LINES-27); this spec adds only the compose-level facts.

## 7. Tests [P1]

Test command (RULINGS RL-06): `uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt pytest tests/alerts`

Status: `proposed_unexecuted`. No real run exists, so recorded fixtures are `sample missing`; calendar fixtures come from the calendar library.

| Test | Requirement | Fixture | Action | Semantic oracle | Negative control |
|---|---|---|---|---|---|
| T-OPS-01 | R-OPS-03 | calendar library, `XETR` and `XNYS` | slot on a Saturday; slot at an open session | Saturday: 0 `RunRecord`, `SLOT_GATED` logged; open session: 1 record | slot with a pending completed session runs even when no session is open |
| T-OPS-02 | R-OPS-04 | two simultaneous triggers | start both | 1 run `RUNNING`; the other record `SKIPPED` with F-OPS-03, no module called | two sequential triggers both run |
| T-OPS-03 | R-OPS-06, 07 | sample missing (SAP.DE bars lagged 90 minutes in open `XETR` hours) | run twice, then fresh bars | 0 market events for SAP.DE; 1 `OPS-STALE:SAP.DE` `STALE`; second run adds 0; recovery adds 1 `FRESH` | lag below `max_age_1h` yields no event |
| T-OPS-04 | R-OPS-11 | `runs` with last `hourly` record 3 hours old in a session day | start-up | 1 F-OPS-02 event naming first and last missed slot | last record within one slot yields none |
| T-OPS-05 | R-OPS-05, 11 | a `RUNNING` record | start-up | record `SKIPPED`, F-OPS-05 event | closed record untouched |
| T-OPS-06 | R-OPS-10 | clock at 18:00 Berlin on a Saturday; fake Telegram server | heartbeat job, then again | 1 `OPS-HEARTBEAT` event, 1 message; second run 0 events | job at 17:59 writes none |
| T-OPS-07 | R-OPS-13 | compose file | static check | only `127.0.0.1:8095:8095` published; `shared-db-net` `external: true`; no `postgres` service; no `/mnt/c`; no secret literal | published `8095:8095` fails |
| T-OPS-08 | R-OPS-11(a) | env without `DB_PASSWORD` | start | chain refuses to start; F-OPS-07 logged with the key name only | complete env starts; env without `TELEGRAM_BOT_TOKEN` starts in dry run (RULINGS RL-14) |
| T-OPS-09 | R-OPS-14 | newest dump | restore into a scratch database | row counts of the 7 tables equal the source | n/a |

## 8. Config and limits [P2]

| Constant | Value | Unit | Owner |
|---|---|---|---|
| Slot | minute 25 every hour (RULINGS RL-23) | clock | [DB14] |
| Post-close window | 30 | minutes | [DB14] |
| Heartbeat | 18:00 `Europe/Berlin`, daily | clock | [DB14] |
| `max_age_1h`, `max_age_1d` | DEFAULT (owner review pending, ASSUMPTIONS DF8): [price-feed.md](price-feed.md) section 3 | duration | PRICE |
| Run lock | Postgres advisory lock (`pg_try_advisory_lock`, R-OPS-04) on a fixed key derived from `ipos-alerts-run` | key | OPS |
| Run time limit | 20 per run; one-CPU worst case: 50 sequential requests at the 10 s timeout = 500 s per download, 1000 s for `1d` and `1h`; measured 1.8 s (`1h`) and 0.9 s (`1d`) for 48 symbols with `threads=True` on yfinance 1.8.0 | minutes | OPS |

Deployment ([DB3], [DB4], [DB5], [DB6]):

| Item | Value |
|---|---|
| Compose project | `ipos-alerts` (`name:` in the compose file) |
| Services | `tickview` (R-LINES-20 to R-LINES-27), `ipos-watch` |
| `ipos-watch` image | built from this repo on Python 3.12, tagged `ipos-alerts/ipos-watch:YYYY-MM-DD` with the build date (RULINGS RL-11); installs the `ipos` package, TA-Lib, `yfinance` and a Postgres driver at pinned versions; base image pinned by digest (digest: sample missing until the first build) |
| Networks | `ipos-watch`: project default network and `shared-db-net` (`external: true`, [C3 §2]); `tickview`: project default network only, so Postgres and OpenProject cannot reach its unauthenticated UI |
| Volumes | named `tickview-data`: read-write in `tickview`, read-only at `/tickview-data` in `ipos-watch`; no bind mount, no `/mnt/c` path |
| Bind addresses | `tickview` publishes `127.0.0.1:8095:8095`; `ipos-watch` publishes nothing |
| Env file | `ipos-alerts.env` outside the Git work tree (DEFAULT, owner review pending, ASSUMPTIONS DF13: `~/.config/ipos-alerts/ipos-alerts.env` in WSL, written by `orchestration/chart-alerts-runs/setup/fill-ipos-env.sh`), loaded with `env_file`; compose uses `${VAR:?required}` ([C3 table "Secrets"]) |
| Env keys (names) | `DB_HOST` (`postgres`), `DB_PORT`, `DB_DATABASE` (`priv_ipos_alerts`), `DB_USERNAME` (`priv_ipos_alerts_app`), `DB_PASSWORD`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `TELEGRAM_THREAD_ID` (optional); key names follow `ki-basis/compose.shared-db.yaml:68-73` |
| Restart | `unless-stopped` for both ([C3 §1] convention for always-on services) |
| Logging | stdout and stderr only (R-OPS-12) |
| Backups | `docker exec -i ki-basis-shared-postgres pg_dump -U postgres -Fc priv_ipos_alerts > <dir>/priv_ipos_alerts-<date>.dump` (pattern of `leela-op178/backup-private-dbs.sh:10-18`); archive of the volume `ipos-alerts_tickview-data` with a throwaway container |

## 9. Platform notes [P2]

Aim: the move from WSL2 to Kubuntu changes the host and nothing else in the compose project.

| Item | WSL2 now | Kubuntu later | Change |
|---|---|---|---|
| Engine | WSL2-native `dockerd` ([C3 §1]) | Docker engine on the server | host install |
| `shared-db-net` and Postgres | exist | MUST exist first: `docker network create shared-db-net`, shared Postgres running ([C3 §7]) | host prerequisite, outside this project |
| Keep-alive | Windows `wsl-keepalive.vbs` holds the VM (`INFRASTRUCTURE.md:70`) | not needed | none in the project |
| Bind | `127.0.0.1:8095` | `127.0.0.1:8095`; owner reaches it by SSH port forward (owner confirms) | none in the project |
| Paths and volumes | named volumes on ext4 | named volumes | none |
| Time | UTC in storage; `Europe/Berlin` from the tz database in the image | same | none |
| Line endings | `.gitattributes` sets LF for text; `.sh` and Dockerfiles copied into the image MUST be LF | LF | none |
| Backup job | host timer inside the Ubuntu distro (`systemd=true`, [C3 §6]) | host systemd timer | same unit |
| Secrets | env file outside Git on the Windows-side path or WSL home | env file on the server | file path only |

## 10. Open items [P3]

- VERIFY: APScheduler (or an alternative) gives minute-05 cron, a time-zone-aware 18:00 job, and one worker without overlap inside a container.
- VERIFIED: `exchange_calendars` 4.13.4 installs on Python 3.12, covers `XNYS`, `XNAS` (alias of `XNYS`), `XETR`, and returns session open, close and early closes; it has no last-session-of-week lookup (RULES groups sessions, [rule-evaluator.md](rule-evaluator.md) R-RULES-07).
- VERIFIED: a Postgres session advisory lock is freed at session end; after a network loss without FIN or RST the server keeps the session until the OS keepalive fires (Linux default about 2 hours, `tcp_keepalives_idle` 0 selects the OS default), hence R-OPS-04.
- OPEN: Docker restarts `unless-stopped` containers when the daemon restarts (https://docs.docker.com/engine/containers/start-containers-automatically/), and `/etc/wsl.conf` `[boot] systemd=true` with `docker` enabled starts the daemon once the distro runs; no documentation says a Windows reboot starts the distro, and WSL idles a distro after `instanceIdleTimeout` (default 15000 ms, https://learn.microsoft.com/en-us/windows/wsl/wsl-config). The keep-alive artifact `wsl-keepalive.vbs` MUST be located (the Windows Startup folder holds only `Ollama.lnk`) and tested after a host reboot. A container stopped by `docker compose stop` stays down under `unless-stopped`. Owner: OPS.
- VERIFY: a port published on `127.0.0.1` in WSL2 is reachable from the Windows browser ([C3 §5]: Hermes uses `127.0.0.1`, OpenProject's comment says WSL NAT needs `0.0.0.0`).
- VERIFY: a read-only mount of the volume lets `ipos-watch` read a WAL-mode SQLite file ([C2 §2] unverified).
- VERIFY: a file-level archive of the live volume gives a consistent TickView database.
- VERIFY: the TickView image builds headless (`nicegui[native]`, [C2 §1]) and binds inside the container ([C2 §6] NiceGUI default).
- OPEN: gap between [DB14] (runs only within 30 minutes after close) and [DB11] (RULES after close): a close at minute 06 to 34 has no slot inside the window. R-OPS-03(c) closes it; confirm. Owner: owner.
- DEFAULT (owner review pending, ASSUMPTIONS DF8): `max_age_1h` and `max_age_1d` follow [price-feed.md](price-feed.md) section 3: a `1h` lag of 90 minutes or more during a session is stale; the complete `1d` bar of the last closed session must exist before the next session opens.
- OPEN: restore test and a visible failure signal (F-OPS-08); frequency and retention follow the R-OPS-14 DEFAULT (ASSUMPTIONS DF10). No scheduled backup of the shared cluster exists ([C3 §2]). Owner: owner.
- DEFAULT (owner review pending, ASSUMPTIONS DF11): the compose file is `deploy/chart-alerts/compose.yaml` in this repo. OPEN: repo location of the Dockerfiles and the backup script ([C3] table "Compose placement"). Owner: owner.
- OPEN: `tickview` joins only the project network; [DB3] names `shared-db-net` for the project. Confirm. Owner: owner.
- OPEN: `ipos-watch` healthcheck definition, resource limits, log rotation, role `CONNECTION LIMIT` (existing roles: 20 to 40, [C3 §2]). Owner: OPS.
- RULED (RULINGS RL-14; RUN-04 #11): `SYSTEM` dedupe is per UTC day; a second `STALE` after a `FRESH` on the same day inserts nothing, and `F-OPS-03` appears once per day.
- OPEN: `AGENTS.md` says "sovereign and local"; the server is a separate machine ([ASM §5]). Owner: owner.

## Traceability

[DB3] to [DB6], [DB11], [DB14]: [D0](../../research/2026-12-07-chart-level-alerting/findings/D0_spec_design_brief.md). [C2], [C3]: [C2_tickview_integration_surface.md](../../research/2026-12-07-chart-level-alerting/findings/C2_tickview_integration_surface.md), [C3_shared_infrastructure.md](../../research/2026-12-07-chart-level-alerting/findings/C3_shared_infrastructure.md). [ASM]: [ASSUMPTIONS.md](../../research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md). [RPT §2(f), §8.2]: `deepresearch_report/Automated Chart-Structure Detection to Alert Pipeline.md`.

## Failure guard

[P0] OPS MUST NOT let a dead, stuck or stale pipeline look quiet. Every run ends in one recorded state, every fault becomes a SYSTEM event, and a missing 18:00 heartbeat is the owner's alarm.
