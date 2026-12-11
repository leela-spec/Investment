---
type: Specification
id: DASH-VIEWS
title: "Dashboard views and axes"
description: "Defines nine views, the question each answers, its axes, its data and why those axes were chosen, with the prototype panel (P1 to P12) that shows each today."
tags: [ipos, machine-a, dashboard, views, axes]
status: draft
---

# Views and axes

## Invariants

- [P0] Every view has an explicit horizontal axis, vertical axis and color meaning.
- [P0] Time runs along the horizontal axis. The 0 to 100 score runs along the vertical axis (owner confirms in D5).
- [P0] All modules share one vertical scale in any view that compares them.
- [P1] Direction (change over 4 and 12 weeks) is shown next to level.
- [P1] Placeholder, stale and low-confidence data carry a visible mark.

## Why time horizontal, score vertical

- A trend is read left to right; a score is read up and down.
- A shared 0 to 100 vertical scale makes the 22 inputs and 8 modules directly comparable.
- Alternatives that use another horizontal axis exist and answer a different question: V8 puts the score level on the horizontal axis and the 4-week change on the vertical axis, so it shows level and direction in one point.

## View catalogue

| View | Operator question | Horizontal | Vertical | Color | Data (stored name) | State today |
|---|---|---|---|---|---|---|
| V1 Now | Q1, Q2 | the 8 modules | module score 0 to 100 | score on a continuous scale | `agg_module` | partial: P1 header strip and P3 latest-week titles; no shared band (D3 open) |
| V2 Module direction | Q3 | time, last 52 weeks | module score, one panel per module, same scale | direction arrow from 4-week and 12-week change | module scores per week | built in the prototype: P3 eight small multiples on one 0 to 100 axis, 240 weeks recomputed (11 stored); artefact weeks hatched |
| V3 Inputs relative to each other | Q4 | time | the 22 inputs grouped by module | score on a continuous scale (heat strip) | `fact_score` | built in the prototype: P5 heat strip of all 22 inputs and P11 index explorer (raw value and score of one series); the weekly report keeps the 22 by 52 weeks heatmap |
| V4 Budget decomposition | Q2 | time | base budget as stacked module contributions | one hue per module | module scores times weights | built in the prototype: P2 stacked contributions, P4 against 4 weeks before; gap in the weekly report |
| V5 Regime and confidence | Q1, Q5 | time | shading under V4; confidence as opacity | regime label | `agg_regime` | built in the prototype: P2 shading; 240 weeks recomputed, 11 stored |
| V6 Contradictions and rules | Q4 | time | one row per contradiction or rule | severity | contradiction log, later rule hits | partial: P9 shows shadow rule hits week by week (240 weeks); contradiction strips stay in the weekly report |
| V7 Data state | Q5 | the 22 inputs | age of last real observation | placeholder hatch, stale outline | warehouse freshness | partial: P7 data trust; artefact-week marks on P2, P3, P11 and a flag on P1 (8 holiday-Friday weeks) |
| V9 Rules module | Q4, Q5 | the three readings and the fired rules | stance -100 to +100, danger flag, coverage | direction of pressure | rule hits per week | partial: P9 shows hits; stance, danger flag and coverage wait for D6; design in [07-rules-view.md](07-rules-view.md) |
| V8 Module phase plot | Q3 | module score (level) | 4-week change in score (momentum) | module identity, tail of 8 weeks | module scores per week | gap |

The sources of the "state" column are in [04-current-state-and-gaps.md](04-current-state-and-gaps.md).

## Prototype panels today (12; labelled defaults, not in the weekly report)

| Panel | Shows | Evidence |
|---|---|---|
| P1 header strip | latest numbers, shadow line, artefact flag | `ipos/history/dashboard.py` docstring; [MA-20 report](../../../orchestration/machine-a-runs/runs-out/MA-20.report.md) |
| P2 budget over time | stacked contributions, regime shading, shadow lines, artefact marks | [MA-26 report](../../../orchestration/machine-a-runs/runs-out/MA-26.report.md) |
| P3 module small multiples | 8 modules on one axis, shadow dotted in 5 modules, artefact marks | same |
| P4 divergence and dispersion | change against 4 weeks before | [MA-11 report](../../../orchestration/machine-a-runs/runs-out/MA-11.report.md) |
| P5 heat strip | all 22 inputs over time | same |
| P6 research and watch lane | counts per week, ids only | [MA-07 report](../../../orchestration/machine-a-runs/runs-out/MA-07.report.md) |
| P7 data trust | placeholder and stale state | same as P1 |
| P8 week replay | a week selector that moves a marker across P2, P3, P5, P6, P9, P11 | [MA-11 report](../../../orchestration/machine-a-runs/runs-out/MA-11.report.md) |
| P9 playbook rules | shadow rule hits per week | [MA-11 report](../../../orchestration/machine-a-runs/runs-out/MA-11.report.md) |
| P10 placeholder bend | how far the 9 placeholders move the scaled budget and module tilt signs | [MA-20 report](../../../orchestration/machine-a-runs/runs-out/MA-20.report.md) |
| P11 index explorer | one series, raw value and score, shadow for the placeholders | [MA-22 report](../../../orchestration/machine-a-runs/runs-out/MA-22.report.md) |
| P12 relations | which areas move together or first; inputs furthest from their module; the 8 artefact weeks are excluded | [MA-23 report](../../../orchestration/machine-a-runs/runs-out/MA-23.report.md); [MA-26 report](../../../orchestration/machine-a-runs/runs-out/MA-26.report.md) |

## Relative development of the inputs

- Heat strip (V3): all inputs on one grid, sorted by module, so rows that move together are visible.
- Divergence line: an input's score minus its module's score, over time (built: P12 bars of inputs furthest from their module).
- Rolling correlation between module scores: shows which areas move together (built: P12).
- The research prompt asks for established methods for lead and lag ([00_PROMPT.md](../research-pack/00_PROMPT.md), question 5).

## Failure guards

- Do not give each module its own vertical scale. Comparison breaks.
- Do not scale each sparkline from its own minimum to maximum.
- Do not draw a view whose axes the reader cannot name in one sentence.
- Do not drop the placeholder mark to simplify a chart.
