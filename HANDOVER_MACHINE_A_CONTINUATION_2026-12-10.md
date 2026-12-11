---
okf_version: "0.2"
type: Handover
id: IPOS-HANDOVER-MACHINE-A-CONTINUATION-2026-12-10
title: "Machine A (market data to risk budget): continuation after the 2026-12-10 review and Goose runs MA-00 to MA-29"
description: "Resume point for Machine A: what was verified, what was written, the data-integrity finding (seed data stored as real data), what the owner has not decided yet, and the critical path with the first actions."
status: superseded
as_of: 2026-12-11
tags: [ipos, machine-a, handover, continuation, dashboard, playbook]
---

# Machine A continuation

**Superseded on 2026-12-11 by [HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md](HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md). Open that file; this one is history.**

Start prompt for a new chat: **Open `HANDOVER_MACHINE_A_CONTINUATION_2026-12-10.md` from `C:\GitDev\Investment` and continue. I am the owner and not a developer. Lead with the one thing you need from me, in plain words. Change no existing number, file or setting without my word. Start with `docs/machine-a/data-integrity-2026-12-11.md`.**

## 0. Binding constraints (restated; a delegated chat may not see AGENTS.md)

- Windows 11. Python is `C:\GitDev\Investment\.venv\Scripts\python.exe -I`. The bare `python` is a stub. Do not build Windows virtual environments from the Claude desktop session; the owner runs those in a normal PowerShell.
- Work on `main`. No branches, no worktrees. Commit named paths only (`git add -- <paths>`). Other sessions hold uncommitted work in this tree (`docs/machine-c/`, `orchestration/spec-review/`, `HANDOVER_SPEC_REVIEW_OPERATOR_FLOW_2026-12-10.md`); leave it alone.
- **The GitHub repository `leela-spec/Investment` is PUBLIC.** A push publishes. Never commit or push account numbers, broker file names, holdings, amounts, e-mail contents, credentials or the FRED key. `data/` is git-ignored; keep it so.
- The owner sets the `FRED_API_KEY`. Never ask for it, read it or type it.
- Read-only on `Sources/`, `data/warehouse.duckdb` (open with `read_only=True`) and `data/archive/`.
- Governing axiom: code computes every number; the model only narrates.
- Agents run on Sonnet at medium effort or lower. No Opus, no Haiku.
- No OpenProject writes. No automated trading, ever.
- Machine A runs go through `orchestration/machine-a-runs/run.sh` (Goose, Sonnet). Rulings RM-01 to RM-19 in `orchestration/machine-a-runs/RULINGS.md` bind those runs.
- Search first: `qmd search "<subject>"`. Never `--daemon`, never `--full`.

## 1. Where Machine A stands

Verified by hand on 2026-12-10 (evidence ledger: [findings.md](docs/machine-a/findings.md)), then extended by Goose runs MA-00 to MA-29 (MA-12, MA-21 and MA-28 updated the operating files). Everything added is standalone: no weekly-run code calls it, and no existing number changed. Two draft patches exist and are **not applied**. **Read [data-integrity-2026-12-11.md](docs/machine-a/data-integrity-2026-12-11.md) first**: it says in plain words that seed values are stored as real data (rows below).

