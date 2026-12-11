---
okf_version: "0.2"
type: Specification
id: CP-MA-META
title: "Machine A critical path"
description: "Answers: where is Machine A, which steps remain, in which order, and what is the next action?"
tags: [ipos, machine-a, critical-path, meta]
status: draft
---

# Machine A critical path

## Position

- [P0] Machine A works and its arithmetic is verified. 9 of 22 series are still placeholders. Built on 2026-12-10 and not yet in the weekly report: module and regime history for 240 weeks (verified 128 of 128), the rule map, the shadow rule-hit history, the research history and a dashboard prototype (data/exports/machine-a/dashboard.html, local). The playbook rules change no number.
- [P0] The longest chain is E2 -> E5 -> E7 -> E9: 13 days [EST]. It ends with the decision on widening the inputs.
- [P0] The owner has answered none of the 16 open decisions as of 2026-12-11 ([decision sheet](../operator/04-owner-decisions.md)): D1 to D6, MAP, PH, HZ, HIST, Q3, Q4, E8R and, new, HVF, ARF and ARQ. The prototype shows labelled defaults, not decisions. E3 report integration and E6 promotion wait for D3, D5 and D4; E5 waits for D2 and D6; E2 closes when the owner answers MAP.
- [P0] Data integrity first (MA-24 to MA-29, [note](../data-integrity-2026-12-11.md)): seed values sit in the warehouse under real vintage ids because the archive replay serves seed files when live sources fail; 8 holiday-Friday weeks are wrong in the stored history and the same can recur on any normal Friday. Three open decisions, defaults "do not apply until the 2026-12-11 run is reviewed": HVF (holiday-vintage fix, before 2026-12-25), ARF (archive-replay fix), ARQ (move 13 seed files out of data/archive). They sit in E8 and touch E3 and E6 numbers. Nothing is applied.
- [P0] Then the owner answers D3, D5 and MAP in one reply, then D4. Setting the FRED key (E8) is an action, not a decision, and can happen today. How the 9 series get real data (the key, or a no-key fallback) is open as E8R on the sheet. A real-data shadow (not used) puts the latest scaled budget at 23.18 against 26.92 with placeholders.

Page: [critical-path.html](visuals/critical-path.html). Dependency graph: [critical-path.mmd](visuals/critical-path.mmd).

## Steps

| Step | Line | Output | OpenProject | Repository state | Estimate [EST] | Next action | Critical |
|---|---|---|---|---|---|---|---|
| [E1](sub-paths/e1-decide-axes-and-bands.md) Decide axes and bands | Dashboard | Decision record for D3 and D5 | no Epic yet | partly built | 1 d | Owner decides D3 and D5 (open) | no |
| [E2](sub-paths/e2-map-series-to-playbook-and-rule-sources.md) Map series to playbook and rule sources | Playbook | Rule-to-source map | no Epic yet | built | 2 d | Owner sees the counts and answers MAP (open) | yes |
| [E4](sub-paths/e4-dashboard-research-and-tool-decision.md) Dashboard research and tool decision | Dashboard | Research memo and tool decision | no Epic yet | partly built | 2 d | Owner reads the memo and answers D4 (open) | no |
| [E8](sub-paths/e8-connect-real-data-for-the-9-placeholder.md) Connect real data for the 9 placeholder series | Real data | 22 of 22 series current | #230 [OP-OFFLINE] | not started | 2 d | Owner reads the data-integrity note and answers HVF, ARF and ARQ after the 2026-12-11 run is reviewed (open); then the key (E8R open: key as planned, or a no-key public-CSV fallback) | no |
| [E3](sub-paths/e3-module-history-and-per-module-blocks.md) Module history and per-module blocks | Dashboard | Per-module direction blocks | no Epic yet | partly built | 3 d | After the 2026-12-11 Friday run reads OK or DEGRADED and the owner agrees, apply the draft weekly patch; the owner answers HVF first (history values change) | no |
| [E5](sub-paths/e5-rules-shadow-run-and-rules-module.md) Rules shadow run and rules module | Playbook | Rule hits and rules module | no Epic yet | partly built | 4 d | Owner reads P9 and answers D2 and D6; the module follows | yes |
| [E6](sub-paths/e6-dashboard-prototype-on-stored-history.md) Dashboard prototype on stored history | Dashboard | Dashboard page, views V1 to V9 | no Epic yet | partly built | 5 d | Owner reviews the prototype with the five questions; promotion waits for D3, D5 and D4 | no |
| [E7](sub-paths/e7-playbook-gate-decision.md) Playbook gate decision | Playbook | Annotate, blend or replace decision | no Epic yet | not started | 2 d | Compare rule and module tilts | yes |
| [E9](sub-paths/e9-widen-the-inputs-with-the-seminar-s-own.md) Widen the inputs with the seminar's own indicators | Playbook | Extended registry | no Epic yet | not started | 5 d | Rank missing series by rules unlocked | yes |

## Gates

| Gate | Opens when | Step |
|---|---|---|
| Design decided | D3, D5 and D4 are made | E1, E4 |
| Numbers trusted | 22 of 22 series current | E8 |
| Playbook gate | D2 decided on shadow and backtest evidence | E7 |

## Deviations from the Layer 0 specification

| Item | Reason |
|---|---|
| No OpenProject read or write | owner instruction on 2026-12-10; every row shows `no Epic yet` or `[OP-OFFLINE]` |
| Every connector is dashed | no relation is stored in OpenProject |
| Estimates tagged [EST] | no dates and no estimatedTime exist; they are the author's estimates |
| `layer0-export.json` not produced | no OpenProject ids to export |
| Verification game (L0-10) not played | draft; the owner reads the page first |

Specification: `apexai-os-meta/apex-meta/informatics/final/specs/critical-path-layer0/SPEC-LAYER0-CRITICAL-PATH.okf.md` (read-only, other repository).

## Failure guards

- Do not read this file as a status report. Status lives in OpenProject once Epics exist.
- Do not promote the E6 prototype into the weekly report before D3, D5 and D4 are decided.
- Do not wire the playbook into the budget before E7 passes.
