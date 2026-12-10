#!/bin/bash
# ipos-backup (RUN-11 B1; R-OPS-14, DF10). Information only: it reads data and writes archives, nothing else.
#   backup.sh          service mode: every day at 23:00 Europe/Berlin
#                        - pg_dump -Fc of $DB_DATABASE (priv_ipos_alerts) -> $BACKUP_DIR/priv_ipos_alerts-<UTC>.dump, keep 14
#                        - on Sundays also the TickView volume -> $BACKUP_DIR/tickview-data-<UTC>.tar.gz, keep 4
#   backup.sh now      one cycle now: dump AND volume archive; exit code 0 only when both succeeded
# Volume archive: the volume is mounted read-only at $TICKVIEW_DATA_DIR. tickview.db runs in WAL mode (its newest data
# sits in tickview.db-wal), so sqlite_snapshot.py copies it with the SQLite online backup API into a temp dir and the tar
# holds that consistent copy (a tar of the live files would lose the WAL).
# Failure: the reason goes to the log and, through `python -m ipos.alerts.cli backup-failed`, into the events table as
# a SYSTEM event (F-OPS-08), so the next digest carries it. $BACKUP_DIR/last_status holds `OK <UTC>` or `FAILED <UTC>`.
# The password (DB_PASSWORD, from the same env file as ipos-watch) is passed to pg_dump only as PGPASSWORD and is never
# printed; this script never uses `set -x`.
#
# RESTORE (tested end to end on 2026-12-10, RUN-11b, orchestration/chart-alerts-runs/runs-out/RUN-11b.md: 20/20 tables and the
# TickView drawings count equal to live, integrity_check ok). Run in deploy/chart-alerts. The dump holds tables, data,
# indexes and triggers of priv_ipos_alerts, not roles; use --no-owner.
#   1. list files:          docker compose run --rm ipos-backup ls -l /backups
#   2. database drill (worked 2026-12-10; the app role has no CREATEDB, so use a throwaway Postgres, never the shared one):
#        docker pull postgres:16     # pin: postgres@sha256:ce81150802644ddfac1db4da9e63be6f2a3818aa6ee98a7a28838aeea65dc37a
#        docker run -d --rm --name ipos-restore-drill --network none -e POSTGRES_PASSWORD="$(head -c24 /dev/urandom | base64 | tr -dc A-Za-z0-9)" postgres@sha256:ce81150802644ddfac1db4da9e63be6f2a3818aa6ee98a7a28838aeea65dc37a
#        docker cp ipos-alerts-ipos-backup-1:/backups/<file>.dump /tmp/drill/ ; docker cp /tmp/drill ipos-restore-drill:/tmp/drill
#        docker exec ipos-restore-drill psql -U postgres -c "create database drill"
#        docker exec ipos-restore-drill pg_restore -U postgres -d drill --no-owner /tmp/drill/<file>.dump    (exit 0)
#      compare exact counts per table, restored vs live (the same query in both, live through the app role via ipos-backup):
#        select schemaname||'.'||tablename, (xpath('/row/c/text()', query_to_xml(format('select count(*) as c from %I.%I',
#          schemaname, tablename), false, true, '')))[1]::text from pg_tables
#          where schemaname not in ('pg_catalog','information_schema') order by 1
#      clean up: docker stop ipos-restore-drill (--rm removes it); rm -rf /tmp/drill
#      (with an admin-created empty database the same pg_restore works through the ipos-backup service: createdb is then not needed.)
#      Restore over the live database: stop ipos-watch, `pg_restore --clean --if-exists --no-owner -d priv_ipos_alerts`.
#   3. TickView volume:     stop tickview, then
#        docker compose run --rm --no-deps -v ipos-alerts_tickview-data:/restore --user root ipos-backup \
#          sh -c 'rm -f /restore/tickview.db-wal /restore/tickview.db-shm && tar xzf /backups/<file>.tar.gz -C /restore \
#                 && chown -R 10001:10001 /restore'
#      then start tickview. (UID 10001 owns the TickView volume.)
#      archive drill (worked 2026-12-10, no volume touched): docker run -d --rm --name ipos-restore-drill-sqlite alpine sleep 300;
#        docker cp <file>.tar.gz ipos-restore-drill-sqlite:/tmp/t.tgz; docker exec ipos-restore-drill-sqlite sh -c 'apk add --no-cache sqlite;
#        mkdir /tmp/x && tar xzf /tmp/t.tgz -C /tmp/x && sqlite3 /tmp/x/tickview.db "PRAGMA integrity_check; select count(*) from drawings;"'
#        -> ok, 9 (live: 9); live count read-only: docker exec ipos-alerts-ipos-backup-1 python -c (sqlite3 file:/tickview-data/tickview.db?mode=ro)
set -u -o pipefail

