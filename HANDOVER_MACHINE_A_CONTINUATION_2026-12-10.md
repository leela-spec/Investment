---
okf_version: "0.2"
type: Handover
id: IPOS-HANDOVER-MACHINE-A-CONTINUATION-2026-12-10
title: "Machine A (market data to risk budget): continuation after the 2026-12-10 review"
description: "Resume point for Machine A: what was verified, what was written, what the owner has not decided yet, and the critical path with the first actions."
status: draft
as_of: 2026-12-10
tags: [ipos, machine-a, handover, continuation, dashboard, playbook]
---

# Machine A continuation

Start prompt for a new chat: **Open `HANDOVER_MACHINE_A_CONTINUATION_2026-12-10.md` from `C:\GitDev\Investment` and continue. I am the owner and not a developer. Lead with the one thing you need from me, in plain words. Change no existing number, file or setting without my word.**

## 0. Binding constraints (restated; a delegated chat may not see AGENTS.md)

- Windows 11. Python is `C:\GitDev\Investment\.venv\Scripts\python.exe -I`. The bare `python` is a stub. Do not build Windows virtual environments from the Claude desktop session; the owner runs those in a normal PowerShell.
- Work on `main`. No branches, no worktrees. Commit named paths only (`git add -- <paths>`). Other sessions hold uncommitted work in this tree (`docs/machine-c/`, `orchestration/spec-review/`, `HANDOVER_SPEC_REVIEW_OPERATOR_FLOW_2026-12-10.md`); leave it alone.
- **The GitHub repository `leela-spec/Investment` is PUBLIC.** A push publishes. Never commit or push account numbers, broker file names, holdings, amounts, e-mail contents, credentials or the FRED key. `data/` is git-ignored; keep it so.
- The owner sets the `FRED_API_KEY`. Never ask for it, read it or type it.
- Read-only on `Sources/`, `data/warehouse.duckdb` (open with `read_only=True`) and `data/archive/`.
- Governing axiom: code computes every number; the model only narrates.
- Agents run on Sonnet at medium effort or lower. No Opus, no Haiku.
- No OpenProject writes. No automated trading, ever.
- Search first: `qmd search "<subject>"`. Never `--daemon`, never `--full`.

## 1. Where Machine A stands

Verified by hand on 2026-12-10 (evidence ledger: [findings.md](docs/machine-a/findings.md)):

| Layer | State |
|---|---|
| Scoring, module means, budget arithmetic, regime label | verified; reproduces from raw data |
| 13 of 22 inputs | real and current |
| 9 of 22 inputs (DFF, DTWEXBGS, HY_OAS, ICSA, IG_OAS, NFCI, UMCSENT, WALCL, WRESBAL) | frozen placeholders from 2026-07-17; 51% of the base budget's weight. The owner ruled this acceptable for now (DD-05): data to connect later, not a blocker |
| Regime scaler (0.5 in CHOPPY) | backtest shows no timing skill; acts like a fixed half position |
| Playbook rules (126 advisor rules) | built and tested but never called by the weekly run; 9 fired, 38 false, 79 not evaluable on the 22 inputs |
| Status file | fixed on 2026-12-10 to write `DEGRADED`; not yet executed, first test is the next Friday run |
| Test suite | 294 of 298 pass; 4 fail on missing packages (`openbb`, `fastparquet`); `tests/alerts` needs `exchange_calendars` |

## 2. What was written (index)

| What | File |
|---|---|
| Machine A spec, evidence, one-page pictures | [spec.md](docs/machine-a/spec.md), [findings.md](docs/machine-a/findings.md), [overview.html](docs/machine-a/overview.html) |
| Whole-project overview and read-only freshness check | [overview.html](docs/ipos-overview/overview.html), [check_freshness.py](docs/ipos-overview/check_freshness.py) |
| Task specification | [task-spec.md](docs/machine-a/task-spec.md) |
| **Critical path** (start here) | [index.md](docs/machine-a/critical-path/index.md), [critical-path.html](docs/machine-a/critical-path/visuals/critical-path.html), [META-CRITICAL-PATH.okf.md](docs/machine-a/critical-path/META-CRITICAL-PATH.okf.md) |
| Dashboard reasoning bundle (purpose, numbers, views and axes, state, decisions, playbook role, rules module) | [dashboard/index.md](docs/machine-a/dashboard/index.md) |
| Playbook integration plan and picture | [playbook-integration-plan.md](docs/machine-a/playbook-integration-plan.md), [playbook-value.html](docs/machine-a/playbook-value.html) |
| Decision D3 page | [decision-d3-bands.html](docs/machine-a/decision-d3-bands.html) |
| Deep research prompt pack and upload zip | [00_PROMPT.md](docs/machine-a/research-pack/00_PROMPT.md), [research-pack.zip](docs/machine-a/research-pack.zip) |
| Earlier dashboard research inventory | [dashboard-prior-research.md](docs/machine-a/dashboard-prior-research.md) |
| Series-to-playbook trace | [series-trace.csv](docs/machine-a/series-trace.csv) |
| Analysis scripts behind the numbers | [analysis/README.md](docs/machine-a/analysis/README.md) |
| Draft fail-loud patch (NOT applied) | [qa-a3-draft.patch](docs/machine-a/qa-a3-draft.patch) |
| Status-honesty fix (applied, untested) | [run_pipeline_automated.ps1](scripts/run_pipeline_automated.ps1) |
| Archive task for another AI | [HANDOVER_ARCHIVE_SUPERSEDED_2026-12-10.md](HANDOVER_ARCHIVE_SUPERSEDED_2026-12-10.md), [archive/README.md](archive/README.md) |

