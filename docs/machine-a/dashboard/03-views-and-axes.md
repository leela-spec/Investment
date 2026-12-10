---
type: Specification
id: DASH-VIEWS
title: "Dashboard views and axes"
description: "Defines nine views, the question each answers, its axes, its data and why those axes were chosen."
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
| V1 Now | Q1, Q2 | the 8 modules | module score 0 to 100 | score on a continuous scale | `agg_module` | partial: bars exist, no shared band |
| V2 Module direction | Q3 | time, last 52 weeks | module score, one panel per module, same scale | direction arrow from 4-week and 12-week change | module scores per week | gap: 11 weeks stored, recompute needed |
| V3 Inputs relative to each other | Q4 | time | the 22 inputs grouped by module | score on a continuous scale (heat strip) | `fact_score` | partial: 22 by 52 weeks heatmap exists |
| V4 Budget decomposition | Q2 | time | base budget as stacked module contributions | one hue per module | module scores times weights | gap |
| V5 Regime and confidence | Q1, Q5 | time | shading under V4; confidence as opacity | regime label | `agg_regime` | partial: 11 weeks |
| V6 Contradictions and rules | Q4 | time | one row per contradiction or rule | severity | contradiction log, later rule hits | partial |
| V7 Data state | Q5 | the 22 inputs | age of last real observation | placeholder hatch, stale outline | warehouse freshness | partial |
| V9 Rules module | Q4, Q5 | the three readings and the fired rules | stance -100 to +100, danger flag, coverage | direction of pressure | rule hits per week (to build) | gap: [07-rules-view.md](07-rules-view.md) |
| V8 Module phase plot | Q3 | module score (level) | 4-week change in score (momentum) | module identity, tail of 8 weeks | module scores per week | gap |

The sources of the "state" column are in [04-current-state-and-gaps.md](04-current-state-and-gaps.md).

## Relative development of the inputs

- Heat strip (V3): all inputs on one grid, sorted by module, so rows that move together are visible.
- Divergence line: an input's score minus its module's score, over time.
- Rolling correlation between module scores: shows which areas move together.
- The research prompt asks for established methods for lead and lag ([00_PROMPT.md](../research-pack/00_PROMPT.md), question 5).

## Failure guards

- Do not give each module its own vertical scale. Comparison breaks.
- Do not scale each sparkline from its own minimum to maximum.
- Do not draw a view whose axes the reader cannot name in one sentence.
- Do not drop the placeholder mark to simplify a chart.
