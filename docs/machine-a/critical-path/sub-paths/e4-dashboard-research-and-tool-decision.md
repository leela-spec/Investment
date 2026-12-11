---
type: Specification
id: CP-MA-E4
title: "Dashboard research and tool decision"
description: "Critical-path step E4 of Machine A: The owner knows which existing method and free tool to use for the dashboard, from evidence."
epic_id: "no Epic yet"
critical: false
line: dashboard
tags: [ipos, machine-a, critical-path, dashboard]
status: draft
---

# E4 Dashboard research and tool decision

## Goal

- [P0] The owner knows which existing method and free tool to use for the dashboard, from evidence.
- Done when: The research memo exists in the repository and D4 is answered.

## Outputs

### Research memo and tool decision

| Field | Value |
|---|---|
| Output kind | Decision · needs operator |
| What | A memo of at most 6 pages and a decision entry (D4). |
| In plain words | A deep research tool reads the prompt pack and tells you how established indices show many indicators over time, and which free tool to use. |
| Files | [Research memo (received)](../../../../docs/machine-a/dashboard-research-memo-2026-12-10.md)<br>[Owner decision sheet](../../../../docs/machine-a/operator/04-owner-decisions.md)<br>[Prompt](../../../../docs/machine-a/research-pack/00_PROMPT.md)<br>[Upload zip](../../../../docs/machine-a/research-pack.zip) |
| Sample | Memo top three: 1 decomposition plus 8 small multiples, 2 shared-axis overlay plus dispersion strip, 3 snapshot plus budget ribbon. Tool: ECharts top pick, Plotly runner-up. The memo recommends; D4 is not decided. |
| Operator | 1. Open the memo and read the top-three table.<br>2. Pick one design, one tool and one scoring method, or leave D4 open (reply D4 on the owner decision sheet).<br>3. Check that the register shows your answer as a made decision. |
| Done when | The memo file exists and D4 is recorded. |
| Evidence | the memo and the D4 row |
| Repository state | partly built |

## Relations

All relations are proposed. No OpenProject relation was read or written (`[OP-OFFLINE]`).

| Direction | Step | Kind | State |
|---|---|---|---|
| downstream | E6 Dashboard prototype on stored history | follows | proposed |

## Next action and exit criteria

- Next action: Owner reads the memo and answers D4 (open).
- Exit: The research memo exists in the repository and D4 is answered.
- Estimate: 2 days [EST], not written to OpenProject.

## Failure guards

- Do not mark this step done without its evidence.
- Do not store a status in this file. The status comes from OpenProject once an Epic exists.
- Do not fill a missing sample with invented content.
