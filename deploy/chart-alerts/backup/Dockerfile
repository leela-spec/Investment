# ipos-backup: the ipos-watch image (same python:3.12-slim digest; it carries `python -m ipos.alerts.cli backup-failed`)
# plus the PostgreSQL 16 client from the PGDG repository (Debian trixie only ships 17; a 17 dump does not restore
# into the pg16 server). Size added over the ipos-watch image: see RUN-11. The postgres:16 image was not chosen:
# it is larger and has no python for the failure hook. `ipos-watch` is the compose additional context (same build).
FROM ipos-watch
USER root
RUN . /etc/os-release \
 && python -c "import urllib.request as u; open('/tmp/pgdg.asc','wb').write(u.urlopen('https://www.postgresql.org/media/keys/ACCC4CF8.asc', timeout=60).read())" \
 && mkdir -p /etc/apt/keyrings && mv /tmp/pgdg.asc /etc/apt/keyrings/pgdg.asc \
 && echo "deb [signed-by=/etc/apt/keyrings/pgdg.asc] https://apt.postgresql.org/pub/repos/apt ${VERSION_CODENAME}-pgdg main" > /etc/apt/sources.list.d/pgdg.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends postgresql-client-16 \
 && rm -rf /var/lib/apt/lists/* \
 && mkdir -p /backup /backups && chown ipos:ipos /backups
COPY backup.sh sqlite_snapshot.py /backup/
RUN chmod 0755 /backup/backup.sh
USER ipos
CMD ["/backup/backup.sh"]