| Layer | State |
|---|---|
| Scoring, module means, budget arithmetic, regime label | verified; reproduces from raw data |
| 13 of 22 inputs | real and current in the latest week. Stored history holds wrong values in 8 holiday-Friday weeks (below) |
| **Data integrity (MA-24 to MA-29, read first)** | [data-integrity-2026-12-11.md](docs/machine-a/data-integrity-2026-12-11.md). When all live sources of a series fail, the run replays the first archive file in registry chain order; for 22 series that is a seed file (`data/archive/*/<ID>/2026-07-24.parquet`), stored as a real vintage. Written on 2026-10-03 (22 series, run 2026-10-02) and 2026-11-28 (`T10Y3M`, run 2026-11-27); 14 bad vintages are in `fact_observation` today (detection query in the note). Effect: 8 holiday-Friday weeks hold seed values (hatched on the dashboard, left out of P12 statistics); it can recur on any normal Friday. Origin of the 22 seed files not proven. **Two draft patches, not applied:** [holiday-vintage-fix.patch](docs/machine-a/holiday-vintage-fix.patch) (HVF; latest base budget 53.85 to 51.75 on a warehouse copy; [runbook](docs/machine-a/holiday-vintage-fix.md)) and [archive-replay-fix.patch](docs/machine-a/archive-replay-fix.patch) (ARF; no stored number changes; [runbook](docs/machine-a/archive-replay-fix.md)); owner data action ARQ: move the 13 non-FRED-only seed files out of `data/archive/`. All three are open owner decisions with the default "do not apply until the 2026-12-11 run is reviewed" |
| 9 of 22 inputs (DFF, DTWEXBGS, HY_OAS, ICSA, IG_OAS, NFCI, UMCSENT, WALCL, WRESBAL) | frozen placeholders from 2026-07-17; 51% of the base budget's weight. They are seed files replayed from `data/archive/` every week because FRED fails without the key (`ipos/etl/base.py:130-139`), stored as real vintages; they are not hand-made fixtures (MA-27). The owner ruled this acceptable for now (DD-05): data to connect later, not a blocker. **New (MA-18, [input-availability.md](docs/machine-a/input-availability.md)):** all 9 download from FRED's public CSV without a key (9 of 9 reachable); the connector still stops without one (`ipos/etl/fred.py:24-26`); HY_OAS and IG_OAS exist on FRED only for a rolling 3 years (first date 2023-12-11), and UMCSENT's latest value is dated 2026-10-01 |
| Public FRED data of the 9 series (MA-19) | a dated copy of all 9 public CSVs is preserved locally: `data/exports/machine-a/fred-public/2026-12-10/` (with `manifest.json`; git-ignored). No script keeps a weekly copy; FRED drops the oldest HY_OAS/IG_OAS weeks as time passes (owner action A3 on the sheet) |
| Real-data shadow (MA-19, RM-16) | on a warehouse copy, 156 weeks (2023-12-15 to 2026-12-04) recomputed with real data for the 9 series: **latest scaled budget 23.18 with real data against 26.92 with placeholders** (base 46.37 against 53.85); Credit 47.4 against 13.5; mean absolute difference 3.0 points on the scaled budget (max 11.8); a module tilt sign differs in 142 of 156 weeks (5 modules affected); early Credit weeks rest on short HY/IG windows. Shadow only: no stored or recomputed number changed, the warehouse is byte-identical. Files: `data/exports/machine-a/history_real/` (`compare.csv`, local, git-ignored) |
| Regime scaler (0.5 in CHOPPY) | backtest shows no timing skill; acts like a fixed half position |
| Playbook rules (126 advisor rules) | built and tested but never called by the weekly run; 9 fired, 38 false, 79 not evaluable on the 22 inputs (2026-12-04). Shadow hit history now exists for 240 weeks; the rules change no number |
| History layer ([ipos/history/](ipos/history/)) | built: module, regime, budget and series history for 240 weeks (2022-05-06 to 2026-12-04), research history (4 items, 45 weeks), rule hits per week. Independent review recomputed 128 of 128 checks. 7 of 11 stored weeks reproduce; the 4 that differ are flagged, stored rows are never overwritten (RM-10) |
| Rule map ([rule-map.md](docs/machine-a/rule-map.md)) | built: 126 rules, A 5, B 22, C 28, D 60, U 11; 29 cite a seminar rule (14 clean, 13 with unverified direction, 2 contradicting); 37 run on the 22 inputs. The owner has not seen the counts (MAP open) |
| Dashboard prototype | built under labelled defaults: v3 with 12 panels, Plotly, one offline file at `data/exports/machine-a/dashboard.html` (8.4 MB, local, git-ignored). P10 shows how far the 9 placeholders bend the budget; P1 to P3 carry labelled real-data shadow lines (MA-20); **P11 index explorer** (raw value and score of one series, shadow for the placeholders, MA-22); **P12 relations** (which areas move together, which moved first, inputs furthest from their module, MA-23, `ipos/history/relations.py`); **artefact-week marks** on P2, P3 and P11 and P12 exclusion of the 8 stale weeks (MA-26). Reviews: v2 0 blockers, 4 major, fixed; v3 (MA-24) 84 of 84 numbers match, 1 blocker (the holiday weeks, upstream of the dashboard, HVF) and 1 major, F2 to F9 fixed in MA-26. The statement "Commodities and EquityRisk moved together (+0.92)" does not hold (-0.09 without the artefact weeks); keep it out of any report. Not in the weekly report |
| Owner decisions | 16 open, none answered (HVF, ARF, ARQ added 2026-12-11 and listed first; E8R: key or no-key fallback for the 9 series); one sheet: [04-owner-decisions.md](docs/machine-a/operator/04-owner-decisions.md) |
| Status file | fixed on 2026-12-10 to write `DEGRADED`; not yet executed, first test is the next Friday run |
| Test suite | 294 of 298 pass; 4 fail on missing packages (`openbb`, `fastparquet`); `tests/alerts` needs `exchange_calendars`. The five Machine A test files pass 113 of 113 (`tests/test_machine_a_history.py`, `_research_history.py`, `_rules_history.py`, `_relations.py`, `_dashboard.py`). The draft patches carry their own tests (`tests/test_canonical_holiday_vintage.py` 2, `tests/test_archive_replay.py` 12), not yet in the tree; 13 full-suite failures on a temp copy are unexplained (MA-29) |

