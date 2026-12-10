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
| Files | [Prompt](../../../../docs/machine-a/research-pack/00_PROMPT.md)<br>[Upload zip](../../../../docs/machine-a/research-pack.zip)<br>[Pack file list](../../../../docs/machine-a/research-pack/README_FILES.md) |
| Sample | Question 2 of the prompt: How do established composites aggregate indicators? Cover NFCI, the St. Louis and Kansas City stress indexes, the OFR index, OECD CLI, CNN Fear and Greed ... |
| Operator | 1. Open your deep research tool and paste 00_PROMPT.md as the prompt.<br>2. Attach the zip file.<br>3. Save the result as a file in docs/machine-a/ and tell me its name.<br>4. Read the top-three table and pick one design (D4). |
| Done when | The memo file exists and D4 is recorded. |
| Evidence | the memo and the D4 row |
| Repository state | partly built |

## Relations

All relations are proposed. No OpenProject relation was read or written (`[OP-OFFLINE]`).

| Direction | Step | Kind | State |
|---|---|---|---|
| downstream | E6 Dashboard prototype on stored history | follows | proposed |

## Next action and exit criteria

- Next action: Run the research (owner).
- Exit: The research memo exists in the repository and D4 is answered.
- Estimate: 2 days [EST], not written to OpenProject.

## Failure guards

- Do not mark this step done without its evidence.
- Do not store a status in this file. The status comes from OpenProject once an Epic exists.
- Do not fill a missing sample with invented content.
