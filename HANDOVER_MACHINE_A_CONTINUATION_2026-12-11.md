---
okf_version: "0.2"
type: Handover
id: IPOS-HANDOVER-MACHINE-A-CONTINUATION-2026-12-11
title: "Machine A (market data to risk budget): continuation after the 2026-12-10/11 Goose sprint (MA-00 to MA-29)"
description: "The one file a new chat opens to continue Machine A: state by layer, index of everything the sprint produced, the data-integrity situation with the order of owner actions, the 16 open decisions, the critical path, how to run work, and what changed for Machines B and C and the rest of the project."
status: current
as_of: 2026-12-11
tags: [ipos, machine-a, handover, continuation, dashboard, playbook, data-integrity]
---

# Machine A continuation

Start prompt for a new chat: **Open `HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md` from `C:\GitDev\Investment` and continue. I am the owner and not a developer. Lead with the one thing you need from me, in plain words. Change no existing number, file or setting without my word. Start with `docs/machine-a/data-integrity-2026-12-11.md`.**

**Update 2026-12-11 late (read first):** under the owner's granted autonomy HVF is applied, the 104 stored seed vintages are relabelled `synthetic@` (detection query 0 rows), the 9 FRED series are live, the weekly run for 2026-12-11 ran (status OK, 22 of 22 series, scaled risk budget 21.4; 2026-12-04 recomputed 26.9 to 22.2), the weekly history step is applied, and a 17-year labelled backfill exists (`backfill_*` tables). Details, numbers, commands and open items: [history-and-run-2026-12-11.md](docs/machine-a/history-and-run-2026-12-11.md). Only ARQ (a file move, now a second safeguard) remains open of HVF, ARF and ARQ. Text below that still says "HVF not applied", "9 placeholders" or "run has not happened" is superseded by that note.

**Original owner ask (superseded):** one reply line each for HVF, ARF and ARQ (apply or hold). The defaults were "hold"; a default is not an answer.

## Bottom line

- **Built, standalone, uncommitted.** A history layer (240 weeks), research and rules history, a relations layer, a 12-panel offline dashboard, an operator bundle, a rule map, an input-availability study and two draft patches. No weekly-run code calls any of it and no stored number changed (`git status --short` lists `ipos/history/` and all new files as untracked or modified; `ipos/run.py` is not in the list).
- **Most important finding: seed data is stored as real data.** 22 seed files in `data/archive/` are replayed as real vintages whenever live sources fail. Eight historical weeks hold impossible values and the same can recur on any normal Friday. Source: [data-integrity-2026-12-11.md](docs/machine-a/data-integrity-2026-12-11.md).
- **ARF applied 2026-12-11 (owner: "run the arf patch"); HVF applied 2026-12-11 (owner granted autonomy);** the file move ARQ is not done. **16 owner decisions are open, none answered** ([04-owner-decisions.md](docs/machine-a/operator/04-owner-decisions.md)).
- **The 2026-12-11 weekly run has not happened** as of 2026-12-11 12:11 local: `data/warehouse.duckdb` mtime is 2026-12-05 09:54, the newest file in `logs/scheduled/` is `run_2026-12-05.log` (`ls -la --time-style=full-iso`). The task is registered by default for Saturday 06:00 (`scripts/register_scheduler.ps1:4-5,90`; the registered task itself was not read), so the run for as-of date 2026-12-11 is due 2026-12-12 06:00.

## 0. Binding constraints (restated; a delegated chat may not see AGENTS.md)

- Windows 11. Python is `C:\GitDev\Investment\.venv\Scripts\python.exe -I`. The bare `python` is a stub. Do not build Windows virtual environments from the Claude desktop session; the owner runs those in a normal PowerShell.
- Work on `main`. No branches, no worktrees. Commit named paths only (`git add -- <paths>`), and only when the owner asks. Other sessions hold uncommitted work in this tree (`docs/machine-c/`, `orchestration/spec-review/`, `orchestration/machine-c-runs/`, `orchestration/chart-alerts-runs/`, `HANDOVER_SPEC_REVIEW_OPERATOR_FLOW_2026-12-10.md`, `HANDOVER_MACHINE_B_CONTINUATION_2026-12-10.md`, `ipos/evidence/email_adapter.py`, `scripts/fetch_research_emails.py`); leave it alone.
- **The GitHub repository `leela-spec/Investment` is PUBLIC.** A push publishes. Never commit or push account or depot numbers, broker file names, holdings, amounts, e-mail contents, research source names or credentials. `data/` is git-ignored except `data/action_watch_register.json`, which is tracked (section 7).
- The owner sets the `FRED_API_KEY`. Never ask for it, read it or type it.
- Read-only on `Sources/`, `data/warehouse.duckdb` (open with `read_only=True`) and `data/archive/`. Agents never write `data/archive/`.
- Governing axiom: code computes every number; the model only narrates.
- Agents run on Sonnet at medium effort or lower. No Opus, no Haiku.
- No OpenProject writes. No automated trading, ever: IPOS never buys, sells or sends an order.
- Machine A runs go through `orchestration/machine-a-runs/run.sh` (Goose, Sonnet). Rulings RM-01 to RM-19 in [RULINGS.md](orchestration/machine-a-runs/RULINGS.md) bind those runs.
- Do not run the weekly pipeline from an agent session. After any full test run in the real repository, re-run the detection query of the integrity note (a test may recontaminate `data/archive/`).
- Search first: `qmd search "<subject>"`. Never `--daemon`, never `--full`.