## 2. What was written (index)

| What | File |
|---|---|
| Machine A spec, evidence, one-page pictures | [spec.md](docs/machine-a/spec.md), [findings.md](docs/machine-a/findings.md), [overview.html](docs/machine-a/overview.html) |
| Whole-project overview and read-only freshness check | [overview.html](docs/ipos-overview/overview.html), [check_freshness.py](docs/ipos-overview/check_freshness.py) |
| Task specification | [task-spec.md](docs/machine-a/task-spec.md) |
| Plain-language data-flow page (includes the real-data shadow step) | [data-flow.html](docs/machine-a/operator/data-flow.html) |
| Input availability of the 9 placeholder series and the top missing inputs (MA-18) | [input-availability.md](docs/machine-a/input-availability.md) |
| Public FRED copy of the 9 series, shadow warehouse copy and real-data history (local, git-ignored, MA-19) | `data/exports/machine-a/fred-public/2026-12-10/`, `data/exports/machine-a/shadow/`, `data/exports/machine-a/history_real/` |
| **Data-integrity note** (open this first) | [data-integrity-2026-12-11.md](docs/machine-a/data-integrity-2026-12-11.md) |
| Draft fixes, NOT applied: holiday vintage (MA-25) and archive replay (MA-29), each with runbook | [holiday-vintage-fix.patch](docs/machine-a/holiday-vintage-fix.patch), [holiday-vintage-fix.md](docs/machine-a/holiday-vintage-fix.md), [archive-replay-fix.patch](docs/machine-a/archive-replay-fix.patch), [archive-replay-fix.md](docs/machine-a/archive-replay-fix.md) |
| Relations layer behind panel P12 and its tests (MA-23, MA-26) | [relations.py](ipos/history/relations.py), [test_machine_a_relations.py](tests/test_machine_a_relations.py) |
| **Owner decision sheet** (open second, then `dashboard.html`) | [04-owner-decisions.md](docs/machine-a/operator/04-owner-decisions.md), [owner-decisions.html](docs/machine-a/operator/owner-decisions.html) |
| Operator bundle: inventory of what is tracked over time (14 gaps), 32 user stories, research tracking spec | [operator/index.md](docs/machine-a/operator/index.md) |
| History layer (build, research, rules, dashboard) and its tests | [ipos/history/](ipos/history/), [tests/test_machine_a_history.py](tests/test_machine_a_history.py) |
| Rule map (126 rules, 22 series) and builder | [rule-map.md](docs/machine-a/rule-map.md), [rule-map.csv](docs/machine-a/rule-map.csv), [rule-map-series.csv](docs/machine-a/rule-map-series.csv), [build_rule_map.py](docs/machine-a/analysis/build_rule_map.py) |
| Dashboard research memo (received) | [dashboard-research-memo-2026-12-10.md](docs/machine-a/dashboard-research-memo-2026-12-10.md) |
| Draft weekly history step (patch, NOT applied) | [weekly-history-step.md](docs/machine-a/weekly-history-step.md), [weekly-history-step.patch](docs/machine-a/weekly-history-step.patch) |
| Goose run folder: prompts, rulings, queue, log, run reports | [orchestration/machine-a-runs/](orchestration/machine-a-runs/QUEUE.md) |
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

