---
type: Reference
id: DASH-STATE
title: "Dashboard current state and gaps"
description: "Records what the report draws today, how much history is stored, and which views are missing, with the source of each fact."
tags: [ipos, machine-a, dashboard, state, gaps]
status: draft
---

# Current state and gaps

Measured 2026-12-10, updated 2026-12-11 after runs MA-01 to MA-29. Full inventory with file references: [dashboard-prior-research.md](../dashboard-prior-research.md).

## Invariants

- [P0] State claims carry their source. An unsourced claim is removed.
- [P1] This file holds current truth only. History goes to [log.md](log.md).

## What the report draws today

| Chart | Notes |
|---|---|
| Risk budget and confidence with sparklines | 11 weeks of stored history |
| Module contribution bars | change in base budget by module |
| Modules table, one sparkline per module | each sparkline scaled on its own, not comparable |
| Indicators table with percentile strips | |
| 22 indicators by 52 weeks score heatmap | the only shared-axis view of inputs |
| Regime map and regime timeline | 11 weeks |
| Contradiction strips, top movers | |

The report is plain inline SVG, no plotting library. Source: [html.py](../../../ipos/report/html.py), [charts.py](../../../ipos/report/charts.py). The weekly report is unchanged. A separate prototype (12 panels P1 to P12, Plotly, one offline file of 8.4 MB, local and git-ignored) exists beside it, see the next two sections.

## History available

| Item | Value | Command or source |
|---|---|---|
| Series score history | 2,971 weeks (S&P 500, from 1970) down to 240 weeks (from May 2022) for 9 series | read-only DuckDB count of `fact_score` per series |
| Stored module score history | 11 weeks (2026-07-17 to 2026-12-04) | `select count(distinct as_of_date) from agg_module` |
| Stored regime history | 11 weeks | same query on `agg_regime` |
| Module, regime and budget history (recomputed from stored series scores) | 240 weeks, 2022-05-06 to 2026-12-04; independent recomputation matched 128 of 128 checks; 7 of 11 stored weeks reproduce, the 4 that differ are flagged | `python -I -m ipos.history.build` writes `data/exports/machine-a/history/` (local, git-ignored): `module_history.csv`, `budget_history.csv`, `regime_history.csv`, `manifest.json`; [build.py](../../../ipos/history/build.py); [MA-06 report](../../../orchestration/machine-a-runs/runs-out/MA-06.report.md) |
| Research history | 4 research items (3 e-mail, 1 document), 7 watch items, 45 weeks; no item-to-module key exists | `python -I -m ipos.history.research`; [research.py](../../../ipos/history/research.py) |
| Shadow rule-hit history | 240 weeks, 39 rules fired at least once; shadow only, no number changes | `python -I -m ipos.history.rules`; [rules.py](../../../ipos/history/rules.py) |

Stored module and regime rows stay as published and are never overwritten. The 240 weeks of the 9 placeholder series are placeholder-based; every history view marks them.

## Closed in the prototype (not yet in the weekly report)

| Closed gap | Current truth | Evidence |
|---|---|---|
| No module or regime history beyond 11 weeks | 240 weeks | `data/exports/machine-a/history/manifest.json` (local); [test_machine_a_history.py](../../../tests/test_machine_a_history.py) |
| No shared-axis view of the 8 modules | P2 stacked contributions and P3 eight small multiples share one 0 to 100 axis | `data/exports/machine-a/dashboard.html` (local); [dashboard.py](../../../ipos/history/dashboard.py); render check in [MA-06 report](../../../orchestration/machine-a-runs/runs-out/MA-06.report.md), section R3 |
| No budget decomposition over time | P2 contribution bars by module and P4 lollipop against 4 weeks before | same page; `contrib_*` columns in `budget_history.csv` |
| No placeholder mark on screen | 9 series and 3 placeholder-only modules (Credit, Fundamentals, Liquidity) are marked in P1 to P5, P7, P8 | [MA-11 report](../../../orchestration/machine-a-runs/runs-out/MA-11.report.md), item 1; `tests/test_machine_a_dashboard.py` |
| No long-history view | P2 range buttons 52 weeks, 156 weeks, all 240 weeks | same page |
| No earlier research on how composites aggregate and display parts | memo received; D4 open | [memo](../dashboard-research-memo-2026-12-10.md) |
| No view of how far the 9 placeholders bend the numbers | P1 to P3 carry labelled real-FRED shadow lines (shadow only, not used); P10 shows the scaled-budget difference over 156 weeks and the weeks where a module tilt sign flips (142 of 156) | [MA-20 report](../../../orchestration/machine-a-runs/runs-out/MA-20.report.md), items 2 to 5 |
| No way to see one index over time | P11 index explorer: weekly raw value and score of one of the 22 series, shadow line for the 9 placeholders | [MA-22 report](../../../orchestration/machine-a-runs/runs-out/MA-22.report.md) |
| No view of which areas move together or first | P12 relations: module correlation heatmap, lead and lag against the base budget or the SPX score, inputs furthest from their module (`ipos/history/relations.py`) | [MA-23 report](../../../orchestration/machine-a-runs/runs-out/MA-23.report.md); [MA-26 report](../../../orchestration/machine-a-runs/runs-out/MA-26.report.md) |
| No mark for weeks with stale stored data | 8 artefact weeks (holiday Fridays) are hatched on P2, P3 and P11, flagged on P1 and left out of P12 statistics until HVF is decided | [MA-26 report](../../../orchestration/machine-a-runs/runs-out/MA-26.report.md); [data-integrity note](../data-integrity-2026-12-11.md) |

The prototype labels bands and axes "D3 default, not decided". D3, D4 and D5 stay open ([decision sheet](../operator/04-owner-decisions.md)).

## Gaps

| Gap | View |
|---|---|
| The weekly report has no per-module direction marker (the prototype P3 titles show 4-week and 12-week arrows) | V2 |
| The weekly report shows 22 inputs over 52 weeks only (the prototype P5 shows all 22 over time with a slider) | V3 |
| No recession shading | V4, V5 |
| No drill-down beyond the week selector of the prototype | all |
| The prototype is not in the weekly report; promotion waits for D3, D5 and D4 | all |
| The 8 artefact weeks stay in every stored number until HVF is decided (marks only, no repair) | V2, V4, V5, V7 |

## Failure guards

- Do not quote "weeks of history" without saying which table.
- Do not treat the 11 stored module weeks as the available history.
- Do not delete a gap from this list until the view is opened with real data. The closed gaps above were opened with real stored data in headless Edge (MA-06, MA-11).
