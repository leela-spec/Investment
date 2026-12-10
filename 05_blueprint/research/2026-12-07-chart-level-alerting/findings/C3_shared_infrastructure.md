# C3 - Shared infrastructure facts for the IPOS alert pipeline (read-only research, 2026-12-09)

Scope: facts only. Evidence is a file:line or a command run on 2026-12-09 against the live engine. Nothing was started, stopped, created or modified. No secret values were read or printed; env items are key NAMES only.

Paths are written `<repo>/<path>` under `C:\GitDev\`. `WSL` means `wsl -d Ubuntu -- ...`.

Limits of this research (stated up front):
- A root-level read of `/root/.hermes` (Hermes state and `.env`) was attempted with `wsl -u root` and was denied by the permission layer. It was not retried. Hermes' live config, live version and live Telegram state are therefore NOT verified live; Section 3 says what that means.
- `docker exec` (psql, hermes CLI, valkey-cli) was not used. The live list of Postgres databases/roles is therefore taken from scripts and docs, not from the live cluster.

---

## 1. Where the environment is defined

One WSL2-native Docker engine ("Apex"), Ubuntu distro, Docker 29.1.3, Compose 2.40.3 (WSL: `docker --version`, `docker compose version`; `apexai-os-meta/ki-basis/docs/INFRASTRUCTURE.md:23`). There is no single compose file: four compose projects on one engine (`INFRASTRUCTURE.md:25-32`).

Live check: `WSL docker compose ls`

| Compose project | Compose file (live) | State on 2026-12-09 |
|---|---|---|
| `ki-basis-infra` | `/mnt/c/GitDev/ki-basis-shared/compose.yaml` | running(1) |
| `ki-basis` | `/mnt/c/GitDev/apexai-os-meta/ki-basis/compose.shared-db.yaml` | running(2) |
| `leela-op178` | `/mnt/c/GitDev/leela-op178/compose.shared-db.yaml` | running(1) |
| `community` | `lika-community/compose.wsl.yaml` (`INFRASTRUCTURE.md:30`) | not listed by `compose ls` (all containers Exited) |

Authority order: live system > `INFRASTRUCTURE.md` > ADR-002 > older docs (`INFRASTRUCTURE.md:11`). Older `apexai-os-meta/ki-basis/STACK_ARCHITECTURE.md` is bannered SUPERSEDED (`STACK_ARCHITECTURE.md:3`).

### Running services (command: `WSL docker ps`, `docker inspect` via a small python script; env values never printed)

| Service / container | Image and pin | Networks (live IP) | Host ports | Volumes / mounts | Restart | Healthcheck | Env key NAMES |
|---|---|---|---|---|---|---|---|
| `ki-basis-shared-postgres` (project `ki-basis-infra`) | `pgvector/pgvector:pg16` (floating tag, `ki-basis-shared/compose.yaml:8`); live PG_VERSION 16.15 | `shared-db-net` 172.20.0.2, DNS aliases `postgres`, `ki-basis-shared-postgres` | none (`compose.yaml:3`) | named volume `ki-basis-infra_shared_pgdata` -> `/var/lib/postgresql/data` | `unless-stopped` (`compose.yaml:21`) | `pg_isready -U postgres`, 10s/5s/10 (`compose.yaml:22-26`) | `POSTGRES_PASSWORD` (from compose `${POSTGRES_SUPER_PW}`, `compose.yaml:11`) |
| `ki-basis-valkey` (project `ki-basis`) | `valkey/valkey@sha256:f110e5df...` (digest pin, `ki-basis/compose.shared-db.yaml:40`); live VALKEY_VERSION 8.0.11 | `ki-basis-net` 172.18.0.2, aliases `ki-basis-valkey`, `valkey` | none | named volume `ki-basis-valkey-data` -> `/data` | `unless-stopped` (`:42`) | `valkey-cli ping` (`:46-51`) | none set by compose; command `valkey-server --save 60 1 --loglevel notice` (`:43`), no `--requirepass` in the command |
| `ki-basis-hermes` (project `ki-basis`) | `nousresearch/hermes-agent@sha256:09d743f5...` (digest pin, `:139`); image tag `:latest`, created 2026-08-26, revision label `dcfdc8de` (`docker image inspect`) | `ki-basis-net` 172.18.0.4, aliases `ki-basis-hermes`, `hermes` | `127.0.0.1:8642->8642` (API), `127.0.0.1:9119->9119` (dashboard) (`:143-145`) | bind `/root/.hermes -> /opt/data`, bind `/root/workspaces -> /root/workspaces` (`:173-174`) | `unless-stopped` (`:141`) | none | `HERMES_DASHBOARD, HERMES_GATEWAY_EXTERNAL_SUPERVISOR, HERMES_GATEWAY_BOOTSTRAP_STATE, HERMES_DASHBOARD_BASIC_AUTH_USERNAME, HERMES_DASHBOARD_BASIC_AUTH_PASSWORD, HERMES_HOME, HERMES_WRITE_SAFE_ROOT, HERMES_DISABLE_LAZY_INSTALLS, HERMES_LAZY_INSTALL_TARGET, API_SERVER_ENABLED, API_SERVER_HOST, API_SERVER_KEY, FIREFLY_API_URL, PAPERLESS_API_URL, OPENPROJECT_API_URL, OPENPROJECT_KEY` (live `docker inspect`, matches `:147-166`). No `TELEGRAM_*` key exists in the container env. |
| `leela-op178-openproject` (project `leela-op178`) | `openproject/openproject:17.8.0` (`leela-op178/compose.shared-db.yaml:13`) | `ki-basis-net` 172.18.0.3, `leela-op178_default` 172.19.0.2, `shared-db-net` 172.20.0.3; aliases `leela-op178-openproject`, `leela-openproject` | `0.0.0.0:8083->80` (`:38`; comment `:35-37` says all-interface bind is needed for WSL NAT forwarding, Windows firewall enforces loopback-only) | volumes `leela-op178_pgdata`, `leela-op178_assets`, bind `disable-hocuspocus.sh` | `unless-stopped` (`:39`) | none; `mem_limit 1536M` (`:29`) | `OPENPROJECT_HOST__NAME, OPENPROJECT_HTTPS, OPENPROJECT_DEFAULT__LANGUAGE, OPENPROJECT_WEB_WORKERS, OPENPROJECT_BACKGROUND_WORKERS, OPENPROJECT_WEB__MAX__THREADS, OPENPROJECT_GOOD__JOB__MAX__THREADS, OPENPROJECT_COLLABORATIVE__EDITING__HOCUSPOCUS__URL, MALLOC_*, USE_JEMALLOC, SECRET_KEY_BASE, DATABASE_URL` |

Stopped containers present (command: `WSL docker ps -a`): private `ki-basis-paperless`, `ki-basis-firefly`, `ki-basis-nginx`, `ki-basis-tika`, `ki-basis-gotenberg`, `ki-basis-stirling-pdf`, `ki-basis-firefly-cron`; all `community-*` (hermes, nginx, paperless, firefly, valkey, openproject); old `ki-basis-postgres`, `hermes-*`. They are on-demand (`restart: "no"`, `ki-basis/compose.shared-db.yaml:58,83,121`; `INFRASTRUCTURE.md:85,91`). No container named karakeep, activepieces, caddy or forgejo exists (command: `WSL docker ps -a --format '{{.Names}}' | grep -i -E 'karakeep|activepieces|caddy|forgejo'` -> no output).

Env files (key NAMES only):
- `ki-basis-shared/.env`: `POSTGRES_SUPER_PW, COMM_OPENPROJECT_PW, COMM_FIREFLY_PW, COMM_PAPERLESS_PW, PRIV_FIREFLY_PW, PRIV_PAPERLESS_PW, PRIV_OPENPROJECT_PW` (command: `sed 's/=.*//' .env`).
- `apexai-os-meta/ki-basis/.env.shared-db`: `FIREFLY_APP_KEY, FIREFLY_HOST_PORT, FIREFLY_DB_NAME, FIREFLY_DB_USER, FIREFLY_DB_PASSWORD, PAPERLESS_ADMIN_USER, PAPERLESS_ADMIN_PASSWORD, PAPERLESS_API_TOKEN, PAPERLESS_SECRET_KEY, PAPERLESS_HOST_PORT, PAPERLESS_DB_NAME, PAPERLESS_DB_USER, PAPERLESS_DB_PASSWORD, OPENPROJECT_SECRET_KEY_BASE, OPENPROJECT_HOST_PORT, OPENPROJECT_DB_NAME, OPENPROJECT_DB_USER, OPENPROJECT_DB_PASSWORD, NGINX_HOST_PORT, HERMES_API_SERVER_KEY, HERMES_DASHBOARD_BASIC_AUTH_USERNAME, HERMES_DASHBOARD_BASIC_AUTH_PASSWORD, HERMES_GATEWAY_HOST_PORT, HERMES_DASHBOARD_HOST_PORT, TELEGRAM_BOT_TOKEN (present, EMPTY at `.env.shared-db:33`), KI_NETWORK_NAME, OPENPROJECT_API_KEY, FIREFLY_CRON_TOKEN, STIRLING_ADMIN_PASSWORD`.
- `leela-op178/.env.shared-db` (73 bytes) holds `OPENPROJECT_DB_PASSWORD` per `compose.shared-db.yaml:28`.

Observation (not acted on): `leela-op178/compose.shared-db.yaml:24` contains a literal `SECRET_KEY_BASE` value in the checked-in compose file (value not repeated here). The shared-postgres setup docs state secrets live in `.env` files, never in compose (`INFRASTRUCTURE.md:73`).

Lifecycle and operating rules (`INFRASTRUCTURE.md`):
- Always-on: shared Postgres, Hermes, Valkey, OpenProject (`:29-32`, `:83-84`). On-demand: Paperless, Firefly, Nginx, community stack (`:85,91`).
- Postgres must run before any stack that joins `shared-db-net` (`:138`). Start commands at `:131-135`.
- Never `docker compose down -v` (`:139`). Legacy start/stop scripts are fail-closed (`exit 2`) (`:139`).
- WSL idle-sleep is prevented by a Windows startup `wsl-keepalive.vbs` holding a `wsl.exe` session (`:70`); owner reports this is the `sleep infinity` keepalive. WSL memory cap 16 GB, swap 4 GB in `C:\Users\gehma\.wslconfig`; changing it needs `wsl --shutdown`, which stops all stacks (`:69`). Live: 15993 MB total, 2303 MB used (command: `WSL free -m`).
- Compose files and several scripts reference `/mnt/c/GitDev/...` (e.g. `ki-basis-shared/setup-roles.sh:6`, `ki-basis/compose.shared-db.yaml:125` relative bind).

---

## 2. Shared Postgres conventions

Facts:
- Cluster: `pgvector/pgvector:pg16`, live version 16.15 (command: `docker inspect ... Env` filtered to `PG_VERSION`; image tag `ki-basis-shared/compose.yaml:8`). `max_connections=200`, `shared_buffers=1GB`, `effective_cache_size=3GB`, `maintenance_work_mem=512MB` (`compose.yaml:12-17`).
- Reachability: internal only on external bridge `shared-db-net`, DNS name `postgres:5432`, no host port (`compose.yaml:1-4`; `INFRASTRUCTURE.md:73`; live alias `postgres` on `shared-db-net`, command `docker inspect`). A client must be attached to `shared-db-net`. `shared-db-net` is `external: true`, created once with `docker network create shared-db-net` (`compose.yaml:4,27-29`; `INFRASTRUCTURE.md:76`). Existing consumers declare it as `external: true` (`ki-basis/compose.shared-db.yaml:22-23`, `leela-op178/compose.shared-db.yaml:46-47`).
- Per-app provisioning pattern (manual, by superuser, via `docker exec -i ki-basis-shared-postgres psql -U postgres`):
  - Role `<tenant>_<app>_app` LOGIN with a hex password and a `CONNECTION LIMIT` (firefly 20, paperless 30, openproject 40); database `<tenant>_<app>` owned by that role; `REVOKE CONNECT ON DATABASE ... FROM PUBLIC`; `GRANT CONNECT ... TO <role>` (`ki-basis-shared/setup-roles.sh:9-21` for `comm_*`; `leela-op178/setup-priv-roles.sh:27-40` for `priv_*`).
  - Tenant prefixes are `priv_` (private) and `comm_` (community) (`INFRASTRUCTURE.md:24,74`). Live DB list is taken from these docs: `priv_firefly|openproject|paperless`, `comm_firefly|openproject|paperless` (`INFRASTRUCTURE.md:74`). Not re-queried live.
  - Passwords are generated with `openssl rand -hex 24`, appended to `ki-basis-shared/.env` as `PRIV_<APP>_PW`, never echoed (`setup-priv-roles.sh:15-25`); the script aborts if `PRIV_FIREFLY_PW` already exists (`:10-13`). It is hard-coded to three apps; a new app needs a new, edited block or a one-off SQL run.
  - Cross-tenant isolation verified live per `INFRASTRUCTURE.md:75` (2026-10-08 health test, GREEN, `:12`).
  - App connection strings: `DB_HOST: postgres`, `DB_PORT: 5432`, `DB_DATABASE`, `DB_USERNAME`, `DB_PASSWORD` (Firefly, `ki-basis/compose.shared-db.yaml:68-73`); `DATABASE_URL: postgres://<role>:<pw>@postgres:5432/<db>` (`leela-op178/compose.shared-db.yaml:28`).