Regenerate the critical path from one source: edit `docs/machine-a/critical-path/_build/cp_data.py` (the Position, Gates and failure-guard text sits in `cp_gen.py`), then run `.venv\Scripts\python.exe docs\machine-a\critical-path\_build\cp_gen.py`. The generator rewrites the page, the meta path and the step files; `critical-path/index.md` is hand-kept.

Local outputs (git-ignored, rebuild on demand), from `C:\GitDev\Investment`:

```
.venv\Scripts\python.exe -I -m ipos.history.build
.venv\Scripts\python.exe -I -m ipos.history.research
.venv\Scripts\python.exe -I -m ipos.history.rules
.venv\Scripts\python.exe -I -m ipos.history.dashboard      (writes data\exports\machine-a\dashboard.html)
```

**Goose run folder** `orchestration/machine-a-runs/`: run `bash orchestration/machine-a-runs/run.sh <RUN-ID> <MaxTurns>` from `/mnt/c/GitDev/Investment` (WSL). It calls `Invoke-GooseRun.ps1`, reads `<RUN-ID>.prompt.md` and appends one line to `RUNLOG.md`. Runs MA-00 to MA-29 are listed in `QUEUE.md`; the binding orchestrator answers RM-01 to RM-19 are in `RULINGS.md`; each build run left `runs-out/MA-xx.report.md`. Cost of the 29 logged runs (all rows of `RUNLOG.md`, MA-00 to MA-27 and MA-29): 22.90 USD (sum of `cost_usd` on 2026-12-11; the MA-28 run is not yet logged). About 16.9 of the starting 39.8 remain.

## 3. Decisions: none answered yet

The owner answered **none** of D1 to D6, HVF, ARF or ARQ as of 2026-12-11. **D3 is not decided.** The decision sheet lists 16 open decisions: **HVF, ARF, ARQ** (new 2026-12-11, listed first because they change the numbers you read now or the next Friday runs; default "do not apply until the 2026-12-11 run is reviewed"; see the integrity note), D1 to D6, MAP, PH, HZ, HIST, Q3, Q4 and E8R (how the 9 series get real data; default: the key, as planned; not decided). Register: [dashboard/05-decisions.md](docs/machine-a/dashboard/05-decisions.md).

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

Data integrity is not on the longest chain, but it decides whether the numbers every later step uses are right; HVF, ARF and ARQ come first. Longest chain: E2 (rule-to-source map, built; closes on MAP) → E5 (rules shadow run and rules module, history built) → E7 (playbook gate) → E9 (widen inputs), about 13 days [EST]. Two more lines run beside it: the dashboard (E1, E3, E4, E6; E3, E4 and E6 partly built) and real data (E8, not started; the owner sets the key, or answers E8R for a no-key public-CSV fallback). All order is proposed; nothing is in OpenProject.

