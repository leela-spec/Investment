RUN-18: write the server migration plan for the IPOS alert pipeline. The owner will send it to the server architect. Documents only: change no code, start or stop nothing, connect to no server. Model: Sonnet.

AUDIENCE AND TONE
A server engineer who knows Linux and Docker but not IPOS. Plain, exact, numbered, with commands. No marketing. Mark every assumption, and list every question the architect must answer.

READ (evidence; cite path:line)
- /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/R2_environment_review.md (whole file, especially section 4, the Kubuntu checklist).
- /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/R1_code_review.md: P0 and P1 rows.
- /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/C3_shared_infrastructure.md (shared Postgres, networks, tenants, roles).
- /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/operations.md: the deployment and platform-notes sections.
- /mnt/c/GitDev/Investment/deploy/chart-alerts/ (compose.yaml, Dockerfiles, requirements), /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/setup/ (setup and env scripts), RULINGS.md, QUEUE.md.
- qmd collection ki-basis-infra-docs (via `cmd.exe /c "qmd search ..."`) for how the shared stack (ki-basis-shared Postgres, Hermes, OpenProject) is meant to reach the server, and what MasterOfArts says about the Kubuntu/Forgejo server (M09).
- /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md: D5, D9, D12 and A4.
- Live facts (read-only docker commands):
  - image sizes;
  - volume names and sizes (`docker system df -v` filtered to ipos-alerts);
  - the database size of priv_ipos_alerts.

SCOPE
- Only the alert pipeline: the compose project `ipos-alerts` with `tickview`, `ipos-watch` and the backup service once RUN-11 adds it; its Postgres database `priv_ipos_alerts`; its volumes; its env file.
- The Windows weekly pipeline and the email poller are OUT of scope. Name them in one "Later" section only.

WRITE /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/SERVER_MIGRATION_PLAN.md
Flat OKF frontmatter (type Runbook; id IPOS-RUNBOOK-ALERTS-SERVER-MIGRATION; status draft; as_of 2026-12-10).
1. Bottom line: what moves, what the server must provide, the estimated downtime, and the two or three decisions the architect must make first.
2. Architecture on the server: a container and network diagram (Mermaid), ports, volumes, data flows, outbound hosts (Yahoo, Telegram), with nothing exposed publicly.
3. Server prerequisites, as a checklist with verification commands:
   - OS settings for an always-on service on Kubuntu: power and suspend, unattended-upgrades reboots, time sync;
   - Docker Engine from the official repository, not snap; Compose v2; log driver defaults;
   - the user and groups;
   - disk layout and space;
   - firewall;
   - SSH access for the owner (tunnel, so TickView `127.0.0.1:8095` can be reached).
4. Decision A, the database. Option 1: reuse a shared ki-basis Postgres on the server; the shared stack must move first. Option 2: a dedicated Postgres 16 container in the `ipos-alerts` project. Compare them against AGENTS.md (no duplicate database containers on the local workstation; does that rule apply on the server?), backups, isolation and effort. Recommend one and state the trade-off.
5. Transfer method:
   - code via Git: the owner's Forgejo on the same server is the natural remote. Steps: push from the workstation and clone on the server. It needs the work committed first; say so.
   - Images built on the server from the repo. Pin and verify the base digest.
   - Data:
     - `pg_dump -Fc` of priv_ipos_alerts, restored with `pg_restore`;
     - a TickView volume copy via `sqlite3 .backup` or a tar of a stopped volume, with the exact commands;
     - the env file through a secure channel, never Git; give the owner the steps.
6. Migration runbook, numbered, with commands:
   - freeze and final backup on WSL;
   - transfer;
   - restore;
   - start;
   - verify (health check, one hourly run, a dry-run digest, the TickView lines visible through the SSH tunnel);
   - cut over: stop the WSL stack, so two stacks never run at once; cite the runs uniqueness finding F16 of the code review;
   - rollback steps and when to use them.
7. Operations on the server: backups (schedule, retention, an off-host copy), monitoring (healthcheck, heartbeat, a dead-man switch independent of the pipeline), updates (images, TickView pin), log rotation, restore drill.
8. Open items that block or risk the move. Take them from R1, R2 and QUEUE.md, marking which fix runs close them (RUN-11, RUN-17a, RUN-17b) and which stay with the owner (Telegram bot, commit to Git).
9. Later: the Windows weekly pipeline and the email poller, with what moving them would need (one paragraph each). Paused waves W3-W5.
10. Questions for the server architect (numbered).
End with a failure guard (one line).

Reply with one line: RUN-18 OK <sections>.
