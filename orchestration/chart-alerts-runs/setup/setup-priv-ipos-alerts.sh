#!/bin/bash
# setup-priv-ipos-alerts.sh  --  critical-path step O1 (owner setup), chart-line alerts.
#
# WHO / WHEN: the owner runs this ONCE, by hand, from WSL Ubuntu:
#   bash /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/setup/setup-priv-ipos-alerts.sh
#
# WHAT IT CHANGES (and nothing else):
#   1. Appends two lines to /mnt/c/GitDev/ki-basis-shared/.env: a comment line and
#      PRIV_IPOS_ALERTS_PW=<48 hex chars from `openssl rand -hex 24`>. The value is never echoed.
#   2. In the shared Postgres container ki-basis-shared-postgres:
#        CREATE ROLE priv_ipos_alerts_app LOGIN ... CONNECTION LIMIT 10
#        CREATE DATABASE priv_ipos_alerts OWNER priv_ipos_alerts_app
#        REVOKE CONNECT ... FROM PUBLIC; GRANT CONNECT ... TO priv_ipos_alerts_app
#   It touches no existing role, no existing database and no running container.
#   Connection-limit budget: existing app roles sum to 180 of max_connections 200
#   (measured 2026-12-09); this role adds 10, so the sum becomes 190.
#
# MODEL: leela-op178/setup-priv-roles.sh (same structure; house pattern, C3 section 2).
#
# ABORTS (exit 1, changes nothing) when PRIV_IPOS_ALERTS_PW is already in the env file,
# so a second run never regenerates the password and never drifts from the database.
#
# UNDO (run by hand, in this order, only if you want to remove what this script made):
#   docker exec -i ki-basis-shared-postgres psql -U postgres -v ON_ERROR_STOP=1 <<'SQL'
#   DROP DATABASE IF EXISTS priv_ipos_alerts;
#   DROP ROLE IF EXISTS priv_ipos_alerts_app;
#   SQL
#   then delete the line PRIV_IPOS_ALERTS_PW=... (and its comment line) from
#   /mnt/c/GitDev/ki-basis-shared/.env with an editor. Never paste the value anywhere.
#
# PARTIAL FAILURE: the password is appended BEFORE the SQL runs (house pattern). If the SQL
# fails, run the UNDO block (DROP ... IF EXISTS is safe), remove the env line, and run again.
set -euo pipefail
ENV_FILE=/mnt/c/GitDev/ki-basis-shared/.env
PG=ki-basis-shared-postgres

if grep -q '^PRIV_IPOS_ALERTS_PW=' "$ENV_FILE" 2>/dev/null; then
  echo "PRIV_IPOS_ALERTS_PW already present in $ENV_FILE — not regenerating. Aborting to avoid drift." >&2
  exit 1
fi

PRIV_IPOS_ALERTS_PW=$(openssl rand -hex 24)

{
  echo ""
  echo "# --- IPOS chart alerts (priv_ipos_alerts) — added $(date -u +%Y-%m-%dT%H:%M:%SZ) ---"
  echo "PRIV_IPOS_ALERTS_PW=$PRIV_IPOS_ALERTS_PW"
} >> "$ENV_FILE"

docker exec -i "$PG" psql -U postgres -v ON_ERROR_STOP=1 <<SQL
CREATE ROLE priv_ipos_alerts_app LOGIN PASSWORD '$PRIV_IPOS_ALERTS_PW' CONNECTION LIMIT 10;
CREATE DATABASE priv_ipos_alerts OWNER priv_ipos_alerts_app;
REVOKE CONNECT ON DATABASE priv_ipos_alerts FROM PUBLIC;
GRANT CONNECT ON DATABASE priv_ipos_alerts TO priv_ipos_alerts_app;
SQL

echo "=== roles ==="
docker exec -i "$PG" psql -U postgres -tAc "SELECT rolname||' (limit '||rolconnlimit||')' FROM pg_roles WHERE rolname LIKE 'priv_%' ORDER BY 1;"
echo "=== databases ==="
docker exec -i "$PG" psql -U postgres -tAc "SELECT datname||' owner='||pg_catalog.pg_get_userbyid(datdba) FROM pg_database WHERE datname LIKE 'priv_%' ORDER BY 1;"