| Order | Who | Action |
|---|---|---|
| 1 | owner | **first thing to open: [data-integrity-2026-12-11.md](docs/machine-a/data-integrity-2026-12-11.md)** (plain words: seed data is stored as real data; three open decisions). **Second: [owner-decisions.html](docs/machine-a/operator/owner-decisions.html)** (markdown twin [04-owner-decisions.md](docs/machine-a/operator/04-owner-decisions.md)); answer HVF, ARF and ARQ once the 2026-12-11 run is reviewed (defaults: do not apply), then D3, D5 and MAP in one reply, then D4 (16 decisions are open, none answered). **Third: `data/exports/machine-a/dashboard.html`** (local; P10 and the shadow lines show what real data would change; P11 and P12 are new; hatched weeks are the artefact weeks) |
| 2 | owner | set the FRED key in the Friday task's environment (10 minutes; an action, not a decision), unless E8R is answered with the no-key fallback (open, default: key). Also keep a weekly copy of the HY_OAS and IG_OAS public CSVs (action A3; FRED serves 3 years only) |
| 3 | agent | after the Friday run (2026-12-11): run `check_freshness.py`, confirm the status file reads DEGRADED (or OK once the key works); run the read-only detection query from the integrity note (14 rows before the run; any new row is a new bad vintage; the stale list of `run_log` names replayed series); report both to the owner. Then, if the owner agrees, apply the draft patch [weekly-history-step.patch](docs/machine-a/weekly-history-step.patch) (E3 report integration) |
| 4 | agent | only on the owner's answer: apply [holiday-vintage-fix.patch](docs/machine-a/holiday-vintage-fix.patch) (HVF; before 2026-12-25, ideally before the 2026-12-18 run), then [archive-replay-fix.patch](docs/machine-a/archive-replay-fix.patch) (ARF): `git apply --check`, then `git apply`, then the named tests; rebuild history and dashboard after HVF (history parity against the 11 stored weeks drops to 0 of 11, expected; no `--strict`). ARQ is the owner's data action (move the 13 non-FRED-only seed files out of `data/archive/`, not the 9 FRED-only files); agents do not write `data/archive/`. Record each answer in the register with the owner's name and date |
| 5 | agent | when the owner answers: write each answer into [05-decisions.md](docs/machine-a/dashboard/05-decisions.md) (add a row first for HVF, ARF, ARQ, MAP, PH, HZ, HIST, Q3, Q4, E8R: the register lists D1 to D6 only) with the owner's name and date, then regenerate the critical path |
| 6 | agent | E5 rules module after MAP, D2 and D6 (the shadow hit history for 240 weeks exists) |
| 7 | agent | E3 per-module blocks in the weekly report after D3 (history for 240 weeks exists) |
| 8 | agent | E6: promote the prototype into the weekly report after D3, D5 and D4 |
| 9 | agent | only if the owner answers E8R with option b: draft the no-key public-CSV fallback for the FRED connector after the Friday run, as a reviewed change; the connector change alters the weekly run (RM-15) |
| 10 | agent | research tracking Slice 1 (register re-ingest guard, optional watch item fields) after Machine C commits its work on `ipos/evidence/register.py` (RM-14) |

Do not promote the E6 prototype into the weekly report before D3, D5 and D4 are decided. Do not wire the playbook into the budget before E7 passes.

## 5. Residuals