## 1. Where Machine A stands (by layer)

| Layer | State | Evidence |
|---|---|---|
| Scoring, module means, budget arithmetic, regime label | verified; reproduces from raw data (2026-12-04 base 53.85, scaler 0.5, scaled 26.92) | [findings.md](docs/machine-a/findings.md) E6, E6b, E7 |
| 13 of 22 inputs | real and current in the latest week; stored history holds seed values in 8 holiday-Friday weeks | [data-integrity-2026-12-11.md](docs/machine-a/data-integrity-2026-12-11.md) findings 1, 2 |
| Data integrity | 22 seed files in `data/archive/` replayed as real vintages; 14 bad vintages in `fact_observation` on 2026-12-11 (13 `<ID>@2026-10-02` plus `T10Y3M@2026-11-27`); bad vintages relabelled `synthetic@` 2026-12-11 (detection query 0); HVF and ARF applied, ARQ open | same note, findings 3 to 18; [history-and-run-2026-12-11.md](docs/machine-a/history-and-run-2026-12-11.md) |
| 9 of 22 inputs (DFF, DTWEXBGS, HY_OAS, ICSA, IG_OAS, NFCI, UMCSENT, WALCL, WRESBAL) | **live since 2026-12-11** (FRED key in `.env`; no placeholders; `docs/machine-a/fred-fetch-2026-12-11.md`); the text that follows describes the earlier placeholder state | [findings.md](docs/machine-a/findings.md) E1, E2, E5; `ipos/etl/base.py:130-139`; `ipos/etl/fred.py:24-26` |
| Public FRED data of the 9 | all 9 download without a key (9 of 9); HY_OAS and IG_OAS only a rolling 3 years (first date 2023-12-11); dated local copy preserved | [input-availability.md](docs/machine-a/input-availability.md); `data/exports/machine-a/fred-public/2026-12-10/manifest.json` (local) |
| Real-data shadow (shadow only, not used) | 156 weeks recomputed with real data for the 9: latest scaled budget 23.18 against 26.92; base 46.37 against 53.85; Credit 47.4 against 13.5; a module tilt sign differs in 142 of 156 weeks | [MA-19.report.md](orchestration/machine-a-runs/runs-out/MA-19.report.md); `data/exports/machine-a/history_real/compare.csv` (local) |
| Regime scaler (0.5 in CHOPPY) | backtest shows no timing skill; acts like a fixed half position; never reviewed by the owner (QA-A5) | [findings.md](docs/machine-a/findings.md) E10 |
| Playbook rules (126 advisor rules) | built, never called by the weekly run; 9 fired, 38 false, 79 not evaluable on the 22 inputs (2026-12-04); shadow hit history for 240 weeks; rules change no number | [MA-08.report.md](orchestration/machine-a-runs/runs-out/MA-08.report.md) |
| History layer | built: module, regime, budget and series history, 240 weeks (2022-05-06 to 2026-12-04); independent review recomputed 128 of 128 checks; 7 of 11 stored weeks reproduce, 4 differ and are flagged, stored rows never overwritten (RM-10) | `data/exports/machine-a/history/manifest.json` (parity 7 of 11); [MA-06.report.md](orchestration/machine-a-runs/runs-out/MA-06.report.md); [MA-03.report.md](orchestration/machine-a-runs/runs-out/MA-03.report.md) |
| Research history | built: 4 research items, 7 watch items (5 WATCH, 2 ACTION, all OPEN), 45 weeks; counts only, no text; module link blank for all 7 (no stored sector-to-module map) | [MA-07.report.md](orchestration/machine-a-runs/runs-out/MA-07.report.md) |
| Rule map | built: 126 rules, A 5, B 22, C 28, D 60, U 11; 29 cite a seminar rule (14 clean, 13 direction unverified, 2 contradicting); 37 run on the 22 inputs; the owner has not seen the counts (MAP open) | [rule-map.md](docs/machine-a/rule-map.md) |
| Relations layer | built: rolling correlation, lead and lag, input divergence; the 8 artefact weeks (and the week after each) are excluded from P12 statistics; the statement "Commodities and EquityRisk moved together (+0.92)" does not hold (-0.09 without them) and stays out of every report | [relations.py](ipos/history/relations.py); data-integrity note finding 17 |
| Dashboard prototype | built under labelled defaults: 12 panels (P1 to P12), Plotly, one offline file, 8,396,237 bytes, generated 2026-12-11 11:11, local and git-ignored; v3 review: 84 of 84 numbers match; not in the weekly report | `data/exports/machine-a/dashboard.html` (local); [MA-24.report.md](orchestration/machine-a-runs/runs-out/MA-24.report.md); [MA-26.report.md](orchestration/machine-a-runs/runs-out/MA-26.report.md) |
| Weekly integration | applied 2026-12-11 (plus `ipos.history.backfill` as first step); modules run one by one, the `.ps1` itself not yet run end to end | [weekly-history-step.md](docs/machine-a/weekly-history-step.md); [MA-14.report.md](orchestration/machine-a-runs/runs-out/MA-14.report.md) |
| Status file | `scripts/run_pipeline_automated.ps1:136-137,172` writes `DEGRADED` (committed in `2d64bf3`); not yet exercised by a run: `data/exports/automation_status.json` still reads `OK` from the 2026-12-05 run | `git log -1 -- scripts/run_pipeline_automated.ps1`; the json file |
| Tests | the five Machine A test files pass 113 of 113; full suite 294 of 298 on 2026-12-10 (4 fail on missing `openbb`, `fastparquet`); a later full run with `tests/alerts` excluded: 356 passed, 4 failed, all 4 the known missing `openbb` and `fastparquet` packages, none new ([chat_record.md](05_blueprint/research/2026-12-10-machine-a-goose-sprint/chat_record.md) line 465; not re-run here because a full run can write to `data/archive/`) | [MA-26.report.md](orchestration/machine-a-runs/runs-out/MA-26.report.md) line 9; [findings.md](docs/machine-a/findings.md) E9 |
| Owner decisions | 16 open, none answered | [04-owner-decisions.md](docs/machine-a/operator/04-owner-decisions.md) |
| Commit state | nothing from the sprint is committed | `git status --short` (2026-12-11) |

