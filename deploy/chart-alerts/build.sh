#!/bin/sh
# B9: build with a date-time tag so a rebuild never overwrites the previous image (rollback = set IPOS_TAG back).
# Writes the tag to ./.env (compose reads it for `up`, `run`, `ps`), then builds ipos-watch and ipos-backup.
set -eu
cd "$(dirname "$0")"
tag="${IPOS_TAG:-$(date +%Y%m%d-%H%M)}"
printf 'IPOS_TAG=%s\n' "$tag" > .env
docker compose build
echo "built ipos-alerts/ipos-watch:$tag and ipos-alerts/ipos-backup:$tag"
