RUN-15-W3: implement build wave W3 of the indicator and macro tracking spec. Model: Sonnet.

READ (only these)
- /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/indicator-and-macro-tracking.md: section 11, row W3 (scope, depends on, done when); the requirements, contracts, failure modes and tests that row names; section 10 open items that concern W3.
- /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/I1_indicator_tracking_design.md: only the sections the spec row cites.
- /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/RULINGS.md
- The existing code you extend, in ipos/alerts/ (and for W3 ipos/advisor/, ipos/run.py, ipos/report/). Extend it; do not build parallel code paths.

RULES
- Implement exactly the scope of row W3. Prove every "done when" item with a command and its output.
- This wave touches the weekly pipeline code (ipos/advisor, ipos/run.py). Do NOT run the weekly pipeline against the live warehouse: use a temporary copy, as the spec says. Do not change scripts/*.ps1 or Task Scheduler.
- Tests: `cd /mnt/c/GitDev/Investment && uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt --with-requirements deploy/chart-alerts/ipos-watch/requirements-test.txt pytest tests/alerts` (if requirements-test.txt does not exist yet, add `--with jinja2`). All tests pass; never weaken a test.
- Then rebuild and restart only this project's service: `cd deploy/chart-alerts && docker compose build ipos-watch && docker compose run --rm ipos-watch python -m ipos.alerts.cli init-db && docker compose up -d ipos-watch`.
- Never run uv inside the repo without --no-project. Never touch .venv. Never send Telegram.

REPORT /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-15-W3.md:
- one line per "done when" item with its evidence;
- file:line per change;
- the pytest summary;
- any spec ambiguity and your resolution (no spec edits).

Reply with one line: RUN-15-W3 OK <done-when met>/<total> <passed>/<total>.
