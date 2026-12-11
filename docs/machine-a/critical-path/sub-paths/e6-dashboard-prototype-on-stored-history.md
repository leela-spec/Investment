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

### Dashboard page, views V1 to V9

| Field | Value |
|---|---|
| Output kind | Final · needs integration |
| What | A page built with a free tool from stored data (Plotly in the prototype per RM-03; D4 not decided). |
| In plain words | The time charts, the heat strip of all inputs, the module panels, an explorer for one index and a view of which areas move together, with placeholder data clearly marked. |
| Files | [Dashboard page (local, git-ignored)](../../../../data/exports/machine-a/dashboard.html)<br>[Generator](../../../../ipos/history/dashboard.py)<br>[Dashboard tests](../../../../tests/test_machine_a_dashboard.py)<br>[Relations layer (P12)](../../../../ipos/history/relations.py)<br>[Relations tests](../../../../tests/test_machine_a_relations.py)<br>[Data-integrity note (artefact weeks)](../../../../docs/machine-a/data-integrity-2026-12-11.md)<br>[Operator user stories](../../../../docs/machine-a/operator/02-user-stories.md)<br>[Purpose and questions](../../../../docs/machine-a/dashboard/01-purpose.md)<br>[Views](../../../../docs/machine-a/dashboard/03-views-and-axes.md) |
| Sample | Prototype v3 with 12 panels (P1 to P12), one offline file of about 8.4 MB, built with Plotly under labelled defaults ('D3 default, not decided'). New since v2: P10 placeholder bend, P11 index explorer (raw value and score of one series, real-FRED shadow for the 9 placeholders, MA-22), P12 relations (which areas move together, which moved first, inputs furthest from their module, MA-23), and hatched artefact-week marks on P2, P3 and P11 for 8 holiday weeks with seed values under real vintage ids, which P12 leaves out of its statistics (MA-26). Review v3 (MA-24): 84 of 84 numbers match, 1 blocker (the artefact weeks, upstream of the dashboard) and 1 major, findings F2 to F9 fixed in MA-26; the artefact weeks stay marked until the holiday-vintage fix (HVF, open) is applied. Tests: 113 of 113 over the five history, relations and dashboard test files. |
| Operator | 1. Run: .venv\Scripts\python.exe -I -m ipos.history.dashboard, then open data/exports/machine-a/dashboard.html.<br>2. Answer the five questions of the purpose file without help.<br>3. Try P11 (pick one index, see its raw value and score) and P12 (which areas move together); read P12 only with the hatched artefact weeks in mind (data-integrity note).<br>4. Name anything you could not read. |
| Done when | You answered all five questions from the page. |
| Evidence | the page and your answers |
| Repository state | partly built |

## Relations

All relations are proposed. No OpenProject relation was read or written (`[OP-OFFLINE]`).

| Direction | Step | Kind | State |
|---|---|---|---|
| upstream | E3 Module history and per-module blocks | follows | proposed |
| upstream | E4 Dashboard research and tool decision | follows | proposed |
| upstream | E5 Rules shadow run and rules module | follows | proposed |

## Next action and exit criteria

- Next action: Owner reviews the prototype with the five questions; promotion waits for D3, D5 and D4.
- Exit: The owner answers Q1 to Q5 from the page in 30 seconds.
- Estimate: 5 days [EST], not written to OpenProject.

## Failure guards

- Do not mark this step done without its evidence.
- Do not store a status in this file. The status comes from OpenProject once an Epic exists.
- Do not fill a missing sample with invented content.
