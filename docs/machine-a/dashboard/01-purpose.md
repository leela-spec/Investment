---
type: Specification
id: DASH-PURPOSE
title: "Dashboard purpose and operator questions"
description: "States the decision the dashboard serves and the five questions the operator must answer from it in 30 seconds."
tags: [ipos, machine-a, dashboard, purpose]
status: draft
---

# Dashboard purpose

## Invariants

- [P0] Serve one decision: how much risk the portfolio carries this week.
- [P0] Answer "is the environment sound or bad" before anything else is shown.
- [P0] Name the cause of every verdict: which module and which input moved it.
- [P1] Show direction and level together. A level without direction hides a turn.
- [P1] Show how sure the system is: data freshness, placeholder status, confidence.

## Operator questions

Derived from the owner's request of 2026-12-10. The owner confirms or edits them.

| # | Operator question | Answered by view |
|---|---|---|
| Q1 | Is the environment sound or bad, overall and per area? | V1 |
| Q2 | Which areas drive that verdict? | V1, V4 |
| Q3 | Is each area improving or worsening, and how fast? | V2, V8 |
| Q4 | Do the areas agree, or do they diverge? | V3, V6 |
| Q5 | Can I trust this week's data? | V7 |

Views are defined in [03-views-and-axes.md](03-views-and-axes.md).

## Who reads it

- The owner, a private investor who is not a developer. He reads it weekly and decides by hand.
- Machine B receives the same numbers through the snapshot, not through the dashboard.

## Non-goals

- Trade signals or order tickets. The dashboard is information only.
- Predicting markets. It describes the environment.
- A new index. It reuses the existing score chain.

## Failure guards

- Do not add a chart that answers none of Q1 to Q5.
- Do not show a verdict without its cause and its data state.
- Do not use red-amber-green lights; use a continuous scale.
