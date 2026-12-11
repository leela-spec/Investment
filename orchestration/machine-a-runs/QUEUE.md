---
type: Register
id: IPOS-MA-QUEUE
title: "Machine A Goose run queue"
description: "Ordered run queue for Machine A infrastructure and operator dashboard work on the Leela API credits."
tags: [ipos, machine-a, queue, goose]
status: current
as_of: 2026-12-10
---

# Queue

Budget at start: about $39.8 left of $79.99 (chart-alerts $37.13 + Machine B $3.08 spent).

| Run | What | Writes | Depends | State | Cost |
|---|---|---|---|---|---|
| MA-00 | Smoke | runs-out/MA-00.report.md | - | done | 0.04 |
| MA-01 | Inventory: what is tracked over time (series, modules, regime, research items, snapshots, alerts) | docs/machine-a/operator/01-time-tracking-inventory.md | - | done: 27 objects, 7/11 link pairs, 14 gaps | 0.50 |
| MA-02 | E2 rule-to-source map | docs/machine-a/rule-map.csv, rule-map.md, analysis/build_rule_map.py | - | done: A7 B22 C28 D60 U9 (MA-10: A5, U11), 37 evaluable | 0.70 |
| MA-03 | E3 history layer: module, regime, budget history for every stored week; reproduces stored weeks | ipos/history/, tests/test_machine_a_history.py | - | done: 240 weeks, parity 7/11 (4 explained), tests 10/10 | 0.70 |
| MA-04 | Operator user stories: data through Machine A over time | docs/machine-a/operator/02-user-stories.md | MA-01 | done: 10 journeys, 32 stories (S1 21, S2 8, S3 3), 8 panels | 0.43 |
| MA-05 | Operator dashboard prototype (standalone, Plotly offline) | ipos/history/dashboard.py, data/exports/machine-a/ | MA-03, MA-04 | done: 8/8 panels, tests 25/25, 6.7 MB offline | 0.96 |
| MA-06 | Independent review of MA-03/MA-05 numbers | runs-out/MA-06.report.md | MA-05 | done: 0 blockers, 4 major, 9 minor, numbers 128/128, 5 screenshots | see RUNLOG |
| MA-07 | Research-over-time data layer (research items, watch items, weekly counts; no text) | ipos/history/research.py, tests | MA-03 | done: 4 research, 7 items, 45 weeks, tests 7/7; no item-to-module key exists | 0.29 |
| MA-08 | Rules over time, shadow only (which advisor rules fired per week, 240 weeks) | ipos/history/rules.py, tests | MA-03 | done: 240 weeks, 9/38/79 check, 39 rules ever fired, 42% hits read placeholders (48% after MA-10, RM-12 flag), tests 6/6 | 0.30 |
| MA-09 | Research tracking spec (module link, outcome, life cycle, claim store, intake health) | docs/machine-a/operator/03-research-tracking-spec.md | MA-04 | done: 10 fields, 3 logs, 4 slices; found register overwrite on re-ingest | see RUNLOG |
| MA-10 | Review fixes in data layers (per-week placeholder state, neutral research ids, week label, rules placeholder/data-gap flags, rule-map seminar quality) | ipos/history/{build,research,rules}.py, rule map | MA-06 | done: 7/7, tests 45/45, seminar 14 clean / 13 unverified / 2 contradicting, 0 leaks | 0.84 |
| MA-11 | Dashboard v2: review fixes M1, M4, m3-m9 + P9 rules over time + replay updates P3/P4 | ipos/history/dashboard.py, tests | MA-10 | done: 12/12, 9 panels, tests 56/56, 7.3 MB, 0 leaks | see RUNLOG |
| MA-13 | Owner decision sheet (12 open decisions, reply template) | docs/machine-a/operator/04-owner-decisions.md, owner-decisions.html | MA-10 | done: 12 decisions, first D3, D5, MAP | 0.43 |
| MA-14 | Draft weekly integration patch (not applied) | docs/machine-a/weekly-history-step.patch, .md | MA-11 | done: apply --check pass, live script unchanged | 0.15 |
| MA-12 | Operating files to current truth (critical path, dashboard state, handover, project state) | see prompt | MA-11, MA-13, MA-14 | done: critical path regenerated, 18 files, handover updated | 0.97 |
| MA-15 | Plain-language data-flow page (one Friday, one research e-mail, what works today) | docs/machine-a/operator/data-flow.html | MA-11 | done: data-flow.html | 0.62 |
| MA-16 | Consistency review across all Machine A outputs | runs-out/MA-16.report.md | MA-12, MA-15 | done: 22 findings, 0 broken links, 3 privacy hard hits in tests | 1.32 |