## 2. Sprint result index (everything new or changed)

**Code** (new, untracked):

| Path | Purpose |
|---|---|
| [ipos/history/build.py](ipos/history/build.py) | module, regime, budget and series history for every stored week; parity check against stored aggregates |
| [ipos/history/research.py](ipos/history/research.py) | research and watch-item history (counts per week; neutral ids; `build_deny_list` privacy helper) |
| [ipos/history/rules.py](ipos/history/rules.py) | shadow rule hits per week (240 weeks) |
| [ipos/history/relations.py](ipos/history/relations.py) | correlation, lead and lag, divergence; artefact-week detection (`ARTEFACT_MIN_SERIES`) |
| [ipos/history/dashboard.py](ipos/history/dashboard.py) | the 12-panel offline dashboard generator |

**Tests** (new, untracked): [test_machine_a_history.py](tests/test_machine_a_history.py), [test_machine_a_research_history.py](tests/test_machine_a_research_history.py), [test_machine_a_rules_history.py](tests/test_machine_a_rules_history.py), [test_machine_a_relations.py](tests/test_machine_a_relations.py), [test_machine_a_dashboard.py](tests/test_machine_a_dashboard.py) (113 of 113 pass).

**Docs**:

| Path | Purpose |
|---|---|
| [docs/machine-a/data-integrity-2026-12-11.md](docs/machine-a/data-integrity-2026-12-11.md) | plain-words integrity note: 18 evidence rows, detection query, HVF, ARF, ARQ (open this first) |
| [docs/machine-a/operator/index.md](docs/machine-a/operator/index.md) | router of the operator bundle |
| [docs/machine-a/operator/01-time-tracking-inventory.md](docs/machine-a/operator/01-time-tracking-inventory.md) | what is stored with a date; 14 gaps |
| [docs/machine-a/operator/02-user-stories.md](docs/machine-a/operator/02-user-stories.md) | 32 stories, 3 slices, panel spec |
| [docs/machine-a/operator/03-research-tracking-spec.md](docs/machine-a/operator/03-research-tracking-spec.md) | research tracking spec: 10 fields, 3 logs, 4 slices |
| [docs/machine-a/operator/04-owner-decisions.md](docs/machine-a/operator/04-owner-decisions.md) | the 16 open decisions with one reply template |
| [docs/machine-a/rule-map.md](docs/machine-a/rule-map.md), [rule-map.csv](docs/machine-a/rule-map.csv), [rule-map-series.csv](docs/machine-a/rule-map-series.csv) | 126 rules to 22 series; builder [build_rule_map.py](docs/machine-a/analysis/build_rule_map.py) |
| [docs/machine-a/input-availability.md](docs/machine-a/input-availability.md) | public availability of the 9 placeholder series and top missing inputs |
| [docs/machine-a/dashboard-research-memo-2026-12-10.md](docs/machine-a/dashboard-research-memo-2026-12-10.md) | received dashboard research memo |
| [docs/machine-a/holiday-vintage-fix.md](docs/machine-a/holiday-vintage-fix.md), [archive-replay-fix.md](docs/machine-a/archive-replay-fix.md), [weekly-history-step.md](docs/machine-a/weekly-history-step.md) | runbooks of the three draft patches |
| [docs/machine-a/findings.md](docs/machine-a/findings.md), [critical-path/](docs/machine-a/critical-path/index.md), [dashboard/](docs/machine-a/dashboard/index.md) | operating files updated during the sprint (evidence ledger E13 to E15; critical path regenerated) |

