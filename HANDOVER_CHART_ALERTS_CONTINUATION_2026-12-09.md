---
type: Handover
id: IPOS-HANDOVER-CHART-ALERTS-2026-12-09
title: "Chart-line and playbook-rule alerts: continuation for Claude Code CLI"
description: "Where the chart-alert work stands after the 2026-12-09 desktop session and the exact next steps for the next session."
tags: [ipos, handover, chart-alerts, continuation]
status: current
as_of: 2026-12-10
---

# Chart-line alerts: continuation

Start prompt for a new Claude Code CLI session in `C:\GitDev\Investment`:
**Open `HANDOVER_CHART_ALERTS_CONTINUATION_2026-12-09.md` and continue from "Next steps". Read every file it lists before acting. Change nothing that the step does not name.**

## 0. Binding constraints [P0]

- **HC-01** [P0] IPOS never buys, sells or sends an order (`AGENTS.md`, No Automated Trading).
- **HC-02** [P0] The owner's decisions in [ASSUMPTIONS.md](05_blueprint/research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md) §1 (D1-D14) override every older file in that research folder:
  - Linear daily charts only; no special chart scales.
  - No TradingView.
  - Hourly checks, one grouped Telegram message per hour.
  - TickView is the drawing tool only.
  - IPOS evaluates lines and playbook rules itself.
  - Build in the shared WSL2 Docker environment, then move to Kubuntu.
- **HC-03** [P0] Retired ideas MUST NOT come back: see ASSUMPTIONS §4.
- **HC-04** [P0] Retrieve context with qmd before reading files:
  - Specs and research: collection `ipos-former-blueprints`.
  - Infrastructure: collection `ki-basis-infra-docs` (created 2026-12-09).
  - Run `qmd update` and `qmd embed -c <collection>` after adding files.
  - Never use `--daemon` or `--full`.
- **HC-05** [P0] Every spec, plan and handover in this work follows two canonical house standards. Read them before writing or reviewing any of these files:
  - Writing profile: `apexai-os-meta/apex-meta/informatics/final/specs/writing-profile.md`. It covers P0-P3 priority tiers, EARS lines with MUST and MUST NOT, bottom line first, tables over prose, and the closing failure guard.
  - File architecture: `apexai-os-meta/apex-meta/informatics/final/specs/file-architecture.md`. It covers flat OKF frontmatter, durable IDs, one canonical file per subject, history out of live files, and one owner per data object.

  The `apex-governed-authoring` skill carries copies of both. The `apexai-os-meta` files win on conflict. Edit with minimal exact-match changes, never full rewrites.
- **HC-06** [P0] Never read, print or commit secret values (Telegram token, Postgres password). The owner enters them.

## 1. State on 2026-12-10 [P0]

