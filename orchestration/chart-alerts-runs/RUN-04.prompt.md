RUN-04: implement DIGEST (dry-run until a Telegram token exists) and OPS (scheduler, stale check, heartbeat), then run the service (critical path O3 + O5).

READ (only these)
1. /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/RULINGS.md.
2. /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/digest-sender.md lines 18-144.
3. /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/operations.md lines 18-194.
4. /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/FLOWS.md (scenarios S1-S4).
5. The existing code in /mnt/c/GitDev/Investment/ipos/alerts/ and tests/alerts/ (extend it; do not duplicate it).
6. /mnt/c/GitDev/Investment/ipos/export/telegram.py: `send_telegram_message` only. Reuse it through import; do not change it.

WRITE / CHANGE
- `ipos/alerts/digest.py`:
  - Owns the `digests` table.
  - Groups unsent events: SYSTEM first, then CHART_LINE, then SYMBOL_RULE, then by symbol.
  - Uses the literal layout template from digest-sender.md; escapes Markdown control characters; splits at 3,900 characters.
  - Send-then-mark: `mark_sent` only after a 2xx reply.
  - Dry run (DF14): while TELEGRAM_BOT_TOKEN is empty, write the message to `/app-data/alert-digests/<UTC time>.md` (named volume `ipos-alerts-data`, mounted in `ipos-watch`), mark the digest `DRY_RUN` and leave the events unsent. They go out with the first real send. Confirm this behavior against digest-sender.md; if the spec says otherwise, follow the spec.
  - No holdings values, sizes, cash or broker data.
- `ipos/alerts/ops.py`:
  - Owns the `runs` table (replace the placeholder).
  - Scheduler inside the service. Use APScheduler if the spec names it; otherwise a simple loop with the exchange calendar.
  - Schedule: hourly at minute 05 while XNYS, XNAS or XETR is in session or within 30 minutes after its close, plus the RULES catch-up slot from R-OPS-03.
  - Overlap lock with `pg_try_advisory_lock` and keepalives (R-OPS-04).
  - Stale check right after PRICE.
  - Missed-run check at start-up.
  - Daily heartbeat at 18:00 Europe/Berlin as a SYSTEM event, which the digest sends even when no other events exist.
  - One RunRecord per run with exactly one terminal state.
- `ipos/alerts/cli.py`: add `serve` (scheduler loop), `digest-once`, `heartbeat-now`.
- `compose.yaml`: `ipos-watch` runs `serve` with `restart: unless-stopped`; add the named volume `ipos-alerts-data` at `/app-data`.
- Tests (real fixtures; freeze time with a fixed `now` argument, not by sleeping):
  - layout and grouping;
  - split at 3,900;
  - dry run writes a file and keeps events unsent;
  - a 2xx marks events sent, a non-2xx keeps them unsent (stub the HTTP layer);
  - scheduler slots for a US+XETR day including a half day;
  - overlap lock;
  - missed-run detection;
  - heartbeat at 18:00 Berlin across a daylight-saving change;
  - every run ends in exactly one terminal state.

RUN (WSL; only this project's containers)
1. `cd /mnt/c/GitDev/Investment && uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt pytest tests/alerts`. Fix code until all pass; never weaken a test.
2. `cd deploy/chart-alerts && docker compose build ipos-watch && docker compose run --rm ipos-watch python -m ipos.alerts.cli init-db`.
3. `docker compose run --rm ipos-watch python -m ipos.alerts.cli heartbeat-now`, then `... digest-once`.
   Expected: one DRY_RUN digest file containing the SYSTEM heartbeat line.
   Show the file content; it contains no secret by construction.
4. `docker compose up -d ipos-watch`, wait 60 s, then `docker compose ps` and `docker compose logs --tail 20 ipos-watch`.

REPORT /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-04.md
- Files with line counts.
- The pytest summary.
- Outputs of steps 3 and 4, including the dry-run digest text.
- The next 5 scheduled slots the service computed.
- Spec gaps (do not edit specs).

Reply with one line: RUN-04 OK <passed>/<total>, or RUN-04 BLOCKED: <reason>.
