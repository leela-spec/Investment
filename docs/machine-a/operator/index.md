---
okf_version: "0.2"
type: Index
id: MA-OPS-INDEX
title: "Machine A operator bundle: tracking over time"
description: "Routes to the inventory of what IPOS stores over time and to the operator user stories that drive the dashboard prototype."
status: draft
as_of: 2026-12-11
tags: [ipos, machine-a, operator, index]
---

# Machine A operator bundle

- Purpose: answer how research, indices and watched items are tracked over time, and how the owner views all of it.
- The owner is a private investor who reads weekly and decides by hand; IPOS never trades.
- The inventory states what is stored with a date and what is missing (14 gaps).
- The stories turn that inventory into journeys, stories, three build slices and one panel spec.
- Slice 1 drives the dashboard prototype (MA-05); Slices 2 and 3 drive later data additions and owner decisions.

## Where to find what

| Question | File |
|---|---|
| What does IPOS store with a date, how far back, and what links to what? | [01-time-tracking-inventory.md](01-time-tracking-inventory.md) |
| Which operator journeys and stories exist, in which build order, on which panel? | [02-user-stories.md](02-user-stories.md) |
| Which fields, mapping, life-cycle rules, read-side columns and slices track research over time (Slice 2 spec)? | [03-research-tracking-spec.md](03-research-tracking-spec.md) |
| Why the dashboard exists, its views, axes and open decisions D1-D6? | [../dashboard/index.md](../dashboard/index.md) |
| Which design options and chart-to-data mapping were researched? | [../dashboard-research-memo-2026-12-10.md](../dashboard-research-memo-2026-12-10.md) |
| What is wrong with some stored weekly values (seed data stored as real data), since when, how much it moves the numbers, and the owner actions HVF, ARF and ARQ? Read first. | [../data-integrity-2026-12-11.md](../data-integrity-2026-12-11.md) |
| Which open owner decisions wait for a one-line answer, in which order, with one reply template? | [04-owner-decisions.md](04-owner-decisions.md), [owner-decisions.html](owner-decisions.html) |
| How does one week of data and research move through Machine A, and where do I see each step on the dashboard? | [data-flow.html](data-flow.html) |
| Do the 9 placeholder series and the top missing inputs exist at their public source, how far back, and is a key needed? | [../input-availability.md](../input-availability.md) |
| What would the budget be with real data for the 9 placeholders (real-data shadow, not used)? | Local file `data/exports/machine-a/history_real/compare.csv` (156 weeks, not in git); shown on dashboard panels P1 to P3 and P10. Latest week 2026-12-04: scaled budget 23.18 with real data against 26.92 with placeholders. |
