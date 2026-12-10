RUN-07: align the spec text with the orchestrator rulings and the built code. Minimal exact edits only; change no code.

FILES YOU MAY EDIT
/mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/{price-feed.md, line-source.md, line-evaluator.md, rule-evaluator.md, event-store.md, digest-sender.md, operations.md, LEDGER.md}
Write the report to /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-07.md.

SOURCE OF TRUTH
/mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/RULINGS.md (RL-01..RL-14) and each ruling's cited run report in runs-out/ (read only the cited item).

RULES
- One small exact replacement per change (assert the old text occurs once). Never rewrite a file.
- Keep IDs. Keep EARS + MUST style and [P0]-[P3] tiers.
- Where a ruling closes an OPEN or VERIFY item, replace that item with the ruled value plus "(RULINGS RL-xx)".
- Where code behavior was kept as reported (RL-05, RL-08, RL-14), state that behavior in the owning requirement or failure row, citing the run item.
- Do not add history or status to specs. LEDGER.md is the only file that takes dated state.

LEDGER.md (dated 2026-12-09, measured state only): one row per module.
- built: yes/no.
- tests: count from runs-out/RUN-05.md, 153 total.
- last real run: the RUN id and its observable result.
- Add the TickView row: container healthy, 6 test drawings present (RUN-06).

REPORT: one line per ruling RL-01..RL-14 with file:line changed, and any ruling you could not place.

Reply with one line: RUN-07 OK <rulings placed>/14.