**Operator pages** (html): [owner-decisions.html](docs/machine-a/operator/owner-decisions.html) (phone-readable decision sheet), [data-flow.html](docs/machine-a/operator/data-flow.html) (how one week and one research e-mail move through Machine A), [critical-path.html](docs/machine-a/critical-path/visuals/critical-path.html).

**Patches, NOT applied** (all drafts; each `git apply --check` passed in its run):

| Path | Touches | Purpose |
|---|---|---|
| [holiday-vintage-fix.patch](docs/machine-a/holiday-vintage-fix.patch) (HVF) | `ipos/transforms/sql/canonical_weekly.sql`, `tests/test_canonical_holiday_vintage.py` | holiday Fridays use the newest vintage's Thursday value, not a stale one |
| [archive-replay-fix.patch](docs/machine-a/archive-replay-fix.patch) (ARF) | `ipos/cli.py`, `ipos/etl/base.py`, `ipos/etl/fixtures.py`, `ipos/etl/pull.py`, `ipos/run.py`, `tests/test_archive_replay.py` | newest archive file wins; replayed seed stored as `synthetic@`; run status names replayed series |
| [weekly-history-step.patch](docs/machine-a/weekly-history-step.patch) | `scripts/run_pipeline_automated.ps1` | after a successful run, rebuilds history and dashboard; every failure is logged and ignored; apply only after the 2026-12-11 run reads DEGRADED or OK (E3 integration) |

File lists come from `grep '^diff' docs/machine-a/<patch>` (the weekly step has no `diff` header; its hunk targets the script named). The older [qa-a3-draft.patch](docs/machine-a/qa-a3-draft.patch) (fail-loud) is also unapplied.

**Run folder** [orchestration/machine-a-runs/](orchestration/machine-a-runs/QUEUE.md): 30 prompts `MA-00..MA-29.prompt.md`, [QUEUE.md](orchestration/machine-a-runs/QUEUE.md), [RULINGS.md](orchestration/machine-a-runs/RULINGS.md) (RM-01 to RM-19), [RUNLOG.md](orchestration/machine-a-runs/RUNLOG.md), `runs-out/MA-*.report.md` (a report for most runs), `run.sh`. Transcripts `*.goose.json` and `_MA-*.instructions.generated.md` are git-ignored (`orchestration/machine-a-runs/.gitignore`). The saved orchestrator chat is [chat_record.md](05_blueprint/research/2026-12-10-machine-a-goose-sprint/chat_record.md).

**Local-only data** (git-ignored; rebuild on demand; verified present on 2026-12-11): `data/exports/machine-a/dashboard.html`; `data/exports/machine-a/history/` (CSVs and `manifest.json`); `data/exports/machine-a/history_real/` (real-data shadow); `data/exports/machine-a/history_fixed/` (HVF shadow); `data/exports/machine-a/shadow/`; `data/exports/machine-a/fred-public/2026-12-10/` (nine public CSVs and `manifest.json`); `data/exports/machine-a/review/` (screenshots).

Rebuild, from `C:\GitDev\Investment`:

```
.venv\Scripts\python.exe -I -m ipos.history.build
.venv\Scripts\python.exe -I -m ipos.history.research
.venv\Scripts\python.exe -I -m ipos.history.rules
.venv\Scripts\python.exe -I -m ipos.history.dashboard      (writes data\exports\machine-a\dashboard.html)
```

Regenerate the critical path only from its source: edit `docs/machine-a/critical-path/_build/cp_data.py` (Position, Gates and guard text sit in `cp_gen.py`), then run `.venv\Scripts\python.exe -I docs\machine-a\critical-path\_build\cp_gen.py`. `docs/machine-a/critical-path/index.md` is hand-kept.

## 3. The data-integrity situation and the order of owner actions

Plain words: when every live source of a series fails, the weekly run replays the first old archive file in registry order. For 22 series that file is a seed (test) file, and the run stores it under a real-looking name. The writer is `ipos/etl/base.py:130-139` with the vintage naming at `ipos/etl/pull.py:197-199`. Bad stored data sets were written on 2026-10-03 (22 series) and 2026-11-28 (`T10Y3M`). Effect: 8 historical weeks are wrong (2022-11-11, 2023-04-07, 2024-03-29, 2025-04-18, 2025-07-04, 2026-04-03, 2026-06-19, 2026-07-03); the latest base budget would move from 53.85 to 51.75 with HVF (measured on a warehouse copy); 239 of 240 historical budgets shift. Origin of the 22 seed files is not proven. Source for every figure: [data-integrity-2026-12-11.md](docs/machine-a/data-integrity-2026-12-11.md).

Order (all proposed; none decided):

