# RUN-11: operations hygiene (B1-B4, B6-B9; B5 removed 2026-12-10)

Date 2026-12-10. Paths are repo-relative to `Investment/`. Result: **RUN-11 OK 663/663** (restore test skipped, see section 5).

## 1. Changes (file:line)

| Item | Change | Where |
|---|---|---|
| B1 | `ipos-backup` service; image from the ipos-watch image (same `python:3.12-slim@sha256:5b5fe8...` digest) plus PGDG `postgresql-client-16` (+81 MB: 629 MB vs 548 MB). Chosen over `postgres:16` (larger, no python for the failure hook). | `deploy/chart-alerts/compose.yaml:79-105`, `deploy/chart-alerts/backup/Dockerfile:1-17` |
| B1 | `backup.sh`: daily 23:00 Europe/Berlin, `pg_dump -Fc` keep 14, Sunday volume archive keep 4, `now` runs both, `pg_restore -l` check, failure hook, restore note in header | `deploy/chart-alerts/backup/backup.sh:1-33` (header), `:35-36` (keep), `:52-72` (dump), `:75-93` (volume), `:118-` (loop) |
| B1 | Volume archive uses the SQLite online backup (tickview.db is WAL; the main file was 4 KB, data sat in a 927 KB `-wal`), then tar of that copy; the volume mount is read-only | `deploy/chart-alerts/backup/sqlite_snapshot.py:1-45`, `compose.yaml:96` |
| B1 | Named volume `ipos-alerts-backups`; password only from the same env file | `compose.yaml:98,110`, `compose.yaml:86-88` |
| B1 | Hook `backup-failed --reason`: SYSTEM event `F-OPS-08:backup:<date>` (once per day), reason redacted and cut to 160 chars | `ipos/alerts/cli.py:178-187,209-210` |
| B2 | Universe bind `${IPOS_REPO:-/mnt/c/GitDev/Investment}/configs/alert_universe.yaml`; `IPOS_REPO` documented in the header; the only other `/mnt/c` is that default and the header text | `compose.yaml:3-4,60` (`grep -n mnt/c compose.yaml`) |
| B3 | `requirements-test.txt` (jinja2==3.1.6, markupsafe==3.0.4); image installs runtime requirements only; header of `requirements.txt` carries the new command | `deploy/chart-alerts/ipos-watch/requirements-test.txt:1-5`, `requirements.txt:1-2` |
| B4 | `week-report [--days 7]`: runs by state, missed slots, heartbeats per Berlin day, F-PRICE failures per symbol, events by family, dry-run digests (outbox) | `ipos/alerts/report.py:1-85`, `ipos/alerts/cli.py:171-176,207-208` |
| B4 | Test | `tests/alerts/test_run11.py:25-55` (`test_week_report_...`) |
| B6 | `healthz` (exit 0 only if: loop tick < 5 min, Postgres reachable, last hourly run < 2 h during a session [age counted from the later of run and session open], newest complete 1h bar within 89 min for an open exchange); prints one line | `ipos/alerts/health.py:1-105`, `ipos/alerts/cli.py:216-217` |
| B6 | Tick file `/app-data/heartbeat` written each loop pass, nap step and step call | `ipos/alerts/ops.py:52,392-404,426,756,821` |
| B6 | HEALTHCHECK of ipos-watch, interval 5 m | `compose.yaml:72-78` |
| B6 | Tests (tick, reasons, steps) | `tests/alerts/test_run11.py:58-110` |
| B7 | Limits (numbers in section 3) and json-file logging 10m x 3 on all three services | `compose.yaml:11-15` (anchor), `:27-29`, `:67-71`, `:103-105` |
| B8 | `stop_grace_period: 40s`; sleep steps <= 5 s (`SLEEP_STEP_S`, `nap`); SIGTERM handler already existed (`ops.py:serve_main`) | `compose.yaml:67`, `ops.py:51,407-415,850,874,877` |
| B9 | Tag `%Y%m%d-%H%M` via build arg `IPOS_TAG`; `build.sh` writes it to the git-ignored `./.env`; `BUILD_REF` = tag; startup `SCHEDULE` line prints `build=` | `compose.yaml:42-43,85`, `ipos-watch/Dockerfile:28-30`, `deploy/chart-alerts/build.sh:1-9`, `ops.py:835` |
| B9 side | `.gitignore` (`.env`) and `.gitattributes` (`*.sh` LF) | `deploy/chart-alerts/.gitignore`, `.gitattributes` |

Rollback proof: `ipos-alerts/ipos-watch:2026-12-09` still exists next to `ipos-alerts/ipos-watch:20261210-1144`.
Startup log: `SCHEDULE run_id=- build=20261210-1144 calendars=XETR,XNAS,XNYS ...`.

## 2. Tests

`uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt --with-requirements deploy/chart-alerts/ipos-watch/requirements-test.txt pytest tests/alerts`
-> `663 passed in 81.99s` (4 new tests in `test_run11.py`). `sh deploy/chart-alerts/ipos-watch/check.sh`: ruff "All checks passed", mypy "no issues found in 23 source files".

## 3. Limits (B7), from `docker stats --no-stream` before the change, +100 %

