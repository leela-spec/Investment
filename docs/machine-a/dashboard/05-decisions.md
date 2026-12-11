---
type: Decision
id: DASH-DECISIONS
title: "Dashboard decisions made and open"
description: "Lists the decisions that bind the dashboard design and the questions the owner still has to answer, each with its source."
tags: [ipos, machine-a, dashboard, decisions]
status: draft
---

# Decisions

## Invariants

- [P0] A decision binds only when it names who decided it and where it was recorded.
- [P0] An open item keeps its default until the owner answers.

## Made

| ID | Decision | Decided by, when | Recorded in |
|---|---|---|---|
| DD-01 | Static self-contained HTML report is the primary view; no Streamlit, Plotly or similar in the weekly run | earlier project decision (2026-07; not the open dashboard D3) | [01_DECISION_ANALYSIS.md](../../../05_blueprint/01_DECISION_ANALYSIS.md) |
| DD-02 | No red-amber-green traffic lights; use continuous scores | master plan, 2026-07-19 | [00_MASTER_PLAN.md](../../../05_blueprint/00_MASTER_PLAN.md) |
| DD-03 | Level percentiles stay grey and are not direction-adjusted | dashboard audit, 2026-07-29 | [dashboard audit](../../../05_blueprint/research/2026-07-29_dashboard_visualization_audit.md) |
| DD-04 | Do not build a charting engine or a new index; reuse existing methods and tools | owner, 2026-12-10 | [dashboard-research-prompt.md](../research-pack/00_PROMPT.md) |
| DD-05 | The 9 placeholder inputs are acceptable for now and are noted as data to connect later | owner, 2026-12-10 | [findings.md](../findings.md#open-questions) (QA-A1) |
| DD-06 | Each of the 8 modules gets its own direction display in the report | owner request, 2026-12-10 | [task-spec.md](../task-spec.md) (T4) |

## Open

As of 2026-12-11 the owner has answered none of the 16 decisions on the [owner sheet](../operator/04-owner-decisions.md) (D1 to D6 and the ten rows added below). D3 is not decided; the options are shown in [decision-d3-bands.html](../decision-d3-bands.html). Every default below is shown as "default, not decided".

| ID | Open question | Default | Needed for |
|---|---|---|---|
| D1 | Which seminar indicators to add to the 22 | none, keep 22 | V3, playbook coverage |
| D2 | Playbook rules replace the module tilts or only annotate them | annotate only | V6 |
| D3 | Bands for sound, neutral, bad | modules and inputs: 40 and 60; combined budget shown against its own history (about 46.5 and 56.2). Recommended, not decided | V1, V2 |
| D4 | Which existing tool and which composite method to use | decided after the research result | all views |
| D5 | Time horizontal, score vertical | yes | all views |
| D6 | Rules module: severity weights and whether the stance is shown as three readings | low 1, med 2, high 3; three readings | V9 |
| HVF | Apply the draft holiday-vintage fix (`holiday-vintage-fix.patch`) | hold until the 2026-12-11 run is reviewed (default, not decided) | trustworthy history; E3, E6 numbers; ends the artefact-week marks. [sheet](../operator/04-owner-decisions.md) |
| ARF | Apply the draft archive-replay fix (`archive-replay-fix.patch`) | hold (default, not decided) | no new seed data stored as real. [sheet](../operator/04-owner-decisions.md) |
| ARQ | Move the 13 non-FRED-only seed files out of `data/archive/` (owner data action) | hold (default, not decided) | closes the replay path for the 13 series. [sheet](../operator/04-owner-decisions.md) |
| MAP | Accept the rule map counts | none; E2 stays open and E5 does not start (default, not decided) | E2, E5, E7, E9. [sheet](../operator/04-owner-decisions.md) |
| PH | How the 9 placeholders count in dispersion and the budget line | none recorded; the prototype marks them and draws a dotted live-only line (default, not decided) | P2, P3, P4. [sheet](../operator/04-owner-decisions.md) |
| HZ | Change horizon for direction marks: 1 week or 4 to 8 weeks | none recorded; the prototype shows 1w and 4w (default, not decided) | stance markers, contribution bars. [sheet](../operator/04-owner-decisions.md) |
| HIST | Accept recomputed history (240 weeks, 4 weeks flagged) or stored weeks only | recomputed weeks shown, 4 flagged, as orchestrator ruling RM-10 (default, not decided) | history views. [sheet](../operator/04-owner-decisions.md) |
| Q3 | Who picks module and outcome of a research item | code proposes, you confirm (default, not decided) | research tracking Slice 2. [sheet](../operator/04-owner-decisions.md) |
| Q4 | How a watch item is closed | you close by hand with a date and a code (default, not decided) | research tracking Slice 2. [sheet](../operator/04-owner-decisions.md) |
| E8R | How the 9 series get real data: key or no-key fallback | key, as planned (default, not decided) | E8. [sheet](../operator/04-owner-decisions.md) |

## Order of decisions

0. HVF, ARF and ARQ before the rest, after the 2026-12-11 run is reviewed: they change stored numbers or stop new bad data ([data-integrity-2026-12-11.md](../data-integrity-2026-12-11.md)).
1. D5 and D3 now. They fix the axes and the meaning of color. MAP follows with them on the longest chain; E8R, PH, HZ, HIST, Q3 and Q4 are listed in the open table with their gates.
2. D4 after the deep research result.
3. D2 and D1 after the playbook shadow run ([06-playbook-role.md](06-playbook-role.md)).

## Failure guards

- Do not build a view before D5 and D3 are answered.
- Do not record an agent's recommendation as a decision.
- Do not change a made decision without a new row that names who changed it.
