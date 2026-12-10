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

- [P0] Machine A works and its arithmetic is verified. It lacks trusted inputs for 9 of 22 series, a dashboard over time, per-module direction and the playbook rules.
- [P0] The longest chain is E2 -> E5 -> E7 -> E9: 13 days [EST]. It ends with the decision on widening the inputs.
- [P0] Decision D3 (sound, neutral, bad cut points) and D5 (axes) are NOT decided as of 2026-12-10. E3 and E6 wait for them.
- [P0] The owner acts first on E1 (decide bands, 1 reply) and E8 (set the FRED key). Both can happen today. E4 (run the deep research) is next.

Page: [critical-path.html](visuals/critical-path.html). Dependency graph: [critical-path.mmd](visuals/critical-path.mmd).

## Steps

| Step | Line | Output | OpenProject | Repository state | Estimate [EST] | Next action | Critical |
|---|---|---|---|---|---|---|---|
| [E1](sub-paths/e1-decide-axes-and-bands.md) Decide axes and bands | Dashboard | Decision record for D3 and D5 | no Epic yet | partly built | 1 d | Owner decides D3 and D5 (open) | no |
| [E2](sub-paths/e2-map-series-to-playbook-and-rule-sources.md) Map series to playbook and rule sources | Playbook | Rule-to-source map | no Epic yet | partly built | 2 d | Extract rule ids, names and series each rule reads | yes |
| [E4](sub-paths/e4-dashboard-research-and-tool-decision.md) Dashboard research and tool decision | Dashboard | Research memo and tool decision | no Epic yet | partly built | 2 d | Run the research (owner) | no |
| [E8](sub-paths/e8-connect-real-data-for-the-9-placeholder.md) Connect real data for the 9 placeholder series | Real data | 22 of 22 series current | #230 [OP-OFFLINE] | not started | 2 d | Owner sets the key | no |
| [E3](sub-paths/e3-module-history-and-per-module-blocks.md) Module history and per-module blocks | Dashboard | Per-module direction blocks | no Epic yet | partly built | 3 d | Rebuild module and regime history from stored scores | no |
| [E5](sub-paths/e5-rules-shadow-run-and-rules-module.md) Rules shadow run and rules module | Playbook | Rule hits and rules module | no Epic yet | not started | 4 d | Adapter from stored scores to advisor state | yes |
| [E6](sub-paths/e6-dashboard-prototype-on-stored-history.md) Dashboard prototype on stored history | Dashboard | Dashboard page, views V1 to V8 | no Epic yet | not started | 5 d | Build V1, V2, V4 | no |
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
- Do not start E6 before E1 and E4 are decided.
- Do not wire the playbook into the budget before E7 passes.