Total cost, 21 logged runs (MA-00 to MA-20, all rows of RUNLOG.md; MA-21 not yet logged): 13.48 USD, the sum of cost_usd in RUNLOG.md on 2026-12-10. About 26.3 of the starting 39.8 remain.
| MA-18 | Input availability: 9 placeholders and top missing inputs on public FRED CSV | docs/machine-a/input-availability.md | - | done: 9/9 placeholders reachable without key; OAS 3-year window | 0.24 |
| MA-17 | Apply MA-16 fixes and privacy sweep of all Machine A files | many, surgical | MA-16 | done: 21/21 applied, sweep 0 hits, tests 56/56 | 0.72 |
| MA-19 | Preserve public FRED data of the 9 series; real-data shadow history on a warehouse copy | data/exports/machine-a/{fred-public,shadow,history_real} | MA-18 | done: 9/9 preserved, live identical, real scaled 23.18 vs 26.92, warehouse unchanged | 0.57 |
| MA-20 | Dashboard: real-data shadow lines, P1 line, P10 placeholder bend panel | ipos/history/dashboard.py, tests | MA-19 | done: 6/6, tests 65/65, shadow 23.2 scaled on P1 | 0.64 |
| MA-21 | Operating files to current truth for MA-15..MA-20 (E8R decision, preservation, shadow) | handover, decisions, critical path | MA-20 | done: 13 decisions (E8R added), cp regenerated, handover current | 0.86 |
| MA-22 | Dashboard P11 index explorer (raw value + score per series, shadow for placeholders) | ipos/history/dashboard.py, tests | MA-20 | done: 22/22 series, 9 shadow, tests 73/73, 8.1 MB | 0.92 |
| MA-23 | Relations layer + P12 (rolling correlation, lead/lag, input divergence) | ipos/history/relations.py, dashboard | MA-22 | done: 3/3, tests 89/89, 8.4 MB; no module clearly leads the budget | 1.25 |
| MA-24 | Final independent review of v3 (P10-P12, shadow, relations) | runs-out/MA-24.report.md | MA-23 | done: 84/84 numbers; F1 blocker holiday-Friday stale vintage; F2 major | 1.33 |
| MA-25 | Holiday-Friday stale-vintage bug: root cause, failing test, DRAFT patch, proof on a warehouse copy | docs/machine-a/holiday-vintage-fix.{patch,md} | MA-24 | done: cause = synthetic-seed values under real vintage ids; patch passes apply --check; latest base 53.85 -> 51.75 with fix | 1.02 |
| MA-26 | Dashboard: MA-24 F2-F9 + interim artefact-week marks and P12 exclusion | ipos/history/{dashboard,relations}.py, tests | MA-24 | done: 9/9, 8 artefact weeks detected, tests 113/113 | 2.20 |
| MA-27 | Find the writer of synthetic-seed values under real vintage ids (read-only) | runs-out/MA-27.report.md | MA-25 | done: writer = archive replay by chain order (ipos/etl/base.py:130-139) + real vintage id (pull.py:197-199); 22 seed files in data/archive; recurs | 0.65 |
| MA-29 | DRAFT patch: archive replay by recency, seed guard, status line (not applied) | docs/machine-a/archive-replay-fix.{patch,md} | MA-27 | done: 12 new tests fail->pass, 56 existing unchanged, both patches apply, warehouse unchanged | 1.18 |
| MA-28 | Final docs: data-integrity note, decisions HVF/ARF/ARQ, critical path, findings ledger, handover | docs, handover | MA-29 | done: integrity note, 16 open decisions, cp regenerated, handover current | 1.75 |

Total after MA-28 (2026-12-11): 24.65 USD over 30 logged runs (sum of cost_usd in RUNLOG.md); about 15.1 of the 39.8 start budget remain. Next runs wait for owner decisions HVF, ARF, ARQ (apply after the 2026-12-11 run is reviewed).