| Item | State | File |
|---|---|---|
| Decisions, facts, defaults | Current: D1-D18, DF1-DF14, later to-dos | [ASSUMPTIONS.md](05_blueprint/research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md) |
| Orchestrator rulings | RL-01..RL-23 | [RULINGS.md](orchestration/chart-alerts-runs/RULINGS.md) |
| Run queue and costs | 29 Goose runs, about $36 of $79.99 (Leela Team API credits) | [QUEUE.md](orchestration/chart-alerts-runs/QUEUE.md), [COSTS.md](orchestration/chart-alerts-runs/COSTS.md), `runs-out/` |
| Execution route | Goose v1.62.0 in WSL on the Leela key; the desktop session only orchestrates (desktop `claude -p` is refused, F12) | [README.md](orchestration/chart-alerts-runs/README.md), `Invoke-GooseRun.ps1` |
| Code | `ipos/alerts/`: prices, lines (incl. Fibonacci, any timeframe), all 37 playbook rules, Yahoo registry indicators (W1), events, digest (dry-run + Telegram outbox), ops (hourly at :25, healthz, heartbeat), versioned schema (migration 3+); 685 tests, ruff and mypy clean | `tests/alerts/`, `deploy/chart-alerts/ipos-watch/check.sh` |
| Containers | Compose project `ipos-alerts`: `tickview` (http://localhost:8095), `ipos-watch` (healthy), `ipos-backup` (daily dump, weekly TickView archive; restore proven 20/20 tables, RUN-11b) | `deploy/chart-alerts/compose.yaml` |
| Reviews | Code review R1 and environment review R2; their P0/P1 items fixed by RUN-17a, RUN-17b, RUN-11, RUN-11b, except the owner items below | `findings/R1_code_review.md`, `findings/R2_environment_review.md` |
| Server move | Plan and system description for the architect; not started | [SERVER_MIGRATION_PLAN.md](05_blueprint/specs/chart-alerts/SERVER_MIGRATION_PLAN.md), [SYSTEM_DESCRIPTION.md](05_blueprint/specs/chart-alerts/SYSTEM_DESCRIPTION.md) |
| Paused | Indicator waves W3-W5 (market rules and dashboard feed build on the Windows weekly job; wait until it moves to Docker) | QUEUE.md |
| Windows jobs | Email poller down since 2026-12-09 19:00 (RL-22); the weekly pipeline on Saturday has the same cause | RULINGS.md RL-22 |

## 2. Owner actions and decisions pending [P0]

| # | Action or decision | Why |
|---|---|---|
| 1 | Local Windows jobs (email poller, weekly job): still exit 103 (launcher: no Python found) at 2026-12-10 12:30. In a PowerShell opened from the Start menu, not from Claude: `Test-Path "$env:APPDATA\uv\python\cpython-3.12.13-windows-x86_64-none\pythonw.exe"` (must print True), then `cd C:\GitDev\Investment; Remove-Item -Recurse -Force .venv; uv sync --all-extras`, then `schtasks /run /tn "IPOS Research Email Poller"` | Local only, not needed on the server; the poller looks back 7 days, so nothing is lost (RL-22) |
| 2 | Create the IPOS Telegram bot, then run `setup/fill-ipos-env.sh` and restart `ipos-watch` | No message has ever reached the owner; failures stay unseen |
| 3 | Set `FRED_API_KEY` | 9 of 22 registry indicators are frozen without it |
| 4 | Draw real lines in TickView (English via CS/EN; type `NVDA`, `SAP.DE`, `^GDAXI`; daily chart for sloped lines); delete the six test lines (`runs-out/RUN-06.md`) | Line alerts matter only on the owner's lines |
| 5 | Decide NBIS, KPTI, NVO in `configs/alert_universe.yaml` | Parked symbols |
| 6 | Review defaults DF1-DF14, the 29 DEFAULT thresholds in `rule-catalogue-full.md`, and the D18 immediate triggers | Rules run on proposed thresholds |
| 7 | Send the server architect SERVER_MIGRATION_PLAN.md and SYSTEM_DESCRIPTION.md | The architect decides (owner does not): Decision A (dedicated vs shared Postgres and the AGENTS.md exception), Git remote for the server (Forgejo vs GitHub), off-host backup target, independent monitor, server facts, access and tunnel (plan section 10) |

## 3. Next agent steps [P0]

1. RUN-16: urgency levels and the 5-year replay of the immediate triggers (prompt ready).
2. RUN-15-W2: Treasury and FRED observation indicators (prompt ready; FRED legs fail visibly until the key exists).
3. One clean week: run `python -m ipos.alerts.cli week-report --days 7` daily and record the result in `05_blueprint/specs/chart-alerts/LEDGER.md` (critical path O5, O6).
4. Server move with the architect, following SERVER_MIGRATION_PLAN.md section 6.
5. Later: move the weekly pipeline and email poller into Docker, then resume W3-W5.

## 4. Failure guard [P0]

Do not widen the scope (more playbook rules, macro rules, new signal types) before one clean week of operation is recorded in `LEDGER.md`. Unchecked assumptions have already produced wrong designs in this project twice: the chart-scale fit and the TradingView route.
