---
type: Specification
id: CP-MA-E1
title: "Decide axes and bands"
description: "Critical-path step E1 of Machine A: The owner has chosen the sound/neutral/bad cut points and the chart axes, so no view is built on a guess. STAT."
epic_id: "no Epic yet"
critical: false
line: dashboard
tags: [ipos, machine-a, critical-path, dashboard]
status: draft
---

# E1 Decide axes and bands

## Goal

- [P0] The owner has chosen the sound/neutral/bad cut points and the chart axes, so no view is built on a guess. STATUS 2026-12-10: D3 and D5 are NOT decided; the owner has not answered.
- Done when: D3 and D5 appear under Made decisions in dashboard/05-decisions.md with the owner named.

## Outputs

### Decision record for D3 and D5

| Field | Value |
|---|---|
| Output kind | Decision · needs operator |
| What | A short entry in the decision register. |
| In plain words | You pick where 'bad', 'neutral' and 'sound' begin on the 0 to 100 scale, and confirm time runs left to right. |
| Files | [D3 bands page](../../../../docs/machine-a/decision-d3-bands.html)<br>[Decision register](../../../../docs/machine-a/dashboard/05-decisions.md)<br>[Owner decision sheet (all 16 open decisions)](../../../../docs/machine-a/operator/04-owner-decisions.md) |
| Sample | Option A, cut points 40 and 60: today 1 bad / 4 neutral / 3 sound; over all weeks 31% / 33% / 36%. |
| Operator | 1. Open the D3 bands page and look at the four options.<br>2. Reply with one line, for example: D3: A, budget own-history; D5: yes.<br>3. Check that the register shows your answer as a made decision. |
| Done when | Your answer is recorded under Made in the register. |
| Evidence | the register row with your answer |
| Repository state | partly built |

## Relations

All relations are proposed. No OpenProject relation was read or written (`[OP-OFFLINE]`).

| Direction | Step | Kind | State |
|---|---|---|---|
| downstream | E3 Module history and per-module blocks | follows | proposed |

## Next action and exit criteria

- Next action: Owner decides D3 and D5 (open).
- Exit: D3 and D5 appear under Made decisions in dashboard/05-decisions.md with the owner named.
- Estimate: 1 days [EST], not written to OpenProject.

## Failure guards

- Do not mark this step done without its evidence.
- Do not store a status in this file. The status comes from OpenProject once an Epic exists.
- Do not fill a missing sample with invented content.