- The archive task, briefed in [HANDOVER_ARCHIVE_SUPERSEDED_2026-12-10.md](HANDOVER_ARCHIVE_SUPERSEDED_2026-12-10.md), for another AI.
- Weights and regime scaler were never reviewed by the owner (QA-A4, QA-A5).
- Fail-loud patch (QA-A3) after the key is set.
- Machines B and C were not verified here; both broker files are 76 days old.
- The three missing packages in the test environment.
- No weekly copy of the HY_OAS and IG_OAS public CSVs exists; only the 2026-12-10 copy. The dashboard register [05-decisions.md](docs/machine-a/dashboard/05-decisions.md) has no E8R row yet (it lists D1 to D6; add rows when the owner answers).
- Research tracking Slice 1 (register re-ingest guard, optional watch item fields; spec in [03-research-tracking-spec.md](docs/machine-a/operator/03-research-tracking-spec.md), section 6a). The Machine C session works on the same register; one writer per file set (RM-14).
- Weekly integration draft [weekly-history-step.patch](docs/machine-a/weekly-history-step.patch): `git apply --check` passes, not applied, not run end to end; its first real test is the Friday run.
- Review findings M1 to M4 and m1 to m9 are reported fixed in the MA-10 and MA-11 reports (`orchestration/machine-a-runs/runs-out/`); no review finding is recorded as unfixed. Minor doubts remain in the run reports (replay title update tested by string, not in a browser; placeholder-only set taken from the latest week for all weeks; the 4 weeks where stored values differ were not compared rule by rule).
- Nothing from the Goose runs is committed (history layer, relations layer, tests, rule map, operator folder, run folder, the three draft patches).
- Data integrity (MA-24 to MA-29): HVF, ARF and ARQ open; the origin of the 22 seed files in `data/archive/` is unproven (a test or script can recontaminate the archive: re-run the detection query after every full test run in the real repository); 13 full-suite test failures on a temp copy before and after ARF are unexplained; ARF's shadow did not run `run_weekly` and did not check rules or alerts that read HY_OAS or IG_OAS; relabelling the nine stored seed vintages (22 to 13 scored series, 8 to 5 modules, confidence 69 to 87 as an artefact) is not part of any patch and needs its own owner decision.
- The artefact-week detection (MA-26) uses a threshold of 3 series (8 weeks incl. 2022-11-11); 4 returns the 7 listed in MA-24. One constant (`ARTEFACT_MIN_SERIES`), owner call.

## 6. Known limits

- Every stored or recomputed number involving rules or module history includes the 9 placeholder inputs and, until HVF is applied, the 8 artefact weeks (module history, base budget, P12 statistics). The real-data shadow (156 weeks, shadow only) shows the effect; rerun the D3 numbers after real data is connected. The placeholder baseline is seed data replayed from `data/archive/` (MA-27), so the shadow measures "seed data against real"; HY/IG credit weeks before 2024-12-06 rest on short windows (MA-26 corrected the cut from 2024-12-13); the placeholder and the shadow sides both still contain the 8 holiday-week artefacts until HVF is applied.
- Module history older than 2026-07 is recomputed from stored series scores, not stored.
- The critical-path page was not checked with the owner (the Layer 0 question-and-answer game was not played). Its estimates are the author's, tagged [EST].
- The scheduler's environment was not read; whether it can see the FRED key is unknown.

## Continuation (six fields)

- **Goal:** the owner reads the data-integrity note and answers HVF, ARF and ARQ once the 2026-12-11 run is reviewed; then the other open decisions (D3, D5 and MAP first, then D4); the prototype is promoted into the weekly report after D3, D5 and D4; the rules module follows D2 and D6; if the gate passes, playbook rules enter the evaluation.
- **Input:** this file; [data-integrity-2026-12-11.md](docs/machine-a/data-integrity-2026-12-11.md); the two draft patches and runbooks ([holiday-vintage-fix.md](docs/machine-a/holiday-vintage-fix.md), [archive-replay-fix.md](docs/machine-a/archive-replay-fix.md)); [owner decision sheet](docs/machine-a/operator/owner-decisions.html) ([md twin](docs/machine-a/operator/04-owner-decisions.md)); [input-availability.md](docs/machine-a/input-availability.md); [operator/index.md](docs/machine-a/operator/index.md); [critical-path/index.md](docs/machine-a/critical-path/index.md); [dashboard/index.md](docs/machine-a/dashboard/index.md); `orchestration/machine-a-runs/QUEUE.md` and `RULINGS.md`.
- **Process and Skills:** direct file and database inspection; Machine A runs through `orchestration/machine-a-runs/run.sh` (Goose, Sonnet); `apex-governed-authoring` for any governed file; `qmd` for search.
- **Output:** the decisions recorded with the owner's name and date (HVF, ARF, ARQ: apply or move only on the owner's word); regenerated critical path; E3 and E6 integration after the Friday run; E5 rules module.
- **Redraft:** the owner's reply to the decision sheet, written into [05-decisions.md](docs/machine-a/dashboard/05-decisions.md) before any default is promoted.

## Failure guards

- Do not treat this file as a status report. Re-read the register and the critical path before acting.
- Do not publish private data. The repository is public.
- Do not record a default as an owner decision.