- No init scripts: compose mounts only the data volume (`compose.yaml:18-19`); there is no `docker-entrypoint-initdb.d` mount.
- Backups: no scheduled backup of the shared cluster was found.
  - One-off pre-migration dumps from 2026-09-26: `leela-op178/backups/community-2026-09-26/` and `private-2026-09-26/` (`pg_dump -Fc` + `pg_dumpall --globals-only`, `leela-op178/backup-private-dbs.sh:10-18`). These dumped the OLD `ki-basis-postgres`, not the shared cluster.
  - `ki-basis/scripts/backup-stack.sh` and `lika-community/scripts/backup-stack.sh` dump from `${project_name}-postgres` containers (`lika-community/scripts/backup-stack.sh:98,125,130`), i.e. the pre-consolidation layout.
  - Commands run: `WSL systemctl list-timers` (only `dpkg-db-backup`, `apt-daily-upgrade`), `WSL crontab -l` ("no crontab for gehma"). No pg backup timer or cron found in the WSL user context; a root crontab was not checked.

Open: no documented backup/restore for the shared cluster; a new DB would be uncovered unless added.

Capacity note: sum of role connection limits for six existing roles = 20+30+40 per tenant x 2 = 180 of `max_connections=200`; documented live usage <= 18% (`INFRASTRUCTURE.md:75`). Role limits are caps, not reservations.

