#!/usr/bin/env bash
# Wait (up to 30 min) for the next hourly ipos-watch run to finish, then print its step lines. Read-only.
cd /mnt/c/GitDev/Investment/deploy/chart-alerts || exit 1
for _ in $(seq 1 90); do
  if docker compose logs --since 40m ipos-watch 2>&1 | grep -q "RUN_END.*job=hourly"; then break; fi
  sleep 20
done
docker compose logs --since 40m ipos-watch 2>&1 \
  | grep -E "RUN_START|RUN_END|PRICE|LINES|LINEEVAL|RULES|DIGEST|Traceback|Error|FAILED" \
  | cut -c1-230 | tail -25
