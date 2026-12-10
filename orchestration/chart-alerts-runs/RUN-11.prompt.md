RUN-11: operations hygiene (quick wins H1 ranks 4, 9; environment review R2 findings F01, F02, F04, F08, F09, F13, F16). Model: Sonnet. Also read /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/R2_environment_review.md rows F01, F02, F04, F08, F09, F13, F16 and section 3.

READ (only these)
- /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/H1_next_quick_wins.md (rows for ranks 4, 6 and 9, and the blocker list).
- /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/RULINGS.md
- /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/operations.md: `grep -n -E "R-OPS-14|DF10|backup" operations.md` and read only those lines.
- /mnt/c/GitDev/Investment/deploy/chart-alerts/compose.yaml, ipos-watch/Dockerfile, ipos-watch/requirements.txt
- /mnt/c/GitDev/Investment/scripts/run_pipeline_automated.ps1: around line 169 only (the status write).
- /mnt/c/GitDev/Investment/ipos/alerts/cli.py, ops.py

CHANGES
B1 Backups (R-OPS-14, DF10).
- Add `deploy/chart-alerts/backup/backup.sh`, run by a new compose service `ipos-backup`. It uses the same python:3.12-slim digest, or the postgres:16 client image pinned by digest. Choose the smaller and say which.
- Daily at 23:00 Europe/Berlin:
  - `pg_dump -Fc` of `priv_ipos_alerts` into the named volume `ipos-alerts-backups`, keeping 14 files;
  - weekly (Sunday) a tar of the `tickview-data` volume, read-only mount, keeping 4.
- The password comes from the same env file; it is never printed.
- On failure, write a SYSTEM event through the existing EVENTS insert (a small `python -m ipos.alerts.cli backup-failed --reason ...` hook), so it reaches the digest.
- Add a restore note as a header comment: exact commands, tested once below.
B2 Kubuntu blocker: replace the `/mnt/c/...` bind of the universe file with `${IPOS_REPO:-/mnt/c/GitDev/Investment}/configs/alert_universe.yaml` and document `IPOS_REPO` in the compose header. Do the same for any other `/mnt/c` path in compose.
B3 Test dependency: add jinja2 (exact pin) to deploy/chart-alerts/ipos-watch/requirements-test.txt (a new file). The test command becomes `--with-requirements requirements.txt --with-requirements requirements-test.txt`. The image keeps only the runtime requirements.
B4 `week-report` CLI (O5, O6, A3). `python -m ipos.alerts.cli week-report [--days 7]` prints:
- runs by terminal state;
- missed slots;
- heartbeats present per day;
- Yahoo failures per symbol;
- events by family;
- dry-run digests written.
It reads only the database and the outbox. Add one test.
B5 (removed 2026-12-10: Windows-only, not part of the server build)
B6 Health model (R2 F04, section 3 item 5).
- Add `python -m ipos.alerts.cli healthz`. It exits 0 only if all of these hold:
  - the scheduler loop ticked in the last 5 minutes;
  - the last hourly run during a session window is under 2 hours old;
  - Postgres is reachable;
  - the newest complete 1h bar is under the stale limit during a session.
  Otherwise it exits non-zero and prints a one-line reason.
- Use it as the HEALTHCHECK of `ipos-watch` in compose (interval 5 min).
- Write the loop tick time to `/app-data/heartbeat` so the check needs no database for the tick test.
B7 Limits and logs (R2 F08, F09):
- compose `mem_limit` and `cpus` for both services. Size them from `docker stats --no-stream` plus 100% headroom, and state the numbers.
- json-file logging with `max-size: 10m`, `max-file: 3` for every service in this project.
B8 Clean stop (R2 F16):
- `stop_grace_period: 40s` for `ipos-watch`.
- The serve loop sleeps in steps of at most 5 s and exits cleanly on SIGTERM.
B9 Rollback-safe image tags (R2 F13): tag images with the build date and time (`%Y%m%d-%H%M`) through a build arg, so a rebuild no longer overwrites the previous image. Print the tag in the startup log.

RUN
1. Tests: `cd /mnt/c/GitDev/Investment && uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt --with-requirements deploy/chart-alerts/ipos-watch/requirements-test.txt pytest tests/alerts`. All must pass.
2. `cd deploy/chart-alerts && docker compose build && docker compose up -d`.
3. Run one backup now: `docker compose run --rm ipos-backup /backup/backup.sh now`.
4. Restore test into a throwaway database `priv_ipos_alerts_restoretest`:
   - create it with the app role;
   - `pg_restore` the dump;
   - count rows in `bars`, `lines` and `events` and compare with the live database;
   - drop the throwaway database.
   - If the app role cannot create databases, skip this step and say so.
5. `docker compose run --rm ipos-watch python -m ipos.alerts.cli week-report --days 1`

REPORT /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-11.md: file:line per change B1-B9, the healthz output, the pytest summary, the backup file list, the restore comparison, the week-report output.
Reply with one line: RUN-11 OK <passed>/<total>.
