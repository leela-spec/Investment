RUN-03c: implement LINEEVAL and EVENTS, apply rulings, build the ipos-watch container and run one real pass against Postgres (critical path O2, part 3).

READ (only these)
1. /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/RULINGS.md (binding rulings RL-01..RL-06).
2. /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/line-evaluator.md sections 1-8 (lines 18-155).
3. /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/event-store.md sections 1-8 (lines 18-136).
4. /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/operations.md: `grep -n -E "R-OPS-0[1-6]|Compose project|Networks|Volumes|Env file|Restart|Logging" operations.md` and read only those lines.
5. The existing code in /mnt/c/GitDev/Investment/ipos/alerts/ (models.py, price.py, lines.py, db.py, schema.sql, config.py), so that you extend it rather than duplicate it.

WRITE / CHANGE
- Apply RL-03 (`lines.py`: `EXPECTED_USER_VERSION = 4`; `daily_timeframe_value = "1D"`) and RL-04 (`price.py`: complete flag uses `now - data_delay_allowance`, 20 minutes). Adjust the tests that cover them.
- `ipos/alerts/lineeval.py`:
  - trading-day index from the exchange calendar;
  - anchor index outside the bar range per R-LINEEVAL-03 (C04 fix);
  - domain per kind (RL-02);
  - line value formula;
  - state machine with the spec thresholds as config;
  - wick touch on 1h high/low; cross on 1h close;
  - stale handling;
  - `LineState` persistence;
  - one `Event` per transition;
  - step result.
- `ipos/alerts/events.py`:
  - `events` table per event-store.md (replace the placeholder in schema.sql);
  - sha256 `event_id` over the dedupe key;
  - insert-or-ignore with the duplicate counter;
  - query of unsent events for DIGEST;
  - `mark_sent`;
  - the BEFORE UPDATE trigger (R-EVENTS-08).
- `ipos/alerts/schema.sql`: `line_state` and the final `events` table. Idempotent.
- `ipos/alerts/cli.py` with `python -m ipos.alerts.cli`:
  - `init-db`: apply the schema.
  - `fetch`: PRICE for the universe.
  - `check-lines [--symbol S]`: prints each active line's value today and its state; no events.
  - `run-once`: PRICE, LINES, LINEEVAL and EVENTS, then prints the step results.
- Tests in tests/alerts/:
  - Use the real fixtures that already exist.
  - Cover:
    - line value on 3 dates across a weekend, for a sloped line built from two fixture bars;
    - anchor beyond the last bar;
    - each state transition firing once;
    - a re-run produces no duplicate event;
    - hysteresis stops chatter;
    - a stale symbol produces no market event.
- `deploy/chart-alerts/ipos-watch/Dockerfile`:
  - python:3.12-slim pinned to the same digest as tickview;
  - installs requirements.txt;
  - copies only ipos/__init__.py and ipos/alerts/;
  - non-root user;
  - CMD `python -m ipos.alerts.cli run-once` (the scheduler comes in a later run).
- `deploy/chart-alerts/compose.yaml`, add service `ipos-watch`:
  - build context repo root (`../..`), dockerfile `deploy/chart-alerts/ipos-watch/Dockerfile`;
  - `env_file: ${HOME}/.config/ipos-alerts/ipos-alerts.env` (mark `required: false`);
  - environment DB_HOST=postgres, DB_PORT=5432, DB_DATABASE=priv_ipos_alerts, DB_USERNAME=priv_ipos_alerts_app, TICKVIEW_DATA_DIR=/tickview-data;
  - volume `tickview-data:/tickview-data:ro`;
  - networks: default plus external `shared-db-net`;
  - `restart: "no"` for now.

DATABASE PASSWORD WITHOUT SEEING IT
- The env file may not exist yet: the owner has not created the Telegram bot.
- Create /home/$USER/.config/ipos-alerts/ipos-alerts.env (mode 600, directory mode 700) only if it does not exist. Copy the DB_PASSWORD value from the line PRIV_IPOS_ALERTS_PW in /mnt/c/GitDev/ki-basis-shared/.env with a one-line shell command that never prints it, for example:
  `grep '^PRIV_IPOS_ALERTS_PW=' /mnt/c/GitDev/ki-basis-shared/.env | sed 's/^PRIV_IPOS_ALERTS_PW=/DB_PASSWORD=/' > "$f"`
- Add empty TELEGRAM_BOT_TOKEN=, TELEGRAM_CHAT_ID= and TELEGRAM_THREAD_ID= lines.
- Never cat, echo or grep-print that file afterwards; check it only with `test -s` and `grep -c '^DB_PASSWORD=.\+'`.

RUN (WSL; only this project's containers)
1. Tests: `cd /mnt/c/GitDev/Investment && uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt pytest tests/alerts` (RL-06). Fix code until all pass; do not weaken tests.
2. `cd deploy/chart-alerts && docker compose build ipos-watch`.
3. `docker compose run --rm ipos-watch python -m ipos.alerts.cli init-db`.
4. `docker compose run --rm ipos-watch python -m ipos.alerts.cli run-once`. Expected: bars stored for the confirmed universe entries; zero lines (the owner has not drawn yet); no crash.
5. `docker compose run --rm ipos-watch python -m ipos.alerts.cli check-lines` (expected: "no active lines").

REPORT /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-03c.md
- Files with line counts.
- The pytest summary.
- Output of steps 3 to 5, with secrets impossible by construction.
- The number of bars stored per interval.
- Any spec gap (do not edit specs).

Reply with one line: RUN-03c OK <passed>/<total> bars=<n>, or RUN-03c BLOCKED: <reason>.
