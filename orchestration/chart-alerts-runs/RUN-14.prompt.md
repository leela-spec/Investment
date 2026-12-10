RUN-14: independent ENVIRONMENT review: resilience, security, operability and readiness for the Kubuntu server. Model: Sonnet.

SCOPE
- /mnt/c/GitDev/Investment/deploy/chart-alerts/ (compose.yaml, Dockerfiles, requirements, backup if present).
- /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/setup/ (setup scripts, env handling).
- /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/operations.md (deployment section).
- The shared environment it joins: /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/C3_shared_infrastructure.md and qmd collection ki-basis-infra-docs (call qmd as described in the run rules).
- The running containers (read-only docker commands).

CHECK AT LEAST
- restart and recovery after a WSL or host reboot, a Postgres restart, a Yahoo outage and a full disk;
- resource limits;
- image pinning and the supply chain (base digest, pip pins, the TickView source tarball);
- the non-root user and file permissions on the volumes;
- secrets handling (the env file, the shared .env);
- network exposure (TickView without auth on 127.0.0.1; what changes on a server);
- time zone and clock;
- backups and restore;
- monitoring and the heartbeat: who notices a failure today, with no Telegram yet;
- logs: rotation and size;
- Windows-only assumptions (`/mnt/c`, `.venv`, Task Scheduler);
- what a server engineer needs, as a concrete handover checklist: ports, volumes, env, a migration order, and rollback.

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

REPORT /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/R2_environment_review.md
- Bottom line (5 lines).
- Ranked findings table.
- A "Kubuntu move checklist" section (numbered steps).
- The 5 changes you would make first, each as a small run-sized task.
Reply with one line: RUN-14 OK P0=<n> P1=<n> P2=<n> P3=<n>.
