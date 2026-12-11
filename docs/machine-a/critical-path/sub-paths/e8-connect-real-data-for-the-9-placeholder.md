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
| What | A passing freshness check and a clean weekly run log. Facts of 2026-12-10: all 9 series download from FRED's public CSV without a key (9 of 9 reachable), but the weekly connector refuses to run without a key (ipos/etl/fred.py:24-26). FRED keeps only a rolling 3-year window of HY_OAS and IG_OAS (first date 2023-12-11); a dated copy of all 9 public CSVs is preserved locally. Real-data shadow (not used): on 2026-12-04 the scaled budget is 23.18 with real data against 26.92 with placeholders, Credit 47.4 against 13.5, and a module tilt sign differs in 142 of 156 weeks. Data integrity, 2026-12-11 (MA-24 to MA-29): the 9 placeholders are seed files replayed from data/archive when FRED fails without the key (ipos/etl/base.py:130-139), stored as real vintages. The same replay stored seed values for 22 series on 2026-10-02 and for T10Y3M on 2026-11-27 (the bad vintages), and it can recur on any normal Friday. The bad vintages put wrong values into 8 holiday-Friday weeks (hatched on the dashboard). Draft fixes, not applied: docs/machine-a/holiday-vintage-fix.patch (HVF; latest base budget 53.85 to 51.75) and docs/machine-a/archive-replay-fix.patch (ARF); owner data action ARQ: move the 13 non-FRED-only seed files out of data/archive. Plain-words note: docs/machine-a/data-integrity-2026-12-11.md. |
| In plain words | The 9 stand-in series are replaced by real FRED data, so every score rests on real numbers. The data itself needs no key at its source; only the current connector does. Two routes: set the key in the Friday task (planned), or add a no-key public-CSV fallback to the connector (decision E8R, open). Before that, the integrity note says what is wrong with some stored weekly values and in which order to act on HVF, ARF and ARQ (all open). |
| Files | [Data-integrity note (read first)](../../../../docs/machine-a/data-integrity-2026-12-11.md)<br>[Holiday-vintage fix, runbook (draft, not applied)](../../../../docs/machine-a/holiday-vintage-fix.md)<br>[Holiday-vintage fix, patch (draft, not applied)](../../../../docs/machine-a/holiday-vintage-fix.patch)<br>[Archive-replay fix, runbook (draft, not applied)](../../../../docs/machine-a/archive-replay-fix.md)<br>[Archive-replay fix, patch (draft, not applied)](../../../../docs/machine-a/archive-replay-fix.patch)<br>[Freshness check](../../../../docs/ipos-overview/check_freshness.py)<br>[Status fix](../../../../scripts/run_pipeline_automated.ps1)<br>[Findings](../../../../docs/machine-a/findings.md)<br>[Fail-loud draft patch (not applied)](../../../../docs/machine-a/qa-a3-draft.patch)<br>[Input availability of the 9 series (MA-18)](../../../../docs/machine-a/input-availability.md)<br>[FRED connector (key check at lines 24-26)](../../../../ipos/etl/fred.py)<br>[Owner decision sheet (E8R)](../../../../docs/machine-a/operator/04-owner-decisions.md)<br>[Real-data shadow comparison (local, git-ignored)](../../../../data/exports/machine-a/history_real/compare.csv)<br>[Preserved public CSVs of the 9 series (local, git-ignored)](../../../../data/exports/machine-a/fred-public/2026-12-10/manifest.json) |
| Sample | Freshness before: HY_OAS 2026-07-17 146 days STALE ... 9 of 22 series stale. Shadow 2026-12-04: scaled budget 23.18 with real data against 26.92 with placeholders; Credit 47.4 against 13.5. |
| Operator | 1. Read the data-integrity note first (docs/machine-a/data-integrity-2026-12-11.md), after the 2026-12-11 run is reviewed. Open on the decision sheet, defaults 'do not apply': HVF (apply the holiday-vintage fix, before 2026-12-25), ARF (apply the archive-replay fix), ARQ (move the 13 non-FRED-only seed files out of data/archive). Not decided.<br>2. Create a free FRED account and copy your API key (about 10 minutes).<br>3. Set the key as FRED_API_KEY in the environment the Friday task runs in. Do not send it to me.<br>4. After the next Friday run, run the freshness check and tell me the result.<br>5. Open decision E8R on the owner decision sheet: key in the Friday task (planned default) or a no-key public-CSV fallback in the connector (code change after the Friday run, reviewed). Not decided.<br>6. Keep a weekly copy of the HY_OAS and IG_OAS public CSVs (owner action A3 on the sheet); FRED drops the oldest weeks of their 3-year window. |
| Done when | check_freshness.py prints 0 of 22 stale. |
| Evidence | the freshness output and the run log |
| Repository state | not started |

## Relations

All relations are proposed. No OpenProject relation was read or written (`[OP-OFFLINE]`).

| Direction | Step | Kind | State |
|---|---|---|---|
| downstream | E7 Playbook gate decision | follows | proposed |

## Next action and exit criteria

- Next action: Owner reads the data-integrity note and answers HVF, ARF and ARQ after the 2026-12-11 run is reviewed (open); then the key (E8R open: key as planned, or a no-key public-CSV fallback).
- Exit: check_freshness.py reports 0 of 22 stale and the next scheduled run ends with status OK.
- Estimate: 2 days [EST], not written to OpenProject.

## Failure guards

- Do not mark this step done without its evidence.
- Do not store a status in this file. The status comes from OpenProject once an Epic exists.
- Do not fill a missing sample with invented content.