| Service | Measured | Limit | CPU |
|---|---|---|---|
| tickview | 608.7 MiB, 0.54 % CPU | `mem_limit: 1280m` (1218 rounded up) | `cpus: "1.0"` |
| ipos-watch | 173.9 MiB (cgroup `memory.peak` 178 MiB), 0.00 % CPU | `mem_limit: 384m` (348 rounded up) | `cpus: "1.0"` (one run is single-threaded; 100 % headroom on 0.5 % is meaningless) |
| ipos-backup | 3.3 MiB idle (new) | `mem_limit: 256m` (pg_dump, SQLite copy) | `cpus: "0.5"` |

After `up -d`: ipos-watch 173.9 MiB / 384 MiB, tickview 183.8 MiB / 1.25 GiB, ipos-backup 3.3 MiB / 256 MiB; `docker inspect` shows `Memory=402653184 NanoCpus=1000000000`, `LogConfig json-file max-size 10m max-file 3`. Peak during a full hourly run was not sampled (the next slot was 50 min away); the 384m limit is 2.1x the measured peak.

## 4. healthz and backup

```
$ docker compose exec ipos-watch python -m ipos.alerts.cli healthz
healthz: OK            (exit 0; container status "Up (healthy)")
$ docker compose run --rm ipos-backup /backup/backup.sh now
2026-12-10T10:45:02Z backup dump ok priv_ipos_alerts-20261210T104501Z.dump 479149 bytes
2026-12-10T10:45:02Z backup volume ok tickview-data-20261210T104502Z.tar.gz 44951 bytes; tickview.db integrity=ok drawings=9
$ ls -l /backups   (volume ipos-alerts_ipos-alerts-backups)
-rw-r--r-- 1 ipos ipos     24 Dec 10 10:45 last_status          (OK 2026-12-10T10:45:02Z)
-rw-r--r-- 1 ipos ipos 479149 Dec 10 10:45 priv_ipos_alerts-20261210T104501Z.dump
-rw-r--r-- 1 ipos ipos  44951 Dec 10 10:45 tickview-data-20261210T104502Z.tar.gz
```

Failure path (run with `DB_HOST=nonexistent BACKUP_DIR=/tmp/bk`, so no live event or status file): exit 1, log `backup FAILED pg_dump failed: pg_dump: error: could not translate host name ...`. With an unreachable database the event cannot be written either (`the failure event could not be written`); with a reachable database the hook writes the event (test `test_backup_failed_writes_one_redacted_system_event_per_day`). Not tested live: a failure with a reachable database (it would put a false event into the owner's digest).

## 5. Restore comparison

Throwaway database: **skipped**. `create database priv_ipos_alerts_restoretest` as `priv_ipos_alerts_app` -> `ERROR:  permission denied to create database` (role has no CREATEDB; `select rolcreatedb` = f). The restore commands in the `backup.sh` header are therefore marked untested; T-OPS-09 stays open until an admin creates the empty database.

Substitute check, no write: `pg_restore -l` passes on the dump (also built into `backup.sh`), and the table data inside the dump versus the live database, schema `public`:

| table | dump | live |
|---|---|---|
| bars | 17910 | 17910 |
| lines | 6 | 6 |
| events | 6 | 6 |

Finding (not fixed, outside scope): `priv_ipos_alerts` holds two leaked pytest schemas `t_fcf0a047f787` and `t_7508ddb8c68f` (3 event rows); they are in the dump (raw `COPY` count for `events` shows 9). Origin unknown (may predate this run). Owner decision: drop them.

## 6. week-report --days 1

```
week-report: 1 day(s), 2026-12-09 10:45Z to 2026-12-10 10:45Z
runs by terminal state:
  hourly     SENT_DRY_RUN  1
  hourly     SKIPPED       1
  hourly     SUPPRESSED    5
  startup    SUPPRESSED    12
missed slots: 12 (12-09 11:25Z, 12-09 12:25Z, 12-09 13:25Z, 12-09 14:25Z, 12-09 15:25Z, 12-09 16:25Z, 12-09 17:25Z, 12-09 18:25Z, 12-09 19:25Z, 12-09 20:25Z, 12-09 21:25Z, 12-10 08:25Z)
heartbeats per Berlin day (event/run):
  2026-12-09  event=1 run=0
Yahoo failures per symbol (F-PRICE events):
  KPTI       F-PRICE-02  1
  KPTI       F-PRICE-07  1
events by family: CHART_LINE=2, SYSTEM=4
dry-run digests written: 2
```

Reading: the missed slots come from the many container restarts and the Windows `.venv` incident of 2026-12-09, not from this change. "Missed" counts in-session and post-close slots without an hourly run record; RULES catch-up slots are not counted as expected.

## 7. Notes

- Plain `docker compose build` reuses the tag in `./.env` (it overwrites that tag); use `sh build.sh` for a new tag. Without `.env` the tag is `dev`.
- A run in progress cannot be interrupted by SIGTERM; the loop stops after it (a run is normally under 1 minute; `stop_grace_period` 40 s). The tick is written during a run at every step.
- PGDG apt key is fetched over HTTPS without a pinned fingerprint at build time (no gpg in the image).
- Not touched: spec text (`operations.md`), `.venv`, Docker engine settings.
