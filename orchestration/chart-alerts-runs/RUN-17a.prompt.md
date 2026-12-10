RUN-17a: fix code-review findings that make failures visible and runs robust. Model: Sonnet.

READ (only these)
- /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/R1_code_review.md: rows and detail sections for F03, F04 (connection and statement timeouts and the run deadline only; the healthcheck comes in RUN-11), F07 (getMe start-up probe only: dry-run safe, skipped when no token), F08, F09, F12, F17, F19, F20; plus "The 5 changes" item 4 (RUN-D).
- /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/RULINGS.md
- The code those findings cite.

FIX
- F03: every dropped or missed slot and every DB reconnect writes an F-OPS-02 SYSTEM event that reaches the digest. Change the test at test_ops.py (the reviewer cites :503) to assert the event.
- F04: Postgres connect_timeout and statement_timeout plus keepalives on every connection; a whole-run deadline (20 min, RL from W8/C18) that ends the run as DEGRADED with a SYSTEM event; Yahoo call timeouts.
- F07: start-up `getMe` probe when a token is set; a clear SYSTEM event if it fails; skipped in dry-run.
- F08: TickView schema guards for the three paths the reviewer names, plus one contract test built from the pinned CREATE TABLE text, not a hand copy.
- F09: per-symbol exception isolation in LINEEVAL, like RULES.
- F12: alert latency. Move the hourly slot from minute 05 to minute 25 so the bar that closed at :00 is complete after the 20-minute Yahoo allowance. Update the schedule tests and the spec line in operations.md (one exact edit) citing a new ruling RL-23 that you append to RULINGS.md.
- F17: one shared logfmt `log` helper with quoted free text.
- F19: replace the blind excepts and the try/except/pass with narrow exceptions, except the OPS top-level loop guard, which stays broad but logs and writes a SYSTEM event.
- F20: outbox retention, keeping the newest 5,000 lines.

RUN
1. Tests: `cd /mnt/c/GitDev/Investment && uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt --with jinja2 pytest tests/alerts`. All pass; never weaken a test.
2. `cd deploy/chart-alerts && docker compose build ipos-watch && docker compose run --rm ipos-watch python -m ipos.alerts.cli init-db && docker compose up -d ipos-watch && sleep 40 && docker compose logs --tail 15 ipos-watch`.
Never run uv inside the repo without --no-project. Never touch .venv. Never send Telegram.

REPORT /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-17a.md:
- per finding: done or not, file:line, and the evidence (a command and its output);
- the pytest summary with its runtime;
- the log tail.
Reply with one line: RUN-17a OK <findings done>/<total> <passed>/<total>.