| Order | Who | Action | Gate |
|---|---|---|---|
| 1 | agent | Verify the 2026-12-11 weekly run (expected 2026-12-12 06:00): `.venv\Scripts\python.exe -I docs\ipos-overview\check_freshness.py`; read `data/exports/automation_status.json` (expect `DEGRADED`, or `OK` once the key works); read `logs/scheduled/run_2026-12-12.log`; run the detection query of the integrity note read-only (14 rows before the run; any new row is a new bad vintage); report all three to the owner in plain words | the run has happened (warehouse mtime newer than 2026-12-05) |
| 2 | owner | Answer HVF, ARF and ARQ, one line each | step 1 reported |
| 3 | agent | On `HVF: apply`: `git apply --check docs/machine-a/holiday-vintage-fix.patch`, then `git apply`, then `tests/test_canonical_holiday_vintage.py` (created by the patch; not in the tree today); rebuild history and dashboard. Target: before 2026-12-25, ideally before the 2026-12-18 run (each run rewrites all 240 weeks). History parity drops from 7 of 11 to 0 of 11 (expected; no `--strict`) | owner answer |
| 4 | agent | On `ARF: apply`: same procedure for `docs/machine-a/archive-replay-fix.patch`, then `tests/test_archive_replay.py` (created by the patch; not in the tree today) and the existing tests listed in [archive-replay-fix.md](docs/machine-a/archive-replay-fix.md) (56 selected existing tests pass before and after, [MA-29.report.md](orchestration/machine-a-runs/runs-out/MA-29.report.md)) | owner answer; HVF first |
| 5 | owner | ARQ, if answered "move": move (never delete) the 13 non-FRED-only seed files out of `data/archive/` when no run is in progress; the 9 FRED-only seed files stay | owner answer; each of the 13 series has a real archive in another folder (integrity note finding 15) |
| 6 | owner | E8: set `FRED_API_KEY` in the environment the Friday task runs in (an action, about 10 minutes), unless E8R is answered "b" (no-key fallback). Whether the scheduler sees the variable is unknown ([findings.md](docs/machine-a/findings.md) E12) | none |
| 7 | owner or agent | A3: keep a weekly copy of the HY_OAS and IG_OAS public CSVs (FRED serves 3 years only; only the 2026-12-10 copy exists; no script makes a weekly copy) | none; the agent can run it on request |

## 4. Open decisions (16; none answered)

The sheet [04-owner-decisions.md](docs/machine-a/operator/04-owner-decisions.md) (html twin [owner-decisions.html](docs/machine-a/operator/owner-decisions.html)) holds all 16 with options, evidence and one reply template. First five, in the sheet's order:

| ID | Subject | If the owner stays silent (not an answer) | Reply line (format only) |
|---|---|---|---|
| HVF | Apply the holiday-vintage fix? | hold until the 2026-12-11 run is reviewed | `HVF: apply after review` or `HVF: hold` |
| ARF | Apply the archive-replay fix? | hold | `ARF: apply after review` or `ARF: hold` |
| ARQ | Move the 13 seed files out of `data/archive/`? | hold | `ARQ: move after review` or `ARQ: hold` |
| D3 | Where do "bad", "neutral" and "sound" begin? | modules and inputs 40/60; budget against its own history (about 46.5 and 56.2) | `D3: A, budget own-history` |
| D5 | Time horizontal, score vertical on every view? | yes (labelled default) | `D5: yes` |

The other eleven: MAP (accept the rule map counts), D4 (dashboard design, tool, method), PH (placeholders in dispersion), HZ (change horizon), HIST (recomputed history), E8R (key or no-key fallback), D2, D1, D6 (after the E5 shadow run), Q3, Q4 (research tracking). D3 options: [decision-d3-bands.html](docs/machine-a/decision-d3-bands.html). Record every answer in [05-decisions.md](docs/machine-a/dashboard/05-decisions.md) with the owner's name and date (the register already holds an open row for each of the 16 ids, added 2026-12-11), then regenerate the critical path. Do not apply a default as a decision.

## 5. Critical path and next agent actions after each owner answer

Data integrity is not on the longest chain, but it decides whether the numbers every later step uses are right. Longest chain: E2 (rule map built; closes on MAP) to E5 (rules shadow run and rules module) to E7 (playbook gate) to E9 (widen inputs), about 13 days [EST]. Two lines run beside it: the dashboard (E1, E3, E4, E6; partly built) and real data (E8, not started). All order is proposed; nothing is in OpenProject. Pages: [critical-path/index.md](docs/machine-a/critical-path/index.md), [META-CRITICAL-PATH.okf.md](docs/machine-a/critical-path/META-CRITICAL-PATH.okf.md). Both already state the 16 open decisions and the three integrity decisions (checked 2026-12-11; no edit needed).

| Owner answer | Next agent action |
|---|---|
| HVF apply | section 3, step 3; rebuild history and dashboard; refresh the stored-aggregate comparison before using `--strict` |
| ARF apply | section 3, step 4; re-run the detection query after the next full test run |
| ARQ move | verify by `ls data/archive/*/<ID>` that no `2026-07-24.parquet` seed remains for the 13; agents do not write `data/archive/` |
| D3 and D5 (with D4) | E1 records bands and axes; then E3 (per-module blocks in the weekly report, after the weekly-history patch review) and E6 (promote the prototype); rerun the D3 numbers after real data is connected |
| MAP | E2 closes; E5 rules shadow run and rules module (also needs D2 and D6) |
| E8R "a" | none in code; after the key works, rerun the D3 numbers and the shadow comparison. "b": draft the no-key public-CSV fallback for `ipos/etl/fred.py` as a reviewed change that alters the weekly run (RM-15) |
| PH, HZ, HIST | final form of panels P2 to P4 and the history views |
| Q3, Q4 | research tracking Slice 2 (see section 7) |

