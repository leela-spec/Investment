---
type: task-spec
title: Plan to integrate the playbook into the evaluation of the 22 inputs
description: "Answers: in which steps, with which gates, does the seminar playbook become part of how Machine A evaluates the 22 inputs, without breaking the numbers that already work?"
tags: [ipos, machine-a, playbook, advisor, integration-plan]
timestamp: 2026-12-10
authority_tier: 3
status: draft
owner: machine-a
---

# Plan: integrating the playbook into the evaluation of the 22 inputs

Part of [task-spec.md](task-spec.md), task T2. Nothing in this plan is built yet. Facts below were measured on 2026-12-10 with read-only runs; the commands are named in each row.

## At a glance

| Field | In one line | Go to |
|---|---|---|
| Open | decisions D2 (annotate or replace), D1 (which inputs to add), and sign-off of the rule list | [Decisions](#decisions-for-the-owner) |
| Starting point | the numbers come from scoring only; the playbook rules exist as code but never run | [Where we start](#where-we-start) |
| Approach | shadow first: run the rules next to the numbers, show both, change nothing until the owner has seen them | [Phases](#phases) |
| Does not own | Machine B's use of the result | [Phase 7](#phases) |
| Method background | how risk budget and confidence were designed | [01_METHOD_EXPLAINED.md](research-pack/01_METHOD_EXPLAINED.md) |

## Where we start

Three different things are called "the playbook". They are not the same.

| Name | What it is | Where | Used by the weekly run? |
|---|---|---|---|
| Seminar extract | 34 indicators, 126 rules (57 process, 27 portfolio, 23 module, 19 indicator), 44 process steps, taken from a seminar | [03_extract/](../../03_extract/rules.jsonl) | no |
| Playbook modules | 10 markdown modules (regime, stops, sentiment, execution, drawdown governor, technicals) | [04_playbook/modules/](../../04_playbook/modules/MARKET_CONDITIONS.md) | only `MARKET_CONDITIONS` (regime thresholds) and as narration text |
| Advisor | `R001` to `R126`, 126 macro rule functions in 8 rulebooks (Equity, Rates, Macro, Credit, Liquidity, FX, Positioning, Commodities) | [advisor/rule_engine.py](../../ipos/advisor/rule_engine.py) | no |

Facts from a read-only shadow run of the advisor on the 2026-12-04 state (script in the scratchpad, reads the warehouse with `read_only=True`):

| Measure | Value |
|---|---|
| Advisor rules | 126 |
| Fired | 9 (3 high severity) |
| Evaluated and false | 38 |
| Cannot run because a needed series is not among the 22 | 79 |
| Series the advisor code refers to | 84; 21 of the 22 registry series, 63 not in the registry |
| Of those 63, present in the candidate registry | 60 ([registry_120.yaml](../../configs/registry_120.yaml)) |
| Advisor posture | HEDGED |

| Stance | Module tilt (reported) | Advisor tilt (shadow) |
|---|---|---|
| equity | +0.42 | +0.01 |
| duration | -0.44 | -0.18 |
| credit | -0.05 | -0.25 |
| commodities | +0.43 | +0.20 |
| growth | +0.15 | +0.12 |
| usd | -0.18 | -0.08 |

Reading: the playbook-style rules would change the picture materially (equity from clearly positive to flat, credit from flat to negative). Only 47 of 126 rules can run on today's 22 inputs. Nine inputs are placeholders, and the advisor refers to HY_OAS in 16 places, so these shadow results are indicative only.

Three problems to resolve before anything is wired:

- **Provenance is not established.** The advisor's header says its 126 rules map 1:1 to the seminar text. The advisor uses ids `R001` to `R126` in macro rulebooks, while the seminar's 126 rules are mostly process (57) and portfolio (27) rules. The project's own earlier audit said explicit mappings to seminar rule ids were not established. I have not mapped them.
- **Double counting.** The advisor seeds its tilts from the same module scores, then adds rule adjustments from the same indicator scores.
- **Coverage.** A rule that cannot run is silently skipped. A report that shows "9 fired" without "79 not evaluated" overstates what the rules say.

## Principles

- The numbers stay computed by code, and the rules stay deterministic.
- The playbook judges, the scores measure: rules read scores and values, they never replace the scoring.
- Every rule traces to a seminar source or is labelled as project-made.
- Shadow before effect: nothing changes the risk budget until the owner has seen both versions side by side.
- Coverage is always shown next to results (fired, false, not evaluated).

## Phases

| # | Phase | Work | Output | Gate | Who |
|---|---|---|---|---|---|
| P0 | Align | agree the three meanings of "playbook"; decide D2 default (annotate only) | decision recorded | owner answers D2 | owner |
| P1 | Provenance map | map each of `R001` to `R126` to a seminar rule id and page, or label it project-made; classify each: runs on the 22 now, needs new series, belongs to Machine B, technical | `rule-map.csv` with counts | owner sees the counts | agent |
| P2 | Series link | for each of the 22, record seminar indicator, applicable rules, direction and bands; compare registry bands with the seminar's | extends [series-trace.csv](series-trace.csv) | no band conflicts left unexplained | agent |
| P3 | Shadow run | adapter that builds the advisor state from the warehouse; run weekly and for every historical week; store per rule and week: fired, false or not evaluated | new table `rule_hit`, history of rule hits | advisor vs module tilt report reviewed by the owner | agent |
| P4 | Show it | per module block: rules fired, rules not evaluated and why; one coverage line | report section | owner reads one real week | agent |
| P5 | Decide use | with the P3 evidence and a backtest of the advisor overlay: annotate, blend or replace (D2) | decision record | owner signs the rule list | owner |
| P6 | Widen inputs | rank the missing series by how many rules each unlocks; add the top ones from the candidate registry after a free-source check | extended registry, tests | each new series verified against an independent source | agent, owner picks (D1) |
| P7 | Machine B seam | define what B receives (posture, tilts, fired rules); B's spec decides its use | seam note | B owner review | later |
| P8 | Governors | drawdown cap from the playbook module (NORMAL 100, CAUTION 70, RECOVERY 40, DEFENSIVE 25), needs portfolio state | planned, not built | after P5 | later |

Critical path: P1 then P3 then P5. P2 and P4 run beside P3. P6 can start after P1 shows which series unlock the most rules.

## What an agent can do alone

- P1, P2, P3 (shadow only), P4 (in a test copy of the report): read-only on the warehouse, new files only, no change to any existing number.
- Every step produces files the owner can open, and each phase ends at its gate before the next starts.

## What needs the owner

- D2 (annotate or replace), D1 (which inputs to add), the sign-off of the rule list at P5.
- The FRED key, which turns the 9 placeholders into real data. Shadow results before that are indicative only.

## Risks

| Risk | Effect | Counter |
|---|---|---|
| The rules are AI-written and their link to the seminar is unverified | wrong rules shape the budget | P1 provenance map; label project-made rules |
| Rules and module scores count the same signal twice | exaggerated tilts | P3 compares both; P5 chooses blend rules explicitly |
| 79 rules skipped | false sense of coverage | coverage line in every view |
| Placeholder inputs feed rules | rule hits not trustworthy | mark placeholder-based hits; revisit after the key |
| Golden snapshot tests pin today's output | tests fail on additive change | additive fields only, regenerate the golden once with the owner's OK |
| A backtest shows the rules add nothing | wasted integration | P5 gate stops before any effect on the budget |
