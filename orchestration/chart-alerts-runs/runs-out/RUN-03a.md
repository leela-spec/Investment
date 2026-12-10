# RUN-03a: tickview service

## Files written (line counts)
```
  28 deploy/chart-alerts/tickview/Dockerfile
 229 deploy/chart-alerts/tickview/constraints.txt
  32 deploy/chart-alerts/compose.yaml
 289 total
```

## Python base image digest
`python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016` (python:3.12-slim, pinned in the Dockerfile FROM line)

## Result
- Build: OK, image `ipos-alerts/tickview:8056c2f`. `nicegui[native]` installed on slim without GUI libraries; no fallback to plain `nicegui` needed (nicegui==4.1.0, pywebview==6.2.1 in constraints.txt).
- Constraints: `uv pip compile requirements.txt --python-version 3.12 --no-header`, run in /tmp/tickview-src on the same tarball.
- `docker compose ps`: `ipos-alerts-tickview-1  ipos-alerts/tickview:8056c2f  "python main.py --po…"  tickview  Up 45 seconds (healthy)  127.0.0.1:8095->8095/tcp`
- HTTP: 200 on http://127.0.0.1:8095/
- Logs (last): `NiceGUI ready to go on http://localhost:8095, and http://172.22.0.2:8095`
- /data: `tickview.db` (4096 B), `tickview.db-shm`, `tickview.db-wal`, owned by tickview (uid 10001); created at startup.
- Container user: uid 10001 (non-root). No env_file, no secrets, project default network only.

## Deviations from spec lines
- None on R-LINES-20..26. R-LINES-23 read-only mount in ipos-watch is deferred to RUN-03b (placeholder in compose.yaml).
- The tarball is fetched via Dockerfile `ADD <url>` (build arg TICKVIEW_COMMIT) instead of curl; same source and commit.
- The compose healthcheck uses start_period 60s, timeout 15s, retries 3 (task fixed only the 60 s interval).
- constraints.txt keeps uv's "# via" comments.
