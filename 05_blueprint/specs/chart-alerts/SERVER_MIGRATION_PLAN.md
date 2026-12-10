---
type: Runbook
id: IPOS-RUNBOOK-ALERTS-SERVER-MIGRATION
title: "Server migration plan: IPOS alert pipeline from WSL2 to the Kubuntu server"
description: "Plan for the server architect: what moves, what the server must provide, the database decision, transfer method, cut-over, rollback and operations for the ipos-alerts compose project."
tags: [ipos, chart-alerts, runbook, migration, server, docker]
status: draft
version: "0.1.0"
as_of: 2026-12-10
---

# Server migration plan: IPOS alert pipeline (WSL2 to the Kubuntu server)

Reader: a server engineer who knows Linux and Docker, not IPOS. Everything here is a plan. Nothing in this document has been run on the server. Commands marked `WSL` run on the owner's Windows PC inside the Ubuntu distro; commands marked `SRV` run on the Kubuntu server.

Conventions:

- `[ASSUMPTION]` marks a fact I could not verify. The architect confirms or corrects it.
- `[Qn]` points to a question in section 10.
- Evidence is cited as `path:line`. Paths are relative to the `Investment` repo unless they start with another repo name. Docker and Compose facts about the current host were read live on 2026-12-10 (read-only commands).
- Placeholders in angle brackets (`<server>`, `<forgejo-host>`) are for the architect to fill.
- IPOS never places orders. This service sends information (Telegram messages) only. There is no order, position-size or cash field anywhere in it.

**Documentation standards.** This file and its companions follow the house writing profile (`apexai-os-meta/apex-meta/informatics/final/specs/writing-profile.md`) and file architecture (`apexai-os-meta/apex-meta/informatics/final/specs/file-architecture.md`): P0-P3 priority tiers, MUST/MUST NOT requirements, one canonical file per subject. Companion documents: [SYSTEM_DESCRIPTION.md](SYSTEM_DESCRIPTION.md) (what the system is) and [SERVER_MIGRATION_PLAN.md](SERVER_MIGRATION_PLAN.md) (how it moves).

## 1. Bottom line

**What moves.** One Docker Compose project, `ipos-alerts` (`deploy/chart-alerts/compose.yaml:1`), with two services today and one more after RUN-11:

| Service | What it does | Moves as |
|---|---|---|
| `tickview` | NiceGUI chart UI where the owner draws price lines. Writes one SQLite file. | image built on the server; volume `tickview-data` restored |
| `ipos-watch` | Python scheduler. Every hour it downloads Yahoo prices, reads the drawn lines, evaluates lines and playbook rules, writes events to Postgres, sends one grouped Telegram digest. | image built on the server |
| `ipos-backup` (planned, RUN-11 B1, not in the compose file yet) | daily `pg_dump`, weekly TickView backup | comes with the repo once RUN-11 is committed |

Plus: the Postgres database `priv_ipos_alerts` (23 MB, measured 2026-12-10), the volumes `ipos-alerts_tickview-data` (about 1 MB) and `ipos-alerts_ipos-alerts-data` (4 KB), and one env file with secrets.

**What the server must provide.**

