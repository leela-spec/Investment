RUN-17b: fix code-review findings on schema versioning, type safety, tests and scale. Model: Sonnet.

READ (only these)
- /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/R1_code_review.md: rows and detail sections for F06 (RUN-E), F11, F13, F14, F15, F16, F18.
- /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/RULINGS.md
- The code those findings cite.

FIX
- F06 versioned schema:
  - split schema.sql into numbered migrations under ipos/alerts/migrations/; add a `schema_migrations` table and a runner under an advisory lock, called by `serve` and `init-db`;
  - refuse to start on a version mismatch;
  - remove the duplicated rule-id CHECK (validate rule ids in code against the catalogue list instead);
  - tests for a fresh install and for an upgrade from today's schema: dump the live schema with `pg_dump --schema-only` from the running database through the app role, read-only, as the upgrade fixture.
- F14: fix all mypy errors in ipos/alerts. Add `[tool.ruff]` and `[tool.mypy]` sections scoped to ipos/alerts in a new deploy/chart-alerts/ipos-watch/pyproject-tools.toml (do NOT edit the repo pyproject.toml). Run ruff with `--fix` for the safe auto-fixes. Report the remaining counts.
- F15: tests stop touching the live database.
  - Create a test database on the fly per session (e.g. `priv_ipos_alerts_test`) only if the app role can; otherwise use a separate schema with `search_path`, dropped at teardown.
  - Make silent DB skips explicit (skip with a reason, or fail in CI mode).
  - Add tests for the failure modes the reviewer lists as untested.
- Test runtime: the suite takes 249 s. Profile with `--durations=15`. Cut the slowest by sharing fixtures and computed indicators per session (no behavior change), aiming under 90 s. Report before and after.
- F11: PRICE batching and N+1 queries at 50 to 100 symbols. Measure with 100 symbols from fixtures (no network), aiming at one run under 60 s.
- F13: split the digest's sender import so the alert image no longer pulls duckdb and pydantic (a thin local sender module that calls the same Bot API), or justify keeping it in the report.
- F16: a UNIQUE constraint on runs (job, scheduled_for).
- F18: split rules.py by module family into a package, keeping the imports stable; remove the unused `restated` plumbing.

RUN
1. Tests: `cd /mnt/c/GitDev/Investment && uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt --with jinja2 pytest tests/alerts`. All pass; never weaken a test.
2. `cd deploy/chart-alerts && docker compose build ipos-watch && docker compose run --rm ipos-watch python -m ipos.alerts.cli init-db && docker compose up -d ipos-watch && sleep 40 && docker compose logs --tail 15 ipos-watch`.
Never run uv inside the repo without --no-project. Never touch .venv. Never send Telegram.

REPORT /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-17b.md:
- per finding: done or not, file:line, and the evidence (a command and its output);
- the pytest summary with its runtime;
- the log tail.
Reply with one line: RUN-17b OK <findings done>/<total> <passed>/<total>.
