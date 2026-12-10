RUN-08: fix the terminal-state label of hourly runs, then rebuild and restart. Small, exact change.

PROBLEM (measured on the live run 2026-12-09 19:05Z, run_id 7ebde92c-5736-4b80-a8c8-a3f1966a12b0)
- Every step ran: LINES OK, PRICE DEGRADED, RULES DEGRADED, STALE DEGRADED, DIGEST OK (dry run), LINEEVAL OK.
- The run was nevertheless recorded as `SKIPPED`.
- /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/FLOWS.md defines:
  - `SKIPPED` = "Run did not evaluate; logged".
  - `DEGRADED` = "Digest sent with a stale or partial marker".
- Ruling RL-15: a run whose steps ran but reported failure IDs ends `DEGRADED`, in dry-run mode too. `SKIPPED` stays only for a run that evaluated nothing: overlap lock, aborted body, all steps failed.

DO
1. Find where `ipos/alerts/ops.py` (or digest.py) maps a dry run with failure IDs to `SKIPPED`: `grep -n "SKIPPED" /mnt/c/GitDev/Investment/ipos/alerts/*.py`. Change only that mapping.
2. Add one test in tests/alerts/ for the case of steps run with failure IDs under a dry run, expecting `DEGRADED`. Keep the existing tests that expect `SKIPPED` for the overlap lock and aborted body.
3. `cd /mnt/c/GitDev/Investment && uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt pytest tests/alerts`. All tests must pass.
4. `cd deploy/chart-alerts && docker compose build ipos-watch && docker compose up -d ipos-watch && sleep 30 && docker compose logs --tail 6 ipos-watch`. The universe line must list NBIS, NVO and KPTI as skipped.
5. Append to /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/RULINGS.md one table row: `| RL-15 | Live run 2026-12-09 19:05Z labelled SKIPPED although all steps ran | Steps ran with failure IDs -> DEGRADED, also in dry run; SKIPPED only when nothing was evaluated. | FLOWS.md terminal states |`

REPORT /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-08.md: the file:line changed, the pytest summary, the log lines.
Reply with one line: RUN-08 OK <passed>/<total>.
