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
| Files | [History builder](../../../../ipos/history/build.py)<br>[History tests](../../../../tests/test_machine_a_history.py)<br>[Draft weekly patch (not applied)](../../../../docs/machine-a/weekly-history-step.patch)<br>[Weekly patch notes](../../../../docs/machine-a/weekly-history-step.md)<br>[History tables (local, git-ignored)](../../../../data/exports/machine-a/history/module_history.csv)<br>[Data-integrity note (HVF changes these numbers)](../../../../docs/machine-a/data-integrity-2026-12-11.md)<br>[Views](../../../../docs/machine-a/dashboard/03-views-and-axes.md)<br>[Report code](../../../../ipos/report/html.py) |
| Sample | 240 weeks of module, regime and budget history rebuilt from stored scores, with 4- and 12-week changes. An independent recomputation matched 128 of 128 checks. 4 stored weeks differ from the recomputed value and are flagged. Data integrity (MA-24, MA-25): 8 holiday-Friday weeks hold seed values under real vintage ids; the holiday-vintage fix (HVF, draft, not applied) would shift 239 of the 240 history budgets and the latest base budget from 53.85 to 51.75. The dashboard hatches the 8 weeks. |
| Operator | 1. Open the dashboard (data/exports/machine-a/dashboard.html) and read the 8 module panels.<br>2. Check two modules against what you expect from the markets.<br>3. Say 'accept' or name the block that confuses you. |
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

- Next action: After the 2026-12-11 Friday run reads OK or DEGRADED and the owner agrees, apply the draft weekly patch; the owner answers HVF first (history values change).
- Exit: The report shows one block per module with score, 4- and 12-week change and members, and module history covers every stored week.
- Estimate: 3 days [EST], not written to OpenProject.

## Failure guards

- Do not mark this step done without its evidence.
- Do not store a status in this file. The status comes from OpenProject once an Epic exists.
- Do not fill a missing sample with invented content.
