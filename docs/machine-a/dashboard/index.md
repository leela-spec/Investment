---
okf_version: "0.2"
title: "Machine A dashboard: reasoning and design bundle"
description: "Routes every question about why the macro dashboard exists, what it must show, what exists today and what is decided."
tags: [ipos, machine-a, dashboard, index]
---

# Machine A dashboard bundle

Start here. This bundle records the reasoning behind the dashboard so a human or an agent can find any answer in one hop. Each file answers one question. Facts carry the command or file that produced them.

## Critical rules

- [P0] The dashboard answers one question: is the surrounding environment sound or bad, and why. Everything else is secondary ([DASH-PURPOSE](01-purpose.md)).
- [P0] Code computes every number. The dashboard only draws numbers that the pipeline stored ([DASH-MODEL](02-numbers-and-principles.md)).
- [P0] No custom charting engine. Reuse an existing library and an existing aggregation method ([DASH-DECISIONS](05-decisions.md)).
- [P0] Placeholder and stale data is always visible on screen, never hidden ([DASH-VIEWS](03-views-and-axes.md)).

## Where to find what

| Question | File |
|---|---|
| Why does the dashboard exist, and what must the operator be able to answer? | [01-purpose.md](01-purpose.md) |
| How are the numbers built, and why that way? | [02-numbers-and-principles.md](02-numbers-and-principles.md) |
| Which views are needed, what are the axes, and what does each show? | [03-views-and-axes.md](03-views-and-axes.md) |
| What exists today, how much history is there, what is missing? | [04-current-state-and-gaps.md](04-current-state-and-gaps.md) |
| What is decided, and what does the owner still have to decide? | [05-decisions.md](05-decisions.md) |
| Why add the playbook rules, and what would they change? | [06-playbook-role.md](06-playbook-role.md) |
| How do the active rules appear on the dashboard, and what is the rules stance? | [07-rules-view.md](07-rules-view.md) |
| Where are the sound, neutral and bad cut points shown? | [decision-d3-bands.html](../decision-d3-bands.html) |

## Evidence and neighbours

| What | Where |
|---|---|
| Formulas of score, budget, confidence, regime (single owner) | [01_METHOD_EXPLAINED.md](../research-pack/01_METHOD_EXPLAINED.md) |
| Deep research prompt and upload pack | [research-pack/](../research-pack/00_PROMPT.md), [research-pack.zip](../research-pack.zip) |
| Inventory of earlier dashboard work | [dashboard-prior-research.md](../dashboard-prior-research.md) |
| Task plan including the dashboard | [task-spec.md](../task-spec.md), [playbook-integration-plan.md](../playbook-integration-plan.md) |
| Evidence ledger of Machine A checks | [findings.md](../findings.md) |
| One-page picture of the playbook change | [playbook-value.html](../playbook-value.html) |
| History of this bundle | [log.md](log.md) |

## Failure guards

- Do not restate a formula here. Link its owner and keep one operative sentence.
- Do not mark a view "done" without opening it with real stored data.
- Do not hide a placeholder series to make a chart look clean.
