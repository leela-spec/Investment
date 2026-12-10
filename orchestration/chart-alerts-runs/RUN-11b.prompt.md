RUN-11b: prove the backup restores. Small run. Model: Sonnet.

CONTEXT
RUN-11 created deploy/chart-alerts/backup/backup.sh and one dump, but skipped the restore test: the app role has no CREATEDB. Read /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-11.md sections 4 and 5, and the restore note in the backup.sh header.

DO (WSL, Docker; never touch the shared Postgres beyond read-only)
1. Find the newest dump in the `ipos-alerts-backups` volume and the newest TickView archive, if one exists. If no TickView archive exists yet, create one with `docker compose run --rm ipos-backup /backup/backup.sh now`.
2. Start a throwaway Postgres 16 container that belongs to nothing else: `docker run -d --rm --name ipos-restore-drill -e POSTGRES_PASSWORD=<random generated in the shell, never printed> postgres:16` pinned by digest (pull it, then inspect for the digest). No ports published, no networks shared.
3. Copy the dump in and run `pg_restore` into a new database. Compare the row counts of every table of the dump with the live database (the live counts read-only through the app role, as RUN-11 did). Every count must be equal, or the difference must be explained by rows written after the dump time (compare `created_at` or `max(ts_utc)`).
4. Extract the TickView archive into a temporary folder in the drill container (or a throwaway alpine container). Run `sqlite3 <db> "PRAGMA integrity_check; select count(*) from drawings;"` and compare the drawings count with the live TickView database (read-only).
5. Remove the drill containers and temporary files. Show `docker ps -a | grep ipos-restore-drill` returns nothing.
6. Update the restore note in the backup.sh header: replace "untested" with the date and the exact commands that worked.

REPORT /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-11b.md:
- the commands run;
- the per-table count comparison;
- the integrity_check result;
- the cleanup proof.
Reply with one line: RUN-11b OK <tables equal>/<tables>.