Do not promote the prototype into the weekly report before D3, D5 and D4 are decided. Do not wire the playbook into the budget before E7 passes.

## 6. How to run work

- **Runner.** From WSL: `cd /mnt/c/GitDev/Investment && bash orchestration/machine-a-runs/run.sh <RUN-ID> <MaxTurns>`. It calls `Invoke-GooseRun.ps1` in the Goose folder named inside `run.sh`, reads `<RUN-ID>.prompt.md` and appends one line to [RUNLOG.md](orchestration/machine-a-runs/RUNLOG.md). Model: Sonnet only; small turn caps (the sprint used 10 to 130).
- **Prompt rules** (copy the shape of [MA-27.prompt.md](orchestration/machine-a-runs/MA-27.prompt.md)): WHY, BINDING, READ, DO, WRITE one named report. Binding lines: read-only on data, DuckDB `read_only=True`, Python via `./.venv/Scripts/python.exe -I` and never touch `.venv` (RM-04), no `.env` or secrets, generated numbers only under `data/exports/machine-a/` (RM-05), no edit of other sessions' folders.
- **Rulings** RM-01 to RM-19 bind runs; bands and axes appear only as labelled defaults ("D3 default, not decided"); no default is recorded as a decision. The desktop chat orchestrates, checks and gates; checks each report against files before the next run.
- **Queue and cost.** [QUEUE.md](orchestration/machine-a-runs/QUEUE.md) lists MA-00 to MA-29, all done. Cost so far: 24.65 USD over 30 logged runs (`grep -o 'cost_usd=[0-9.]*' RUNLOG.md`, sum 24.6468). Against the starting 39.8 about 15 USD remain; other sessions draw on the same credit (Machine C recorded 6.46 USD in `orchestration/machine-c-runs/QUEUE.md`), so check the real balance before a large run. No further runs are queued; they wait for HVF, ARF and ARQ.

## 7. How Machine A connects to Machines B and C and research intake

**Machine B (portfolio to BUY/TRIM/HOLD).** B consumes the scaled risk budget from A's snapshot (`overall_info["risk_budget"]`, `ipos/portfolio/action_matrix.py:84,90`; `ipos/portfolio/decision.py:412`), and B's return matrix reads `fact_observation` directly with `AVG(value)` over all vintages for 7 stand-in index series (`ipos/portfolio/returns.py:14,75-83`). What changes for B when A changes: HVF lowers the latest base budget 53.85 to 51.75 (scaled about 25.9 at an unchanged scaler, arithmetic); real data for the 9 lowers the scaled budget to 23.18 (shadow); HVF changes only `canonical_weekly.sql` (`grep '^diff' docs/machine-a/holiday-vintage-fix.patch`), so it does not change B's return matrix; ARF would store seed replays as `synthetic@`, which B's return query does not filter (no vintage filter at `returns.py:75-83`); the size of the seed effect on B's volatilities is not measured. Full detail: section "Impact of the Machine A sprint (2026-12-11)" in [HANDOVER_MACHINE_B_CONTINUATION_2026-12-10.md](HANDOVER_MACHINE_B_CONTINUATION_2026-12-10.md). B should wait for HVF and E8R answers before re-running its generators on a new snapshot.

**Machine C (research alerts) and research intake.** A reads the register `data/action_watch_register.json` and the intake receipts by raw JSON (`ipos/history/research.py`), counts only. The research-over-time read side exists for A (4 research items, 7 watch items, 45 weeks); dashboard lane P6 shows it. The spec [03-research-tracking-spec.md](docs/machine-a/operator/03-research-tracking-spec.md) defines 4 slices, none built: Slice 1 storage, life cycle and upsert guard; Slice 2 mapping and claim store; Slice 3 read side and P6 columns; Slice 4 adapter and fetch hooks. Hazard: `upsert_item` replaces an item whole on every re-ingest (`ipos/evidence/register.py:88-99`). RM-14: Slice 1 is not built here because it shares `ipos/evidence/register.py` with the Machine C work; it goes to whichever session owns that file next, after Machine C commits. On 2026-12-11 `git status --short` shows no uncommitted change to `ipos/evidence/register.py` or `schemas.py` (only `email_adapter.py` and `scripts/fetch_research_emails.py`), so the open point is a coordination decision, not a file conflict. Detail: section "Impact of the Machine A sprint (2026-12-11)" in [data/private/machine-c/docs/machine-c/spec.md](data/private/machine-c/docs/machine-c/spec.md).

