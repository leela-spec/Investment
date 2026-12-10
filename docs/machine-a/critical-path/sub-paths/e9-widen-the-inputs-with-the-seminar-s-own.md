---
type: Specification
id: CP-MA-E9
title: "Widen the inputs with the seminar's own indicators"
description: "Critical-path step E9 of Machine A: The top missing inputs are added to the registry, each verified against an independent source."
epic_id: "no Epic yet"
critical: true
line: playbook
tags: [ipos, machine-a, critical-path, playbook]
status: draft
---

# E9 Widen the inputs with the seminar's own indicators

## Goal

- [P0] The top missing inputs are added to the registry, each verified against an independent source.
- Done when: The new series appear in the weekly run and each matches an independent value.

## Outputs

### Extended registry

| Field | Value |
|---|---|
| Output kind | Final · needs integration |
| What | New registry entries, tests and a verification note per series. |
| In plain words | Rules that were blind (ISM, breadth, put/call, funding spreads) start to see data. |
| Files | [Candidate registry](../../../../configs/registry_120.yaml)<br>[Active registry](../../../../configs/registry.yaml) |
| Sample | The advisor refers to 63 series outside the 22; 60 of them are in the candidate registry. |
| Operator | 1. Pick the series to add from the ranked list (D1).<br>2. Spot-check two new series against a public source.<br>3. Say 'accept'. |
| Done when | Each new series matches an independent value. |
| Evidence | the verification note per series |
| Repository state | not started |

## Relations

All relations are proposed. No OpenProject relation was read or written (`[OP-OFFLINE]`).

| Direction | Step | Kind | State |
|---|---|---|---|
| upstream | E7 Playbook gate decision | follows | proposed |

## Next action and exit criteria

- Next action: Rank missing series by rules unlocked.
- Exit: The new series appear in the weekly run and each matches an independent value.
- Estimate: 5 days [EST], not written to OpenProject.

## Failure guards

- Do not mark this step done without its evidence.
- Do not store a status in this file. The status comes from OpenProject once an Epic exists.
- Do not fill a missing sample with invented content.