BACKUP_DIR="${BACKUP_DIR:-/backups}"
SRC_DIR="${TICKVIEW_DATA_DIR:-/tickview-data}"
KEEP_DUMPS=14
KEEP_VOLUMES=4
RUN_AT_HOUR=23
export TZ=Europe/Berlin
STOP=0
trap 'STOP=1' TERM INT

log() { printf '%s backup %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }

fail() {  # fail <reason>: log, SYSTEM event, status file; returns 1
    local reason="$1"
    log "FAILED $reason"
    printf 'FAILED %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$BACKUP_DIR/last_status" 2>/dev/null
    python -m ipos.alerts.cli backup-failed --reason "$reason" || log "the failure event could not be written"
    return 1
}

prune() {  # prune <glob-prefix> <keep>
    ls -1t "$BACKUP_DIR"/$1* 2>/dev/null | tail -n +"$(($2 + 1))" | xargs -r rm -f
}

do_dump() {
    local ts tmp final err
    ts=$(date -u +%Y%m%dT%H%M%SZ)
    tmp="$BACKUP_DIR/.${DB_DATABASE}-$ts.part"
    final="$BACKUP_DIR/${DB_DATABASE}-$ts.dump"
    err=$(PGPASSWORD="${DB_PASSWORD:-}" pg_dump -Fc -h "${DB_HOST:-}" -p "${DB_PORT:-5432}" -U "${DB_USERNAME:-}" \
          -d "${DB_DATABASE:-}" -f "$tmp" 2>&1 >/dev/null)
    if [ $? -ne 0 ]; then
        rm -f "$tmp"
        fail "pg_dump failed: ${err:0:120}"; return 1
    fi
    if [ ! -s "$tmp" ] || ! pg_restore -l "$tmp" >/dev/null 2>&1; then
        rm -f "$tmp"
        fail "pg_dump output unreadable by pg_restore -l"; return 1
    fi
    mv "$tmp" "$final"
    prune "${DB_DATABASE}-" "$KEEP_DUMPS"
    log "dump ok $(basename "$final") $(stat -c %s "$final") bytes"
}

do_volume() {
    local ts work out final
    ts=$(date -u +%Y%m%dT%H%M%SZ)
    work=$(mktemp -d "$BACKUP_DIR/.snap-XXXXXX") || { fail "no temp dir in $BACKUP_DIR"; return 1; }
    out=$(python /backup/sqlite_snapshot.py "$SRC_DIR" "$work" 2>&1)
    if [ $? -ne 0 ]; then
        rm -rf "$work"
        fail "volume snapshot failed: ${out//$'\n'/ ; }"; return 1
    fi
    final="$BACKUP_DIR/tickview-data-$ts.tar.gz"
    if ! tar czf "$final.part" -C "$work" . || ! tar tzf "$final.part" >/dev/null; then
        rm -rf "$work" "$final.part"
        fail "volume tar failed"; return 1
    fi
    mv "$final.part" "$final"
    rm -rf "$work"
    prune "tickview-data-" "$KEEP_VOLUMES"
    log "volume ok $(basename "$final") $(stat -c %s "$final") bytes; ${out//$'\n'/ ; }"
}

cycle() {  # cycle <with_volume 0|1>
    local rc=0
    mkdir -p "$BACKUP_DIR" || return 1
    do_dump || rc=1
    if [ "$1" = 1 ]; then do_volume || rc=1; fi
    [ "$rc" = 0 ] && printf 'OK %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$BACKUP_DIR/last_status"
    return "$rc"
}

next_run_epoch() {  # next 23:00 Europe/Berlin as epoch seconds
    local t now
    now=$(date +%s)
    t=$(date -d "today ${RUN_AT_HOUR}:00" +%s)
    [ "$t" -le "$now" ] && t=$(date -d "tomorrow ${RUN_AT_HOUR}:00" +%s)
    echo "$t"
}

if [ "${1:-}" = "now" ]; then
    cycle 1
    exit $?
fi

log "service mode: daily ${RUN_AT_HOUR}:00 Europe/Berlin, dumps keep $KEEP_DUMPS, volume (Sunday) keep $KEEP_VOLUMES"
target=$(next_run_epoch)
while [ "$STOP" = 0 ]; do
    if [ "$(date +%s)" -ge "$target" ]; then
        if [ "$(date +%u)" = 7 ]; then cycle 1; else cycle 0; fi
        target=$(next_run_epoch)
    fi
    sleep 5 & wait $!
done
log "stopped on signal"
