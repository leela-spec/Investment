---
okf_version: "0.2"
type: Specification
id: IPOS-SPEC-ALERT-SYSTEM-DESCRIPTION
title: "IPOS alert pipeline: system description for the server architect"
description: "What the ipos-alerts Docker project is, what it contains, what it stores, how one hourly run works, how it is configured, operated and secured, which decisions are fixed and what is still open. Companion to SERVER_MIGRATION_PLAN.md."
tags: [ipos, spec, chart-alerts, system-description, server, docker]
status: current
version: "1.0.0"
as_of: 2026-12-10
---

# IPOS alert pipeline: system description

**Reader:** a server architect who knows Linux, Docker and Postgres, not IPOS. **Companion:** [SERVER_MIGRATION_PLAN.md](SERVER_MIGRATION_PLAN.md) says how to move it; this file says what it is. Where the two differ on a fact, this file is newer (section 11.5 lists the plan's stale statements).

**How facts were checked.** All live numbers were read on 2026-12-10 on the WSL2 host with read-only commands (`docker compose ps`, `docker inspect`, `docker image inspect`, `docker stats --no-stream`, `docker exec` running `SELECT` queries through the app role, `git status`, `sh deploy/chart-alerts/ipos-watch/check.sh`). Paths are relative to the `Investment` repo. A claim without a live command cites `path:line`. Secret values were never read or printed; for the Telegram keys only "set or empty" was tested.

**Documentation standards.** This file and its companions follow the house writing profile (`apexai-os-meta/apex-meta/informatics/final/specs/writing-profile.md`) and file architecture (`apexai-os-meta/apex-meta/informatics/final/specs/file-architecture.md`): P0-P3 priority tiers, MUST/MUST NOT requirements, one canonical file per subject. Companion documents: [SYSTEM_DESCRIPTION.md](SYSTEM_DESCRIPTION.md) (what the system is) and [SERVER_MIGRATION_PLAN.md](SERVER_MIGRATION_PLAN.md) (how it moves).

## 1. Purpose

1. The owner gets one grouped Telegram message per hour (only when something changed) about: a price crossing or approaching a line he drew by hand, a playbook rule changing state on one of his watch-list symbols, a tracked market indicator changing state, and a system fault.
2. The owner draws the lines in a web UI (TickView); the pipeline reads them and checks them itself against hourly Yahoo prices.
3. A daily 18:00 (Berlin) heartbeat message proves the pipeline is alive; a missing heartbeat is the alarm.
4. IPOS never buys, sells, sizes or routes an order. No order, position-size or cash field exists in any table or message (`AGENTS.md` "No Automated Trading"; `ipos/alerts/migrations/0001_init.sql:11`; `ipos/alerts/events.py:42`). Only the owner trades, by hand at the broker.
5. Today no Telegram message has left the system: the bot token is empty, the digest runs in dry-run mode and writes files instead (section 6.5).

## 2. Context

```mermaid
flowchart LR
  OWN([Owner]) -->|SSH tunnel to 127.0.0.1:8095, draws lines| TV
  OWN -->|reads digest| TG{{Telegram Bot API<br/>dry-run today: token empty}}
  subgraph DOCKER[Shared Docker environment: project ipos-alerts + network shared-db-net]
    TV[tickview<br/>NiceGUI UI, SQLite WAL]
    W[ipos-watch<br/>scheduler loop, one process]
    B[ipos-backup<br/>pg_dump + SQLite snapshot]
    PG[(Postgres 16<br/>database priv_ipos_alerts<br/>shared container ki-basis-shared-postgres)]
    VOL[(volume tickview-data)]
    OUT[(volume ipos-alerts-data<br/>dry-run files, outbox, tick file)]
    BK[(volume ipos-alerts-backups)]
  end
  TV -->|writes drawings| VOL
  VOL -->|read-only| W
  VOL -->|read-only| B
  W -->|SQL, role priv_ipos_alerts_app| PG
  W --> OUT
  B -->|pg_dump -Fc| PG
  B --> BK
  W -->|HTTPS 443, yfinance 1h and 1d bars| YF{{Yahoo Finance<br/>unofficial}}
  TV -->|HTTPS charts| YF
  W -.->|W2, not built: keyless observation leg| UST{{US Treasury}}
  W -->|HTTPS 443 sendMessage, sending off| TG
```

Source of the edges: `05_blueprint/specs/chart-alerts/INTERACTIONS.md:31-62` (written 2026-12-09, before TRACK and backup; the Treasury leg is named only as a connector in `ipos/alerts/track.py:36` and is not built, section 11.1).

## 3. Components

Read live from `docker compose ps`, `docker inspect`, `docker image inspect` on 2026-12-10. Compose file: `deploy/chart-alerts/compose.yaml`.

| | `tickview` | `ipos-watch` | `ipos-backup` |
|---|---|---|---|
| Job | UI where the owner draws lines; stores them in SQLite | the whole alert pipeline: scheduler, PRICE, LINES, LINEEVAL, RULES, TRACK, EVENTS, DIGEST, OPS | daily `pg_dump`, Sunday TickView archive |
| Image | `ipos-alerts/tickview:8056c2f`, id `1824575cd65f` | `ipos-alerts/ipos-watch:20261210-1144`, id `1334374c40ea` | `ipos-alerts/ipos-backup:20261210-1144`, id `e85a96f4c9c6` |
| Base image | `python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016` (`tickview/Dockerfile:4`) | same digest (`ipos-watch/Dockerfile:5`) | `FROM ipos-watch` (compose `additional_contexts`, `compose.yaml:94-95`) plus `postgresql-client-16` from PGDG (`backup/Dockerfile:8-12`) |
| OS, arch | Debian 13 trixie, x86_64 | same | same |
| Size | 886 MB on disk (`docker images`); 206 MB content (`docker image inspect`) | 548 MB; 123 MB | 629 MB; 138 MB |
| Created | 2026-12-09 18:53 | 2026-12-10 12:04 | 2026-12-10 11:46 |
| Process (PID 1) | `python main.py --port 8095` (`tickview/Dockerfile:28`) | `python -m ipos.alerts.cli serve` (`compose.yaml:56`) | `/backup/backup.sh` (`compose.yaml:106`) |
| User | `tickview` uid 10001 (`tickview/Dockerfile:12`) | `ipos` uid 10002 (`ipos-watch/Dockerfile:12`) | `ipos` uid 10002 |
| Published ports | `127.0.0.1:8095 -> 8095` only (`compose.yaml:21-22`) | none | none |
| Volumes | `tickview-data` rw at `/data` | `tickview-data` **ro** at `/tickview-data`; `ipos-alerts-data` rw at `/app-data`; three **ro** file binds from the repo into `/config/` (universe, indicator universe, registry; `compose.yaml:57-73`) | `tickview-data` **ro** at `/tickview-data`; `ipos-alerts-backups` rw at `/backups` |
| Networks | `ipos-alerts_default` only | `ipos-alerts_default` and `shared-db-net` (external) | `shared-db-net` only |
| Restart | `unless-stopped` | `unless-stopped`, `stop_grace_period: 40s` (`compose.yaml:78`) | `unless-stopped` |
| Healthcheck | HTTP GET `127.0.0.1:8095/`; every 60 s, timeout 15 s, 3 retries, 60 s start period (`compose.yaml:30-35`) | `python -m ipos.alerts.cli healthz`; every 5 min, timeout 60 s, 1 retry, 2 min start period (`compose.yaml:83-88`) | none |
| Memory limit | 1280 MiB (`compose.yaml:27`); now 203 MiB, earlier measured 609 MiB | 384 MiB (`compose.yaml:80`); now 174 MiB, cgroup peak 178 MiB | 256 MiB (`compose.yaml:114`); now 1.6 MiB |
| CPU limit | 1.0 core | 1.0 core | 0.5 core |
| Logging | `json-file`, 10 MB x 3 files (`compose.yaml:11-15`), all three | same | same |
| Status at read time | Up 21 min, healthy | Up 1 min (restarted at 11:05Z), healthy | Up 20 min |

Not set on any service (checked: `grep -n "pids_limit\|cap_drop\|read_only\|security_opt" compose.yaml` returns only the three bind `read_only` lines): `pids_limit`, `cap_drop`, `no-new-privileges`, read-only root filesystem.

External prerequisites the compose file expects: Docker network `shared-db-net` (`external: true`, `compose.yaml:123-125`); a Postgres reachable on it under the DNS name `postgres` (`DB_HOST`, `compose.yaml:48`), today the container `ki-basis-shared-postgres`; the env file `${HOME}/.config/ipos-alerts/ipos-alerts.env` (`compose.yaml:44-46`).

## 4. Software stack

| Item | Version | Where pinned or read |
|---|---|---|
| Python | 3.12.16 (all three containers) | `docker exec ... python --version`; base image digest above |
| yfinance | 1.8.0 | `ipos-watch/requirements-runtime.txt:32`; also in the TickView image (live import) |
| pandas | 3.1.2 | `requirements-runtime.txt:15`; TickView `constraints.txt:117` |
| numpy | 2.5.5 (ipos-watch), 2.2.6 (TickView) | `requirements-runtime.txt:13`; `tickview/constraints.txt:107` |
| TA-Lib (Python wrapper) | 0.8.4, binary wheel only (RL-07) | `requirements-runtime.txt:34`; live import `talib.__version__` |
| exchange-calendars | 4.13.4 (calendars `XETR`, `XNYS`, `XNAS`) | `requirements-runtime.txt:9` |
| psycopg | 3.3.10 with `[binary]` | `requirements-runtime.txt:19,33` |
| requests, pyyaml, curl-cffi | 2.34.2, 6.0.4, 0.17.1 | `requirements-runtime.txt:25,24,8` |
| Runtime dependency pins | 31 packages, exact `==`, no hashes | `requirements-runtime.txt` |
| TickView | upstream `svopex/TickView`, commit `8056c2f193ebdfdf64c2223ac44e1ebc7756013a` (committed 2026-12-07T21:33Z), fetched as a GitHub tarball at build time | `tickview/Dockerfile:6,18`; `LEDGER.md:57` |
| NiceGUI (TickView UI) | 4.1.0 (FastAPI 0.166.0, ib-async 3.1.0, pandas-ta 0.4.71b0) | `tickview/constraints.txt:103,51,74`; live import |
| Postgres server | 16.15 (Debian 16.15-1.pgdg12+2), image tag `pgvector/pgvector:pg16` (floating tag), image id `sha256:ccc6e83d6e35e931dc7c5def2022729d5a6c370318d099181995567ff1fb4d6b`; `max_connections` 200; server time zone UTC | `docker exec ki-basis-shared-postgres psql --version`; `SHOW max_connections` |
| Postgres client in backup image | `pg_dump` 16.16 (PGDG; Debian trixie ships only 17, which cannot restore into 16) | `docker exec ipos-alerts-ipos-backup-1 pg_dump --version`; `backup/Dockerfile:2-4` |
| Restore-drill Postgres | `postgres@sha256:ce81150802644ddfac1db4da9e63be6f2a3818aa6ee98a7a28838aeea65dc37a` (16) | `backup/backup.sh:20` |
| Docker Engine, Compose (WSL host today) | 29.1.3, 2.40.3 | `docker --version`, `docker compose version` |
| Test and lint tools | pytest 9.2.0; ruff and mypy via `uv run --no-project` | `requirements.txt:6`; `ipos-watch/check.sh:10` |

TickView is the only third-party application. Its own dependencies are locked by `tickview/constraints.txt` (no hashes). The `ipos-watch` image holds only `ipos/__init__.py`, `ipos/alerts/`, `ipos/indicators/`, `ipos/aggregate/` and three config files (`ipos-watch/Dockerfile:21-29`); it holds no DuckDB, no holdings and no market data files.

## 5. Data

### 5.1 Postgres schema

Database `priv_ipos_alerts`, role `priv_ipos_alerts_app` (not superuser, no CREATEDB, no CREATEROLE, connection limit 10). Schema `public`: 8 tables. **Migration version: 4** (`SELECT max(version) FROM schema_migrations`). Migrations are numbered SQL files in `ipos/alerts/migrations/` applied by `ipos/alerts/migrate.py` at `serve` start-up and by `cli init-db`, each in one transaction under an advisory lock; the runner refuses to start on a database whose version the code does not know, or whose recorded checksum differs (`migrate.py:1-8`). The database was 24,329,239 bytes (23 MB) on 2026-12-10. Row counts read with `SELECT count(*)`.

| Table | Owner module (file) | Purpose | Rows | Size | Retention today |
|---|---|---|---|---|---|
| `bars` | PRICE (`price.py`) | Yahoo OHLCV bars, intervals `1d` (16,971 rows, 2023-12-05 to 2026-12-10) and `1h` (939 rows, 2026-12-02 to 2026-12-10), 24 symbols; key `(symbol, interval, ts_utc)` | 17,910 | 3.8 MB | none; fetch windows: first `1d` fill 1,100 days, `1h` at most 700 days (`price.py:31-34`) |
| `lines` | LINES (`lines.py`) | snapshot of the owner's drawings, one row per line or Fibonacci level; 6 active | 6 | 48 kB | none; removed lines keep `removed_at` |
| `line_state` | LINEEVAL (`lineeval.py`) | last state per line: `CLEAR_ABOVE`, `CLEAR_BELOW`, `APPROACHING`, `TOUCHED`, `CROSSED_UP`, `CROSSED_DOWN` | 6 | 32 kB | none |
| `rule_state` | RULES (`rules/`) | last state per `(symbol, rule_id)` plus side-state JSON `inputs` | 714 (23 symbols, 37 rule ids) | 216 kB | none |
| `events` | EVENTS (`events.py`) | append-only event log, one row per state change; 6 rows today: `CHART_LINE` 2, `SYSTEM` 4 | 6 | 64 kB | none; `purge_sent` exists (`events.py:173`) but no code calls it |
| `digests` | DIGEST (`digest.py`) | one row per Telegram message part accepted with 2xx; empty in dry-run | 0 | 16 kB | none |
| `runs` | OPS (`ops.py`) | one row per run: job, slot, terminal state, step results, failure ids, `build_ref` | 20 | 64 kB | none |
| `schema_migrations` | `migrate.py` | applied migrations 1 to 4 with checksums | 4 | 32 kB | n/a |

Constraints that matter to an operator (`migrations/0001_init.sql`, `0003`, `0004`):

- `events` rows are immutable: a trigger (`events_guard_update`, `0001_init.sql:110-125`) allows only `digest_id` NULL to value and `purged_at` NULL to value.
- `runs` has `UNIQUE (job, scheduled_for)` (`0003`): two stacks pointing at one database cannot both run one slot.
- Allowed `events.family`: `CHART_LINE`, `SYMBOL_RULE`, `INDICATOR_RULE`, `MACRO_RULE`, `SYSTEM`; allowed `runs.job`: `hourly`, `heartbeat`, `startup`, `daily` (`0004`).
- No foreign keys; no order, size or cash column anywhere.
- The live database also holds two leaked pytest schemas, `t_fcf0a047f787` and `t_7508ddb8c68f` (6 tables each; 3 event rows, 7 run rows; found by RUN-11, `runs-out/RUN-11.md:73`; still present today by `pg_tables`). They are in every dump. The owner has not yet decided to drop them.

Per-table counts were not restored from a dump on the architect's side yet; the proven restore is in section 8.4.

### 5.2 Volumes and files

| Volume (compose name) | Writer | Content | Size now |
|---|---|---|---|
| `ipos-alerts_tickview-data` | `tickview` (uid 10001) | `tickview.db` (SQLite, **WAL mode**: newest data sits in `tickview.db-wal`), `-shm`; tables incl. `drawings` (9 rows) | 299 kB |
| `ipos-alerts_ipos-alerts-data` | `ipos-watch` (uid 10002) | `/app-data/heartbeat` (loop tick time, 21 bytes); `/app-data/alert-digests/<UTC>.md` (dry-run digests, newest 48 kept, `digest.py:223`); `/app-data/telegram-outbox.jsonl` (newest 5,000 lines kept, `digest.py:44`) | 36 kB (`du -sh`) |
| `ipos-alerts_ipos-alerts-backups` | `ipos-backup` | `priv_ipos_alerts-<UTC>.dump` (keep 14), `tickview-data-<UTC>.tar.gz` (keep 4), `last_status` (`OK <UTC>` or `FAILED <UTC>`) | 524 kB: one manual dump of 10:45Z (479,149 bytes) and one archive (44,951 bytes) |

All three are Docker named volumes under `/var/lib/docker/volumes/`. No bind mount holds data; the three repo-file binds are read-only configuration.

### 5.3 What cannot be recreated

| Data | Recreatable? | Where it lives | Protected by |
|---|---|---|---|
| **The owner's drawn lines** | **No. Irreplaceable.** | only in `tickview.db` in `tickview-data` | Sunday archive via SQLite online backup, keep 4 (section 8.3) |
| Alert history: `events`, `runs`, `digests` | No (an event records a past state change) but low value | Postgres | daily `pg_dump`, keep 14 |
| `line_state`, `rule_state` | Rebuildable: the next run re-seeds them silently (seed = no event) | Postgres | daily `pg_dump` |
| `lines` | Rebuildable from TickView on the next run | Postgres | daily `pg_dump` |
| `bars` | **Yes.** Re-fetched from Yahoo (first fill: 1,100 days of `1d`, 7 days of `1h`; `price.py:31-34`) | Postgres | daily `pg_dump` |
| Dry-run files, outbox, tick file | Yes, no value after reading | `ipos-alerts-data` | none needed |
| `configs/alert_universe.yaml`, `indicator_universe.yaml`, `registry.yaml` | In Git once committed (section 11.2: not committed today) | repo checkout | Git |
| Env file with the DB password and the Telegram keys | No (new password can be set; the Telegram token can be reissued) | `~/.config/ipos-alerts/ipos-alerts.env`, mode 600 | owner |

Watch universe today: `configs/alert_universe.yaml` holds 26 entries; 23 are active (XNAS 13, XETR 8, XNYS 5 across all 26) and 3 (`NBIS`, `KPTI`, `NVO`) are skipped because the owner has not confirmed them (`needs_owner_check: true`; container log line `UNIVERSE ... 3 entries skipped`). `configs/indicator_universe.yaml` has 22 rows, 1:1 with the 22 series of `configs/registry.yaml` (10 Yahoo-fed, 12 observation series).

## 6. Processing

### 6.1 Scheduler

One process (`cli serve`, `ops.py:942`), one worker, no host cron. The loop sleeps in steps of at most 5 s, writes `/app-data/heartbeat` at each pass and exits on SIGTERM (`ops.py:52-53,943-950`). Three job types fire from one clock (`ops.py:192-197`), all times Europe/Berlin or UTC as stated:

| Job | Trigger | Gate | What it does | Constant |
|---|---|---|---|---|
| `hourly` | every hour at **minute 25** UTC | exchange calendar gate (6.2) | the run in 6.3 | `SLOT_MINUTE = 25` (`ops.py:39`; RL-23, was 5) |
| `heartbeat` | daily 18:00 Europe/Berlin, every calendar day | none | writes `OPS-HEARTBEAT` event, then DIGEST | `HEARTBEAT_AT` (`ops.py:41`) |
| `daily` | daily 07:05 Europe/Berlin, weekends included | none | TRACK: fetch and evaluate the Yahoo indicator series (6.4), then DIGEST | `DAILY_AT` (`ops.py:42`); DEFAULT, owner review pending |
| `startup` | once at process start | none | close crashed runs, detect missed slots and heartbeats, then DIGEST | `ops.py:637` |
| backup (not in `ipos-watch`) | daily 23:00 Europe/Berlin; plus archive on Sundays | none | section 8.3 | `backup.sh:3-5,47` |

There is no weekly job inside this stack. The weekly IPOS report and the email poller run in Windows Task Scheduler outside this project; waves W3 to W5 that would touch them are paused (`orchestration/chart-alerts-runs/QUEUE.md:15-17`).

### 6.2 Session gate (hourly)

At each slot `decide_slot` (`ops.py:123-143`) asks `exchange_calendars` for each calendar of the universe (`XETR`, `XNAS`, `XNYS`; end date = today + 400 days, `ops.py:43`). The run happens when for at least one exchange:

1. a session is open at the slot minute (`IN_SESSION`), or
2. a session closed at most 30 minutes before (`POST_CLOSE`, `ops.py:40`), or
3. a completed session has no RULES evaluation yet and the exchange has not reopened (`RULES_CATCHUP`).

Otherwise the slot is logged `SLOT_GATED` and writes no run row. A slot that the loop reaches more than 90 minutes late is dropped, not replayed, and noted as an `F-OPS-02` event (`ops.py:44,809-831`). The container clock is UTC; `Europe/Berlin` comes from the tz database in the image (`ops.py:38`).

### 6.3 One hourly run, in order

Code: `ops._hourly_body` (`ops.py:507-548`) inside `ops._locked` (`ops.py:716`).

| # | Step | What happens | Failure handling |
|---|---|---|---|
| 0 | lock and record | `pg_try_advisory_lock` on a dedicated keepalive connection (key from `ipos-alerts-run`, `ops.py:49-50`); `INSERT INTO runs ... ON CONFLICT (job, scheduled_for) DO NOTHING`, state `RUNNING` | lock not taken: run row `SKIPPED`, `F-OPS-03`; duplicate slot: log `RUN_DUPLICATE`, no run |
| 1 | PRICE | one batched `yfinance.download` per interval (`1d`, `1h`), chunks of 25 symbols (`price.py:272`), `auto_adjust=False`, 15 s timeout; bars marked `complete` only after a 20-minute data-delay allowance (RL-04); upsert into `bars` | `F-PRICE-01..07` become `SYSTEM` events; partial results are kept |
| 2 | STALE check | per symbol and interval: newest complete `1h` bar older than 89 minutes during a session is stale (RL-09); stale symbols emit no market event | one `OPS-STALE:<symbol>` event on stale, one on recovery |
| 3 | LINES | read `drawings` from the TickView SQLite file **read-only**; validate; diff against `lines`; removed or foreign data guarded | `F-LINES-01..06`; an all-foreign or empty read keeps the old snapshot |
| 4 | LINEEVAL | line value per trading day; state machine per line; one `CHART_LINE` event per state change; one failing symbol does not stop the rest (`F-LINEEVAL-06`) | module failure ids relayed as `SYSTEM` events |
| 5 | RULES (only if due) | 37 playbook rules per symbol on completed `1d` bars, once per closed session per exchange (6.4) | one failing symbol does not stop the rest |
| 6 | relay faults | each failure id of steps 1 to 5 becomes one `SYSTEM` event (`state_to` `RAISED`) | an error here does not stop DIGEST |
| 7 | DIGEST | build and send or dry-run the digest (6.5) | send failure: events stay unsent, retried next trigger |
| 8 | close | exactly one terminal state in `runs` | see below |

Terminal states (`ops.py:59`): `SENT`, `SENT_DRY_RUN`, `SUPPRESSED` (nothing new), `DEGRADED` (steps ran with failure ids, RL-15), `SKIPPED` (lock not taken, crash found at start-up, or a failed send with no accepted part).

**Timing.** The whole run has a **20-minute wall-clock deadline** (`RUN_DEADLINE_S`, `ops.py:54`; a SIGALRM raises `RunDeadlineExceeded`, cancels the running query, closes the run `DEGRADED` with `F-OPS-09:deadline`). Postgres connections carry `connect_timeout=10 s`, `statement_timeout=60 s`, `idle_in_transaction_session_timeout=120 s` and TCP keepalives 30/10/3 (`db.py:17-20`). **Measured:** the 7 hourly runs in `runs` took 1.4 to 5.1 s each (`SELECT finished_at - started_at FROM runs`); a 100-symbol synthetic run in tests took about 4 s without network (`runs-out/RUN-17b.md:10`).

### 6.4 What is evaluated

| Family | Subject | Rules | Cadence | Source |
|---|---|---|---|---|
| `CHART_LINE` | the owner's lines | 6 states per line, approach band `max(2.0 %, 0.75 x ATR14)`; kinds `hline`, `hray`, `fib`, `fibext` from any timeframe, `trend`, `ray`, `extended` only if drawn on `1D` (RL-17..RL-20) | every hourly run | `lineeval.py:46-47`; RULINGS |
| `SYMBOL_RULE` | each active watch-list symbol (23) | **37 rules**: 4 built, 33 in waves 1 to 3 (moving averages 5, oscillators 3, volume 2, trend breaks 4, trailing levels 4, drawdown 1, liquidity 2, market conditions 6, cross-rule contradiction flags 10); the 37 ids are `RULE_IDS` (`rules/catalogue.py:22`); 714 state rows exist today; 12 of the 37 are flags built on other rules; a rule without enough history or inputs is "not evaluable" and keeps its state | once per closed session per exchange; weekly rules only on the last session of an ISO week | `rule-catalogue-full.md:16,215-230` |
| `INDICATOR_RULE` | **10 Yahoo-fed registry series** (class a: SPX, NDX, RUT, DAX, GOLD, COPPER, WTI, VIXCLS, EURUSD, US10Y_STOOQ); DAX is already covered by `^GDAXI` as a symbol, so 9 extra Yahoo series are fetched | 13 of the 37 rules (4 built + 9 wave 1) = 96 state rows when run live | daily job 07:05 Berlin, one `1d` batch, no `1h` | `track.py:63-64`; `runs-out/RUN-15-W1.md:6-7`; `configs/indicator_universe.yaml` |
| `INDICATOR_RULE` observation series | 12 series (Treasury and FRED data) | none yet | not built (W2) | section 11.1 |
| `SYSTEM` | the pipeline itself | stale, module failures, missed slots, DB outages, backup failure, heartbeat | as raised | `ops.py` |

**State of the indicator leg in the live database:** the `daily` job has not yet run in the live `public` schema. `runs` contains no `daily` row and `rule_state` holds only the 23 universe symbols. The first scheduled run is 2026-12-11 07:05 Berlin (`runs-out/RUN-15-W1.md:23,47`). A missed `daily` run has no start-up catch-up; the next 07:05 takes it.

**Events, dedupe, digest.**

- **Event.** One row per state change of one subject, not per evaluation. A first evaluation only *seeds* the state and emits nothing.
- **Dedupe key.** `event_id = sha256([family, symbol, subject_id, state_to, session_date])` (`events.py:72`); insert is `ON CONFLICT (event_id) DO NOTHING` (`events.py:121`). One state per subject per session produces one event; a re-run produces none. Known limit: a second transition into the same state within one session is suppressed (R1 F10, section 11.3). `SYSTEM` events dedupe per UTC day (RL-14).
- **Atomicity.** State and event are written in one transaction by the caller (`events.py:5` "R-EVENTS-05"; R1 bottom line 1).
- **Digest.** All events with `digest_id IS NULL` go into one message per trigger, grouped by section `SYSTEM`, `CHART LINES`, `SYMBOL RULES`, `INDICATORS` (`digest.py:39`; indicator section capped at 12 lines, then "+N more"), split at symbol-group boundaries below 3,900 characters (`digest.py:35`), footer "Information only. IPOS places no orders." Each part is sent first, then marked in one transaction together with its `digests` row; the loop stops at the first failed part; 3 attempts 30 s apart for transport errors (`digest.py:360-413`). Markdown control characters in event text are replaced by spaces.
- **Heartbeat text** names symbol count, active line count, stale count and last run state, nothing else (`ops.py:550-557`).

### 6.5 Dry-run and outbox (no Telegram token)

`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` and `TELEGRAM_THREAD_ID` are all empty in the running container (tested `[ -n "$VAR" ]`, values not printed). While the token is empty (`digest.py:375-392`):

- DIGEST sends nothing, writes **no** `digests` row and marks no event; events stay unsent by design.
- It writes `/app-data/alert-digests/<UTC>.md` only when events arrived since the last file, keeps the newest 48 (RL-12), and appends JSON lines to `/app-data/telegram-outbox.jsonl` (newest 5,000 kept; the chat id is written as `<unset>`, never a value).
- The run ends `SENT_DRY_RUN` (new events) or `SUPPRESSED` (nothing new; log `DIGEST_DRY_RUN_UNCHANGED`).
- The start-up `getMe` token probe is skipped (`digest.py:305-311`; `ops.py:640`) and the `F-EVENTS-04` alarm "oldest unsent event over 3 h" is off (`ops.py:536`).

Sending starts by setting the token and chat id and restarting `ipos-watch`; the first live send is an owner check, never tested live (`LEDGER.md:27`, section 11.3). Telegram is called through `ipos/alerts/sender.py` (a thin `sendMessage` request, no polling).

## 7. Configuration

### 7.1 Environment variable names (values never listed)

| Name | Set by | Read by | Meaning |
|---|---|---|---|
| `DB_HOST`, `DB_PORT`, `DB_DATABASE`, `DB_USERNAME` | compose `environment` (`compose.yaml:48-51,101-104`): `postgres`, `5432`, `priv_ipos_alerts`, `priv_ipos_alerts_app` | `ipos/alerts/config.py:105-112` | Postgres connection; a missing key refuses start (`F-OPS-07`) |
| `DB_PASSWORD` | env file | `config.py`; `backup.sh` (as `PGPASSWORD` for `pg_dump` only) | app role password |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `TELEGRAM_THREAD_ID` (optional) | env file | `digest.py:365-366`, `sender.py:34-36` | empty = dry-run |
| `TICKVIEW_DATA_DIR` | compose: `/tickview-data` (ipos-watch, backup), `/data` (tickview) | `config.py:116-117` | location of `tickview.db` |
| `ALERT_UNIVERSE_PATH`, `INDICATOR_UNIVERSE_PATH`, `REGISTRY_PATH` | compose: `/config/*.yaml` | `config.py:71`, `track.py:109,116` | read-only config files; the universe is re-read at every run, so a symbol change needs no rebuild (`ops.py:89`) |
| `BUILD_REF` | image `ENV` from build arg `IPOS_TAG` | `ops.py:792` | written to every `runs.build_ref` and the `SCHEDULE` log line |
| `HEARTBEAT_PATH`, `TELEGRAM_OUTBOX_PATH`, `DIGEST_DRYRUN_DIR`, `BACKUP_DIR` | not set (defaults `/app-data/...`, `/backups`) | `health.py:59`, `digest.py:263,376`, `backup.sh:43` | path overrides |
| `FRED_API_KEY` | not set | named in the W2 spec (`indicator-and-macro-tracking.md:145`); no code reads it yet (`grep -rn FRED_API_KEY ipos/alerts/*.py` returns nothing) | future |
| Compose variables `IPOS_REPO`, `IPOS_TAG` | shell or `deploy/chart-alerts/.env` (git-ignored; `build.sh` writes `IPOS_TAG`) | `compose.yaml:3-6,62` | repo checkout path; image tag `%Y%m%d-%H%M` |

### 7.2 Config files

| File | Role | Edited by |
|---|---|---|
| `configs/alert_universe.yaml` | watch universe: `symbol`, `calendar` (`XNYS`, `XNAS`, `XETR`), `name`, `in_holdings` flag; no amounts | owner |
| `configs/indicator_universe.yaml` | per registry series: `kind`, `data`, `calendar`, `exclude_rules`; strictly 1:1 with the registry | owner or build runs |
| `configs/registry.yaml` | 22 indicators (names, frequencies, Yahoo symbols); shared with the weekly pipeline | build runs |
| `ipos/alerts/migrations/*.sql` | schema | build runs |
| `deploy/chart-alerts/{compose.yaml,build.sh,*/Dockerfile,*/requirements*.txt,backup/*}` | deployment | server architect from now on |

### 7.3 What changes between WSL and the server

| Item | WSL2 today | Server | Source |
|---|---|---|---|
| `IPOS_REPO` | default `/mnt/c/GitDev/Investment` | repo checkout path, e.g. `/srv/ipos` (only 3 read-only file binds depend on it) | `compose.yaml:3-4,62` |
| Env file path | `${HOME}/.config/ipos-alerts/ipos-alerts.env` | same path for the service user, or edit `compose.yaml:45,99` | `compose.yaml:44-46` |
| `shared-db-net` and `postgres` host name | external network; container `ki-basis-shared-postgres` | must exist first, or be replaced by a dedicated Postgres container (Decision A in the plan) | `compose.yaml:123-125`; plan section 4 |
| Image tag | `IPOS_TAG` from `build.sh` | same, built on the server | `build.sh` |
| TickView access | `127.0.0.1:8095` from the Windows browser | SSH port forward to `127.0.0.1:8095` | `compose.yaml:22` |
| Keep-alive of the host | Windows start-up trick; a reboot does not restart WSL | not needed; the host must never suspend | `operations.md:207`; R2 F05 |
| Backup copy | one named volume on the same disk | needs a second failure domain | section 8.3 |
| Clock | WSL clock may drift after host sleep | NTP active | R2 F17 |

Nothing in the images or the Python code changes. `deploy/chart-alerts/compose.yaml` stays one project, one file.

## 8. Operations

### 8.1 Health model

`python -m ipos.alerts.cli healthz` (the container HEALTHCHECK) exits 0 only when all four hold (`health.py:1-14,58-103`):

1. the scheduler loop ticked within 5 minutes (`/app-data/heartbeat`; no database needed);
2. Postgres answers `SELECT 1`;
3. during a session window (an exchange of the universe is open), the last finished `hourly` run is younger than 2 hours, counted from the later of that run and the session open;
4. during a session window, at least one open-exchange symbol has a complete `1h` bar within 89 minutes.

It prints one line (`healthz: OK` or `healthz: UNHEALTHY <reason>`) with no secret. Outside session windows conditions 3 and 4 do not apply. Docker only marks the container `unhealthy`; nothing restarts it and nothing notifies anyone. An independent monitor does not exist (section 11.4).

### 8.2 Heartbeat and visibility rules

- Daily 18:00 Berlin the pipeline writes a `SYSTEM` event `OPS-HEARTBEAT` and triggers DIGEST, also on weekends. Its absence is the owner's alarm. It travels through the pipeline it watches (R2 F04), so the pipeline cannot report its own death.
- Invariant INV-02: every fault becomes an owner-visible `SYSTEM` event or a missing heartbeat (`index.md:15`). At start-up OPS closes crashed `RUNNING` rows as `SKIPPED` (`F-OPS-05`), reports two or more missed slots (`F-OPS-02`) and every date without a heartbeat (`F-OPS-04`) (`ops.py:593-672`).
- Without a Telegram token these `SYSTEM` events reach only the dry-run files and the `events` table.

### 8.3 Backups

Service `ipos-backup` (`backup/backup.sh`), timezone Europe/Berlin:

| What | When | How | Keep | Check |
|---|---|---|---|---|
| `priv_ipos_alerts` | daily 23:00 | `pg_dump -Fc` as the app role to `/backups/priv_ipos_alerts-<UTC>.dump` | 14 | `pg_restore -l` must read it |
| TickView volume | Sundays 23:00 | SQLite online backup API of every `*.db` (WAL included), `PRAGMA integrity_check`, tar.gz of the consistent copy | 4 | `tar tzf` must read it |
| Failure | any failure | log, `last_status = FAILED`, and `cli backup-failed` writes a `SYSTEM` event `F-OPS-08:backup:<date>` into the next digest | | |

Limits: the backups sit on the same host in a Docker volume; no off-host copy exists. The 23:00 schedule has not yet run on its own: the only files are one manual `backup.sh now` at 10:45Z (`runs-out/RUN-11.md:51-56`; `docker exec ... ls -la /backups` today). The shared Postgres cluster itself has no scheduled backup (R2 F01, F06); `ipos-backup` dumps only `priv_ipos_alerts`.

### 8.4 Proven restore (RUN-11b, 2026-12-10)

Commands are in the header of `backup/backup.sh:15-40`; the report is `orchestration/chart-alerts-runs/runs-out/RUN-11b.md`.

- The dump restored into a throwaway `postgres:16` container (digest pinned, no network, no ports) with `pg_restore --no-owner`, exit 0. Exact `count(*)` per table equal to live for **20 of 20 tables** (8 in `public` plus 12 in the two leaked `t_*` schemas).
- The TickView archive unpacked in an `alpine` container: `PRAGMA integrity_check` = `ok`; `drawings` 9 = live 9.
- The app role has no CREATEDB, so a restore needs a scratch Postgres or an admin-created empty database. Restore over live: stop `ipos-watch`, `pg_restore --clean --if-exists --no-owner`. TickView volume: stop `tickview`, remove `-wal` and `-shm`, untar, `chown 10001:10001`.
- Not yet done: a restore on the target server; a restore of the `-Fc` dump with the `priv_ipos_alerts_app` role present (the drill used `--no-owner`).

### 8.5 Logs

stdout and stderr only, `json-file` 10 MB x 3 per container. Format: logfmt, `<UTC time> EVENT run_id=<id> key=value ...`; free text is JSON-quoted; secrets are redacted before logging (`ipos/alerts/logfmt.py`, `digest.py:58-`). Start-up prints `SCHEMA`, `SCHEDULE` (build tag, calendars, `sending=dry-run|on`, next slots), `UNIVERSE`; each run prints `RUN_START` and `RUN_END` with the terminal state. No log shipping exists.

### 8.6 Image tags and rollback

`sh build.sh` sets `IPOS_TAG=%Y%m%d-%H%M`, writes it to the git-ignored `deploy/chart-alerts/.env` and builds `ipos-watch` and `ipos-backup` with that tag, which becomes `BUILD_REF` (`build.sh:5-9`). Rollback: put the older tag in `.env`, `docker compose up -d` (`compose.yaml:5-6`). Images present now: `ipos-watch` `20261210-1144` (running; created 12:04, so rebuilt under the same tag after the 11:44 `.env` write), `2026-12-09`, `dev`; `ipos-backup` `20261210-1144` (created 11:46, i.e. built from an earlier `ipos-watch` build than the running one); `tickview:8056c2f`. A rollback after a schema change is refused by design: the migration runner will not start on a database whose version it does not know (`migrate.py:3-8`). The `tickview` tag is the upstream commit; a TickView change must update `ARG TICKVIEW_COMMIT`, the compose tag and the spec together (`tickview/Dockerfile:3`).

### 8.7 Week-report

`python -m ipos.alerts.cli week-report [--days 7]` reads only the database and the outbox (SELECT only) and prints the one-clean-week evidence. Output of `week-report --days 1` on 2026-12-10, window 2026-12-09 11:06Z to 2026-12-10 11:06Z:

```
runs by terminal state:
  hourly     SENT_DRY_RUN  1
  hourly     SKIPPED       1
  hourly     SUPPRESSED    5
  startup    SUPPRESSED    13
missed slots: 13 (12-09 11:25Z ... 12-09 21:25Z, 12-10 08:25Z, ...)
heartbeats per Berlin day (event/run):  2026-12-09  event=1 run=0
Yahoo failures per symbol (F-PRICE events):  KPTI  F-PRICE-02  1;  KPTI  F-PRICE-07  1
events by family: CHART_LINE=2, SYSTEM=4
dry-run digests written: 2
```

Reading: the 13 "missed" slots come from container restarts and a Windows `.venv` incident on 2026-12-09 (`RUN-11.md:94`), not from the code. There is no one-clean-week record yet; the server move should start that count (assumption A3: "Yahoo tolerates hourly polling of 40 to 50 symbols for weeks", `ASSUMPTIONS.md:94`).

Other CLI commands (`cli.py:1-3`): `init-db`, `fetch`, `check-lines`, `run-once`, `rules-once`, `daily-once`, `digest-once`, `heartbeat-now`, `outbox-tail`, `purge-unsent`, `backup-failed`, `healthz`, `serve`.

## 9. Security

| Topic | State | Source |
|---|---|---|
| Exposure | only `127.0.0.1:8095` (TickView) is published; `ipos-watch` and `ipos-backup` publish nothing; no reverse proxy | `docker inspect` `PortBindings`; `compose.yaml:21-22` |
| TickView authentication | **none**. Anyone who can open the port can edit or delete the owner's lines (integrity, not only reading). NiceGUI listens on `0.0.0.0` inside the container; TickView also tries to reach an Interactive Brokers TWS API about every 80 s and logs the failure (local noise) | R2 F15; `ASSUMPTIONS.md:97` (A7) |
| TickView network | `ipos-alerts_default` only, so Postgres, OpenProject and other tenants cannot reach it | `docker inspect` networks |
| Users | uid 10001 (`tickview`), uid 10002 (`ipos`); no container runs as root at run time | `docker inspect` `Config.User`; `id` in container |
| Hardening beyond non-root | none: writable root filesystem, default capabilities, no `no-new-privileges`, no `pids_limit` | `compose.yaml` (grep in section 3); R2 F12 |
| Secrets | one env file outside Git, mode 600, directory 700; keys by name only in compose; `DB_PASSWORD` reaches `pg_dump` only as `PGPASSWORD`; logs, outbox and events are redacted for the token, chat id and password | `stat`; `backup.sh:11-13`; `digest.py:58-` |
| Env-file gap | `env_file ... required: false`: a missing file starts the container without `DB_*` keys; it then refuses to run (`F-OPS-07`) and the log names the key. `docker inspect` and `docker compose config` print the values to any member of the `docker` group (root-equivalent) | `compose.yaml:46`; R2 F11 |
| Database role | `priv_ipos_alerts_app`: not superuser, no CREATEDB, no CREATEROLE, connection limit 10. It can `CONNECT` to databases `priv_ipos_alerts`, `postgres` and `ipos_activepieces`, and cannot connect to the six `priv_*` and `comm_*` databases of other tenants (`has_database_privilege`, live). Table access in `postgres` and `ipos_activepieces` was not tested | live `SELECT` on `pg_database` |
| Outbound hosts | runtime: `query1.finance.yahoo.com`, `query2.finance.yahoo.com`, `fc.yahoo.com` (443; further `*.yahoo.com` names possible, not verified), `api.telegram.org` (443, unused until the bot exists); build time only: Docker Hub registry, `pypi.org`, `files.pythonhosted.org`, `codeload.github.com` (TickView tarball), `www.postgresql.org` and `apt.postgresql.org` (PGDG key and client). Planned: a US Treasury host (W2; not named in code) and FRED (needs a key) | plan section 2.4; `backup/Dockerfile:8-12` |
| Supply chain | base image pinned by digest; pip pins exact, no hashes; TickView tarball fetched by commit without `--checksum`; PGDG apt key fetched without a pinned fingerprint | `Dockerfile` files; R2 F10; `RUN-11.md:100` |

**The architect must keep closed:**

1. Never publish port 8095 on anything but loopback. Docker-published ports bypass `ufw`; the control is the `127.0.0.1:` prefix in `compose.yaml:22`.
2. Never attach `tickview` to `shared-db-net`; never add an inbound port or the Docker socket to `ipos-watch` or `ipos-backup`.
3. Any reverse proxy in front of TickView needs authentication first.
4. Keep the env file out of Git and unreadable to others; do not copy it through chat.
5. Never run two `ipos-watch` against two databases with Telegram enabled: the run lock does not span databases and the owner would get duplicate digests (R2 checklist step 9). Two stacks on one database are safe: `UNIQUE (job, scheduled_for)` rejects the second run of a slot (`0003`).
6. Do not grant the app role CREATEDB or superuser; tests use a scratch schema for that reason (`tests/alerts/conftest.py`, RUN-17b F15).
7. Keep the shared Postgres pinned and bounded if it hosts other tenants (floating tag `pgvector/pgvector:pg16`, no memory limit; R2 F06).

## 10. Decisions already made

Sources: `05_blueprint/research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md` (D = owner decision, DF = default pending owner review), `orchestration/chart-alerts-runs/RULINGS.md` (RL), `specs/chart-alerts/index.md` (INV). Only decisions that bind the architect.

| ID | Decision | Reason | Source |
|---|---|---|---|
| D6, INV-01 | IPOS never places, routes or stages an order; no order, size or cash field anywhere | owner rule 2026-12-09 | `ASSUMPTIONS.md:24`; `index.md:14` |
| D1 | normal (linear) price charts only | line math assumes linear scale | `ASSUMPTIONS.md:19` |
| D2 | no TradingView | owner decision | `ASSUMPTIONS.md:20` |
| D4 | hourly check, one grouped Telegram message per hour | owner choice, not every 10 minutes | `ASSUMPTIONS.md:22` |
| D5, D9, INV-06 | build in the shared Docker environment on WSL2, final host is the always-on Kubuntu server; no database container added by this project (Decision A in the plan revisits this for the server) | reuse the existing shared Postgres | `ASSUMPTIONS.md:23,27`; `index.md:19` |
| D11, D16 | TickView only draws; IPOS reads the drawings read-only and evaluates them itself against its own price feed | TickView keeps alert state in memory, ignores Yahoo outages, uses calendar-time slopes | `ASSUMPTIONS.md:29,34` |
| D12 | Telegram goes through IPOS's own sender with its own bot, send only, no polling; the community bot and the Hermes token are not reused | avoid Telegram 409 polling conflicts | `ASSUMPTIONS.md:30` |
| D10, D15, D17 | per-symbol playbook rules run on the same prices; 126 market-wide macro rules and the 22 registry indicators join later | owner widened scope on 2026-12-09 | `ASSUMPTIONS.md:28,33,44` |
| D18 | three urgency levels (immediate, hourly bundle, summary) | owner wants immediate messages for extreme index moves | `ASSUMPTIONS.md:35-43`; **not built** (RUN-16) |
| DF8, RL-04, RL-09 | `1h` bars older than 90 minutes in a session are stale; a bar is complete only 20 minutes after its end; lines older than 6 hours count as stale | Yahoo lags XETRA by about 20 minutes | `RULINGS.md:18,23` |
| RL-23 | hourly slot at minute 25 instead of 05 | removes about 20 minutes of avoidable alert latency | `RULINGS.md:37`; `ops.py:39` |
| RL-11, RL-13 | explicit calendar end date today + 400 days everywhere | `exchange_calendars` default end raises on later dates | `RULINGS.md:25,27` |
| RL-14, RL-15 | missing Telegram token means dry-run; steps that ran with failure ids end `DEGRADED`, also in dry-run | no token yet; honest run labels | `RULINGS.md:28-29` |
| RL-12 | dry-run writes a file only when events changed, keeps 48 | readable operator view | `RULINGS.md:26` |
| RL-17..RL-20 | horizontal lines and Fibonacci from any timeframe; sloped lines only drawn on `1D`; unsupported kinds on universe symbols give one `SYSTEM` line per day; foreign symbols skipped silently | TickView interpolates in bar-index space of the drawing timeframe | `RULINGS.md:31-34` |
| RL-07 | one indicator source: the existing TA-Lib `TechnicalEngine`, in the image | one implementation of each indicator | `RULINGS.md:21` |
| RL-06, RL-16, RL-21 | tests run with `uv run --no-project --python 3.12`, never inside the repo `.venv`; `requires-python >= 3.12` | a Linux `uv run` once replaced the Windows venv of the scheduled jobs | `RULINGS.md:20,30,35` |
| DF10 | backups: daily `pg_dump` keep 14, weekly TickView archive keep 4 | irreplaceable lines | `ASSUMPTIONS.md:59`; `backup.sh:45-46` |
| DF9 | a stock split gives a `SYSTEM` line "check lines for <symbol>"; lines are not rescaled | owner redraws | `ASSUMPTIONS.md:58` |
| DF12, DF13, DF14 | universe file with `needs_owner_check` skip rule; env file outside Git at `~/.config/ipos-alerts/`; dry-run files until a token exists | build was not blocked on the owner | `ASSUMPTIONS.md:61-63` |
| DF11 | deployment files live in this repo at `deploy/chart-alerts/` | one repo for code and deployment | `ASSUMPTIONS.md:60` |
| RL-16 (rule) | the architect must not run `uv run` or `uv sync` inside the repo checkout on the Windows side | protects the scheduled Windows jobs | `RULINGS.md:30` |

All `DF` rows are defaults set by the orchestrator "so the build is not blocked"; the owner may change any of them (`ASSUMPTIONS.md:46`). None has been revised so far.

## 11. Known limits and open items

### 11.1 Not built

| Item | State | Source |
|---|---|---|
| Urgency levels and replay check (D18) | queued (RUN-16): no `urgency` column, no immediate message path, no daily or Saturday summary digest | `QUEUE.md:13`; `RUN-16.prompt.md` |
| Observation indicators, W2 (12 series, Treasury and FRED legs, `indicator_obs` table) | queued; needs `FRED_API_KEY` for 9 series; Treasury leg named only as a connector | `QUEUE.md:14`; `indicator-and-macro-tracking.md:419-425` |
| Market rules W3 to W5 (126 macro rules, ingest, dashboard feed) | **paused** since 2026-12-10: they build on the Windows weekly job and wait until it moves to Docker | `QUEUE.md:15-17` |
| Email poller and weekly IPOS report | stay on Windows; the poller is broken until the owner runs four PowerShell lines (RL-22) | `QUEUE.md:20`; `RULINGS.md:36` |
| Retention for `bars`, `events`, `runs`, `digests` | none | section 5.1; R2 F21 |
| External dead-man's switch, off-host backup copy | not built | section 11.4 |
| First live Telegram send | never run; the start-up `getMe` probe is coded and unit-tested only | `RUN-17a.md:11` |

### 11.2 Maturity and external risks

| Risk | Evidence | Consequence |
|---|---|---|
| **TickView is a young, single-maintainer project.** 4 GitHub stars when selected, last upstream push 2026-12-07; no Dockerfile, no CI, no authentication, no stable schema promise; the image is built from a pinned commit | `ASSUMPTIONS.md:77` (F3); `LEDGER.md:57-59`; `tickview/Dockerfile:1-3` | An upstream schema change breaks LINES: guarded by `EXPECTED_USER_VERSION = 4` (RL-03), a contract test that builds the pinned schema, and `F-LINES-02/05/06` events. Update commit, tag and spec together. |
| **Yahoo data is unofficial and personal-use.** `yfinance` scrapes Yahoo endpoints; no SLA; a server IP can be rate-limited (HTTP 429) differently from a home IP; XETRA data lags 20 minutes | `ASSUMPTIONS.md:75,94`; R2 F14 | `F-PRICE-01..07` become `SYSTEM` events, affected symbols go stale and emit no market event. No retry inside a slot; the next slot is the retry. Assumption A3 (weeks of stable hourly polling) is untested. |
| The code is **not in Git**. `git status --short` shows `?? deploy/`, `?? ipos/alerts/`, `?? tests/alerts/`, `?? configs/alert_universe.yaml`, `?? configs/indicator_universe.yaml`, `?? 05_blueprint/specs/chart-alerts/`, `?? orchestration/chart-alerts-runs/`; last commit `ab897b4` predates all of it | live `git status`, `git log` | The server cannot build the images until the owner commits and pushes (R1 F02 P0, R2 F03). Hard gate in the plan. |
| `AGENTS.md` says "sovereign and local"; a separate server is a different machine | `operations.md:232`; plan Q7 | owner decision, plan Decision A |
| The 3 unconfirmed universe entries (`NBIS`, `KPTI`, `NVO`) are skipped; `KPTI` produced `F-PRICE-02/07` events | `week-report`; `UNIVERSE` log line | owner decides |
| The 6 active lines are test drawings per `LEDGER.md:29`; the queue still lists "draw real lines" as an owner action | `QUEUE.md:24`; `lines` count | no real alert signal has been observed; 2 `CHART_LINE` events exist |

### 11.3 Review findings still open

R1 (code review, RUN-13) had 2 P0, 5 P1, 9 P2, 4 P3. Fixed: F01, F03 to F09, F11 to F20 (reports `RUN-11.md`, `RUN-17a.md`, `RUN-17b.md`). Still open:

| Finding | Pri | State |
|---|---|---|
| R1 F02: pipeline not in Git | P0 | open, owner action ("say commit") |
| R1 F10: dedupe suppresses a second transition into the same state within one session, and the `ignored` counter cannot tell it from an idempotent re-run | P2 | open, needs an owner decision (key by bar time, or emit a "repeat" line) |

R2 (environment review, RUN-14) had 1 P0, 6 P1, 8 P2, 7 P3. Fixed or mostly fixed: F01 backup (local only), F02 compose path (default remains `/mnt/c`, `IPOS_REPO` overrides it), F04 healthcheck (no external alarm), F08 limits (no `pids_limit`), F09 log rotation, F13 tags and rollback, F16 stop behaviour, F20 lint (gate currently red, section 12). Open:

| Finding | Pri | State |
|---|---|---|
| F03 not in Git | P1 | open (same as R1 F02) |
| F04 no external dead-man's switch; Telegram unset | P1 | open |
| F05 Kubuntu desktop defaults (sleep, reboots, Docker via snap) | P1 | server task |
| F06, F07 shared Postgres: floating tag, no memory limit, no backup, OpenProject on `0.0.0.0:8083` | P1 | open; only if the shared Postgres moves |
| F10 supply chain: no pip hashes, no `--checksum` on the TickView tarball, no image scan (runtime/test split done) | P2 | open |
| F11 secrets: `required: false`, values visible via `docker inspect` | P2 | open |
| F12 container hardening beyond non-root | P2 | open |
| F14 failure drills never run (Postgres restart, Yahoo blocked, disk full, reboot) | P2 | open |
| F15 TickView unauthenticated UI | P2 | accepted with loopback plus SSH tunnel |
| F17 DST change-over not tested | P3 | open |
| F18 spec drift (`operations.md`, `INTERACTIONS.md`, `LEDGER.md`, `digest-sender.md`) | P3 | open: they still say minute 05, "two services", 153 tests, `ipos/export/telegram.py` as the sender (now `ipos/alerts/sender.py`) |
| F19 operator scripts hard-code WSL paths | P3 | open, not used on the server |
| F21 retention of tables | P3 | open; files capped |

### 11.4 Owner and architect actions pending

Owner (`QUEUE.md:20-26`): commit and push to Forgejo; create the Telegram bot and put its keys in the env file; set `FRED_API_KEY`; draw real lines; decide `NBIS`, `KPTI`, `NVO`; repair the email poller; drop the two leaked `t_*` schemas; decide the F10 dedupe rule; review the `DF` defaults. Architect: Decision A (database), second backup copy, independent monitor with a phone alarm, hardening, failure drills (plan sections 7 and 10).

### 11.5 Statements in SERVER_MIGRATION_PLAN.md that are stale

The plan was written before RUN-17a, RUN-17b and RUN-11 finished. Today (2026-12-10):

| Plan statement | Fact now |
|---|---|
| section 1: `ipos-backup` "not in the compose file yet" | it is, with image, limits and a proven restore (`compose.yaml:90-116`) |
| section 8 items 2, 3, 5, 6, 7, 9, 10, 11, 12 "queued or running" | done: backup, `IPOS_REPO`, healthcheck, limits, log rotation, timeouts and deadline, gap events, slot 25, versioned schema, `UNIQUE (job, scheduled_for)`, 40 s stop grace, date-time tags |
| section 8 item 4 (`required: false`) | still open (`compose.yaml:46`) |
| section 8 item 8 (Telegram) | `getMe` probe built; no live send yet |
| section 1: schema "no version" and `init-db` as a manual step (item 9) | `serve` migrates itself at start-up; `init-db` is idempotent |
| section 1: `tickview-data` "about 1 MB" | 299 kB |
| image tags `2026-12-09` | now `YYYYmmdd-HHMM` |
| the plan's row counts and "7 tables" | 8 tables, migration version 4 |

## 12. Test and quality evidence

| Item | Result | Source |
|---|---|---|
| Test suite | **685 passed**, 0 failed, 0 skipped, **109.35 s** (`pytest tests/alerts`, 18 test files, 307 test functions, 685 with parametrised cases; the database tests ran against Postgres in a scratch schema `ipos_alerts_test_<uuid>`) | `runs-out/RUN-15-W1.md:3,20`; `ls tests/alerts`; `grep -c "def test_"` |
| Suite history | 153 (RUN-05) to 609 (RUN-10c) to 630 (RUN-17a) to 659 (RUN-17b, 92 to 101 s, runtime aim of 90 s missed) to 663 (RUN-11) to 685 (W1) | `LEDGER.md:16`; run reports |
| Re-run in this task | not re-run: the DB tests write to a scratch schema of the shared Postgres and this task changes no database | task rule |
| Test command | `uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt --with-requirements deploy/chart-alerts/ipos-watch/requirements-test.txt pytest tests/alerts` | `RULINGS.md:20`; `requirements-test.txt:2` |
| Type gate | **mypy: pass**, "no issues found in 24 source files" (run 2026-12-10) | `sh deploy/chart-alerts/ipos-watch/check.sh`, mypy step run separately |
| Lint gate | **ruff: FAIL, 2 errors**, both in `ipos/alerts/track.py` added by RUN-15-W1: F401 unused import `StepResult` (`track.py:22`) and S101 `assert` (`track.py:224`). The gate passed at the end of RUN-17b and RUN-11 ("All checks passed"). Not fixed here (docs-only task); reported to the owner for the next build run | `check.sh` output, 2026-12-10 |
| Gate config | ruff rules E, F, B, BLE, S, line length 150; mypy scoped to `ipos/alerts`; kept apart from the repo `pyproject.toml` (RL-16) | `ipos-watch/pyproject-tools.toml` |
| Independent review R1, code (RUN-13, 2026-12-10) | 2 P0, 5 P1, 9 P2, 4 P3. Verdict: logic sound; "Verdict for the Kubuntu move: not yet" until two P0 and four P1 were fixed. 2 of 20 findings still open (section 11.3) | `findings/R1_code_review.md:13-19` |
| Independent review R2, environment (RUN-14, 2026-12-09) | 1 P0, 6 P1, 8 P2, 7 P3. Verdict: "container design is sound enough; the operating model is not" | `findings/R2_environment_review.md:7-13,44` |
| Spec verification V1, V2 | 35 claims checked: 27 verified, 5 contradicted, 3 unverifiable; corrections applied by RUN-02 | `LEDGER.md:71` |
| Re-review after the fixes | none recorded in `QUEUE.md` | `QUEUE.md:5-27` |
| Live evidence | hourly runs 1.4 to 5.1 s; healthcheck healthy on both services; backup and restore drill 20/20 tables, 9/9 drawings; Yahoo failures only for the unconfirmed `KPTI`; no real line has fired except 2 test-line events | sections 6.3, 8.4, 8.7 |
| Cost of the build | USD 33.28 of 79.99 promotional credit through RUN-11b (before W1) | `COSTS.md:33` |

## Failure guard

[P0] This file states facts of 2026-12-10 and goes stale at the next build run: re-read the live values (section 3 to 5, 12) with the commands named in the header before the architect relies on any number, and never let a quiet pipeline, an empty Telegram token or a green `docker ps` stand in for a verified restore, a fired heartbeat and a clean `week-report`.
