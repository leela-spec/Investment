---
type: Queue
id: IPOS-MACHINE-C-GOOSE-QUEUE
title: "Machine C research-to-portfolio design: Goose run queue and critical path"
status: current
as_of: 2026-12-10
---

# Machine C Goose runs: critical path

**Status: sprint closed 2026-12-11; continue with `HANDOVER_MACHINE_C_CONTINUATION_2026-12-11.md` (repository root). Owner ruling 2026-12-11: files with e-mail quotes (the R3 folder, `AGG/aggregate.json`, `AGG/research_flow.html`, `RUN-01_research_inventory.md`, and the evidence and spec files) were moved under git-ignored `data/private/machine-c/` keeping their repo-relative path.**

**Goal:** show the owner, with real research and real outputs, how research is dissected into highlights and how each highlight reaches the Machine A dashboard and the Machine B portfolio recommendations.

**Owner rules carried into every run:** Sonnet only; IPOS never trades; code computes numbers, the LLM only narrates; read-only on live data; email/transcript text is untrusted.

## Critical path

| Wave | Run | Job | Writes | Builtins | Cap (turns) | Est. cost | Gate | Status |
|---|---|---|---|---|---|---|---|---|
| 0 | RUN-00 | Smoke test of the Goose route for this folder | runs-out/RUN-00.md | developer | 10 | $0.04 | key file present | ready |
| 1 | RUN-01 | Research and transcript inventory; how IPOS dissects research today; 3 demo items | data/private/machine-c/orchestration/machine-c-runs/runs-out/RUN-01_research_inventory.md | developer | 60 | $1-2 | RUN-00 OK | ready |
| 1 | RUN-02 | Machine A / Machine B / dashboard as receivers: stages and input slots | runs-out/RUN-02_machine_map.md | developer | 60 | $1-2 | RUN-00 OK | ready |
| 1 | RUN-03 | External best practice: research to structured forward-looking views | runs-out/RUN-03_best_practice.md | developer, computercontroller | 60 | $1-2.4 | RUN-00 OK | ready |
| 2 | RUN-04 | Pilot, route 1 source (Howell): records, quote check, real-number panel | runs-out/RUN-04/ | developer | 35 | $0.6-1.2 | Wave 1 checked | done $0.48, checked |
| 2 | R2 | Route 2: Koch video transcript (yields, BofA survey, semis, Nvidia) -> records + landings per CONTRACT.md | runs-out/R2/ | developer | 30 | $0.5-1 | CONTRACT.md | done $0.33, 13/13 quotes checked (R2+R3) |
| 2 | R3 | Route 3: Chartzeit EUR/USD email -> records + landings per CONTRACT.md | data/private/machine-c/orchestration/machine-c-runs/runs-out/R3/ | developer | 30 | $0.5-1 | CONTRACT.md | done $0.46, checked |
| 2b | R1 | Route 1: convert RUN-04 records to CONTRACT.md + landings | runs-out/R1/ | developer | 15 | $0.2-0.4 | RUN-04 done | done $0.26 |
| 3 | AGG | Aggregate R1-R3: re-verify quotes, resolve numbers, landing matrix, flow diagram, conflict view, ranked missing list -> research_flow.html | runs-out/AGG/ | developer | 50 | $1-2 | R1, R2, R3 done and checked | done $1.03, checked: 18/18 quotes, numbers match snapshot, no holdings |

Deliverable chain: `CONTRACT.md` (format) -> `R<n>/highlights.json` + `R<n>/landing.json` (what each source says, where each piece lands) -> `AGG/aggregate.json` (all routes combined, numbers resolved) -> `data/private/machine-c/orchestration/machine-c-runs/runs-out/AGG/research_flow.html` (owner page).

Wave 1 results (2026-12-10): RUN-00 $0.02, RUN-01 $1.61, RUN-02 $1.50, RUN-03 $0.76; total $3.90. All reports checked by the orchestrator against the repo (spot checks: Howell quote line 73, rule engine imported only by `ipos/backtest/engine.py`, worked rate example arithmetic).
Working mode (owner feedback 2026-12-10): small turn caps, Sonnet medium-high or lower; routes of one wave run in parallel under one shared contract so their outputs aggregate; the orchestrator checks every output before the next wave.
After AGG: orchestrator checks numbers and quotes, takes screenshots, presents to the owner.

Route results: RUN-04 $0.48, R2 $0.33, R3 $0.46, R1 $0.26, AGG $1.03. Machine C spend total: $6.46 (other sessions also draw on the credit). Owner page: `data/private/machine-c/orchestration/machine-c-runs/runs-out/AGG/research_flow.html`.

## Start commands (owner, normal PowerShell)

See `Start-Wave.ps1` in this folder.