Regenerate the critical path from one source: edit `docs/machine-a/critical-path/_build/cp_data.py`, then run `.venv\Scripts\python.exe docs\machine-a\critical-path\_build\cp_gen.py`.

## 3. Decisions: none answered yet

The owner answered **none** of D1 to D6 as of 2026-12-10. **D3 is not decided.** Register: [dashboard/05-decisions.md](docs/machine-a/dashboard/05-decisions.md).

| ID | Question | Default if silent |
|---|---|---|
| D1 | Which seminar indicators to add to the 22 | none, keep 22 |
| D2 | Playbook rules replace the tilts or only annotate | annotate only |
| **D3** | **Where "bad", "neutral" and "sound" begin (the owner has not decided)** | **modules and inputs 40 and 60; the combined budget against its own history, about 46.5 and 56.2** |
| D4 | Which free tool and composite method for the dashboard | after the research result |
| D5 | Time horizontal, score vertical | yes |
| D6 | Rules module severity weights, three readings | low 1, med 2, high 3; three readings |

Options for D3 with the evidence are on [decision-d3-bands.html](docs/machine-a/decision-d3-bands.html). The owner replies in one line, for example `D3: A, budget own-history`. Record the answer in the register and in [critical-path E1](docs/machine-a/critical-path/sub-paths/e1-decide-axes-and-bands.md); then regenerate the critical path. Steps E3 and E6 wait for D3 and D5. Do not apply a default as a decision.

## 4. Critical path and first actions

Longest chain: E2 (rule-to-source map) → E5 (rules shadow run and rules module) → E7 (playbook gate) → E9 (widen inputs), about 13 days [EST]. Two more lines run beside it: the dashboard (E1, E3, E4, E6) and real data (E8). All order is proposed; nothing is in OpenProject.

| Order | Who | Action |
|---|---|---|
| 1 | owner | decide D3 and D5 (one reply) |
| 2 | owner | run the deep research with the upload pack; save the memo in `docs/machine-a/`; answer D4 |
| 3 | owner | set the FRED key in the Friday task's environment (10 minutes) |
| 4 | agent | E2: map each of the 126 advisor rules to a seminar source or label it project-made; show the owner the counts |
| 5 | agent | after the Friday run (2026-12-11): run `check_freshness.py`, confirm the status file reads DEGRADED (or OK once the key works) |
| 6 | agent | E3 after D3: rebuild module and regime history from stored series scores; add per-module blocks |
| 7 | agent | E5 after E2: shadow-run the rules weekly and for all past weeks; add the rules module (stance, danger flag, coverage) |

Do not start E6 before D3, D5 and D4 are decided. Do not wire the playbook into the budget before E7 passes.

## 5. Residuals

- The archive task, briefed in [HANDOVER_ARCHIVE_SUPERSEDED_2026-12-10.md](HANDOVER_ARCHIVE_SUPERSEDED_2026-12-10.md), for another AI.
- Weights and regime scaler were never reviewed by the owner (QA-A4, QA-A5).
- Fail-loud patch (QA-A3) after the key is set.
- Machines B and C were not verified here; both broker files are 76 days old.
- The three missing packages in the test environment.

## 6. Known limits

- Every shadow number involving rules or module history includes the 9 placeholder inputs; rerun after the key is set.
- Module history older than 2026-07 is recomputed from stored series scores, not stored.
- The critical-path page was not checked with the owner (the Layer 0 question-and-answer game was not played). Its estimates are the author's, tagged [EST].
- The scheduler's environment was not read; whether it can see the FRED key is unknown.

## Continuation (six fields)

- **Goal:** the owner decides D3 and D5, Machine A gets per-module direction, a dashboard over time and, if the gate passes, playbook rules in the evaluation.
- **Input:** this file; [critical-path/index.md](docs/machine-a/critical-path/index.md); [dashboard/index.md](docs/machine-a/dashboard/index.md).
- **Process and Skills:** direct file and database inspection; `apex-governed-authoring` for any governed file; `qmd` for search.
- **Output:** the decisions recorded; E2 rule map; E3 module blocks; regenerated critical path.
- **Redraft:** the E2 rule-map counts, shown to the owner before E5 starts.

## Failure guards

- Do not treat this file as a status report. Re-read the register and the critical path before acting.
- Do not publish private data. The repository is public.
- Do not record a default as an owner decision.
