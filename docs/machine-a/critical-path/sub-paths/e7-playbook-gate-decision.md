---
type: Specification
id: CP-MA-E7
title: "Playbook gate decision"
description: "Critical-path step E7 of Machine A: The owner decides, on evidence, whether the rules only annotate the numbers, blend into them, or replace the t."
epic_id: "no Epic yet"
critical: true
line: playbook
tags: [ipos, machine-a, critical-path, playbook]
status: draft
---

# E7 Playbook gate decision

## Goal

- [P0] The owner decides, on evidence, whether the rules only annotate the numbers, blend into them, or replace the tilts.
- Done when: A decision record names the choice and cites the shadow run and the backtest.

## Outputs

### Annotate, blend or replace decision

| Field | Value |
|---|---|
| Output kind | Decision · needs operator |
| What | A decision entry (D2) with its evidence. |
| In plain words | You see whether the rules add anything the scores do not, and choose how far they influence the budget. |
| Files | [Playbook role](../../../../docs/machine-a/dashboard/06-playbook-role.md)<br>[Backtest engine](../../../../ipos/backtest/engine.py) |
| Sample | sample missing |
| Operator | 1. Read the one-page comparison of rule tilts and module tilts.<br>2. Read the backtest result.<br>3. Choose: annotate, blend or replace. |
| Done when | D2 is recorded as made. |
| Evidence | the decision entry with both results |
| Repository state | not started |

## Relations

All relations are proposed. No OpenProject relation was read or written (`[OP-OFFLINE]`).

| Direction | Step | Kind | State |
|---|---|---|---|
| upstream | E5 Rules shadow run and rules module | follows | proposed |
| upstream | E8 Connect real data for the 9 placeholder series | follows | proposed |
| downstream | E9 Widen the inputs with the seminar's own indicators | follows | proposed |

## Next action and exit criteria

- Next action: Compare rule and module tilts.
- Exit: A decision record names the choice and cites the shadow run and the backtest.
- Estimate: 2 days [EST], not written to OpenProject.

## Failure guards

- Do not mark this step done without its evidence.
- Do not store a status in this file. The status comes from OpenProject once an Epic exists.
- Do not fill a missing sample with invented content.
