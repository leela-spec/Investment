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
| DD-01 | Static self-contained HTML report is the primary view; no Streamlit, Plotly or similar in the weekly run | project decision D3, 2026-07 | [01_DECISION_ANALYSIS.md](../../../05_blueprint/01_DECISION_ANALYSIS.md) |
| DD-02 | No red-amber-green traffic lights; use continuous scores | master plan, 2026-07-19 | [00_MASTER_PLAN.md](../../../05_blueprint/00_MASTER_PLAN.md) |
| DD-03 | Level percentiles stay grey and are not direction-adjusted | dashboard audit, 2026-07-29 | [dashboard audit](../../../05_blueprint/research/2026-07-29_dashboard_visualization_audit.md) |
| DD-04 | Do not build a charting engine or a new index; reuse existing methods and tools | owner, 2026-12-10 | [dashboard-research-prompt.md](../research-pack/00_PROMPT.md) |
| DD-05 | The 9 placeholder inputs are acceptable for now and are noted as data to connect later | owner, 2026-12-10 | [findings.md](../findings.md#open-questions) (QA-A1) |
| DD-06 | Each of the 8 modules gets its own direction display in the report | owner request, 2026-12-10 | [task-spec.md](../task-spec.md) (T4) |

## Open

As of 2026-12-10 the owner has answered none of D1 to D6. D3 is not decided; the options are shown in [decision-d3-bands.html](../decision-d3-bands.html).

| ID | Open question | Default | Needed for |
|---|---|---|---|
| D1 | Which seminar indicators to add to the 22 | none, keep 22 | V3, playbook coverage |
| D2 | Playbook rules replace the module tilts or only annotate them | annotate only | V6 |
| D3 | Bands for sound, neutral, bad | modules and inputs: 40 and 60; combined budget shown against its own history (about 46.5 and 56.2). Recommended, not decided | V1, V2 |
| D4 | Which existing tool and which composite method to use | decided after the research result | all views |
| D5 | Time horizontal, score vertical | yes | all views |
| D6 | Rules module: severity weights and whether the stance is shown as three readings | low 1, med 2, high 3; three readings | V9 |

## Order of decisions

1. D5 and D3 now. They fix the axes and the meaning of color.
2. D4 after the deep research result.
3. D2 and D1 after the playbook shadow run ([06-playbook-role.md](06-playbook-role.md)).

## Failure guards

- Do not build a view before D5 and D3 are answered.
- Do not record an agent's recommendation as a decision.
- Do not change a made decision without a new row that names who changed it.