**Tracked register.** `git ls-files data/action_watch_register.json` prints the file: it is tracked in the public repository (`.gitignore:5` un-ignores it; last commit `6a9e712`). `ipos/history/research.py` states that its `instrument_or_topic` values are free text that can name a holding. Never quote its content; it bears on Machine B's decision OD-1.

## 8. What this means for the rest of the project

| Area | Meaning |
|---|---|
| Machine B | its budget input is both partly placeholder (9 of 22) and partly seed-contaminated in history; its volatility inputs bypass the weekly table's guards (section 7). Re-run its pages after HVF and E8R, not before |
| Machine C | the register is the shared surface; Slice 1 ownership is open; the shared owner questions are still unanswered and need one answer each (section 7) |
| Chart alerts | `grep -rln "fact_observation\|fact_weekly\|data/archive" ipos/alerts` returns no file (2026-12-11), so the alert code does not read those tables directly; rules and alerts that read HY_OAS or IG_OAS were not checked in the ARF shadow ([MA-29.report.md](orchestration/machine-a-runs/runs-out/MA-29.report.md)). Alerts storage needs credentials that runs must not read (RM-08) |
| Research intake | the 30-minute poller and the register are untouched; A only reads them. The weekly stage `evidence_ingest` is Machine C's topic |
| Weekly scheduler | Saturday 06:00 by script default; the first run after this sprint is the first test of the `DEGRADED` status; whether the task sees `FRED_API_KEY` is unknown; HVF should be answered before the 2026-12-18 run |

## 9. Work still to do, by value

| # | Item | Owner or agent | Depends on | Value | First step |
|---|---|---|---|---|---|
| 1 | Review the 2026-12-11 run | agent | the run (2026-12-12 06:00) | confirms the status fix and shows whether new seed data was stored | `check_freshness.py`, read `automation_status.json`, run the detection query |
| 2 | HVF | owner answers, agent applies | item 1 | repairs the 8 wrong weeks; 239 of 240 budgets shift; ends the hatched weeks | `git apply --check` on the patch |
| 3 | ARF and ARQ | owner answers; agent applies ARF; owner moves files | items 1, 2 | stops new seed data entering the warehouse | `git apply --check`; the `ls` check of finding 15 |
| 4 | E8 / E8R real data for the 9 | owner (key) or agent (fallback) | E8R answer | 51% of the base weight becomes real; scaled budget 26.92 to about 23.18 (shadow) | owner sets the key; agent reruns the D3 numbers |
| 5 | A3 weekly OAS copy | owner or agent | none | prevents permanent loss of HY_OAS and IG_OAS weeks | agent runs the copy of the two CSVs on request |
| 6 | D3, D5, D4 then E1, E3, E6 | owner, then agent | owner reply | bands and the per-module report blocks the owner reads weekly | record the reply, regenerate the critical path |
| 7 | MAP then E5, E7, E9 | owner, then agent | MAP | the longest chain: rules shadow run, playbook gate, wider inputs (about 13 days [EST]) | owner reads rule-map counts |
| 8 | Weekly history step | agent | item 1; owner agreement | per-module history in the weekly report | review `weekly-history-step.patch`; `git apply --check` |
| 9 | Research tracking Slice 1 | agent in the session that owns `register.py` | Machine C commit; owner's coordination call (RM-14) | closes the register overwrite hazard for status and new fields | assign the owner of the file set |
| 10 | Commit the sprint | agent, on the owner's word | privacy grep | nothing from the sprint is committed today | `git add -- <named paths>`; run the privacy grep first; leave out `data/private/machine-c/docs/machine-c/spec.md` (deny-list hits, section 10) |
| 11 | Machine B follow-ups | owner and B agents | OD-1; items 2, 4 | B's tickets rest on A's budget; B's return matrix averages `fact_observation` over all vintages (`ipos/portfolio/returns.py:75-83`), so seed vintages can enter its volatilities (effect not measured) | see the B handover section 9; measure the effect read-only on a warehouse copy |

## 10. Residuals and known limits

