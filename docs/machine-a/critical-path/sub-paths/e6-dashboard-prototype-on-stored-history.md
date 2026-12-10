---
type: Specification
id: CP-MA-E6
title: "Dashboard prototype on stored history"
description: "Critical-path step E6 of Machine A: One page tells the owner whether the environment is sound or bad, per area, over time."
epic_id: "no Epic yet"
critical: false
line: dashboard
tags: [ipos, machine-a, critical-path, dashboard]
status: draft
---

# E6 Dashboard prototype on stored history

## Goal

- [P0] One page tells the owner whether the environment is sound or bad, per area, over time.
- Done when: The owner answers Q1 to Q5 from the page in 30 seconds.

## Outputs

### Dashboard page, views V1 to V8

| Field | Value |
|---|---|
| Output kind | Final · needs integration |
| What | A page built with the chosen free tool from stored data. |
| In plain words | The time charts, the heat strip of all inputs and the module panels, with placeholder data clearly marked. |
| Files | [Purpose and questions](../../../../docs/machine-a/dashboard/01-purpose.md)<br>[Views](../../../../docs/machine-a/dashboard/03-views-and-axes.md) |
| Sample | sample missing |
| Operator | 1. Open the page.<br>2. Answer the five questions of the purpose file without help.<br>3. Name anything you could not read. |
| Done when | You answered all five questions from the page. |
| Evidence | the page and your answers |
| Repository state | not started |

## Relations

All relations are proposed. No OpenProject relation was read or written (`[OP-OFFLINE]`).

| Direction | Step | Kind | State |
|---|---|---|---|
| upstream | E3 Module history and per-module blocks | follows | proposed |
| upstream | E4 Dashboard research and tool decision | follows | proposed |
| upstream | E5 Rules shadow run and rules module | follows | proposed |

## Next action and exit criteria

- Next action: Build V1, V2, V4.
- Exit: The owner answers Q1 to Q5 from the page in 30 seconds.
- Estimate: 5 days [EST], not written to OpenProject.

## Failure guards

- Do not mark this step done without its evidence.
- Do not store a status in this file. The status comes from OpenProject once an Epic exists.
- Do not fill a missing sample with invented content.
