---
type: Specification
id: CP-MA-E3
title: "Module history and per-module blocks"
description: "Critical-path step E3 of Machine A: Each of the 8 modules has full history and shows its own direction in the report."
epic_id: "no Epic yet"
critical: false
line: dashboard
tags: [ipos, machine-a, critical-path, dashboard]
status: draft
---

# E3 Module history and per-module blocks

## Goal

- [P0] Each of the 8 modules has full history and shows its own direction in the report.
- Done when: The report shows one block per module with score, 4- and 12-week change and members, and module history covers every stored week.

## Outputs

### Per-module direction blocks

| Field | Value |
|---|---|
| Output kind | Final · needs integration |
| What | Module and regime history for all weeks, and a report section. |
| In plain words | For each area (credit, rates, equity and so on) you see where it stands and which way it is moving. |
| Files | [Recomputed module history](../../../../docs/machine-a/research-pack/data/module_scores_weekly_260w_recomputed.csv)<br>[Views](../../../../docs/machine-a/dashboard/03-views-and-axes.md)<br>[Report code](../../../../ipos/report/html.py) |
| Sample | RatesLiquidity 28.0: -2.3 in 4 weeks, +1.5 in 12. EquityRisk 71.2: +0.6 in 4 weeks, -16.3 in 12. |
| Operator | 1. Open the new report and find the module blocks.<br>2. Check two modules against what you expect from the markets.<br>3. Say 'accept' or name the block that confuses you. |
| Done when | Eight blocks render from stored data. |
| Evidence | the report with the 8 blocks |
| Repository state | partly built |

## Relations

All relations are proposed. No OpenProject relation was read or written (`[OP-OFFLINE]`).

| Direction | Step | Kind | State |
|---|---|---|---|
| upstream | E1 Decide axes and bands | follows | proposed |
| downstream | E6 Dashboard prototype on stored history | follows | proposed |

## Next action and exit criteria

- Next action: Rebuild module and regime history from stored scores.
- Exit: The report shows one block per module with score, 4- and 12-week change and members, and module history covers every stored week.
- Estimate: 3 days [EST], not written to OpenProject.

## Failure guards

- Do not mark this step done without its evidence.
- Do not store a status in this file. The status comes from OpenProject once an Epic exists.
- Do not fill a missing sample with invented content.