---

## 3. Hermes Agent as deployed and documented locally

### 3.1 Version
- Container: image `nousresearch/hermes-agent:latest`, created 2026-08-26, git revision label `dcfdc8deec3c5918fc55be8807cb7e307417f91e` (command: `docker image inspect <digest>`). The in-container CLI version was not queried.
- IPOS M01 evidence: Hermes Agent v0.20.5 (2026.8.19), upstream 1bbb6e5b, local 0159b51f, at `/usr/local/bin/hermes` on WSL2 Ubuntu, provider `opencode-free`, model `muse-spark-1.2-contributor-free`, profile dir `/root/.hermes/profiles/investment` (`05_blueprint/research/2026-08-28-modular-rebuild/implementation-runs/M01/TARGET_PROOF.md:5,13-18`). This is a native install from before the 2026-09-26 consolidation; it is not shown to be identical to the container image (revision labels differ: `0159b51f`/`1bbb6e5b` vs `dcfdc8de`). Unverified whether they are the same build.
- Container state dir is `/root/.hermes` (bind -> `/opt/data`, `ki-basis/compose.shared-db.yaml:173`); M01 profile dir is under the same `/root/.hermes` path, so the profile is plausibly visible to the container. Inference, not verified.

### 3.2 Telegram gateway: configured or not
- Container env has NO `TELEGRAM_*` key (live `docker inspect` env key names, Section 1).
- Compose passes no Telegram variable to private Hermes (`ki-basis/compose.shared-db.yaml:146-166`); `.env.shared-db` has key `TELEGRAM_BOT_TOKEN` present but empty (`.env.shared-db:33`).
- Empty by design: "Leave `TELEGRAM_BOT_TOKEN` blank in `.env.private`. The Private stack Hermes operates strictly via loopback REST API (`http://127.0.0.1:8642`)" to avoid Telegram 409 conflicts with the community bot (`ki-basis/docs/DUAL_INSTANCE_RUNBOOK.md:477-479`).
- The community Hermes (stopped) holds the real bot `@LikasSlave_bot` for the Lika community group (`ki-basis/docs/BOT_WIRING_AND_PERSONA_HANDOVER.md:30-32,127-131`; `lika-community/compose.wsl.yaml:177-180`). It is a different tenant and project; two instances polling the same token cause a 409 (`DUAL_INSTANCE_RUNBOOK.md:473-479`).
- IPOS M02 (Telegram + webhooks) status: "BLOCKED (OPERATOR)" - needs bot token from `@BotFather`, private group ID with topics, operator ID allowlist (`HANDOVER_OPERATIONAL_LAYER.md:53,85`; module plan `M02_HERMES_TELEGRAM_WEBHOOKS.yaml:4` status PLANNED, `:12-16` steps). Dated 2026-09-07.
- IPOS `.env` holds only `WEBDE_USERNAME`, `WEBDE_PASSWORD` (command: `sed 's/=.*//' Investment/.env`); no `TELEGRAM_*` key.
- IPOS already has its own direct Bot API sender: `Investment/ipos/export/telegram.py` posts via `requests` to `https://api.telegram.org` (`telegram.py:30`) and reads `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `TELEGRAM_THREAD_ID` (`telegram.py:224-226`). It sends the weekly report; it does not use Hermes.
- Not verified live: Hermes loads its own persisted `/opt/data/.env` with override (`ki-basis/scripts/invoke-hermes.ps1:12-15,68-72`), which could contain a token that the container env does not show. Reading that file was denied.

**Can Hermes send a Telegram message today? No evidence that it can.** The private Hermes has an empty token by documented design, M02 is blocked on operator credentials, and the IPOS `.env` has no Telegram key. Caveat: `/root/.hermes/.env` was not readable by this agent; one non-secret check by the owner (key names only) would settle it.

### 3.3 Webhook intake
- Planned, not evidenced as deployed. M02-S04 "Configure Hermes webhook route with current supported authentication/HMAC mechanism" (`M02_HERMES_TELEGRAM_WEBHOOKS.yaml:15`); negative test M02-T04 for unsigned requests (`:21`). Intended chain: TradingView/Activepieces -> HMAC-signed -> Hermes webhook route (`04_TRADINGVIEW_INTEGRATION.md:35-52`).
- The deployed Hermes exposes only the API server on 8642 and the dashboard on 9119 (`compose.shared-db.yaml:143-145`). No webhook route, path or secret name was found in compose, env key names, or docs. M19 fault F07 ("invalid Hermes webhook signature -> rejected") is a plan, not a result (`M19_END_TO_END_ACCEPTANCE.yaml:44`).
- No edge or public HTTPS ingress exists (Section 5), so external webhook delivery to Hermes is not possible today.

### 3.4 Cron / no-agent scheduled jobs
- Documented in provenance as an upstream Hermes feature: "Fresh-session scheduled jobs are supported. No-agent script mode runs without LLM/provider involvement, delivers stdout, stays silent on empty stdout, and alerts on non-zero exit/timeout" (`05_blueprint/research/2026-08-28-modular-rebuild/implementation-plans/04_RESEARCH_PROVENANCE.yaml:10-14`, source official Hermes docs, `verify_before_execution: true`). M16 plans to use it, falling back to the OS scheduler "if current docs support command/no-agent jobs; otherwise" (`M16_LOCAL_TECHNICAL_WATCHDOG.yaml:11-13`).
- No deployed cron job was found in local docs or compose. Not checked live (`hermes cron list` needs exec).
- Delivery of cron stdout still depends on a configured Telegram (or other) channel (see 3.2).

### 3.5 How a script could hand Hermes a message
- Only documented, in-use path: HTTP `POST http://127.0.0.1:8642/v1/chat/completions` with header `Authorization: Bearer <API_SERVER_KEY>`, JSON `{"model":"hermes-agent","messages":[{"role":"user","content":"..."}],"stream":false}` (`ki-basis/scripts/invoke-hermes.ps1:7,45-46,100-130`). The key is the env var `API_SERVER_KEY` in the container, sourced from `HERMES_API_SERVER_KEY` in `.env.shared-db` (`compose.shared-db.yaml:158`).
- That call creates an LLM chat turn. It is not a "send this text to Telegram verbatim" call; delivery to Telegram would depend on the agent and a configured gateway.
- From another container the same endpoint is reachable as `http://ki-basis-hermes:8642` only if that container joins `ki-basis-net`; `API_SERVER_HOST=0.0.0.0` (`compose.shared-db.yaml:157`). From the WSL host it is `127.0.0.1:8642`.
- Planned alternatives (not deployed): authenticated webhook route (3.3), no-agent cron stdout delivery (3.4).
- IPOS rule: "Code computes everything numeric; the LLM only narrates" (`Investment/AGENTS.md`, Invariants). Routing alert text through an LLM chat turn conflicts with a verbatim digest.

