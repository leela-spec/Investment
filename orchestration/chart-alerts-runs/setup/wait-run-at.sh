#!/usr/bin/env bash
# Wait (up to 75 min) until the run scheduled for $1 (e.g. 2026-12-09T20:05) has ended, then print its lines. Read-only.
slot="$1"
cd /mnt/c/GitDev/Investment/deploy/chart-alerts || exit 1
for _ in $(seq 1 225); do
  rid=$(docker compose logs --since 90m ipos-watch 2>&1 | grep "RUN_START" | grep "scheduled_for=${slot}" | grep -o "run_id=[^ ]*" | tail -1)
  if [ -n "$rid" ] && docker compose logs --since 90m ipos-watch 2>&1 | grep "RUN_END" | grep -q "$rid"; then
    docker compose logs --since 90m ipos-watch 2>&1 | grep "$rid" | cut -c1-230
    exit 0
  fi
  sleep 20
done
echo "TIMEOUT waiting for run at ${slot}"
exit 1
