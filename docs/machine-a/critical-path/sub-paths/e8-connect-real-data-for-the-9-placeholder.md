---
type: Specification
id: CP-MA-E8
title: "Connect real data for the 9 placeholder series"
description: "Critical-path step E8 of Machine A: All 22 series carry real, current values, and the run status tells the truth."
epic_id: "#230 [OP-OFFLINE]"
critical: false
line: data
tags: [ipos, machine-a, critical-path, data]
status: draft
---

# E8 Connect real data for the 9 placeholder series

## Goal

- [P0] All 22 series carry real, current values, and the run status tells the truth.
- Done when: check_freshness.py reports 0 of 22 stale and the next scheduled run ends with status OK.

## Outputs

### 22 of 22 series current

| Field | Value |
|---|---|
| Output kind | Evidence · proof of done |
| What | A passing freshness check and a clean weekly run log. |
| In plain words | The 9 stand-in series are replaced by real FRED data, so every score rests on real numbers. |
| Files | [Freshness check](../../../../docs/ipos-overview/check_freshness.py)<br>[Status fix](../../../../scripts/run_pipeline_automated.ps1)<br>[Findings](../../../../docs/machine-a/findings.md)<br>[Fail-loud draft patch (not applied)](../../../../docs/machine-a/qa-a3-draft.patch) |
| Sample | HY_OAS 2026-07-17 146 days STALE ... 9 of 22 series stale. |
| Operator | 1. Create a free FRED account and copy your API key (about 10 minutes).<br>2. Set the key as FRED_API_KEY in the environment the Friday task runs in. Do not send it to me.<br>3. After the next Friday run, run the freshness check and tell me the result. |
| Done when | check_freshness.py prints 0 of 22 stale. |
| Evidence | the freshness output and the run log |
| Repository state | not started |

## Relations

All relations are proposed. No OpenProject relation was read or written (`[OP-OFFLINE]`).

| Direction | Step | Kind | State |
|---|---|---|---|
| downstream | E7 Playbook gate decision | follows | proposed |

## Next action and exit criteria

- Next action: Owner sets the key.
- Exit: check_freshness.py reports 0 of 22 stale and the next scheduled run ends with status OK.
- Estimate: 2 days [EST], not written to OpenProject.

## Failure guards

- Do not mark this step done without its evidence.
- Do not store a status in this file. The status comes from OpenProject once an Epic exists.
- Do not fill a missing sample with invented content.
