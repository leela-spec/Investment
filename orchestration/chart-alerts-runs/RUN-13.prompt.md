RUN-13: independent CODE review of the IPOS alert pipeline. Model: Sonnet.

SCOPE
- /mnt/c/GitDev/Investment/ipos/alerts/ (all modules) and /mnt/c/GitDev/Investment/tests/alerts/.
- Specs for intent: /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/ (index.md, INTERACTIONS.md, FLOWS.md; open a module spec only when checking a specific behavior).
- Rulings: /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/RULINGS.md.

CHECK AT LEAST
- correctness and idempotency of PRICE, LINES, LINEEVAL, EVENTS, DIGEST and OPS;
- error handling and timeouts on every external call (Yahoo, Postgres, SQLite, Telegram);
- the transaction boundaries;
- the schema migration approach (ad hoc idempotent SQL versus a migration tool);
- type safety (mypy result), lint (ruff result), dead code and duplication;
- test quality: real fixtures versus mocks, negative controls, flaky time handling, coverage gaps against the specs' failure modes;
- logging (structured, no secrets);
- performance at 50 to 100 symbols;
- the code paths that would break if TickView changes its schema.

RULES FOR THIS REVIEW
- Read-only. Change no file except your one report. Start, stop or rebuild no container. Change no database.
- You may run read-only analysis in /tmp only:
  - `uv run --no-project --python 3.12 --with ruff ruff check <path>`;
  - `uv run --no-project --python 3.12 --with mypy --with-requirements /mnt/c/GitDev/Investment/deploy/chart-alerts/ipos-watch/requirements.txt mypy --ignore-missing-imports <path>`;
  - `docker inspect`, `docker compose config`, `docker stats --no-stream`, `docker compose ps`, `docker compose logs --tail 50`.
- Every finding cites file:line or a command with its output (first lines).
- Judge against named, current standards: for example the Docker best practices docs, 12-factor app, PostgreSQL docs, Python packaging, OWASP for exposed services, and SRE practices for scheduled jobs. Cite the standard by name and URL; fetch the page if your tools allow. Do not invent standards.
- Be critical. The owner asked whether this environment is truly complete and well designed for a move to a Kubuntu server. Say what you would build differently now that it exists.
- Rank findings P0 (breaks or loses data) to P3 (polish). For each: the problem, the evidence, the concrete fix, the effort (S/M/L), and whether it blocks the server move.

REPORT /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/R1_code_review.md
- Bottom line (5 lines).
- Ranked findings table.
- The 5 changes you would make first, each as a small run-sized task.
Reply with one line: RUN-13 OK P0=<n> P1=<n> P2=<n> P3=<n>.
