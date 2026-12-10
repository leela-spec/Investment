---
type: Reference
id: DASH-STATE
title: "Dashboard current state and gaps"
description: "Records what the report draws today, how much history is stored, and which views are missing, with the source of each fact."
tags: [ipos, machine-a, dashboard, state, gaps]
status: draft
---

# Current state and gaps

Measured 2026-12-10. Full inventory with file references: [dashboard-prior-research.md](../dashboard-prior-research.md).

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

The report is plain inline SVG, no plotting library. Source: [html.py](../../../ipos/report/html.py), [charts.py](../../../ipos/report/charts.py).

## History available

| Item | Value | Command or source |
|---|---|---|
| Series score history | 2,971 weeks (S&P 500, from 1970) down to 240 weeks (from May 2022) for 9 series | read-only DuckDB count of `fact_score` per series |
| Module score history | 11 weeks (2026-07-17 to 2026-12-04) | `select count(distinct as_of_date) from agg_module` |
| Regime history | 11 weeks | same query on `agg_regime` |
| Recomputed module history | 240 weeks, 2021-12 to 2026-12 | [module_scores_weekly_260w_recomputed.csv](../research-pack/data/module_scores_weekly_260w_recomputed.csv) |

Module and regime history can be rebuilt for every week from the stored series scores. The 240 weeks of the 9 placeholder series are placeholder-based.

## Gaps

| Gap | View |
|---|---|
| No shared-axis view of the 8 modules | V1, V2 |
| No per-module direction marker | V2 |
| No view of how the 22 inputs move relative to each other beyond a 52-week heatmap | V3 |
| No budget decomposition over time | V4 |
| No long-history view, no recession shading | V4, V5 |
| No placeholder mark on screen | V7 |
| No drill-down | all |
| No earlier research on how established composites aggregate and display parts | research prompt |

## Failure guards

- Do not quote "weeks of history" without saying which table.
- Do not treat the 11 stored module weeks as the available history.
- Do not delete a gap from this list until the view is opened with real data.