### 3.6 IPOS evidence of M01 PASS
- Run report: M01 status PASS, executed 2026-08-31, all four tests PASS (`implementation-runs/M01/RUN_REPORT.md:6-23`).
- Commit: `3b70a1c feat(M01): verify and establish Hermes baseline and Investment execution profile`, 2026-08-31 (command: `git log -1 3b70a1c`).
- Operational handover calls it "PASS & COMMITTED: 3b70a1c" (`HANDOVER_OPERATIONAL_LAYER.md:38`).
- Conflict: `Investment/HANDOVER_INFRASTRUCTURE_ARCHITECTURE.okf.md:158` says M01 is "MAKER COMPLETE / CHECKER PENDING", and the four-eyes rule says PASS needs an independent audit (`:167-169`). No checker report was found (search: `qmd search "M01 Hermes PASS"`, grep for `M01` across the repo outside `.venv`/`Sources`). So M01 is maker-claimed PASS, not checker-verified.
- M01 scope did not include Telegram: M01 tests are chat, scope, negative broker-order, MCP catalog (`M01_HERMES_BASELINE.yaml:31-34`).
- The same infrastructure handover states: "IPOS ... has zero functional dependency on always-on container daemons, Redis/Valkey queues, or web microservices" and "Hermes is not an always-on web daemon. It is invoked via simple CLI command" (`HANDOVER_INFRASTRUCTURE_ARCHITECTURE.okf.md:32,130`). That text predates the later consolidation and conflicts with the later M01-M07 plan; AGENTS.md remains the invariant source.

