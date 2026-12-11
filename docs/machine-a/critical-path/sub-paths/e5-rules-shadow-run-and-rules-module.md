---
type: Specification
id: CP-MA-E5
title: "Rules shadow run and rules module"
description: "Critical-path step E5 of Machine A: The rules run beside the numbers every week and for all past weeks, and the rules module shows stance, danger ."
epic_id: "no Epic yet"
critical: true
line: playbook
tags: [ipos, machine-a, critical-path, playbook]
status: draft
---

# E5 Rules shadow run and rules module

## Goal

- [P0] The rules run beside the numbers every week and for all past weeks, and the rules module shows stance, danger and coverage.
- Done when: A rule-hit history exists, the module is in the report, and the owner has reviewed the fired rules.

## Outputs

### Rule hits and rules module

| Field | Value |
|---|---|
| Output kind | Draft · needs verification |
| What | A rule_hit table with weekly history and a report module. |
| In plain words | Every week you see which seminar rules are active, how strong the danger is, and how many rules could not be checked. |
| Files | [Shadow hit history builder](../../../../ipos/history/rules.py)<br>[Shadow hit tests](../../../../tests/test_machine_a_rules_history.py)<br>[Hits per rule and week (local, git-ignored)](../../../../data/exports/machine-a/history/rule_hits_history.csv)<br>[Module design](../../../../docs/machine-a/dashboard/07-rules-view.md)<br>[Picture](../../../../docs/machine-a/playbook-value.html)<br>[Plan](../../../../docs/machine-a/playbook-integration-plan.md) |
| Sample | Shadow hits stored for 240 weeks; 39 rules fired at least once. 2026-12-04 check: 126 rules, 9 fired, 38 false, 79 not evaluated. R092 is shown as a data gap, not a market hit. The rules do not change any number. |
| Operator | 1. Open panel P9 (rules over time) in the dashboard.<br>2. Read the fired rules and say which make sense (D2: annotate or replace).<br>3. Confirm the severity weights (D6). |
| Done when | Rule hits stored for all weeks and shown with coverage. |
| Evidence | the rule hit history and the report module |
| Repository state | partly built |

## Relations

All relations are proposed. No OpenProject relation was read or written (`[OP-OFFLINE]`).

| Direction | Step | Kind | State |
|---|---|---|---|
| upstream | E2 Map series to playbook and rule sources | follows | proposed |
| downstream | E7 Playbook gate decision | follows | proposed |
| downstream | E6 Dashboard prototype on stored history | follows | proposed |

## Next action and exit criteria

- Next action: Owner reads P9 and answers D2 and D6; the module follows.
- Exit: A rule-hit history exists, the module is in the report, and the owner has reviewed the fired rules.
- Estimate: 4 days [EST], not written to OpenProject.

## Failure guards

- Do not mark this step done without its evidence.
- Do not store a status in this file. The status comes from OpenProject once an Epic exists.
- Do not fill a missing sample with invented content.
