RUN-15-W5: implement build wave W5 of the indicator and macro tracking spec. Model: Sonnet.

READ (only these)
- /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/indicator-and-macro-tracking.md: section 11, row W5 (scope, depends on, done when); the requirements, contracts, failure modes and tests that row names; section 10 open items that concern W5.
- /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/I1_indicator_tracking_design.md: only the sections the spec row cites.
- /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/RULINGS.md
- The existing code you extend, in ipos/alerts/ (and for W3 ipos/advisor/, ipos/run.py, ipos/report/). Extend it; do not build parallel code paths.

RULES
- Implement exactly the scope of row W5. Prove every "done when" item with a command and its output.
- The report change must render with both JSON files missing (age banner or empty state), so the weekly report never breaks.
- Tests: `cd /mnt/c/GitDev/Investment && uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt --with-requirements deploy/chart-alerts/ipos-watch/requirements-test.txt pytest tests/alerts` (if requirements-test.txt does not exist yet, add `--with jinja2`). All tests pass; never weaken a test.
- Then rebuild and restart only this project's service: `cd deploy/chart-alerts && docker compose build ipos-watch && docker compose run --rm ipos-watch python -m ipos.alerts.cli init-db && docker compose up -d ipos-watch`.
- Never run uv inside the repo without --no-project. Never touch .venv. Never send Telegram.

REPORT /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-15-W5.md:
- one line per "done when" item with its evidence;
- file:line per change;
- the pytest summary;
- any spec ambiguity and your resolution (no spec edits).

Reply with one line: RUN-15-W5 OK <done-when met>/<total> <passed>/<total>.