---

## 4. Valkey

- Instance: `ki-basis-valkey`, Valkey 8.0.11, on `ki-basis-net` only (not on `shared-db-net`), no host port, volume `ki-basis-valkey-data`, `--save 60 1` persistence (live `docker inspect`; `ki-basis/compose.shared-db.yaml:39-53`).
- Consumer: Paperless via `PAPERLESS_REDIS: redis://valkey:6379` (`compose.shared-db.yaml:87`). Paperless is stopped by default; Valkey runs always (`INFRASTRUCTURE.md:84`).
- Documented role: "Paperless queue/cache dependency", host surface none, "internal only" (`ki-basis/AGENT-OPERATING-CONTEXT.md:85`). Must stay unexposed to the Windows host (`:94`). Community stack has its own Valkey (`community-valkey`, stopped).
- No convention found that forbids another service using it, and none that permits it. No ACL/password: the command line has no `--requirepass` (`compose.shared-db.yaml:43`); no key-prefix or DB-number convention was found in compose or docs.
- Network reachability: a service joining only `shared-db-net` cannot reach Valkey; it would also need `ki-basis-net`.
- IPOS handover text says IPOS has zero dependency on Valkey queues (`HANDOVER_INFRASTRUCTURE_ARCHITECTURE.okf.md:32`).

