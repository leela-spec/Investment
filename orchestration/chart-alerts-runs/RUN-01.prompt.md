RUN-01: prepare critical-path step O1 (owner setup). Write files only. Run no SQL, no Docker command, no script you write.

CONTEXT (use qmd as described in the run rules, or read the named files directly; Windows paths C:\X are /mnt/c/X in your shell)
- Decisions: C:\GitDev\Investment\05_blueprint\research\2026-12-07-chart-level-alerting\ASSUMPTIONS.md (D1-D14).
- Postgres house pattern: ...\findings\C3_shared_infrastructure.md section 2. Copy the structure of the house script C:\GitDev\leela-op178\setup-priv-roles.sh (read it; do not modify it).
- Specs: C:\GitDev\Investment\05_blueprint\specs\chart-alerts\operations.md (deployment, env keys), price-feed.md (`UniverseEntry` fields).
- Live facts measured by the orchestrator on 2026-12-09 (read-only query):
  - Existing databases: comm_firefly, comm_openproject, comm_paperless, ipos_activepieces, postgres, priv_firefly, priv_openproject, priv_paperless.
  - App role connection limits: 20, 40, 30 per tenant, which sums to 180 of max_connections 200.
  - `priv_ipos_alerts` does not exist.

WRITE THESE FILES
1. C:\GitDev\Investment\orchestration\chart-alerts-runs\setup\setup-priv-ipos-alerts.sh
   - Bash for WSL Ubuntu, modeled line by line on setup-priv-roles.sh.
   - Abort if `PRIV_IPOS_ALERTS_PW` already exists in ki-basis-shared/.env.
   - Generate the password with `openssl rand -hex 24` and append it as `PRIV_IPOS_ALERTS_PW`. Never echo it.
   - Create role `priv_ipos_alerts_app` LOGIN CONNECTION LIMIT 10.
   - Create database `priv_ipos_alerts` owned by that role.
   - REVOKE CONNECT FROM PUBLIC; GRANT CONNECT to the role.
   - Use `docker exec -i ki-basis-shared-postgres psql -U postgres`.
   - `set -euo pipefail`. A header comment states: owner runs it once from WSL, what it changes, and how to undo it (DROP statements in a comment).
2. C:\GitDev\Investment\orchestration\chart-alerts-runs\setup\ipos-alerts.env.example
   - Key names only, empty values.
   - Include every env key that operations.md and digest-sender.md name (Telegram bot token, chat id, optional thread id, Postgres host, port, db, user, password reference). One comment line per key saying where its value comes from.
3. C:\GitDev\Investment\configs\alert_universe.yaml (draft)
   - Use the `UniverseEntry` fields exactly as price-feed.md defines them.
   - Start with the three trial symbols NVDA (XNAS), SAP.DE (XETR), ^GDAXI (XETR index; check how price-feed.md treats indices).
   - Then add the current holdings you can identify from repo data: configs/portfolio_mapping.yaml, the latest data/exports snapshot, and the portfolio CSV/PDF parsers' outputs if present.
   - Mark every entry whose Yahoo ticker you inferred rather than read with `needs_owner_check: true`, plus a comment naming the source.
   - Do not invent tickers. If an instrument has no clear Yahoo ticker, list it in a comment block "unmapped" instead.
   - Header comment: draft, owner completes to 40-50 symbols.
4. C:\GitDev\Investment\orchestration\chart-alerts-runs\runs-out\RUN-01.md: a report with
   (a) each file written with its line count;
   (b) the holdings found, with their source file:line;
   (c) entries needing an owner check;
   (d) anything in the specs that conflicts with the house pattern;
   (e) the exact command the owner runs in WSL to execute the setup script.

RULES
- Write only the four files above.
- No secret values anywhere.
- No order, position-size or cash fields in the universe file.
- Reply with one line: RUN-01 OK, or RUN-01 BLOCKED: <reason>.
