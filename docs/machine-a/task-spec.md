---
type: task-spec
title: Machine A task specification
description: "Answers: what must be done so that every market series is analysed through Machine A and the playbook, shown per module and over time, and handed to Machine B?"
tags: [ipos, machine-a, task-spec, dashboard, playbook]
timestamp: 2026-12-10
authority_tier: 3
status: draft
owner: machine-a
---

# Machine A task specification

Target behaviour is in [spec.md](spec.md). Evidence is in [findings.md](findings.md). This file says what to do next and in what order. Format: the six-field task contract (Goal, Input, Process, Skills, Output, Redraft) from Lila's [task-specification.md](../../../Leela-Cloud-2026/docs/apex/specs/execution-modes/task-specification.md).

## At a glance

| Field | In one line | Go to |
|---|---|---|
| Open | the five operator decisions D1 to D5 below | [Decisions](#operator-decisions) |
| Answers first | is the market-series analysis through the playbook done? Partly: the numbers are done, the playbook rules are not applied | [Answer](#answer-to-the-owners-question) |
| Owns | the plan for Machine A only | [Goal](#goal) |
| Does not own | Machine B's own rules; the fake-data fix, which is only noted | [Data to connect](#data-to-connect-later-not-blocking) |
| Build | `ipos/aggregate/`, `ipos/advisor/`, `ipos/report/`, `configs/` | [Input](#input) |
| Verified by | [series-trace.csv](series-trace.csv), generated read-only from the repo on 2026-12-10 | [Evidence](#answer-to-the-owners-question) |

## Answer to the owner's question

Question: are the 22 series analysed through Machine A and through the playbook, so that risk bucket, regime, tilts and confidence reach Machine B?

| Output | Computed from the 22 series? | Playbook rules applied? | Read by Machine B? |
|---|---|---|---|
| Risk budget | yes: scores, module means, times regime scaler ([modules.py](../../ipos/aggregate/modules.py)) | no | yes |
| Regime | yes, but from the S&P 500 alone, not from the 22 ([regime.py](../../ipos/aggregate/regime.py)) | the module `MARKET_CONDITIONS.md` is the source of the thresholds | yes (label and scaler) |
| Tilts (stance vector) | yes: (module score - 50) / 50 | no | yes, 6 of 8 dimensions |
| Confidence | yes: data freshness (60%) and score stability (40%), not rules | no | yes (below 50 stops buys) |
| Rule hits, 126 seminar rules and 44 process steps | built in [advisor/rule_engine.py](../../ipos/advisor/rule_engine.py) | built, tested, **never called by the weekly run** (no import outside `advisor/` and `backtest/`) | no |

Four facts that follow, each in [series-trace.csv](series-trace.csv):

- **The playbook only chooses narration text.** [ai/playbook.py](../../ipos/ai/playbook.py) picks which playbook module files go into the prompt bundle. It changes no number.
- **Most of the 22 do not come from the seminar.** Only 4 registry entries carry a seminar provenance (`extract_ref`: T10Y2Y, T10Y3M, WALCL, UMCSENT) and SPX is the seminar's reference index. Of the seminar's 34 indicators, 29 are not in the registry: technicals, ISM, CFTC positioning, AAII, put/call, CNN Fear and Greed, NAAIM, buybacks.
- **Machine B ignores two modules.** [decision.py](../../ipos/portfolio/decision.py) reads equity, duration, commodities, credit, growth and usd. Liquidity and Fundamentals reach B only through the risk budget and confidence.
- **Six of eight modules have no playbook link.** [modules.yaml](../../configs/modules.yaml) lists `playbook_refs` for EquityRisk and Credit only.

## Data to connect later, not blocking

The owner's ruling (2026-12-10): the 9 frozen series were placeholders to get a feeling and are not a problem now. They stay as a ledger so they are connected later.

| Series | Module | State | To connect |
|---|---|---|---|
| DFF, NFCI | RatesLiquidity | frozen 2026-07-17 | FRED key |
| DTWEXBGS | FX | frozen 2026-07-17 | FRED key |
| HY_OAS, IG_OAS | Credit | frozen 2026-07-17 | FRED key |
| WALCL, WRESBAL | Liquidity | frozen 2026-07-17 | FRED key |
| UMCSENT, ICSA | Fundamentals | frozen 2026-06-26 and 2026-07-17 | FRED key |

Consequence for every task below: tasks that need real module history for Credit, Liquidity, Fundamentals, FX and RatesLiquidity prototype with the data as it is and mark those modules "placeholder" on screen.

Critical path for these tasks: [critical-path/index.md](critical-path/index.md), page [critical-path.html](critical-path/visuals/critical-path.html).

## Goal

A weekly view in which every one of the 22 series is explained, per module and over time, and in which the owner can see whether the environment is sound or bad and why that reaches the portfolio.

### Tasks and subtasks

| Task | Subtasks | Done when |
|---|---|---|
| T1 Series to playbook map | T1.1 matrix of series, seminar indicator, playbook module, advisor rules, module, stance dimension, Machine B use (generated: [series-trace.csv](series-trace.csv)); T1.2 list the 29 seminar indicators that have no series; T1.3 owner picks which gaps to close from [registry_120.yaml](../../configs/registry_120.yaml) | the owner has seen the matrix and chosen D1 |
| T2 Apply the playbook rules (detailed plan: [playbook-integration-plan.md](playbook-integration-plan.md)) | T2.1 adapter that builds `AdvisorState` from `agg_module`, `fact_score`, `agg_regime`; T2.2 call `advise()` in the weekly run and store fired rules; T2.3 print the fired rules per module in the report; T2.4 owner decides whether advisor tilts replace or only annotate module tilts (D2) | a weekly report lists which seminar rules fired, from which series |
| T3 Explain every output | T3.1 per-series contribution to each module and to the risk budget (module level exists: "What moved the risk budget"); T3.2 confidence split into freshness and stability per module; T3.3 regime inputs shown as measurements next to the scaler | each of risk budget, regime, tilts, confidence has a "because" table traced to series |
| T4 Module sections | T4.1 one block per module: score, change over 1, 4 and 12 weeks, trend arrow, members with their own score and direction, a state label; T4.2 state bands agreed by the owner (D3) | all 8 modules show direction individually |
| T5 Dashboard over time | T5.1 deep research ([dashboard-research-prompt.md](dashboard-research-prompt.md)); T5.2 pick an existing tool and an existing composite method, no custom build (D4); T5.3 rebuild module and regime history for all weeks from the stored series scores (the database holds only 11 weeks of module history today; series scores exist for 240 to 2,971 weeks, and the 240-week history of the 9 frozen series is placeholder-based); T5.4 prototype on real stored history; T5.5 owner review | the owner can see, on one page, whether the environment is sound or bad and how modules develop together |
| T6 Housekeeping | T6.1 archive old and superseded files (briefed in [HANDOVER_ARCHIVE_SUPERSEDED_2026-12-10.md](../../HANDOVER_ARCHIVE_SUPERSEDED_2026-12-10.md), run by another AI); T6.2 commit the work | repo root shows only active handovers |
| T7 Later | the FRED key; weights and scaler review (QA-A4, QA-A5); fail-loud patch; fresh broker files | not blocking T1 to T5 |

## Input

- Repo files: [registry.yaml](../../configs/registry.yaml), [modules.yaml](../../configs/modules.yaml), [weights.yaml](../../configs/weights.yaml), [03_extract/](../../03_extract/indicators.jsonl), [04_playbook/modules/](../../04_playbook/modules/MARKET_CONDITIONS.md), [advisor/rule_engine.py](../../ipos/advisor/rule_engine.py), [decision.py](../../ipos/portfolio/decision.py), [ai/playbook.py](../../ipos/ai/playbook.py).
- Stored history: `fact_score`, `fact_feature`, `fact_weekly`, `agg_module`, `agg_regime` in `data/warehouse.duckdb` (read-only). The scale of the history is measured by the sub-agent in [dashboard-prior-research.md](dashboard-prior-research.md).
- Earlier work: the July 2026 [dashboard audit](../../05_blueprint/research/2026-07-29_dashboard_visualization_audit.md) (top chart picks already built; it deferred long history, regime persistence and rolling correlation), decision D3 in [01_DECISION_ANALYSIS.md](../../05_blueprint/01_DECISION_ANALYSIS.md) (static HTML over Streamlit), and [C7](../../05_blueprint/meso/C7_reporting_visualization.md). Full inventory: [dashboard-prior-research.md](dashboard-prior-research.md). Constraints carried over: static or light output, no traffic lights, level percentiles stay grey.
- Assumptions: time runs along the horizontal axis and the 0 to 100 score along the vertical axis (D5); higher score means more supportive of risk; the 22 series are the starting set.
- Excluded: Machine B and C changes, the FRED key, any new data source before D1.

## Process

- Facts come from code and database reads, one command per claim, as in the [findings](findings.md) ledger.
- Reasoning framework: dependency and critical-path ordering (T1 before T2, T3 and T4; T5.1 in parallel).
- Rule: no custom charting engine; reuse an existing library and an existing composite or index method.
- Rule: code computes every number; the LLM does not.

## Skills

- `qmd` for repo search; `dataviz` and `artifact-design` when a prototype page is built; none for T1 to T3.

## Output

| Task | Files |
|---|---|
| T1 | [series-trace.csv](series-trace.csv) (done), a gap list |
| T2 | `ipos/advisor/adapter.py`, a "rules fired" section in `report.md` and `report.html`, tests |
| T3 | "because" tables in the report |
| T4 | one module section per module in the report |
| T5 | [dashboard-research-prompt.md](dashboard-research-prompt.md), the owner's research result, then a prototype page |
| T6 | `archive/README.md` and the moved files |

## Redraft

A real row from [series-trace.csv](series-trace.csv), as the shape T1 delivers:

| Series | Module | Seminar source | Playbook | Advisor rules mention it | Machine B reads via |
|---|---|---|---|---|---|
| HY_OAS | Credit | none | SENTIMENT_POSITIONING | 19 | credit tilt |

A sketch of a T4 module block (illustrative, values are placeholders):

```
RatesLiquidity    score 28   direction: falling (-3 over 4 weeks)   state: adverse
  DGS10   11  falling     NFCI  35  flat (placeholder)     DFF  44  flat (placeholder)
  rules fired: none        confidence 64
```

## Operator decisions

| ID | Decision | Default if you do not decide |
|---|---|---|
| D1 | Which seminar indicators to add to the 22 (technicals, ISM, positioning, sentiment) | none: keep 22 |
| D2 | Advisor rules replace the module tilts, or only annotate them | annotate only |
| D3 | State bands for "sound, neutral, bad" | 60 and above supportive, 40 to 60 neutral, below 40 adverse |
| D4 | Which existing tool and method to use for the dashboard | decided after the research result |
| D5 | Time on the horizontal axis, score on the vertical axis | yes |