---

## 5. Network and edge

Networks (command: `WSL docker network ls`, `docker network inspect`):

| Network | Subnet | Members now | Owner / declared |
|---|---|---|---|
| `shared-db-net` | 172.20.0.0/16 | `ki-basis-shared-postgres`, `leela-op178-openproject` | external, created manually, owned by no compose project (`INFRASTRUCTURE.md:76`) |
| `ki-basis-net` | 172.18.0.0/16 | `ki-basis-valkey`, `ki-basis-hermes`, `leela-op178-openproject` | project `ki-basis` (`compose.shared-db.yaml:19-21`); `leela-op178` attaches it as external so Hermes can reach OpenProject (`leela-op178/compose.shared-db.yaml:48-52`) |
| `leela-op178_default` | 172.19.0.0/16 | `leela-op178-openproject` | project default |
| `community_internal` | 172.21.0.0/16 | none (community stopped) | community project |

All are Docker-assigned bridge subnets; no custom IPAM in the files read. `AGENTS.md:38` says do not invent artificial subnets or duplicate DB containers.

Port binding:
- Hermes API and dashboard: `127.0.0.1` only (`compose.shared-db.yaml:144-145`).
- Firefly 8086, Paperless 8010, Nginx 8084: `127.0.0.1` (`:60,85,123`), stopped.
- OpenProject: `0.0.0.0:8083` (`leela-op178/compose.shared-db.yaml:38`), with a comment that Hyper-V firewall default-deny inbound limits access to the Windows host (`:35-37`). On a Linux server there is no Hyper-V firewall; this bind would be LAN-reachable.
- Postgres and Valkey: no host port (`INFRASTRUCTURE.md:73,6`; `AGENT-OPERATING-CONTEXT.md:94`).
- Port table: `INFRASTRUCTURE.md:117-125`. Free in that table: 8087 and up not listed; community uses 908x/9642/9219.

Edge gateway:
- None running. `ki-basis-nginx` exists but is stopped (`restart: "no"`), `127.0.0.1:8084`, a "local health/entry surface ... not the product-control bus" (`AGENT-OPERATING-CONTEXT.md:89`; `depends_on` firefly and paperless, `compose.shared-db.yaml:124-128`).
- Planned: M03 "Minimal public ingress" - reuse an existing HTTPS edge, else minimal Caddy, no Kubernetes, no second proxy stack (`M03_PUBLIC_INGRESS.yaml:11-12`); status "DECISION GATE" Cloudflare Tunnel vs Caddy (`HANDOVER_OPERATIONAL_LAYER.md:54`). The Investment AGENTS.md requires a single Edge Gateway (Nginx/Caddy) for Karakeep and Activepieces. Neither Karakeep nor Activepieces nor Caddy is deployed (Section 1 command).
- Compose containers for this alert pipeline would need no inbound edge: TickView, fetch, evaluator, store and the Telegram call are all outbound/local.

---

## 6. Python on WSL2 Ubuntu

