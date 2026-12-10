# Run queue (orchestrator; one Goose run at a time unless noted)

Order follows the owner's priority on 2026-12-09/10: make the alert pipeline solid, then extend it, and build only what will run on the Kubuntu server. Moving the other IPOS jobs into Docker comes later. Each run starts only after the previous report is checked. Results go in `runs-out/`; costs and status in `RUNLOG.md`.

| Order | Run | Content | State |
|---|---|---|---|
| 1 | RUN-10b | Rule wave 2 (trend structure and break, retracement, volume, trailing stops) | done, $2.66, 347 tests |
| 2 | RUN-10c | Rule wave 3 (trend alignment, correction, cross-module flags, market regime) | done, $3.34, 609 tests, all 37 rules |
| 3 | RUN-13 | Independent code review (read-only) | done, $1.54, 2 P0, 5 P1, 9 P2, 4 P3 |
| 4 | RUN-17a, RUN-17b | Fix runs: failures visible, timeouts, TickView guards, latency (a); versioned schema, types, test isolation and speed, scale (b) | done: a $2.07 (630 tests), b $3.34 (659 tests, 92 s) |
| 5 | RUN-11 | Robustness: backup and restore test, health check, limits, logs, clean stop, image tags, no `/mnt/c` path, week-report | done, $1.23, 663 tests, healthy; restore drill RUN-11b done ($0.17): 20/20 tables equal, TickView 9/9 drawings |
| 6 | RUN-15-W1 | Indicators: Yahoo series (class a) | done, $2.26, 685 tests |
| 7 | RUN-16 | Urgency levels (D18) and replay of the immediate triggers | queued |
| 8 | RUN-15-W2 | Indicators: Treasury and FRED observations (class b, c) | queued |
| 9 | RUN-15-W3 | Market rules in the weekly pipeline | PAUSED 2026-12-10: builds on the Windows weekly job; waits until that job moves to Docker |
| 10 | RUN-15-W4 | Market-rule ingest and digest section | PAUSED (depends on W3) |
| 11 | RUN-15-W5 | Dashboard feed | PAUSED (renders in the Windows weekly report; redesign for the server) |
| 12 | RUN-18 | Server migration plan for the server architect (docs only) | done, $1.33: 05_blueprint/specs/chart-alerts/SERVER_MIGRATION_PLAN.md |

Owner actions that unlock value:
- run the 4 PowerShell lines that repair the email poller (RL-22);
- create the Telegram bot;
- set the FRED key;
- draw real lines;
- decide NBIS, KPTI and NVO;
- say "commit".
| 13 | RUN-19 | System description for the server architect (docs only) | done, $1.60: 05_blueprint/specs/chart-alerts/SYSTEM_DESCRIPTION.md |