1. Docker Engine and Compose v2 from Docker's apt repository, always on, never suspended (section 3).
2. A Postgres 16 database, either a shared one or a dedicated container (Decision A, section 4).
3. Outbound HTTPS to Yahoo and Telegram. No inbound port from anywhere except SSH (section 2).
4. A second failure domain for backups and a monitor that does not depend on this pipeline (section 7).
5. A Git remote (the owner's Forgejo) holding the committed code, because the images are built from the repo (section 5).

**Estimated downtime.** Estimate, not measured: 20 to 40 minutes between "stop on WSL" and "start on the server", of which the data steps take under 10 minutes (the database is 23 MB; the dump is a few MB). The pipeline runs hourly (slot at minute 25, `ipos/alerts/ops.py:39`) and only inside market sessions, so a window on a Sunday misses no alert slot. A missed slot is dropped after 90 minutes (`ops.py:43`) and noted at start-up; it is not replayed. All build and rehearsal work happens before the window.

**Decisions the architect must make first.**

1. **Decision A: database.** Shared ki-basis Postgres on the server, or a dedicated Postgres 16 container in the `ipos-alerts` project. I recommend the dedicated container (section 4). Everything else in the runbook branches on this.
2. **Where the second copy of the backups goes** and **which independent monitor raises an alarm when the server is silent** (section 7, [Q9], [Q10]). Both must exist before the Telegram digest is switched on.
3. **Who administers Docker on the server and how the owner logs in.** The `docker` group is root-equivalent; the owner needs an SSH tunnel to port 8095 (section 3, [Q4], [Q5]).

**Hard gates before the window opens** (details in section 8): the pipeline code is committed to `main` and pushed to Forgejo (it is not in Git today), RUN-11 (backup, portable compose, health check) is done, and one backup has been restored successfully on the server (rehearsal, section 6.1).

## 2. Architecture on the server

### 2.1 Diagram

```mermaid
flowchart LR
  owner["Owner laptop"] -- "ssh -L 8095:127.0.0.1:8095" --> sshd["sshd :22 (LAN only)"]
  sshd -- "loopback 127.0.0.1:8095" --> tv

  subgraph server["Kubuntu server (Docker Engine, apt repo)"]
    subgraph proj["compose project ipos-alerts"]
      tv["tickview<br/>NiceGUI :8095<br/>uid 10001"]
      iw["ipos-watch<br/>scheduler, no published port<br/>uid 10002"]
      bk["ipos-backup (RUN-11)<br/>23:00 Europe/Berlin"]
      pg[("postgres 16<br/>Option 2 only<br/>db priv_ipos_alerts")]
      v1[("volume tickview-data")]
      v2[("volume ipos-alerts-data<br/>dry-run digests, outbox")]
      v3[("volume ipos-alerts-backups<br/>(RUN-11)")]
      v4[("volume ipos-alerts-pgdata<br/>Option 2 only")]
    end
    host["host systemd timers:<br/>off-host copy, health ping, disk check"]
  end

  tv -- "rw /data" --> v1
  iw -- "ro /tickview-data" --> v1
  iw -- "rw /app-data" --> v2
  iw -- "5432 (internal network)" --> pg
  pg --- v4
  bk -- "pg_dump" --> pg
  bk -- "ro" --> v1
  bk -- "write" --> v3
  host -- "reads" --> v3
  host -- "rsync / ssh" --> offhost["second failure domain<br/>(architect decides)"]
  host -- "HTTPS ping" --> monitor["independent monitor<br/>(architect decides)"]
  iw -- "443" --> yahoo["Yahoo Finance"]
  iw -- "443" --> tg["api.telegram.org"]
  tv -- "443" --> yahoo
```

Option 1 (shared Postgres) replaces the `pg` box and `v4` with the external container `ki-basis-shared-postgres` on the external network `shared-db-net`.

### 2.2 Containers, ports, networks, volumes

| Item | Value | Evidence |
|---|---|---|
| Compose project name | `ipos-alerts`; volumes get the prefix `ipos-alerts_` | `deploy/chart-alerts/compose.yaml:1`; live `docker system df -v` shows `ipos-alerts_tickview-data` and `ipos-alerts_ipos-alerts-data` |
| Published ports | only `127.0.0.1:8095:8095` (TickView). `ipos-watch` and Postgres publish nothing. | `compose.yaml:7-8`; live `docker ps` |
| Networks today | `tickview`: project default only. `ipos-watch`: project default plus the external `shared-db-net`. | `compose.yaml:44-46,53-55` |
| Volumes | `tickview-data` (rw in `tickview` at `/data`; `:ro` in `ipos-watch` at `/tickview-data`), `ipos-alerts-data` (rw at `/app-data`: dry-run digests, outbox file) | `compose.yaml:9-10,36-38,49-51` |
| Bind mount | `alert_universe.yaml` (read-only). Today the source is the Windows path `/mnt/c/GitDev/Investment/configs/alert_universe.yaml`. RUN-11 B2 replaces it with `${IPOS_REPO:-...}/configs/alert_universe.yaml`. | `compose.yaml:40-43`; `orchestration/chart-alerts-runs/RUN-11.prompt.md` (B2) |
| Run users | `tickview` uid 10001, `ipos-watch` uid 10002. A bind mount over `/data` needs `chown 10001`; use the named volumes. | `deploy/chart-alerts/tickview/Dockerfile:12`, `ipos-watch/Dockerfile:11`; R2 F12 (`R2_environment_review.md:32`) |
| Restart policy | `unless-stopped` on all services | `compose.yaml:11,47` |
| Images (live, 2026-12-10) | `ipos-alerts/ipos-watch:2026-12-09` 667 MB; `ipos-alerts/tickview:8056c2f` 886 MB; shared base `python:3.12-slim` 179 MB; `pgvector/pgvector:pg16` 621 MB (shared Postgres only). Unique layers: ipos-watch 533 MB, tickview 752 MB, base 134 MB. | `docker image ls`, `docker system df -v` |
| Volume sizes (live) | `ipos-alerts_tickview-data` 963.9 kB, `ipos-alerts_ipos-alerts-data` 4.1 kB | `docker system df -v` |
| Database size (live) | `priv_ipos_alerts` 23 MB; seven tables: `bars`, `digests`, `events`, `line_state`, `lines`, `rule_state`, `runs` | `psql -Atc "select pg_size_pretty(pg_database_size(...))"`, `pg_class` query |
| Memory (live, R2) | tickview 499 MiB, ipos-watch 190 MiB idle; no limits set today | `R2_environment_review.md:28` |

### 2.3 Data flows

1. Owner draws lines in TickView over the SSH tunnel. TickView writes `tickview.db` (SQLite, WAL mode) in the volume `tickview-data`.
2. Hourly, `ipos-watch` runs PRICE (Yahoo download into `bars`), LINES (read-only read of `tickview.db`), LINEEVAL and RULES (evaluate, write `events`, `line_state`, `rule_state`), then DIGEST (one Telegram message, or a file in `/app-data/alert-digests/` while no bot token exists). Every run is a row in `runs`.
3. Daily at 18:00 Europe/Berlin a heartbeat event goes out through the same digest path (`operations.md:178`).
4. The backup service copies Postgres and TickView data into a backup volume; a host timer copies that to a second failure domain (section 7).

### 2.4 Outbound hosts (egress allow-list)

Runtime (from R2 checklist step 5, `R2_environment_review.md:63`):

| Host | Port | Used by | Notes |
|---|---|---|---|
| `query1.finance.yahoo.com`, `query2.finance.yahoo.com`, `fc.yahoo.com` | 443 | `ipos-watch` (yfinance 1.8.0), TickView charts | free, unofficial scraper; a server IP may be rate-limited (HTTP 429) differently from a home IP (R2 F14, `R2_environment_review.md:34`). [ASSUMPTION] yfinance may contact further `*.yahoo.com` hosts; verify with one hour of egress logging. |
| `api.telegram.org` | 443 | `ipos-watch` digest | not used until the owner creates the bot; dry-run until then |
| DNS, NTP | 53, 123 | host | |

Build time only: `registry-1.docker.io`, `auth.docker.io`, `production.cloudflare.docker.com` (base image pull), `pypi.org`, `files.pythonhosted.org` (pip), `codeload.github.com` (TickView source tarball, `tickview/Dockerfile:18`). Install time only: `download.docker.com`, your Ubuntu mirrors.

TickView also tries to reach an Interactive Brokers TWS API about every 80 seconds and logs a failure. That is local noise, not an external dependency (R2 F09 evidence, `R2_environment_review.md:29`).

### 2.5 Nothing exposed publicly

- No inbound rule except SSH. TickView has no login (`R2_environment_review.md:35`, F15; `ASSUMPTIONS.md:97`, A7), so it stays on `127.0.0.1` and is reached through an SSH tunnel.
- Docker publishes ports through its own iptables rules, which bypass `ufw` rules for published ports (Docker packet-filtering docs, cited from memory in R2 F07). The control is therefore "publish nothing except loopback", checked by command (section 3, P9), not "trust ufw".
- If the architect later adds a reverse proxy, it goes in front with authentication (AGENTS.md: single edge gateway). Not part of this move.

## 3. Server prerequisites (checklist)

Run each check on the server. A box is ticked only when the verification command gives the stated result. Source for the Kubuntu risks: R2 F05 (`R2_environment_review.md:25`) and checklist steps 3 to 5 (`R2_environment_review.md:61-63`).

**P1. Host facts.** [ASSUMPTION] Kubuntu on x86_64, current LTS, 8 GB RAM or more, one always-on machine that also runs Forgejo ([Q1], [Q2]).

```
SRV: lsb_release -ds; uname -m; nproc; free -h
```
Expect `x86_64`. The pinned wheels (TA-Lib 0.8.4, `ipos-watch/requirements.txt:48`, "binary wheel only") and the base image digest were built and tested on x86_64. On arm64, stop and ask the owner.

**P2. Power: no suspend, no hibernate.** Kubuntu is a desktop distribution; KDE power management can suspend an idle machine. On the current WSL host, host sleep already made the container skip five hourly slots (`R1_code_review.md:74`, F03 evidence).

```
SRV: sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
SRV: sudo install -d /etc/systemd/logind.conf.d
SRV: printf '[Login]\nHandleLidSwitch=ignore\nHandleLidSwitchExternalPower=ignore\nHandleLidSwitchDocked=ignore\nIdleAction=ignore\n' | sudo tee /etc/systemd/logind.conf.d/50-ipos-always-on.conf
SRV: sudo systemctl restart systemd-logind
```
Verify:
```
SRV: systemctl is-enabled sleep.target suspend.target hibernate.target hybrid-sleep.target   # all four: masked
SRV: loginctl show-session $(loginctl | awk '/seat/ {print $1; exit}') -p IdleHint 2>/dev/null; systemd-inhibit --list
```
Also set the firmware option "power on after AC loss" to "on" if the machine has one, and decide whether a UPS exists [Q2]. Optional: `sudo systemctl set-default multi-user.target` frees the desktop session's memory if nobody uses the KDE desktop on this machine [Q1].

**P3. Unattended upgrades and reboots.** Security updates are on by default on Ubuntu. A reboot must happen in a known window, and Docker packages must not restart containers at a random time.

```
SRV: sudo apt-get install -y unattended-upgrades
SRV: sudoedit /etc/apt/apt.conf.d/52ipos-reboot
```
File content (the `52` prefix keeps it after the stock `50unattended-upgrades`):
```
Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-Time "04:30";
Unattended-Upgrade::Automatic-Reboot-WithUsers "true";
Unattended-Upgrade::Package-Blacklist { "docker-ce"; "docker-ce-cli"; "containerd.io"; };
```
The blacklist is my recommendation [Q6]: Docker engine updates then happen by hand once a month, after a backup (section 7.4). 04:30 local time is outside all market sessions the pipeline watches (XETR opens 09:00 Europe/Berlin).
Verify:
```
SRV: apt-config dump | grep -E 'Automatic-Reboot|Package-Blacklist'
SRV: systemctl list-timers 'apt-daily*' --no-pager
SRV: sudo unattended-upgrade --dry-run --debug 2>&1 | tail -n 5
```
Verify after a first real reboot with P12.

**P4. Time sync.** The pipeline stores UTC and converts to Europe/Berlin from the tz database in the image (R2 F17, `R2_environment_review.md:37`), so the host clock must be right; it does not need to be in Berlin time.

```
SRV: timedatectl
```
Expect `System clock synchronized: yes` and `NTP service: active`. If not: `sudo apt-get install -y chrony` (or `sudo timedatectl set-ntp true` when `systemd-timesyncd` is used). Host timers in this plan name their time zone explicitly (`OnCalendar=... Europe/Berlin`), so the host zone can stay as the architect prefers.

**P5. Docker Engine from the official apt repository, not snap, not `docker.io`.** Steps follow Docker's published Ubuntu instructions (https://docs.docker.com/engine/install/ubuntu/, quoted from memory; I did not fetch the page in this run, so compare with the page before running).

```
SRV: sudo apt-get remove -y docker.io docker-doc docker-compose podman-docker containerd runc 2>/dev/null; sudo snap remove docker 2>/dev/null
SRV: sudo apt-get update && sudo apt-get install -y ca-certificates curl
SRV: sudo install -m 0755 -d /etc/apt/keyrings
SRV: sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
SRV: sudo chmod a+r /etc/apt/keyrings/docker.asc
SRV: echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}") stable" | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
SRV: sudo apt-get update
SRV: sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
SRV: sudo systemctl enable --now docker containerd
```
If Docker publishes no repository for this Ubuntu release yet, [Q1] decides between the nearest supported LTS and waiting.
Verify:
```
SRV: snap list docker 2>&1 | head -n 1        # expect: error: no matching snap installed
SRV: command -v docker                        # expect: /usr/bin/docker
SRV: apt-cache policy docker-ce | sed -n 1,3p # installed version, origin download.docker.com
SRV: docker version --format '{{.Server.Version}}'; docker compose version
SRV: systemctl is-enabled docker containerd   # enabled, enabled
SRV: sudo docker run --rm hello-world | head -n 3
```
Compose must be 2.24 or newer: the compose file uses `env_file:` with `required:` (R2 F05, `R2_environment_review.md:25`). The current host runs Docker 29.1.3 and Compose 2.40.3 (C3 section 1, `C3_shared_infrastructure.md:15`); use the same or newer.

**P6. Docker daemon defaults, set before the first container exists.** `daemon.json` log options apply only to containers created after the change; the daemon needs a restart, so do it now, while nothing runs.

```
SRV: sudo install -d /etc/docker
SRV: printf '{\n  "log-driver": "json-file",\n  "log-opts": {"max-size": "10m", "max-file": "3"},\n  "live-restore": true\n}\n' | sudo tee /etc/docker/daemon.json
SRV: sudo systemctl restart docker
SRV: docker info --format '{{.LoggingDriver}} live-restore={{.LiveRestoreEnabled}}'
```
Expect `json-file live-restore=true`. Default today is `json-file` with no size limit (R2 F09, `R2_environment_review.md:29`: `log=json-file map[]`). RUN-11 B7 also sets per-service limits (`RUN-11.prompt.md`, B7); both together are harmless. `live-restore` keeps containers running when the daemon restarts; the architect may refuse it [Q6].

**P7. User and groups.**

```
SRV: sudo adduser --disabled-password --gecos "" ipos
SRV: sudo usermod -aG docker ipos
SRV: sudo install -d -o ipos -g ipos -m 755 /opt/ipos
SRV: sudo install -d -o ipos -g ipos -m 700 /var/backups/ipos-alerts
```
`ipos` has no sudo and no password; login by SSH key only. Membership of `docker` is root-equivalent (anyone in the group can read every container's environment with `docker inspect`; R2 F11c, `R2_environment_review.md:31`). Treat the `ipos` account as a privileged account. Alternative: rootless Docker for `ipos` [Q5]. Not assumed here: rootless changes socket, ports and volume paths.
Verify: `SRV: sudo -u ipos docker ps` works; `SRV: sudo -l -U ipos` shows no sudo rights.

**P8. Disk layout and space.**

```
SRV: df -hT / /var/lib/docker /opt/ipos /var/backups/ipos-alerts
SRV: findmnt -no FSTYPE,SOURCE /var/lib/docker
```
Requirements:

- Docker root `/var/lib/docker` on a local ext4 or xfs filesystem. Not NFS, not CIFS: Postgres and SQLite WAL need POSIX locking. (The ki-basis rule "never place persistent state on 9P", `DUAL_INSTANCE_RUNBOOK.md:23`, applies the same way; that file is marked SUPERSEDED for topology but the rule is generic.)
- At least 20 GB free on the filesystem holding `/var/lib/docker` (R2 checklist step 3, `R2_environment_review.md:61`). Measured need today: images about 1.4 GB unique layers plus build cache (the WSL host shows 9.9 GB build cache across all stacks, R2 F06, `R2_environment_review.md:26`). Database 23 MB; growth rate is unmeasured, and no retention rule exists for `bars`, `events` or `runs` (R2 F21, `R2_environment_review.md:41`).
- Recommended: a separate filesystem or LV for `/var/lib/docker`, so a full Docker disk cannot fill `/` [Q3]. Postgres stops or PANICs on a full disk (PostgreSQL docs "Disk Full Failures", R2 F06).
- Add a disk alarm at 80 % on `/var/lib/docker` to the host health timer (section 7.2).

**P9. Firewall.**

```
SRV: sudo apt-get install -y ufw
SRV: sudo ufw default deny incoming; sudo ufw default allow outgoing
SRV: sudo ufw allow from <lan-cidr> to any port 22 proto tcp
SRV: sudo ufw enable
```
[ASSUMPTION] The owner connects from the LAN, or over a VPN the architect provides [Q4]. Do not open 8095 in `ufw`. Verify what listens and what Docker publishes:
```
SRV: sudo ufw status verbose
SRV: sudo ss -tlnp | grep -E ':(22|8095|5432)\b'
SRV: docker ps --format '{{.Names}}\t{{.Ports}}'
```
Expect: `:22` on all interfaces, `127.0.0.1:8095` only, no `5432` anywhere on the host, and no `0.0.0.0:` in the Ports column. If the shared stack runs on this host (Option 1), `leela-op178-openproject` publishes `0.0.0.0:8083`; that line MUST be changed to `127.0.0.1:8083` first (R2 F07, `R2_environment_review.md:27`; `C3_shared_infrastructure.md:151`).
From a second LAN machine, confirm: `nmap -Pn -p 22,5432,8095,8083 <server>` shows only 22 open. (Optional, depends on `nmap` there.)

**P10. SSH for the owner (tunnel to TickView).** [ASSUMPTION] OpenSSH is the access path and the owner has an ed25519 key.

```
SRV: sudo -u ipos install -d -m 700 /home/ipos/.ssh
SRV: sudo -u ipos sh -c 'cat >> /home/ipos/.ssh/authorized_keys' < <owner-public-key-file>   # public key only
SRV: sudo -u ipos chmod 600 /home/ipos/.ssh/authorized_keys
SRV: sudoedit /etc/ssh/sshd_config.d/50-ipos.conf
```
File content:
```
PasswordAuthentication no
PermitRootLogin no
AllowUsers ipos <admin-user>
```
Reload: `sudo systemctl reload ssh`. Check from another terminal before closing the first session.
Owner command (Windows PowerShell or WSL):
```
ssh -N -L 8095:127.0.0.1:8095 ipos@<server>
```
Then open `http://127.0.0.1:8095` in the owner's browser. The first `127.0.0.1` is the owner's PC; the second is the server's loopback, where Docker publishes TickView (`compose.yaml:8`). `ssh` must be allowed to forward ports (`AllowTcpForwarding yes`, the default). To limit a tunnel-only account, add `PermitOpen 127.0.0.1:8095` in a `Match User` block [Q5].

**P11. Egress check.**

```
SRV: for u in https://query1.finance.yahoo.com https://query2.finance.yahoo.com https://fc.yahoo.com https://api.telegram.org https://pypi.org https://files.pythonhosted.org https://codeload.github.com https://registry-1.docker.io/v2/; do printf '%s ' "$u"; curl -sS -o /dev/null -m 10 -w '%{http_code}\n' "$u" || true; done
```
Any HTTP code (even 401, 403, 404) proves the TCP and TLS path; a timeout or TLS error is a firewall or proxy problem.

**P12. Reboot proof.** After P1 to P11 and the first stack start (section 6.5): `sudo reboot`, wait, then without logging in at the console:
```
SRV: uptime -s; docker ps --format '{{.Names}}\t{{.Status}}'
```
Every service is `Up` and `ipos-watch` returns to health. This replaces the Windows-side keepalive trick, which has no equivalent on the server (`operations.md:220`, `INFRASTRUCTURE.md:70`).

## 4. Decision A: the database

Both options keep the same database name, role and connection settings, so the env file and application code do not change:

- DB name `priv_ipos_alerts`, role `priv_ipos_alerts_app` (LOGIN, `CONNECTION LIMIT 10`), `DB_HOST=postgres`, `DB_PORT=5432` (`setup-priv-ipos-alerts.sh:50-55`, `operations.md:194`).
- The database holds only plain tables. No extension is used (`grep -in 'extension\|vector' ipos/alerts/schema.sql` finds only a column called `extension` for line extension, line 35). The `pgvector` image is therefore not needed; `postgres:16` is enough.

### 4.1 Option 1: reuse a shared ki-basis Postgres on the server

The shared cluster today: `ki-basis-shared-postgres`, image `pgvector/pgvector:pg16` (floating tag, digest `sha256:ccc6e83d6e35...` live), Postgres 16.15, `max_connections=200`, nine databases, internal on the external bridge `shared-db-net`, no host port, no scheduled backup (`C3_shared_infrastructure.md:32,55-74`; live `psql` listing 2026-12-10: `comm_firefly`, `comm_openproject`, `comm_paperless`, `ipos_activepieces` 252 MB, `postgres`, `priv_firefly`, `priv_ipos_alerts` 23 MB, `priv_openproject`, `priv_paperless`).

Requirements: the shared stack must exist on the server first: `docker network create shared-db-net`, the `ki-basis-shared` compose project and a new `.env` (new `POSTGRES_SUPER_PW`, never copied from WSL), tenant roles, and the pinning, memory limit and backup that R2 F06 asks for (`R2_environment_review.md:26`). What the ki-basis documentation says about moving this stack to a server: nothing. `qmd search "Kubuntu"` and `qmd search "Forgejo"` in `ki-basis-infra-docs` return no results (run 2026-12-10); `C3_shared_infrastructure.md:178` records the same grep on the repos; `INFRASTRUCTURE.md:66-70` describes only the WSL2 engine and its keepalive. The scripts hard-code `/mnt/c` paths (`C3_shared_infrastructure.md:51`; `setup-priv-ipos-alerts.sh:34`). So Option 1 is new work for the whole shared stack, not only for IPOS.

### 4.2 Option 2: dedicated Postgres 16 container in the `ipos-alerts` project

Add one service, one volume and one internal network to `deploy/chart-alerts/compose.yaml`. Proposed delta (a plan, not applied; it needs a compose-change run and an update of test T-OPS-07, which today asserts "no `postgres` service" and "`shared-db-net` external", `operations.md:168`):

```yaml
services:
  postgres:
    image: postgres:16@sha256:<digest, pin on the server: docker buildx imagetools inspect postgres:16>
    env_file: ${HOME}/.config/ipos-alerts/postgres.env     # POSTGRES_USER=ipos_admin, POSTGRES_PASSWORD=...
    volumes: [ipos-alerts-pgdata:/var/lib/postgresql/data]
    networks: [db]
    restart: unless-stopped
    mem_limit: 512m
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ipos_admin -d postgres"]
      interval: 10s
      timeout: 5s
      retries: 10
  ipos-watch:
    depends_on: {postgres: {condition: service_healthy}}
    networks: [default, db]            # replaces shared-db-net
volumes:
  ipos-alerts-pgdata:
networks:
  db:
    internal: true                     # no outbound route, no published port; no custom subnet
```

`DB_HOST=postgres` stays valid because the compose service is called `postgres`. The `db` network carries no custom subnet, so AGENTS.md's "no artificial subnets" is respected. TickView stays on `default` only, as the spec requires (`operations.md:190`).

### 4.3 Comparison

| Criterion | Option 1: shared ki-basis Postgres | Option 2: dedicated container |
|---|---|---|
| AGENTS.md "no duplicate database containers on the local workstation" (`AGENTS.md:39`) | Conforms. | The rule's text names "the local workstation", so on the server it does not apply literally. Its purpose is "eliminate memory bloat and port friction". A second Postgres on a separate always-on machine is not what the rule targets. But AGENTS.md also says "sovereign and local", and `operations.md:232` lists the owner decision "server is a separate machine" as OPEN. [Q7] The owner must state in AGENTS.md that the server counts as part of the sovereign environment and that a dedicated container is allowed there. |
| Effort | High: whole shared stack first (network, repo, `.env`, role script, OpenProject bind fix F07, image pin, memory limit), with no migration documentation. | Low: one service in the existing compose project, same commands as WSL. About half a day including rehearsal (estimate). |
| Backups | Cluster-wide backup does not exist. A job for the whole cluster is needed (R2 F06). IPOS adds one `pg_dump` line to it. | The same `pg_dump -Fc` in the RUN-11 backup service; Postgres host name changes only. Backup scope = this project. |
| Isolation | Nine tenants (OpenProject, Paperless, Firefly, Activepieces) share one process, one disk, one `max_connections=200` (190 after the role is added, `setup-priv-ipos-alerts.sh:15-16`). A full disk or a restart affects all, including OpenProject, the PM system (R2 F06). | Alert pipeline fails alone; OpenProject and others are unaffected by it, and the reverse. Cost: one more Postgres to patch (minor versions) and monitor. |
| Network exposure | Joins `shared-db-net` with OpenProject, which publishes `0.0.0.0:8083` unless fixed (R2 F07). | `db` network is `internal: true`; nothing else attaches. |
| Reversibility | Moving to a dedicated container later: one `pg_dump`/`pg_restore`. | Moving into a shared cluster later: one `pg_dump`/`pg_restore`. Symmetric. |
| Match with the written spec (`operations.md:190`, `ASSUMPTIONS.md:27,95`) | Spec says `shared-db-net` external. | Needs a spec and T-OPS-07 edit. |

### 4.4 Recommendation

**Option 2 for the first move**, provided the owner confirms [Q7]. Reasons: it removes the largest unknown (moving the whole shared stack with no migration notes), it isolates the alert database from OpenProject, the backup job is one line instead of a cluster job, and it can be reversed in one dump/restore if the owner later builds a shared cluster on the server.

Trade-off accepted: a second Postgres to patch and watch on the server, a spec and test edit, and an intentional deviation from the WSL layout. If the architect already plans a shared Postgres on the server for other tenants within weeks, choose Option 1 and still move this project first against a temporary dedicated container, then dump and restore into the shared cluster [Q8].

The rest of the document writes commands for both options with two shell variables:

| Variable | Option 1 | Option 2 |
|---|---|---|
| `PGC` (Postgres container) | `ki-basis-shared-postgres` | `ipos-alerts-postgres-1` |
| `PGSU` (superuser inside it) | `postgres` | `ipos_admin` |

## 5. Transfer method

### 5.1 Code via Git (Forgejo on the server)

State today: nothing of the pipeline is in Git (R1 F02 P0, `R1_code_review.md:35,64-69`; live `git status`, 2026-12-10: `?? ipos/alerts/`, `?? tests/alerts/`, `?? deploy/`, `?? configs/alert_universe.yaml`, `?? orchestration/chart-alerts-runs/`, `?? 05_blueprint/specs/chart-alerts/`, `?? tests/fixtures/alerts/`, plus modified `AGENTS.md`, `PROJECT_STATE.md`, `pyproject.toml`, `uv.lock`). The only remote is a private GitHub repository. The repo packs to 3 MB (`git count-objects -vH`), so a full clone is cheap.

**The owner must commit first.** The build context is the repo root (`ipos-watch/Dockerfile:20-29` copies `ipos/...` and `configs/alert_universe.yaml`; `compose.yaml:19-22`), so an uncommitted tree cannot be rebuilt on the server. The "commit" and the push are owner actions (rule: commit directly on `main`; QUEUE.md owner list, `orchestration/chart-alerts-runs/QUEUE.md:20-26`). No agent run commits. Wait for RUN-11, RUN-17a and RUN-17b to finish and be committed before the migration, or accept moving twice.

Steps:

```
SRV (admin or Forgejo UI): create a private, empty repository  <owner>/Investment  on <forgejo-host>; add the owner's SSH key as a deploy/user key.
WSL: cd /mnt/c/GitDev/Investment
WSL: git status --short                 # must be empty for the paths listed above before the push
WSL: git remote add forgejo ssh://git@<forgejo-host>/<owner>/Investment.git
WSL: git push forgejo main
SRV: sudo -u ipos git clone ssh://git@<forgejo-host>/<owner>/Investment.git /opt/ipos/Investment
SRV: sudo -u ipos git -C /opt/ipos/Investment rev-parse HEAD
WSL: git rev-parse HEAD                 # the two hashes must match
```
The server needs a read-only deploy key for Forgejo (`ssh-keygen -t ed25519` as user `ipos`, add the public key to the repository as a read-only deploy key). Line endings: `.gitattributes` forces LF (`R2_environment_review.md:39`); verify on the server with `file deploy/chart-alerts/ipos-watch/Dockerfile`, which must not say "CRLF".

### 5.2 Images: build on the server from the repo

```
SRV: cd /opt/ipos/Investment/deploy/chart-alerts
SRV: echo 'IPOS_REPO=/opt/ipos/Investment' > .env        # after RUN-11 B2 only; non-secret; .env is gitignored (.gitignore:8)
SRV: docker compose build
```
**Pin and verify the base digest.** Both Dockerfiles use `python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016` (`ipos-watch/Dockerfile:4`, `tickview/Dockerfile:4`). Docker verifies content against the digest when it pulls by digest. Check explicitly:

```
SRV: grep -c 'sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016' deploy/chart-alerts/*/Dockerfile   # expect 1 per file
SRV: docker pull python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
SRV: docker image inspect python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 --format '{{index .RepoDigests 0}}'
```
The last line must print the same digest. On the WSL host the image ID prefix is `5b5fe805d367` (live `docker image ls`). A pull that returns a different digest, or a pull failure, is a stop condition. For Option 2, pin the Postgres image the same way (`docker buildx imagetools inspect postgres:16`, copy the digest into the compose file, commit).

**Known limits of "build on the server".**

- The build reaches PyPI and GitHub live. pip pins are exact but have no hashes, and the TickView tarball is fetched without a checksum (R2 F10, `R2_environment_review.md:30`). The result is the same source, but not guaranteed bit-identical to the WSL images. Accept it, or ship the WSL images (fallback below).
- Fallback if the server cannot reach PyPI or GitHub, or if the owner wants byte-identical images: `WSL: docker save ipos-alerts/ipos-watch:2026-12-09 ipos-alerts/tickview:8056c2f | gzip > ipos-alerts-images.tar.gz`, copy with `scp`, `SRV: gunzip -c ipos-alerts-images.tar.gz | docker load`. Compressed size is not measured (uncompressed images: 667 MB and 886 MB, 134 MB shared base).
- Image tags: today `ipos-alerts/ipos-watch:2026-12-09` (hand-edited date) and `ipos-alerts/tickview:8056c2f` (`compose.yaml:6,23`). RUN-11 B9 changes the ipos-watch tag to date and time. Keep the last three images on the server for rollback; do not `docker image prune -a`.

### 5.3 Data

All data commands on WSL run from the compose project directory, with a staging folder on ext4 (never under `/mnt/c`):

```
WSL: export STAGE=$HOME/ipos-migration-$(date -u +%F); mkdir -p "$STAGE"; chmod 700 "$STAGE"
```
Rule from the ki-basis runbook: never use `docker exec -t` (or `docker run -t`) when piping dumps or tar streams; the pseudo-TTY converts line endings and corrupts binary output (`DUAL_INSTANCE_RUNBOOK.md:23` rule 5, quoted in R2 F01 `R2_environment_review.md:21`). Every command below uses `-i` only.

**(a) Postgres: `pg_dump -Fc` and `pg_restore`.**

```
WSL: docker exec -i ki-basis-shared-postgres pg_dump -U postgres -Fc priv_ipos_alerts > "$STAGE/priv_ipos_alerts.dump"
WSL: for t in bars digests events line_state lines rule_state runs; do printf '%s ' "$t"; docker exec -i ki-basis-shared-postgres psql -U postgres -d priv_ipos_alerts -Atc "select count(*) from $t"; done > "$STAGE/counts-wsl.txt"
WSL: (cd "$STAGE" && sha256sum priv_ipos_alerts.dump counts-wsl.txt > MANIFEST.sha256)
```
Restore on the server (database and role created first, section 6.4):
```
SRV: docker exec -i "$PGC" pg_restore -U "$PGSU" -d priv_ipos_alerts --no-owner --role=priv_ipos_alerts_app --exit-on-error < priv_ipos_alerts.dump
```
`--no-owner --role=...` makes the app role own the restored objects. The dump does not carry role passwords. The role is created on the server with a new password (5.3 (c)). R2 also asks for `pg_dumpall --globals-only` as insurance (`R2_environment_review.md:21`); it contains password hashes of all roles in the shared cluster, so keep it on the backup medium only, never in Git, and do not transfer it for this move.

**(b) TickView: online backup, with a stopped-volume tar as a second copy.**

The live file is a WAL-mode SQLite database (R2 F01 evidence: `journal_mode` returns `wal`). A plain file copy of a live WAL database is not safe. The `sqlite3` CLI is not installed in the image (`docker exec ... which sqlite3` exits 1); Python's `sqlite3` module (SQLite 3.46.1) exposes the same online backup API.

Method A, online backup (TickView may keep running; ask the owner not to draw during the window):
```
WSL: docker exec -i ipos-alerts-tickview-1 python - <<'PY'
import sqlite3
src = sqlite3.connect("/data/tickview.db")
dst = sqlite3.connect("/tmp/tickview-backup.db")
src.backup(dst)
print("integrity:", dst.execute("pragma integrity_check").fetchone()[0])
print("user_version:", dst.execute("pragma user_version").fetchone()[0])
for (t,) in dst.execute("select name from sqlite_master where type='table' order by 1"):
    print(t, dst.execute(f'select count(*) from "{t}"').fetchone()[0])
dst.close(); src.close()
PY
WSL: docker cp ipos-alerts-tickview-1:/tmp/tickview-backup.db "$STAGE/tickview-backup.db"
```
Expect `integrity: ok` and `user_version: 4` (the number `ipos-watch` checks, `R1_code_review.md:114-116`, `lines.py:31`). Keep the table counts for comparison. The image has no `sqlite3` binary, so on a host that has it, the equivalent is `sqlite3 tickview.db ".backup 'out.db'"`.

Method B, tar of the stopped volume (done in the freeze, section 6.2, after `tickview` is stopped):
```
WSL: docker run --rm -v ipos-alerts_tickview-data:/data:ro --entrypoint tar ipos-alerts/tickview:8056c2f -C /data -czf - . > "$STAGE/tickview-data.tgz"
WSL: tar -tzvf "$STAGE/tickview-data.tgz"     # lists tickview.db and any -wal / -shm files, owner 10001
```
The archive includes the `-wal` and `-shm` files; restore all three together or none.

On the server, restore Method A (preferred) into the new volume as uid 10001:
```
SRV: cd /opt/ipos/Investment/deploy/chart-alerts && docker compose up --no-start       # creates the volumes ipos-alerts_tickview-data, ipos-alerts_ipos-alerts-data
SRV: docker run --rm --user 10001:10001 -v ipos-alerts_tickview-data:/data -v /opt/ipos/stage:/in:ro --entrypoint sh ipos-alerts/tickview:8056c2f -c 'rm -f /data/tickview.db-wal /data/tickview.db-shm; cp /in/tickview-backup.db /data/tickview.db; ls -l /data'
```
Method B restore: `... --entrypoint sh ... -c 'tar -xzf /in/tickview-data.tgz -C /data'`.
Verify the restored file: run the same Python block against `/data/tickview.db` in a throwaway container (`docker run --rm -i --user 10001:10001 -v ipos-alerts_tickview-data:/data --entrypoint python ipos-alerts/tickview:8056c2f -`), compare `user_version` and table counts. A read-only mount lets `ipos-watch` read the WAL file only if `-shm` is writable by it or no WAL exists; `operations.md:222` lists this as VERIFY and it is working live today (the live container reads the volume with `:ro`).

**(c) The env file: secure channel, never Git.**

State today: the env file lives on the owner's disk at `~/.config/ipos-alerts/ipos-alerts.env`, mode 600, outside the repo; it holds `DB_PASSWORD` and the three Telegram keys, which are still empty (dry-run) (`operations.md:193-194`, R2 F11, `R2_environment_review.md:31`; Telegram unset: R2 bottom line 4).

Recommended: **do not transfer the database password at all.** Generate a new one on the server. Then the only secrets that need a channel are the Telegram token and chat id, and they do not exist yet. Steps for the owner and the architect:

```
SRV (as ipos): umask 077
SRV: install -d -m 700 ~/.config/ipos-alerts
SRV: PW=$(openssl rand -hex 24)
SRV: cat > ~/.config/ipos-alerts/ipos-alerts.env <<EOF
DB_HOST=postgres
DB_PORT=5432
DB_DATABASE=priv_ipos_alerts
DB_USERNAME=priv_ipos_alerts_app
DB_PASSWORD=$PW
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=
TELEGRAM_THREAD_ID=
EOF
SRV: docker exec -i "$PGC" psql -U "$PGSU" -v ON_ERROR_STOP=1 <<SQL
CREATE ROLE priv_ipos_alerts_app LOGIN PASSWORD '$PW' CONNECTION LIMIT 10;
CREATE DATABASE priv_ipos_alerts OWNER priv_ipos_alerts_app;
REVOKE CONNECT ON DATABASE priv_ipos_alerts FROM PUBLIC;
GRANT CONNECT ON DATABASE priv_ipos_alerts TO priv_ipos_alerts_app;
SQL
SRV: unset PW
SRV: stat -c '%a %U' ~/.config ~/.config/ipos-alerts ~/.config/ipos-alerts/ipos-alerts.env     # 755 or 700 ipos; 700; 600
SRV: git -C /opt/ipos/Investment status --short | grep -c env     # 0: the file is not in the work tree
```
This is the SQL of `setup-priv-ipos-alerts.sh:50-55` with the role password written to the env file on the server instead of the Windows-side shared `.env`. Do not run the script itself on the server: it hard-codes `/mnt/c/GitDev/ki-basis-shared/.env` and `ki-basis-shared-postgres` (`setup-priv-ipos-alerts.sh:34-35`; R2 F19, `R2_environment_review.md:39`). The heredoc passes the password through stdin, so it does not appear in `ps` or shell history; `$PW` exists only in that shell.

Compose reads the file at `${HOME}/.config/ipos-alerts/ipos-alerts.env` (`compose.yaml:25`). Run `docker compose` as user `ipos`, never through `sudo` (`$HOME` would change). R2 suggests `/etc/ipos-alerts/` root-owned (R2 F11); that needs a compose edit and is an architect preference [Q6].

Telegram token and chat id, when the owner has created the bot (decision D12, `ASSUMPTIONS.md:30`): the owner enters them directly on the server.
```
SRV: read -r -s -p 'Telegram bot token: ' TOK; echo
SRV: sed -i "s|^TELEGRAM_BOT_TOKEN=.*|TELEGRAM_BOT_TOKEN=$TOK|" ~/.config/ipos-alerts/ipos-alerts.env; unset TOK
```
The chat id comes from `https://api.telegram.org/bot<token>/getUpdates` after the owner sends the bot one message (`fill-ipos-env.sh` shows the method; the script itself is WSL-specific). Never send the token by chat, e-mail or Git. If a file must travel: `scp -p` over the SSH session to `~/.config/ipos-alerts/`, then `chmod 600`, then delete the local copy. Use the IPOS bot only; the community bot token belongs to another stack and causes a 409 conflict if reused (`C3_shared_infrastructure.md:88-89,199`).

For Option 2, the container's own admin password goes into `~/.config/ipos-alerts/postgres.env` the same way (`POSTGRES_USER=ipos_admin`, `POSTGRES_PASSWORD=<openssl rand -hex 24>`), mode 600.

**(d) Moving the files.** From WSL to the server, over SSH only:
```
SRV: install -d -m 700 /opt/ipos/stage
WSL: scp -p "$STAGE"/{priv_ipos_alerts.dump,tickview-backup.db,tickview-data.tgz,counts-wsl.txt,MANIFEST.sha256} ipos@<server>:/opt/ipos/stage/
SRV: cd /opt/ipos/stage && sha256sum -c MANIFEST.sha256
```
Add `tickview-backup.db` and `tickview-data.tgz` to the manifest before copying (`sha256sum` them in `$STAGE`). The files contain the owner's drawn lines and market data, no passwords. Keep the staging folder on the server until the 30-day rollback period ends (section 6.7), mode 700.

## 6. Migration runbook

Prerequisites (all must hold; gates in section 8): the code is committed and pushed (5.1); RUN-11 is done; P1 to P11 are ticked; Decision A is made; the `ipos-alerts` env file exists on the server (5.3 (c)).

Set the Option variables once per shell:
```
SRV: export PGC=ipos-alerts-postgres-1  PGSU=ipos_admin           # Option 2
SRV: # export PGC=ki-basis-shared-postgres  PGSU=postgres          # Option 1
SRV: cd /opt/ipos/Investment/deploy/chart-alerts
```

### 6.1 Rehearsal (day before; the WSL stack keeps running)

Purpose: prove that images build, the dump restores, and the counts match, without touching production traffic. Time: about 1 hour.

1. Build: `SRV: docker compose build` (5.2). Expect success and both images listed by `docker image ls 'ipos-alerts/*'`.
2. Start Postgres only: Option 2: `SRV: docker compose up -d postgres`; wait for `healthy` (`docker compose ps`). Option 1: shared stack already running and healthy.
3. Create role and DB (5.3 (c) SQL).
4. On WSL take a fresh dump (5.3 (a)); copy it; restore as in 5.3 (a).
5. Compare counts:
   ```
   SRV: for t in bars digests events line_state lines rule_state runs; do printf '%s ' "$t"; docker exec -i "$PGC" psql -U "$PGSU" -d priv_ipos_alerts -Atc "select count(*) from $t"; done > counts-server.txt
   SRV: diff counts-wsl.txt counts-server.txt && echo COUNTS_EQUAL
   ```
   Required: `COUNTS_EQUAL`. This is test T-OPS-09 (`operations.md:170`). Stop here if not equal.
6. Initialise: `SRV: docker compose run --rm --no-deps ipos-watch python -m ipos.alerts.cli init-db` (idempotent; `cli.py:54-56`). With RUN-17b the same step applies the numbered migrations.
7. `ipos-watch` must **not** start yet (`docker compose ps` shows it not running). Drop the rehearsal database afterwards or keep it for the real restore with `DROP DATABASE`, `CREATE DATABASE` repeated at 6.4.

### 6.2 Freeze and final backup (WSL)

Choose a Sunday, away from the 18:00 Europe/Berlin heartbeat and not within five minutes after any `:25` slot. Sessions are closed, so hourly runs are gated (`operations.md:162`, T-OPS-01); only the daily heartbeat is emitted. Ask the owner to stop drawing lines.

```
WSL: cd /mnt/c/GitDev/Investment/deploy/chart-alerts
WSL: docker compose ps                                   # record state
WSL: docker compose logs --tail 5 ipos-watch             # last RUN_END is not RUNNING
WSL: docker exec -i ki-basis-shared-postgres psql -U postgres -d priv_ipos_alerts -Atc "select status, count(*) from runs where status='RUNNING' group by 1"    # expect no row
WSL: docker compose stop ipos-watch                      # first, so no run is writing; a SIGKILL after the 10 s grace leaves a RUNNING row that start-up closes (R2 F16, R2_environment_review.md:36)
WSL: git rev-parse HEAD; docker image inspect ipos-alerts/ipos-watch:2026-12-09 ipos-alerts/tickview:8056c2f --format '{{.RepoTags}} {{.Id}}' > "$STAGE/baseline.txt"
WSL: # take 5.3 (a): dump, counts, manifest
WSL: # take 5.3 (b) Method A: tickview-backup.db
WSL: docker compose stop tickview
WSL: # take 5.3 (b) Method B: tickview-data.tgz
WSL: # copy and verify (5.3 (d))
```
After `docker compose stop ipos-watch`, no process writes to `priv_ipos_alerts`. Never use `docker compose down -v` or `docker volume rm`: the WSL volumes are the rollback (R2 step 9, `R2_environment_review.md:67`; `INFRASTRUCTURE.md` lifecycle rule "never `down -v`", `C3_shared_infrastructure.md:49`).

**The WSL stack stays stopped from here on. It must not start again unless the rollback (6.7) is declared.** Both stacks would otherwise hold two copies of the same hourly slots and send two digests. The advisory lock does not help: it lives inside one Postgres, and these are two Postgres instances (`R2_environment_review.md:67`). The schema also has no uniqueness on `runs (job, scheduled_for)`, so two stacks can each execute the same slot against a shared database (R1 F16, `R1_code_review.md:176-179`). RUN-17b adds the constraint (`RUN-17b.prompt.md`, F16); until it lands, the procedure (stop WSL first, never point two stacks at one database) is the only protection.

### 6.3 Transfer

5.3 (d): `scp`, then `sha256sum -c` on the server. Stop if any checksum fails.

### 6.4 Restore (server)

```
SRV: docker compose up -d postgres                      # Option 2; Option 1: already running
SRV: docker exec -i "$PGC" psql -U "$PGSU" -d postgres -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS priv_ipos_alerts" -c "CREATE DATABASE priv_ipos_alerts OWNER priv_ipos_alerts_app" -c "REVOKE CONNECT ON DATABASE priv_ipos_alerts FROM PUBLIC" -c "GRANT CONNECT ON DATABASE priv_ipos_alerts TO priv_ipos_alerts_app"
SRV: docker exec -i "$PGC" pg_restore -U "$PGSU" -d priv_ipos_alerts --no-owner --role=priv_ipos_alerts_app --exit-on-error < /opt/ipos/stage/priv_ipos_alerts.dump
SRV: # counts as in 6.1 step 5; require COUNTS_EQUAL
SRV: # TickView volume restore as in 5.3 (b)
SRV: docker compose run --rm --no-deps ipos-watch python -m ipos.alerts.cli init-db
```
(The role and its password already exist from the rehearsal; if not, run the SQL of 5.3 (c) first.)

### 6.5 Start

```
SRV: docker compose up -d
SRV: docker compose ps
```
Expect `tickview` `healthy`. `ipos-watch` is `healthy` after RUN-11 B6; before RUN-11 it shows only `Up` (no healthcheck today, `R1_code_review.md:37-38`).

### 6.6 Verify

Do all of the following before closing the window. Telegram stays unset (dry-run) here.

1. **Health check.**
   ```
   SRV: docker compose ps --format '{{.Name}} {{.Status}}'
   SRV: docker exec ipos-alerts-ipos-watch-1 python -m ipos.alerts.cli healthz; echo exit=$?     # after RUN-11 B6; expect exit=0
   SRV: docker compose logs --tail 30 ipos-watch
   ```
   The log shows `SCHEDULE ... sending=dry-run` and no `DB_DOWN`, `ENV_KEY_MISSING` or `SCHEMA` errors. The start-up gap check may write one F-OPS-02 SYSTEM event for the missed slots during the window; that is expected and proves the gap detector.
2. **One manual hourly-equivalent run** (works on a Sunday; the scheduler gate does not apply): `SRV: docker compose run --rm ipos-watch python -m ipos.alerts.cli run-once`. It does the Yahoo download, reads TickView lines, evaluates lines and prints per-step results and `bars stored: ...` (`cli.py:77-94`). Expect no `FAILED` step. This proves Yahoo egress from the server IP.
3. **A dry-run digest.** `SRV: docker compose run --rm ipos-watch python -m ipos.alerts.cli digest-once`. Expect `digest-once: status=... DRY_RUN file /app-data/alert-digests/<time>.md`. Read it: `docker compose run --rm --no-deps ipos-watch python -m ipos.alerts.cli outbox-tail -n 3`. Nothing is sent without a token.
4. **TickView lines through the tunnel.** Owner: `ssh -N -L 8095:127.0.0.1:8095 ipos@<server>`, browser to `http://127.0.0.1:8095`, check that the previously drawn lines on the known symbols are visible. Then on the server confirm that `ipos-watch` reads them: `docker compose run --rm --no-deps ipos-watch python -m ipos.alerts.cli check-lines`. Compare the number of active lines with the WSL baseline (`select count(*) from lines`).
5. **First scheduled run.** On the next session day at the `:25` slot (XETR opens 09:00 Europe/Berlin, so first slot 09:25 on a weekday): `SRV: docker compose logs --since 30m ipos-watch | grep -E 'RUN_START|RUN_END'` and `select status, started_at from runs order by started_at desc limit 3`. Required: a terminal state `OK` or `DEGRADED` (RL-15). The 18:00 Berlin heartbeat appears in the next dry-run digest.

The window is closed after items 1 to 4 pass. Item 5 closes the migration.

### 6.7 Cut over and rollback

**Cut over** is not a separate action: stopping the WSL stack in 6.2 and starting the server stack in 6.5 is the cutover. The rule is "WSL stopped before the server starts, in that order, always". Cite R1 F16 (`R1_code_review.md:176-179`): the schema has no uniqueness on scheduled runs, so concurrent stacks double-run the same slot.

Verify no second stack runs:
```
WSL: docker ps --filter name=ipos-alerts --format '{{.Names}} {{.Status}}'     # expect no rows
```

**Rollback: when.**

- Before the first scheduled server run completed (verify item 5): any failure in 6.4 to 6.6. Action: start WSL (below). Data on WSL are unchanged since the freeze.
- After server runs exist, within 7 days (R2 checklist step 13, `R2_environment_review.md:71`): the server cannot reach Yahoo, runs are persistently `FAILED` or `DEGRADED`, or the host is unstable.
- Not a rollback case: Telegram problems (stays dry-run), cosmetic log noise, TickView tunnel trouble (fix SSH).

**Rollback: how.**

1. Server: `docker compose stop` (do not `down -v`).
2. If **no** scheduled run completed on the server: `WSL: docker compose start` and check `docker compose ps`. Done. The restart gap check writes the F-OPS-02 event for the outage.
3. If server runs exist and the owner wants those events and lines: dump the server database and TickView (5.3 methods), copy to WSL, rename the old WSL database (`ALTER DATABASE priv_ipos_alerts RENAME TO priv_ipos_alerts_pre_rollback;` needs no connections), create a new one as in 6.4 reversed, restore, start. Otherwise accept the loss: bars are re-fetchable, line state is recomputed from TickView, and the old events remain in the WSL database. The owner decides.
4. Keep the WSL volumes, WSL images and the staging backups for 30 days after cutover before pruning (R2 step 13).

## 7. Operations on the server

### 7.1 Backups

State today: no backup exists (R2 F01 P0 and R1 F01 P0). RUN-11 B1 builds the service; this section states what the server must add around it. Requirements: R-OPS-14, defaults DF10 (`ASSUMPTIONS.md:59`): daily `pg_dump`, keep 14; weekly TickView copy, keep 4.

| Item | Value | Source |
|---|---|---|
| Postgres | `pg_dump -Fc priv_ipos_alerts` daily 23:00 Europe/Berlin into the volume `ipos-alerts-backups`, keep 14; `-t` never used | `RUN-11.prompt.md` B1 |
| TickView | weekly, keep 4. **Must use the SQLite online backup API, not a file copy of a live WAL database** (R2 F01 and R1 F01 say so, `R2_environment_review.md:21`, `R1_code_review.md:57-62`). RUN-11 B1 as written says "a tar of the `tickview-data` volume, read-only mount". That is the unsafe pattern for a live database. Review the delivered backup script against Method A in 5.3 (b); `operations.md:223` still lists "file-level archive gives a consistent database" as VERIFY. | `RUN-11.prompt.md` B1 |
| Manifest | a sha256 manifest next to each dump | R2 F01 |
| Failure signal | a non-zero exit writes a SYSTEM event through `python -m ipos.alerts.cli backup-failed` (RUN-11 B1) and the host timer in 7.2 alarms on a stale backup | `RUN-11.prompt.md` B1 |
| Off-host copy | see below | required, not delivered by any queued run |
| Restore drill | quarterly, and once before go-live | below |

**Off-host copy (second failure domain).** The backup volume sits on the same disk as the database, so it protects against a bad delete or a corrupt table but not against disk or machine loss. A host systemd timer copies it elsewhere. Because the volume is in `/var/lib/docker`, which only root reads, use a container to read it:

```
SRV (as ipos): docker run --rm -v ipos-alerts_ipos-alerts-backups:/b:ro --entrypoint tar ipos-alerts/ipos-watch:<tag> -C /b -cf - . | ssh <backup-host> 'tar -C /srv/backups/ipos-alerts -xf -'
```
[ASSUMPTION] The volume is named `ipos-alerts_ipos-alerts-backups` (RUN-11 B1 names `ipos-alerts-backups`; check with `docker volume ls`). A bind mount `/var/backups/ipos-alerts` for the backup service would make this a plain `rsync -a` and is simpler; ask for it as a follow-up to RUN-11 [Q9]. Target: [Q9]: a second disk, a NAS, or another host. Not the Forgejo disk if Forgejo is on the same machine: that is the same failure domain. MasterOfArts plans the same pattern: "no new cloud service" for backups and an independent status check (`MasterOfArts/Business/Legal/datenschutz-betrieb-gesamt/_raw/lieferung-datenschutz-betrieb-run-2026-11-29/automatisierung.md:6,9`, status "Konzept, nicht installiert" at `:2`). Use one off-host mechanism for Forgejo and for this project. Retention off-host: [ASSUMPTION] the same 14 daily and 4 weekly, plus 30 days of the migration staging backups.

Timer sketch (`/etc/systemd/system/ipos-alerts-offhost.service` and `.timer`, run as `ipos`):
```
[Timer]
OnCalendar=*-*-* 23:40:00 Europe/Berlin
Persistent=true
```

**Restore drill.** Section 5.3 (a) and 6.1 steps 3 to 5 are the drill: restore the newest dump into a scratch database `priv_ipos_alerts_restoretest` (create it as the app role if allowed, otherwise as `$PGSU`), compare row counts of the seven tables, drop it. Record date and result in `operations.md` section 7 (T-OPS-09). Do the TickView half by running the Python block of 5.3 (b) against the restored file in a throwaway container. Run once before the Telegram digest is switched on, then quarterly.

### 7.2 Monitoring (independent of the pipeline)

The pipeline's own alarm is the 18:00 heartbeat, which travels through the same digest path, so a dead pipeline sends nothing and the owner must notice an absence (R2 F04, `R2_environment_review.md:24`; R1 F03, `R1_code_review.md:36`). The server needs three layers:

1. **Container health.** After RUN-11 B6, `ipos-watch` has a HEALTHCHECK based on `cli healthz` (loop ticked in the last 5 minutes, last hourly run younger than 2 hours in session, Postgres reachable, newest complete 1h bar not stale). `docker compose ps` shows `(healthy)`. Restart policy alone does not restart an unhealthy container; layer 2 does the watching.
2. **Host timer every 10 minutes** (`ipos-alerts-health.timer`, as `ipos`): run `docker exec ipos-alerts-ipos-watch-1 python -m ipos.alerts.cli healthz`, check `docker inspect --format '{{.State.Health.Status}}'` for both services, check `df --output=pcent /var/lib/docker` below 80, check the newest file in the backup volume is under 26 hours old. All green: `curl -fsS -m 10 --retry 2 <ping-url>`. Any red: send a Telegram message (IPOS bot) and skip the ping. The ping URL is a secret; keep it in a mode-600 file.
3. **Dead-man's switch outside the server.** An external monitor that alarms when the ping stops for more than 30 minutes (and a second alarm if the 18:00 heartbeat is missing for the day). It covers a dead host, a dead network and a dead timer, which layers 1 and 2 cannot. Candidates: a self-hosted Healthchecks or ntfy on another machine, a hosted Healthchecks service (`https://healthchecks.io/docs/`, an outside service: contradicts the "sovereign" wording of AGENTS.md and MasterOfArts' "no new cloud service", so owner approval needed), or the owner's laptop status check that MasterOfArts already plans: "independent laptop status detects missing server heartbeat" (`automatisierung.md:6`, concept only). [Q10]. Acceptance from R2 (`R2_environment_review.md:77`): stopping `ipos-watch` produces an alert within 2 hours.

After the move, run the failure drills that R2 F14 lists and record the results (Postgres restart, Yahoo blocked for two slots, a full scratch disk), plus a reboot test (P12) (`R2_environment_review.md:34,69`).

### 7.3 Log rotation

Set at host level in P6 (`json-file`, 10 MB x 3). RUN-11 B7 sets the same per service. Check: `docker inspect ipos-alerts-ipos-watch-1 --format '{{json .HostConfig.LogConfig}}'` shows `max-size`. Host journald: leave the Ubuntu default and set `SystemMaxUse=500M` in `/etc/systemd/journald.conf.d/50-size.conf` if the architect has no standard. Application files: `/app-data/alert-digests/` keeps the newest 48 files (RL-12) and the outbox keeps 5,000 lines after RUN-17a F20; no further rotation needed. `bars`, `events`, `runs` have no retention rule (R2 F21); revisit when the database passes about 500 MB.

### 7.4 Updates

| What | How | Cadence |
|---|---|---|
| Ubuntu security | unattended-upgrades (P3), reboot 04:30 | automatic |
| Docker engine | by hand, with `docker-ce` blacklisted from unattended-upgrades: `apt-get install --only-upgrade docker-ce docker-ce-cli containerd.io` after a fresh backup; with `live-restore` containers keep running | monthly |
| Base image `python:3.12-slim` | edit the digest in both Dockerfiles (`ipos-watch/Dockerfile:4`, `tickview/Dockerfile:4`), `docker compose build --pull`, restart. No process refreshes the digest or scans images today (R2 F10, `R2_environment_review.md:30`); a monthly rebuild with Trivy or `docker scout cves` is recommended. | monthly |
| `ipos-watch` code | `git pull` on the server, `docker compose build ipos-watch`, `docker compose up -d ipos-watch`. Keep the previous image tag for rollback (R2 F13). A schema change is forward-only; take a dump first. | per release |
| TickView pin | A TickView change must update three things together: `ARG TICKVIEW_COMMIT` in `tickview/Dockerfile:6`, the image tag in `compose.yaml:6`, and the schema contract (`PRAGMA user_version`, now 4) in the spec and the guard in `lines.py`. If `user_version` differs, the whole LINES step fails closed (R1 F08, `R1_code_review.md:114-123`). Never bump the pin without a copy of the drawing file to test on. | on demand |
| Postgres (Option 2) | minor: `docker compose pull postgres && docker compose up -d postgres` after a dump; major (16 to 17): dump and restore into a new volume | quarterly check |
| Backups of the repo | Forgejo dump (MasterOfArts M09: `dump`, `doctor`, `automatisierung.md:9`); not specific to this project | architect |

## 8. Open items that block or risk the move

Sources: R1 table (`R1_code_review.md:34-53`), R2 table (`R2_environment_review.md:21-42`), `QUEUE.md:5-26`. "Closes" names the run that fixes it. Runs not yet done at the time of writing (2026-12-10): RUN-17a is running, RUN-17b and RUN-11 are queued (`QUEUE.md:10-11`).

| # | Item | Finding | Blocks the move | Closed by | State |
|---|---|---|---|---|---|
| 1 | Pipeline code, deploy files, universe file, tests are not in Git | R1 F02 P0, R2 F03 | Yes (the server builds from the repo) | **Owner**: commit on `main`, push to Forgejo (5.1) | open |
| 2 | No backup of TickView drawings or of `priv_ipos_alerts` | R1 F01 P0, R2 F01 P0 | Yes | **RUN-11 B1** (the TickView part must use the online-backup API, see 7.1) | queued |
| 3 | Compose binds a Windows path `/mnt/c/...` | R1 F05, R2 F02 | Yes | **RUN-11 B2**: `${IPOS_REPO:-/mnt/c/...}` default; the server sets `IPOS_REPO` (5.2) | queued |
| 4 | `env_file ... required: false`: a missing env file makes a restart loop instead of a deploy error | R1 F05, R2 F11d | No, but a deploy error is better | not in RUN-11; set `required: true` in a follow-up | open |
| 5 | No healthcheck, no resource limits, no log rotation | R1 F04/F05, R2 F04/F08/F09 | No (go-live trust) | **RUN-11 B6, B7**; timeouts and run deadline: **RUN-17a F04** | queued / running |
| 6 | Missed slots and DB outages write no event | R1 F03 | No | **RUN-17a F03** | running |
| 7 | Alert latency (slot minute 05) | R1 F12 | No | **RUN-17a F12**, done in code (`ops.py:39`, RL-23) | code done, spec aligned in batch |
| 8 | Telegram path never ran live; no bot | R1 F07, `QUEUE.md:22` | No (dry-run works) | **Owner** creates the bot and keys; **RUN-17a F07** adds the start-up `getMe` probe; first live digest is an owner check after the move | open |
| 9 | Schema has no version, hand-run `init-db` | R1 F06 | No (runbook step 6.1.6) | **RUN-17b F06** | queued |
| 10 | `runs` has no uniqueness on `(job, scheduled_for)` | R1 F16 | No (procedure in 6.2) | **RUN-17b F16** | queued |
| 11 | Stop takes SIGKILL after 10 s | R2 F16 | No | **RUN-11 B8** | queued |
| 12 | Image tag is a hand-edited date | R2 F13 | No | **RUN-11 B9** | queued |
| 13 | External dead-man's switch | R2 F04, R1 F03 | Before sending is switched on | not in any queued run; **architect and owner** (section 7.2, [Q10]) | open |
| 14 | Off-host backup copy | R2 F01 (c) | Before go-live | not in any queued run; **architect** (7.1, [Q9]) | open |
| 15 | Kubuntu desktop defaults (sleep, reboots, Docker via snap) | R2 F05 | Yes | **architect**: section 3 P2 to P6 | open |
| 16 | Shared Postgres has no backup, no pin, no limit; OpenProject `0.0.0.0:8083` | R2 F06, F07 | Only for Option 1 | **architect**, if Option 1 | open |
| 17 | Supply chain: no pip hashes, no `--checksum` for the TickView tarball, pytest in the runtime image, no scan | R2 F10, R1 F13 | No | not queued (`RUN-17b` F13 handles the sender import); accept risk or schedule | open |
| 18 | Containers not hardened beyond non-root (writable rootfs, all caps) | R2 F12 | No | not queued | open |
| 19 | Operator scripts hard-code WSL paths | R2 F19 | No (not used on the server in this plan) | not queued | open |
| 20 | Failure drills never run (Postgres restart, Yahoo blocked, disk full, reboot) | R2 F14 | Before go-live trust | on the server after the move (7.2) | open |
| 21 | Spec drift: `operations.md` says "nothing else in the compose project changes" on the move | R2 F02, F18 (`R2_environment_review.md:38`) | No | update `operations.md` sections 8 to 10 after RUN-11 and the Decision A edit | open |
| 22 | "Sovereign and local" versus a separate server; dedicated DB container on the server | R2 F22, `operations.md:232`, [Q7] | Decision A | **Owner** | open |
| 23 | Email poller and Windows weekly pipeline | `QUEUE.md:20-21` (poller repair is an owner action) | No | out of scope, section 9 | owner |

Owner actions that unlock value (`QUEUE.md:20-26`): repair the poller (4 PowerShell lines), create the Telegram bot, set the FRED key, draw real lines, decide NBIS/KPTI/NVO, say "commit". Of these, "commit", "create the Telegram bot" and "draw real lines" touch this migration.

**Order I recommend:** commit and push; RUN-17a; RUN-17b; RUN-11; then host preparation (section 3) and the rehearsal (6.1) in parallel with the owner's Telegram bot; then the window (6.2 to 6.6). Moving before RUN-17b means moving twice: RUN-17b changes the schema and the migration mechanism.

## 9. Later (out of scope here)

**Windows weekly pipeline (`scripts/run_pipeline_automated.ps1`, Task Scheduler).** It runs the weekly IPOS report with the Windows `.venv` and the scheduler on the owner's PC; its output feeds the dashboard. Moving it needs a Docker image of the weekly pipeline (the dependency set differs: `ipos-watch` pins yfinance 1.8.0 and ta-lib 0.8.4 while `pyproject.toml` pins 1.7.0 and 0.7.1, `R1_code_review.md:154-160`, F13), a Linux scheduler (systemd timer or a compose job), a place for `data/` and the report outputs, and a decision on whether the owner's reading path (Windows files) changes. It is not in the current queue (`QUEUE.md:3`: "Moving the other IPOS jobs into Docker comes later").

**Email poller (`scripts/fetch_research_emails.py`, 30-minute Windows task).** It reads the WEB.DE mailbox over IMAP with credentials in the repo `.env` (`WEBDE_USERNAME`, `WEBDE_PASSWORD`), and it is currently broken (RL-22 in `RULINGS.md`: the venv was rebuilt from the desktop app; the owner's four PowerShell lines repair it). Moving it needs the same image-plus-timer pattern, a secret channel for the mailbox password (section 5.3 (c) applies), a decision where the fetched mails and their state are stored, and outbound IMAP (port 993) in the firewall allow-list. Repair on Windows first; do not move a broken job.

**Paused waves W3 to W5.** RUN-15-W3 (market rules in the weekly pipeline), W4 (market-rule ingest and digest section), W5 (dashboard feed) are PAUSED since 2026-12-10 (`QUEUE.md:15-17`): W3 builds on the Windows weekly job and waits until that job moves to Docker; W5 renders in the Windows weekly report and needs a redesign for the server. They resume after the weekly pipeline move.

Also on the WSL host and out of scope: the shared stack (Hermes, Valkey, OpenProject, Firefly, Paperless), Karakeep, Activepieces. Under Option 1 only the Postgres part of the shared stack becomes a prerequisite.

## 10. Questions for the server architect

1. Which Kubuntu release and CPU architecture does the server have? Does Docker's apt repository support that release? (P1, P5). The images assume x86_64.
2. Is the server on a UPS, and is "power on after AC loss" enabled in the firmware? Should the desktop session (SDDM/KDE) stay, or can the server boot to `multi-user.target`? What else runs on it (Forgejo, others) and how much RAM and CPU are left for the containers (idle 499 MiB TickView and 190 MiB ipos-watch per R2 F08, `R2_environment_review.md:28`, plus Postgres; limits are set by RUN-11 B7)?
3. Where does `/var/lib/docker` live? Is it a separate filesystem or LV with at least 20 GB free and a disk alarm at 80 %?
4. How does the owner reach the server: LAN only, VPN, or the internet? Which source addresses may use SSH (P9)? Is key-only SSH with port forwarding to `127.0.0.1:8095` acceptable?
5. Who administers Docker? Is membership of the `docker` group for the user `ipos` acceptable (root-equivalent), or should the stack run under rootless Docker or a service user with limited sudo? Should the owner's login be restricted to the tunnel (`PermitOpen 127.0.0.1:8095`)?
6. Do you accept: a blacklist of `docker-ce` in unattended-upgrades (manual monthly Docker updates), `live-restore: true`, a 04:30 automatic reboot window, and the env file under `~ipos/.config/ipos-alerts/` rather than `/etc/ipos-alerts/` (compose edit needed for the latter)?
7. Decision A: Option 1 or Option 2 (section 4)? If Option 2: may the owner amend AGENTS.md to say that a dedicated database container in the `ipos-alerts` project is allowed on the server, and that the server belongs to the sovereign environment?
8. Does the architect plan to run a shared Postgres on this server for other tenants (OpenProject, Firefly, Paperless, Activepieces' `ipos_activepieces`)? If yes, when? (Decides Option 1 versus a later consolidation.)
9. Where does the off-host backup copy go (second disk, NAS, another host)? Is it different from the Forgejo failure domain? Which retention applies, and which tool (`rsync`, `restic`, Forgejo's own dump)? May RUN-11's backup service write to a host bind mount instead of a named volume?
10. Which independent monitor receives the host health ping and alerts on silence (self-hosted Healthchecks/ntfy on another machine, a hosted service, or the owner's laptop status check)? Which channel delivers the alarm to the owner's phone, and who answers it?
11. Which Forgejo URL, organisation and deploy-key policy hold this repository? Is a Forgejo container registry wanted for the images (R2 F10 suggests building once and pulling by digest), or is "build on the server" accepted?
12. May the server reach the egress hosts in 2.4 (including all `*.yahoo.com` names yfinance uses) and, at build time, PyPI, GitHub and Docker Hub? Is there an outbound proxy or DNS filter?
13. Who is the Postgres administrator on the server, and who holds the superuser (or `ipos_admin`) password? Is a cluster-wide `pg_dumpall --globals-only` required in the backup?
14. Which time zone should the host use (the plan names `Europe/Berlin` in every timer, so it works with any), and is chrony or `systemd-timesyncd` the standard?
15. Cut-over window: confirm a Sunday window of about two hours, with the architect reachable. Confirm that the WSL stack is stopped by the owner, not by the architect, and who has the final say on rollback (6.7).

## Failure guard

[P0] No step in this plan may run two ipos-alerts stacks at once, send a digest from an unrehearsed restore, or leave the pipeline silent without an alarm outside the server; if any of these cannot be shown by a command in section 6 or 7, stop and keep the WSL stack as the running one.