Commands: `WSL cat /etc/os-release`, `python3 --version`, `ls`, `uv --version`, `uv python list --only-installed`, `mount`.
- Ubuntu 26.04 LTS "Resolute Raccoon", kernel 6.18.33.2-microsoft-standard-WSL2, `systemd=true` in `/etc/wsl.conf`, systemd state `running`. User `gehma` (uid 1000) is in group `docker`, so `docker` works without root. 8 CPUs, 15993 MB RAM, root filesystem `/dev/sdd` 1007G with 871G free.
- `python3` = 3.14.4 at `/usr/bin/python3`. `python3 -m pip` fails ("No module named pip"); `import ensurepip` fails (system `python3-venv` pieces absent), so `python3 -m venv` would produce no pip. `pip3` is not on PATH.
- `uv` 0.12.18 at `~/.local/bin/uv`, with uv-managed CPython 3.12.14 installed (`uv python list --only-installed`). This is the working route to a venv.
- `/mnt/c/GitDev/Investment` is reachable from WSL (`drwxrwxrwx`, 9p drvfs mount `C:\ on /mnt/c type 9p rw`).
- The repo `.venv` is a Windows venv: `Investment/.venv/pyvenv.cfg` has `home = C:\Users\gehma\AppData\Local\Microsoft\WindowsApps\...Python.3.12` (3.12.10), directories `Lib`, `Scripts`. It cannot run under WSL. Its site-packages include yfinance 1.7.0, pandas, numpy, requests; no psycopg (command: `ls .venv/Lib/site-packages | grep -i ...`).
- WSL-side venv: only one found under `~` (maxdepth 4): `/home/gehma/ipos-media/e05-20260923-230911/.venv` (a media experiment, not IPOS). No IPOS venv exists in WSL for user `gehma`. `/root/workspaces/Investment` (the Hermes checkout) is root-owned and was not readable by `gehma`.
- Project requirement: `requires-python >= 3.11` (`Investment/pyproject.toml:6`), so both 3.12.14 (uv) and 3.14.4 (system) satisfy it; compatibility of the pinned packages with 3.14 was not tested.
- File-system note: docs call for eliminating 9P cross-filesystem I/O for services (`qmd` 06 index, "strict elimination of 9P cross-filesystem..."; `INFRASTRUCTURE.md:87,96` use ext4 for Hermes state). Code and any SQLite file for a new service would sit on ext4 under `/home/gehma` rather than `/mnt/c` to follow that. Inference from the docs, not a stated rule for new services.

---

## 7. Kubuntu target

- No document in `ki-basis-shared`, `apexai-os-meta/ki-basis`, `leela-op178`, `lika-community` or `Leela-Cloud-2026` mentions Kubuntu (command: `grep -rIl -i 'kubuntu\|ubuntu server'` over those repos -> no hits in the infra repos). No migration, deployment or "same compose" note exists.
- Kubuntu appears only in:
  - MasterOfArts data-protection run files: M09 "Kubuntu/Forgejo" maintenance row (`MasterOfArts/Business/Legal/datenschutz-betrieb-gesamt/_raw/lieferung-datenschutz-betrieb-run-2026-11-29/automatisierung.md:9`), status "Konzept, nicht installiert" (`:2`); hardening checklist asks to establish location, host, access, mirror, installed version (`betrieb/haertungs-checkliste.md:4`); decision DB-24 "Kubuntu und Forgejo" (`ergebnis-fragen.md:281`, per `findings/B1_prior_research_and_gemini.md:79` verdict AUSSTEHEND). None of these mention Docker, compose, Postgres or IPOS (`grep` for docker/compose in `automatisierung.md` -> no hit).
  - IPOS chart-alert decisions: D5 "Runs on the Kubuntu server with Forgejo" (`ASSUMPTIONS.md:23`), A4 "Kubuntu server is always on and can run a Python or Docker service ... location 'offen'" (`ASSUMPTIONS.md:50`).
- Portability facts from the compose files: external network must be created first (`ki-basis-shared/compose.yaml:4`); Windows-path coupling (`setup-roles.sh:6`, `/mnt/c/GitDev/...` compose working dirs); pinned by digest: valkey, hermes, nginx, firefly, paperless; floating: `pgvector/pgvector:pg16` (`compose.yaml:8`); pinned by tag: `openproject/openproject:17.8.0`. Hermes state is host bind `/root/.hermes` and `/root/workspaces` (`compose.shared-db.yaml:173-174`), not named volumes.

---

## How a new IPOS service joins

