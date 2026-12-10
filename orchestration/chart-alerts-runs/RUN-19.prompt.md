RUN-19: write the system description of the IPOS alert pipeline for the server architect. Companion to SERVER_MIGRATION_PLAN.md. Documents only; change no code; start nothing. Model: Sonnet.

AUDIENCE
A server architect who knows Linux, Docker and Postgres but nothing about IPOS. They must be able to judge the migration plan from this file plus the plan. They should not have to read the 12 spec files. Plain, exact, tables over prose, with numbers and versions verified from the repo or from read-only commands. Cite path:line for each fact.

READ (verify every fact; do not copy unverified claims)
- Code and config:
  - /mnt/c/GitDev/Investment/ipos/alerts/ (module list and one-line roles; migrations/; cli.py commands);
  - deploy/chart-alerts/ (compose.yaml, Dockerfiles, requirements*, backup/, pyproject-tools.toml);
  - configs/alert_universe.yaml, configs/indicator_universe.yaml.
- Specs: /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/:
  - index.md, INTERACTIONS.md (objects, edges), FLOWS.md;
  - operations.md (schedule, health, backup);
  - digest-sender.md (dry-run, urgency if present);
  - rule-catalogue-full.md (bottom line and module table only);
  - indicator-and-macro-tracking.md (bottom line and wave table only);
  - LEDGER.md;
  - SERVER_MIGRATION_PLAN.md (to align, not to repeat).
- Decisions: /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md (D1-D18, DF1-DF14, later to-dos) and /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/RULINGS.md (RL-01..RL-23).
- Reviews: findings/R1_code_review.md and findings/R2_environment_review.md (which findings are fixed: see runs-out/RUN-17a.md, RUN-17b.md, RUN-11.md, RUN-11b.md).
- State:
  - orchestration/chart-alerts-runs/QUEUE.md, COSTS.md, runs-out/RUN-15-W1.md;
  - live read-only facts: `docker compose ps`, image sizes, volume sizes, the database size, the migration version (`select max(version) from schema_migrations`), row counts per table, and `python -m ipos.alerts.cli week-report --days 1`.

WRITE /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/SYSTEM_DESCRIPTION.md
Flat OKF frontmatter (type Specification; id IPOS-SPEC-ALERT-SYSTEM-DESCRIPTION; status current; as_of 2026-12-10).
1. Purpose in five lines: what the owner gets, what it never does (no trading).
2. Context diagram (Mermaid): owner, TickView, ipos-watch, ipos-backup, Postgres, Yahoo, US Treasury, Telegram (dry-run today), the shared Docker environment.
3. Components table: container, image and base digest, process, user, ports, volumes, networks, restart policy, healthcheck, limits.
4. Software stack table: Python version, key libraries with pins (yfinance, pandas, TA-Lib, exchange_calendars, psycopg, NiceGUI via TickView), the TickView commit, the Postgres version.
5. Data:
   - the Postgres schema (tables, owner module, purpose, row counts today, migration version, retention);
   - the volumes and what lives in them;
   - which data is irreplaceable (the owner's lines) and which can be fetched again (bars).
6. Processing:
   - the hourly run steps in order, with their timing (slot minute 25, session gates, the 20-minute run deadline);
   - the daily and weekly jobs;
   - what rules are evaluated (37 per-symbol rules, indicators per W1);
   - how events, dedupe and the digest work;
   - dry-run and outbox while no Telegram token exists.
7. Configuration: env variable names only (never values), config files, and what changes between WSL and the server.
8. Operations: health check semantics, the heartbeat, backups and the proven restore (RUN-11b), logs, image tags and rollback, and the week-report.
9. Security: exposure (TickView loopback only, no auth), non-root users, secrets handling, outbound hosts, and what the architect must keep closed.
10. Decisions already made: a table of decision ID, the decision, the reason, and the source. Only those that matter to the architect.
11. Known limits and open items: what is not built (urgency levels and replay RUN-16, observation indicators W2, market rules W3-W5 paused); maturity risks (TickView: young single-maintainer project; Yahoo: unofficial, personal use); review findings still open (P2/P3 not fixed); owner actions pending.
12. Test and quality evidence: test count, runtime, the lint and type gates, the independent reviews and their verdicts.
End with a failure guard (one line).

Reply with one line: RUN-19 OK <sections>.
