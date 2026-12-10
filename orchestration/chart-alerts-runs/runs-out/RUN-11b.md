# RUN-11b: backup restore proof

Date 2026-12-10. Result: **RUN-11b OK 20/20** (tables equal / tables), TickView `integrity_check` ok, drawings 9 = 9.

## 1. Inputs

Newest files in volume `ipos-alerts_ipos-alerts-backups` (`docker compose run --rm --no-deps ipos-backup ls -l /backups`):
`priv_ipos_alerts-20261210T104501Z.dump` (479149 bytes) and `tickview-data-20261210T104502Z.tar.gz` (44951 bytes). A TickView archive already existed, so `backup.sh now` was not run.

## 2. Commands run (secrets never printed; password generated in the shell)

```
docker pull postgres:16     # digest sha256:ce81150802644ddfac1db4da9e63be6f2a3818aa6ee98a7a28838aeea65dc37a
docker image inspect postgres:16 --format '{{json .RepoDigests}}'
PW=$(head -c 24 /dev/urandom | base64 | tr -dc A-Za-z0-9)
docker run -d --rm --name ipos-restore-drill --network none -e POSTGRES_PASSWORD="$PW" postgres@sha256:ce81...dc37a   # no ports, no shared network
docker cp ipos-alerts-ipos-backup-1:/backups/<dump|tar.gz> /tmp/drill/ ; docker cp /tmp/drill ipos-restore-drill:/tmp/drill
docker exec ipos-restore-drill psql -U postgres -c "create database drill"
docker exec ipos-restore-drill pg_restore -U postgres -d drill --no-owner /tmp/drill/priv_ipos_alerts-20261210T104501Z.dump   # rc=0
docker exec ipos-restore-drill psql -U postgres -d drill -tA -c "<exact count per table, all non-system schemas>"
docker compose run --rm --no-deps -T ipos-backup bash -c 'PGPASSWORD=$DB_PASSWORD psql ... -d $DB_DATABASE -tA -c "<same query>"'   # live, read-only select
docker run -d --rm --name ipos-restore-drill-sqlite alpine:latest sleep 300     # default bridge; apk add sqlite needed network
docker cp tickview-data-...tar.gz ipos-restore-drill-sqlite:/tmp/t.tgz
docker exec ipos-restore-drill-sqlite sh -c 'apk add --no-cache sqlite; mkdir /tmp/x && tar xzf /tmp/t.tgz -C /tmp/x && sqlite3 /tmp/x/tickview.db "PRAGMA integrity_check; select count(*) from drawings;"'
docker exec ipos-alerts-ipos-backup-1 python -c 'sqlite3.connect("file:/tickview-data/tickview.db?mode=ro", uri=True) ... select count(*) from drawings'   # live; volume mounted :ro
```

The count query: `select schemaname||'.'||tablename, (xpath('/row/c/text()', query_to_xml(format('select count(*) as c from %I.%I', schemaname, tablename), false, true, '')))[1]::text from pg_tables where schemaname not in ('pg_catalog','information_schema') order by 1`.
The shared Postgres saw one read-only `select` session per table; no write.

## 3. Per-table counts (restored | live)

| table | restored | live | |
|---|---|---|---|
| public.bars | 17910 | 17910 | equal |
| public.digests | 0 | 0 | equal |
| public.events | 6 | 6 | equal |
| public.line_state | 6 | 6 | equal |
| public.lines | 6 | 6 | equal |
| public.rule_state | 714 | 714 | equal |
| public.runs | 19 | 19 | equal |
| public.schema_migrations | 3 | 3 | equal |
| t_7508ddb8c68f.bars / digests / line_state / lines | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | equal (4) |
| t_7508ddb8c68f.events / runs | 1 / 2 | 1 / 2 | equal (2) |
| t_fcf0a047f787.bars / digests / line_state / lines | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | equal (4) |
| t_fcf0a047f787.events / runs | 2 / 5 | 2 / 5 | equal (2) |

20 of 20 tables equal; no difference to explain by `created_at`. This run covers `rule_state`, `runs`, `digests`, `line_state`, `schema_migrations`, which RUN-11 had not compared (it checked bars, lines, events). The two leaked pytest schemas (`t_*`) from RUN-11 section 5 are still in the live database; owner decision pending.

## 4. TickView archive

```
sqlite3 3.54.1
integrity_check: ok
drawings (archive): 9
drawings (live, read-only): 9   -> equal
```

## 5. Cleanup proof

`docker stop ipos-restore-drill ipos-restore-drill-sqlite` (both `--rm`), `rm -rf /tmp/drill`.
```
$ docker ps -a | grep ipos-restore-drill
(no output, grep rc=1)
$ ls /tmp/drill  -> No such file or directory
$ docker volume ls | grep -c drill  -> 0
```
Left in place by design: image `postgres:16` and `alpine:latest` (pulled/used), no volumes or networks created.

## 6. File changed

`deploy/chart-alerts/backup/backup.sh` header: "NOT yet tested" replaced by "tested end to end on 2026-12-10" with the exact drill commands (database and TickView archive); `bash -n` ok. Code below the header is untouched.

## 7. Notes

- The dump restores without the app role (`--no-owner`); no role errors.
- The drill Postgres used the local-socket `postgres` superuser inside the container (trust auth), so the generated password was never needed outside the container.