| Item | Convention (what exists today) | Evidence | Open question |
|---|---|---|---|
| Compose placement | Each app group is its own compose project on the one engine; existing projects live in separate repos. No single compose file for the whole environment. | `INFRASTRUCTURE.md:25-32`; `docker compose ls` | Where does an IPOS compose project live (new project in `Investment/`, or in `ki-basis-shared`), and who owns it on the Kubuntu server? |
| Postgres database | Superuser-run SQL: role `<tenant>_<app>_app` (LOGIN, connection limit), database `<tenant>_<app>` owned by it, `REVOKE CONNECT ... FROM PUBLIC`, `GRANT CONNECT` to the role; password hex in `ki-basis-shared/.env`. No init-script mount. | `setup-roles.sh:9-21`; `setup-priv-roles.sh:27-40`; `ki-basis-shared/compose.yaml:18-19` | Name? `priv_ipos_alerts` / `priv_ipos_alerts_app` is an inference from the prefix pattern. Does IPOS count as `priv`? Does the event store go in Postgres or stay SQLite on ext4? |
| Postgres connection | Join external `shared-db-net`; connect to `postgres:5432` (PG 16.15, pgvector image). | `compose.yaml:1-4`; live alias `postgres` | psycopg is not in the Windows venv; client driver to add. |
| Network | Declare `shared-db-net` external for DB access; no new subnets/networks (AGENTS.md:38). `ki-basis-net` only if the service must reach Hermes or Valkey. | `ki-basis/compose.shared-db.yaml:18-23`; `leela-op178/compose.shared-db.yaml:44-52` | Is a service that only needs Postgres and outbound internet allowed to stay on `shared-db-net` alone? |
| Host ports | Web-facing ports bind `127.0.0.1`; Postgres and Valkey have none; OpenProject is the `0.0.0.0` exception due to WSL NAT. | `compose.shared-db.yaml:60,85,123,144-145`; `leela-op178/compose.shared-db.yaml:35-38` | TickView UI port and bind address (loopback plus SSH tunnel on Kubuntu?). Needed port is not yet chosen; free range is not documented. |
| Edge/ingress | None running. M03 (Caddy vs Cloudflare Tunnel) undecided; nothing in this pipeline needs inbound. | `M03_PUBLIC_INGRESS.yaml:11-12`; `HANDOVER_OPERATIONAL_LAYER.md:54`; `docker ps -a` | Is TickView's UI exposed beyond localhost at all? TickView login/network exposure review is A7 in `ASSUMPTIONS.md`. |
| Restart/health | Always-on services use `restart: unless-stopped` with healthcheck; on-demand ones use `restart: "no"`. | `INFRASTRUCTURE.md:83-85`; `compose.yaml:21-26` | Should the alert pipeline be always-on (needs hourly market-hours checks) or on-demand? |
| Image pinning | Digest pin for most images, tag pin for OpenProject, floating `pg16`. | `ki-basis/compose.shared-db.yaml:40,56,81,119,139`; `leela-op178/compose.shared-db.yaml:13` | Pin TickView and the IPOS image by digest. |
| Secrets | `.env` files local only; compose uses `${VAR:?required}`; no secret values in compose (one counter-example, `leela-op178/compose.shared-db.yaml:24`). | `ki-basis/compose.shared-db.yaml:62,73,93`; `INFRASTRUCTURE.md:73` | Where will `TELEGRAM_BOT_TOKEN` live: `Investment/.env` (not present today) or a new `.env.ipos-alerts`? |
| Telegram send | Private Hermes has no token (empty by design); IPOS has a direct Bot API sender `ipos/export/telegram.py` using `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `TELEGRAM_THREAD_ID`; M02 blocked on operator credentials. | `DUAL_INSTANCE_RUNBOOK.md:477-479`; `telegram.py:224-226`; `HANDOVER_OPERATIONAL_LAYER.md:53` | Owner creates a bot token and chat/group ID. Use Bot API directly, or Hermes after M02? Do not reuse the `@LikasSlave_bot` community token (different tenant, 409 conflict). |
| Hermes handoff | Only in-use path: `POST /v1/chat/completions` with Bearer `API_SERVER_KEY` on `ki-basis-net:8642`. Webhook route and no-agent cron are planned, not deployed. | `invoke-hermes.ps1:100-130`; `M02_HERMES_TELEGRAM_WEBHOOKS.yaml:15`; `04_RESEARCH_PROVENANCE.yaml:10-14` | Is an LLM chat turn acceptable for a verbatim alert, or should alerts bypass Hermes? Live Hermes config unverified (Section 3). |
| Valkey queue | Valkey is Paperless's broker, `ki-basis-net` only, no auth, no key-prefix convention. Not documented as forbidden or allowed for other use. | `AGENT-OPERATING-CONTEXT.md:85`; `compose.shared-db.yaml:39-53` | Needed at all? One service with Postgres/SQLite needs no queue. If used, agree a DB number or key prefix and add `ki-basis-net`. |
| Backup | No scheduled backup of the shared cluster found; only one-off 2026-09-26 dumps of the old cluster. | `leela-op178/backup-private-dbs.sh:10-18`; `WSL systemctl list-timers`; `crontab -l` | Who backs up the IPOS database and line store; a daily `pg_dump -Fc` job plus heartbeat is not provided today. |
| Python runtime | Code on WSL ext4; `uv` 0.12.18 with Python 3.12.14 available; system Python 3.14.4 has no pip/ensurepip; repo `.venv` is Windows-only. | WSL checks, Section 6; `pyproject.toml:6` | Container image base for the service, or a uv venv + systemd on Kubuntu? |
| Lifecycle operations | Start Postgres first; never `down -v`; WSL keepalive required; 16 GB WSL cap. | `INFRASTRUCTURE.md:69-70,138-139` | Memory budget for a new always-on service; current use 2303 MB of 15993 MB (`free -m`). |
| Move to Kubuntu | No migration doc. Compose files carry `/mnt/c` paths and a manual `docker network create shared-db-net` prerequisite. | Section 7; `setup-roles.sh:6`; `compose.yaml:4` | Server engineer to define how the four projects, `shared-db-net` and the secrets are reproduced. AGENTS.md "sovereign and local" wording vs a separate server is an open owner decision (`ASSUMPTIONS.md:67`). |
