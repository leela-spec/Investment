---
type: Runbook
id: IPOS-RUNBOOK-CHART-ALERTS-API-RUNS
title: "Chart alerts: execution through headless claude -p runs on the Leela API key"
description: "How the desktop orchestrator session plans and checks each step while the work itself runs as standalone claude -p calls in PowerShell, billed to the Leela Team API credits."
tags: [ipos, chart-alerts, orchestration, api-runs]
status: current
as_of: 2026-12-09
---

# Execution through API runs

**Bottom line:** The desktop session (orchestrator) writes one prompt file per step, starts it with `Invoke-GooseRun.ps1`, then checks the result and the diff before writing the next prompt. Execution runs in Goose v1.62.0 (WSL Ubuntu, `~/.local/bin/goose`, Anthropic provider, model `claude-sonnet-5-5`), which calls the Messages API directly and so draws on the Leela Team API credits. `claude -p` started from the desktop session is refused: Anthropic counts it as desktop Claude Code usage (`05_blueprint/research/2026-12-07-chart-level-alerting/findings/G1_team_api_credit_routes.md`; ASSUMPTIONS F12). `Invoke-IposRun.ps1` stays for `claude -p` runs that the owner starts in a plain terminal.

## Rules [P0]

- **RR-01** [P0] Goose runs with `GOOSE_MODE=auto` and a turn cap (`-MaxTurns`); it has no dollar cap and no tool allowlist. The prompt and the run rules carry the limits, and the orchestrator checks cost (`metadata.cost_usd` in the result JSON) and `git status` after every run. `claude -p` runs keep their dollar cap and tool list (`<Run>.tools.txt`).
- **RR-06** [P0] Changes to shared infrastructure (shared Postgres, other stacks' `.env` files, containers of other projects) are run by the owner or with the owner's explicit permission rule, never routed through Goose to get past a blocked command.
- **RR-02** [P0] The key lives in a DPAPI file that only this Windows user can decrypt. The runner loads it into its own process and removes it at the end. Nobody prints, logs or commits it.
- **RR-03** [P0] Gate: no pipeline code before the Gemini verification (critical path O0) is applied by RUN-02 (`HANDOVER_CHART_ALERTS_CONTINUATION_2026-12-09.md` §4).
- **RR-04** [P0] The orchestrator reads each result file and `git diff` before writing the next prompt. A run with `is_error=True` or an unexpected change stops the sequence.
- **RR-05** [P1] Runs append the global `CLAUDE.md` and `AGENTS.md` to the system prompt, because the `.claude-api` profile loads neither.

## One-time key setup (owner, in PowerShell)

Run this line yourself and paste the Leela key at the hidden prompt:

```powershell
Read-Host -AsSecureString "Leela API key" | ConvertFrom-SecureString | Set-Content "$env:USERPROFILE\.claude-api\leela-key.dpapi"
```

## Run plan

| Run | Step | Writes | Model / effort | Cap | Gate |
|---|---|---|---|---|---|
| RUN-00 | Smoke test: key, credits, tools, rules loaded | `runs-out/RUN-00.md` | sonnet / low | $0.30 | Key file exists |
| RUN-01 | O1 preparation: read-only list of existing Postgres databases and roles; DB and role SQL (house pattern, password asked at run time, never in the file); `configs/alert_universe.yaml` draft from current holdings; env template without values | files listed in its prompt | sonnet / medium | $2.00 | RUN-00 ok |
| RUN-02 | Apply the Gemini verdicts and the owner's answers to the specs | spec edits, `LEDGER.md` | sonnet / high | $3.00 | `findings/E1_gemini_verification.md` exists |
| RUN-03 | O2: compose project, `tickview` container, LINES reader, line check command, tests | code + tests | sonnet / high | $5.00 | RUN-02 ok, O1 done by owner |
| RUN-04 | O3: PRICE, LINEEVAL, EVENTS, DIGEST for 3 symbols; dry run, then one real send | code + tests | sonnet / high | $6.00 | RUN-03 ok |
| RUN-05 | O4: RULES with the rule catalogue | code + tests | sonnet / high | $4.00 | RUN-04 ok |
| RUN-06 | O5: scheduler, stale check, heartbeat; `docker compose up` | code + running service | sonnet / high | $4.00 | RUN-05 ok |
| RUN-07 | O7: server handover runbook for the Kubuntu move | runbook | sonnet / medium | $2.00 | One week of heartbeats |

Environment readiness is already measured (`05_blueprint/research/2026-12-07-chart-level-alerting/findings/C3_shared_infrastructure.md` §6, 2026-12-09), so no separate run. Prompts for RUN-02 onward are written only when their gate opens, from the then-current files. Planned total about $26 of the $79.99 available, before retries.

## Start a run (orchestrator types it in the Terminal panel; owner approves the line)

```powershell
& C:\GitDev\Investment\orchestration\chart-alerts-runs\Invoke-IposRun.ps1 -Run RUN-00 -Effort low -BudgetUsd 0.3
```

Results: `<Run>.<timestamp>.result.json` here; one line per run in `RUNLOG.md`.

## Failure guard

[P0] Never raise a cap or widen a tool list inside a run to get past a failure. Stop, read the result, and change the prompt in the orchestrator session.
