RUN-03a: build and start the `tickview` service (critical path O2, part 1). Stay lean: read only the lines named here.

BINDING SPEC LINES (read these, nothing else from the specs)
- /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/line-source.md lines 36-43 (R-LINES-20..27) and the section 10 line about the constraints file (`grep -n "uv pip compile" line-source.md`).
- /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/operations.md lines 180-195 (deployment table).
- TickView facts: /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/C2_tickview_integration_surface.md section 1 only (start command, Python versions, requirements). Facts about the data folder env var `TICKVIEW_DATA_DIR`: `grep -n TICKVIEW_DATA_DIR` in that file.

BUILD (write exactly these files)
1. /mnt/c/GitDev/Investment/deploy/chart-alerts/tickview/Dockerfile
   - Base image `python:3.12-slim` (pin the digest you pull: `docker pull python:3.12-slim` then `docker inspect --format '{{index .RepoDigests 0}}'`).
   - Fetch the TickView source at commit 8056c2f193ebdfdf64c2223ac44e1ebc7756013a as a GitHub tarball (https://codeload.github.com/svopex/TickView/tar.gz/8056c2f193ebdfdf64c2223ac44e1ebc7756013a) inside the build, and install with `pip install -r requirements.txt -c constraints.txt`.
   - Run as a non-root user. `CMD ["python","main.py","--port","8095"]`. Set `TICKVIEW_DATA_DIR=/data`.
   - If `nicegui[native]` pulls GUI libraries that fail on slim, install the plain `nicegui` version that requirements.txt pins instead, and record this in the report.
2. /mnt/c/GitDev/Investment/deploy/chart-alerts/tickview/constraints.txt: produced with `uv pip compile` from TickView's requirements.txt for Python 3.12 (run it in /tmp/tickview-src after downloading the same tarball).
3. /mnt/c/GitDev/Investment/deploy/chart-alerts/compose.yaml
   - `name: ipos-alerts`.
   - Service `tickview` only for now: build ./tickview, image tag `ipos-alerts/tickview:8056c2f`, ports `127.0.0.1:8095:8095`, volume `tickview-data:/data`, `restart: unless-stopped`.
   - Healthcheck: python urllib GET http://127.0.0.1:8095/ every 60 s.
   - No env_file, no secrets, project default network only.
   - Declare the named volume `tickview-data`.
   - Leave a commented placeholder for the `ipos-watch` service and the external network `shared-db-net` (built in RUN-03b).

RUN (WSL shell; this project's own containers only)
- cd /mnt/c/GitDev/Investment/deploy/chart-alerts && docker compose build tickview && docker compose up -d tickview
- Wait up to 90 s, then check:
  - `docker compose ps`
  - `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8095/`
  - `docker compose logs --tail 30 tickview`
  - `docker exec <container> ls -la /data` (a `tickview.db` may appear only after first use; report what is there)
- Do not touch any other compose project, container, network or volume.

REPORT /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-03a.md
- Files written with their line counts.
- The python base image digest.
- Build result, `docker compose ps` line, HTTP code, last log lines (secrets: none expected).
- Every deviation from the spec lines, with the reason.

Reply with one line: RUN-03a OK <http_code>, or RUN-03a BLOCKED: <reason>.
