---
type: Specification
id: CP-MA-E2
title: "Map series to playbook and rule sources"
description: "Critical-path step E2 of Machine A: Every one of the 126 advisor rules is mapped to a seminar source or labelled project-made, and each of the 22 ."
epic_id: "no Epic yet"
critical: true
line: playbook
tags: [ipos, machine-a, critical-path, playbook]
status: draft
---

# E2 Map series to playbook and rule sources

## Goal

- [P0] Every one of the 126 advisor rules is mapped to a seminar source or labelled project-made, and each of the 22 series shows which rules read it.
- Done when: rule-map.csv exists with a bucket for all 126 rules and the owner has seen the counts.

## Outputs

### Rule-to-source map

| Field | Value |
|---|---|
| Output kind | Draft · needs verification |
| What | A CSV with one row per rule and one row per series. |
| In plain words | A table that says which rules come from your seminar, which are project-made, which can run on the 22 inputs and which need new inputs. |
| Files | [Rule map, one row per rule](../../../../docs/machine-a/rule-map.csv)<br>[Rule map, counts and reading](../../../../docs/machine-a/rule-map.md)<br>[Series map, one row per series](../../../../docs/machine-a/rule-map-series.csv)<br>[Builder script](../../../../docs/machine-a/analysis/build_rule_map.py)<br>[Series trace](../../../../docs/machine-a/series-trace.csv)<br>[Advisor code](../../../../ipos/advisor/rule_engine.py)<br>[Seminar rules](../../../../03_extract/rules.jsonl) |
| Sample | 126 rules: A 5, B 22, C 28, D 60, U 11. 29 cite a seminar rule (14 clean, 13 with unverified direction, 2 contradicting). 37 can run on the 22 inputs; 16 of those read a placeholder series. |
| Operator | 1. Open rule-map.md and read the counts at the top.<br>2. Decide which gaps matter (D1): keep 22 inputs, or add seminar indicators.<br>3. Reply MAP: accept, or name the rules you doubt (the owner decision sheet). |
| Done when | All 126 rules have a bucket and a source or the label project-made. |
| Evidence | rule-map.csv and a count per bucket |
| Repository state | built |

## Relations

All relations are proposed. No OpenProject relation was read or written (`[OP-OFFLINE]`).

| Direction | Step | Kind | State |
|---|---|---|---|
| downstream | E5 Rules shadow run and rules module | follows | proposed |

## Next action and exit criteria

- Next action: Owner sees the counts and answers MAP (open).
- Exit: rule-map.csv exists with a bucket for all 126 rules and the owner has seen the counts.
- Estimate: 2 days [EST], not written to OpenProject.

## Failure guards

- Do not mark this step done without its evidence.
- Do not store a status in this file. The status comes from OpenProject once an Epic exists.
- Do not fill a missing sample with invented content.