- Weights and regime scaler were never reviewed by the owner (QA-A4, QA-A5). The fail-loud patch (QA-A3) waits for the key.
- Every stored or recomputed number that involves rules or module history includes the 9 placeholders and, until HVF is applied, the 8 artefact weeks. Module history older than 2026-07 is recomputed from stored series scores. HY and IG credit weeks before 2024-12-06 rest on short windows.
- The artefact-week threshold is 3 series (8 weeks); 4 returns 7. One constant (`ARTEFACT_MIN_SERIES`), owner call.
- Relabelling the nine stored placeholder vintages: done 2026-12-11 (`scripts/relabel_seed_vintages.py`); with real FRED data all 8 modules stay scored, so the 3-module artefact measured on a copy did not occur.
- Backfill (`backfill_*` tables, basis `backfill_revised_data`): HY_OAS and IG_OAS exist only from 2024-12-06 (3-year FRED window), so the Credit module and 8-module budgets span 106 weeks; earlier weeks use 7 modules.
- 13 full-suite test failures on a temp copy before and after ARF are unexplained (MA-29). The origin of the 22 seed files is unproven.
- Review findings M1 to M4 and m1 to m9 are reported fixed (MA-10, MA-11 reports); minor doubts remain in run reports (replay title tested by string; placeholder set taken from the latest week; the 4 differing weeks not compared rule by rule).
- The critical-path page was not played with the owner; its estimates are the author's [EST]. The scheduler's environment was not read.
- `data/private/machine-c/docs/machine-c/spec.md` (another session's file, untracked) already contains deny-list hits in its existing text (49 case-insensitive substring hits, 2026-12-11); it must not be committed unreviewed.
- Machines B and C were not verified in the sprint; the 2026-12-10 B handover records the broker files as 70 days old.
- This file replaces `HANDOVER_MACHINE_A_CONTINUATION_2026-12-10.md` (kept on disk, marked superseded). Operating files still link to the old name; it points here.

## Continuation (five fields)

- **Goal:** the agent reviews the 2026-12-11 run; the owner answers HVF, ARF and ARQ, then D3, D5 and MAP in one reply, then D4; the prototype is promoted into the weekly report after D3, D5 and D4; the rules module follows D2 and D6; the playbook enters the evaluation only after the E7 gate passes.
- **Input and Assumptions:** this file; [data-integrity-2026-12-11.md](docs/machine-a/data-integrity-2026-12-11.md); [04-owner-decisions.md](docs/machine-a/operator/04-owner-decisions.md); the two patches and runbooks; [critical-path/index.md](docs/machine-a/critical-path/index.md); [QUEUE.md](orchestration/machine-a-runs/QUEUE.md) and [RULINGS.md](orchestration/machine-a-runs/RULINGS.md). Assumed: the run happens 2026-12-12 06:00; no default counts as an answer. Excluded: `data/archive/` writes, the weekly pipeline from an agent session, other sessions' folders.
- **Process and Skills:** direct file and read-only database inspection; Machine A runs through `run.sh` (Goose, Sonnet); `apex-governed-authoring` for governed files; `apex-surgical-patch` for patch application; `qmd` for search; after any patch, the named tests and a rebuild.
- **Output:** answers recorded in `docs/machine-a/dashboard/05-decisions.md` with the owner's name and date; patches applied only on the owner's word and tested; regenerated critical path; E3 and E6 integration; E5 rules module; named-path commit of the sprint on request.
- **Redraft:** the report of the 2026-12-11 run review (status file, detection query, stale list) in plain words, shown to the owner before HVF is asked again.

## Failure guards

- Do not treat this file as a status report. Re-read the register and the critical path before acting.
- Do not apply a patch, move a file or record a default as an owner decision.
- Do not publish private data. The repository is public.
- Do not quote the statement "Commodities and EquityRisk moved together (+0.92)".
- Do not run a full test suite in the real repository without re-running the detection query afterwards.

## Inputs from Machine C (2026-12-11)

Machine C (research cut into typed highlight records) demonstrated 18 records from 3 real sources. 52 of the 90 landings go to Machine A: 14 work today, 3 sit unused, 35 need building (`data/private/machine-c/orchestration/machine-c-runs/runs-out/AGG/aggregate.json`, key `counts.landings_by_group_status`). No research changes a Machine A number today; the 22 market series read none. This section lists the research landing slots and complements the Machine C paragraph in section 7 (register read side, Slice 1, RM-14); it does not repeat it. Detail and file:line connection points: `HANDOVER_MACHINE_C_CONTINUATION_2026-12-11.md` section 7.1.

| Slot | Status | What it needs |
|---|---|---|
| A2 market-implied rate series | BUILD, 4 records | a feed (2-year yield, candidate at `configs/registry_120.yaml:291`; fed funds futures, OIS or SOFR); a fresh policy rate (DFF is one of the 9 frozen inputs, owner decision E8R); an ECB rate; your decision D1 on added indicators |
| A3 typed claim fields on the register item | BUILD, 12 records | the owner's default expiry rule (Machine C decision 1); new optional fields at `ipos/evidence/schemas.py:59-71`; this is the same work as research tracking Slice 1 (RM-14), so one session owns the register change |
| A1 watch threshold | UNUSED, 3 records | a reader for `target_threshold` (`ipos/evidence/schemas.py:70-71`); a 30-year yield series for one record |
| A4 scenario beside the computed stance | BUILD, 3 records | owner decisions: may a sourced view show as a labelled scenario beside the computed duration stance, never replacing it |
| A6, A7 confidence and contradiction | BUILD, 1 and 5 records | a register-reading helper in `ipos/aggregate/contradictions.py:31`; owner decisions on which stance counts as disagreeing |
| A9 event calendar | EXISTS; entries missing | owner-supplied dates after the last FOMC entry (2026-12-09), named policy events, earnings if wanted |
| A10 forecast scorecard | BUILD, 9 records | price history at the source date; a horizon; three owner decisions (default expiry, retroactive claims, size-less claims) |
| A8, A11 snapshot note, narration | EXISTS | nothing |

None of these Machine C decisions is answered; none of the defaults is a decision.
