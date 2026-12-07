---
type: feature-spec
title: Machine A — market data to risk budget
description: "Answers: how much risk should the portfolio carry this week, according to 22 fixed market measurements?"
tags: [ipos, machine-a, feature, risk-budget]
timestamp: 2026-12-07
authority_tier: 2
status: draft
owner: machine-a
baseline_ids: []
---

# Machine A — SSOT

## At a glance

This head is an index. Each row says what the chapter answers; open it when you need that.

**Purpose:** Machine A turns 22 fixed market measurements into one weekly number, the risk budget (0 to 100), plus a stance vector and a confidence. It never decides what to buy or sell, and it never lets an LLM touch a number.

| Field | In one line | Go to |
|---|---|---|
| Open | 9 of 22 inputs are frozen July placeholders, 51% of the budget's weight rests on them; the safety net for this case is bypassed; the status file says OK while the run says DEGRADED; module weights and regime scaler are unreviewed defaults | [findings.md](findings.md#open-questions) |
| User stories | the owner gets one repeatable Friday number instead of watching 22 charts; that number sizes the portfolio in Machine B | [US-06 and US-07](../../06_modular_pipeline_alignment/00_INDEX.md#5-the-12-user-stories-summary), [master plan](../../05_blueprint/00_MASTER_PLAN.md) |
| Owns | the indicator registry, the pull and fallback chain, the scoring math, the regime label, the risk budget, `snapshot.json` and the report | [Responsibility](#responsibility-and-ownership), [registry](../../configs/registry.yaml) |
| Does not own | holdings and trades → Machine B (portfolio actions); research claims and alerts → Machine C; the wording of the narration → the LLM last mile | [Boundaries](#responsibility-and-ownership) |
| Neighbours | hands `agg_regime` + `agg_module` rows and `snapshot.json` to Machine B; receives nothing from B or C | [Interfaces](#interfaces) |
| Rules | 12 rules: code computes, never serve fake as real, fail loud, honest status | [Rules](#rules) |
| Build | `ipos/run.py`, `ipos/etl/`, `ipos/transforms/`, `ipos/aggregate/`, `ipos/export/`, `configs/` | [Build map](#build-map) |
| Verified by | `tests/test_scoring.py`, `test_regime.py`, `test_etl.py`, `test_failsafe.py`, `test_golden.py`; hand checks in the findings ledger | [evidence ledger](findings.md#evidence-ledger) |
| Contains | nothing; the picture is [overview.html](overview.html) | [overview.html](overview.html) |

## Responsibility and ownership

### Value, in plain words

- **The problem:** the owner cannot watch rates, credit, liquidity, dollar, stocks and commodities every week and combine them the same way each time.
- **The product:** one dial, 0 (hold almost no risk) to 100 (hold full risk), recomputed every Friday from the same 22 questions, scored against that series' own trailing history (2 to 3 years).
- **Where the value is:** the dial scales every position in Machine B's action matrix. A wrong dial changes real trims and buys, so the input data must be real.

### Owns

- The 22 measurements and where each comes from.
- The 0 to 100 score of each measurement.
- The 8 module scores, the stance tilts and the blended base budget.
- The regime label (CHOPPY, TRENDY, MOMENTUM, UNCERTAIN) and its scaler.
- The weekly files: `snapshot.json`, `report.md`, `report.html`, `prompt_bundle.md`.

### Does not own

- Holdings, targets, trims, order tickets → Machine B.
- Research emails, claims, the watch register → Machine C.
- The narration text → the LLM, which only reads the finished snapshot.

## Assumptions

Each assumption is stated by design. The check against reality is in the findings file.

| # | Assumption | Check |
|---|---|---|
| 1 | The 22 measurements are the right and sufficient picture of macro risk. | [none, design choice from the seminar](findings.md#evidence-ledger) |
| 2 | A free data source delivers each measurement every week. | [E1, E2](findings.md#evidence-ledger) |
| 3 | A score against the series' own history says "good or bad for risk" regardless of level. | [E6](findings.md#evidence-ledger) |
| 4 | All 8 modules deserve the same weight (12.5% each). | [QA-A4](findings.md#open-questions) |
| 5 | One regime label, from S&P 500 weekly closes, may halve or keep the budget. | [E7, QA-A5](findings.md#evidence-ledger) |
| 6 | A stale series is harmless because its confidence is lowered. | [E3](findings.md#evidence-ledger) |
| 7 | A critical series that fails stops the export. | [E4](findings.md#evidence-ledger) |

## Interfaces

### In

| What | From | Form |
|---|---|---|
| 22 measurements | FRED, Yahoo, US Treasury, Stooq (blocked), manual CSV | `configs/registry.yaml`, one fallback chain per series |
| FRED key | the operator's environment variable `FRED_API_KEY` | free key; the operator sets it, never an agent |
| Last run's archive | `data/archive/<source>/<series>/<date>.parquet` | replayed when every live source fails |

### Out

| What | To | Form |
|---|---|---|
| Risk budget, regime, confidence | Machine B | DuckDB tables `agg_regime`, `agg_module` in `data/warehouse.duckdb` |
| Weekly snapshot | Machine B, the LLM, the operator | `data/exports/snapshots/<friday>/snapshot.json` |
| Weekly report | the operator | `report.html`, `report.md`, `data/exports/latest.html` |
| Run health | the operator | `data/exports/automation_status.json`, `logs/scheduled/run_<date>.log` |

## Behaviours

The weekly run is `run_weekly` in [`ipos/run.py`](../../ipos/run.py). Machine A is stages 1 to 6 plus export.

| # | Step | What happens | Code |
|---|---|---|---|
| 1 | Pull | each of the 22 series tries its sources in order, archives the answer | [`ipos/etl/pull.py`](../../ipos/etl/pull.py), [`base.py`](../../ipos/etl/base.py) |
| 2 | Canonical week | the last value on or before each Friday | [`ipos/transforms/run.py`](../../ipos/transforms/run.py) |
| 3 | Score | percentile, z-score with tanh, or band, 0 to 100, inverted where high is bad | [`scoring.py`](../../ipos/transforms/scoring.py) |
| 4 | Regime | 16 weekly S&P 500 closes give efficiency ratio and overlap; the label sets a scaler | [`regime.py`](../../ipos/aggregate/regime.py) |
| 5 | Aggregate | weighted mean to 8 module scores, equal-weight mean to the base budget, times the scaler | [`modules.py`](../../ipos/aggregate/modules.py), [`weights.yaml`](../../configs/weights.yaml) |
| 6 | Contradictions | YAML predicates flag signals that disagree | [`contradictions.py`](../../ipos/aggregate/contradictions.py) |
| 7 | Export | snapshot, report, prompt bundle; an LLM may narrate last | [`ipos/export/`](../../ipos/export/snapshot.py), [`ipos/ai/bundle.py`](../../ipos/ai/bundle.py) |

## Rules

- **[P0] Code computes:** every number comes from deterministic code; the LLM reads the finished snapshot and writes words only.
- **[P0] Real or absent:** a value shown as current is read from a live source in this run, or it is marked as not current.
- **[P0] Never re-label:** archive replay never receives a new vintage name; it keeps the date it was really observed.
- **[P0] Synthetic stays out:** data generated by `--seed-offline` never enters the real warehouse or the real archive.
- **[P0] Fail loud:** a critical series with no real current value aborts the export and keeps the last good snapshot.
- **[P0] Honest status:** `automation_status.json` reads DEGRADED whenever the run says DEGRADED.
- **[P1] Show the fake share:** the report states how many series and what share of the budget's weight come from stale data.
- **[P1] Key by the operator:** an agent never reads or types `FRED_API_KEY`; the operator sets it.
- **[P1] One source of weights:** module weights live in `configs/weights.yaml` only.
- **[P1] Reproducible:** a fixed `as_of` date gives byte-identical scores.
- **[P2] Regime visible:** the report shows the raw regime measurements next to the scaler.
- **[P3] Breadth later:** widening from 22 to 60 indicators waits until all 22 are real.

## Build map

| What | Path |
|---|---|
| Entry point | [`ipos/run.py`](../../ipos/run.py), [`ipos/cli.py`](../../ipos/cli.py) |
| Scheduler | [`scripts/register_scheduler.ps1`](../../scripts/register_scheduler.ps1), [`scripts/run_pipeline_automated.ps1`](../../scripts/run_pipeline_automated.ps1) |
| Config | [`registry.yaml`](../../configs/registry.yaml), [`weights.yaml`](../../configs/weights.yaml), [`modules.yaml`](../../configs/modules.yaml), [`scoring_defaults.yaml`](../../configs/scoring_defaults.yaml) |
| Connectors | [`fred.py`](../../ipos/etl/fred.py), [`yahoo.py`](../../ipos/etl/yahoo.py), [`ustreasury.py`](../../ipos/etl/ustreasury.py), [`fixtures.py`](../../ipos/etl/fixtures.py) |
| Known bug class | [`scripts/purge_synthetic.py`](../../scripts/purge_synthetic.py) |
| Older plans | [`C2 ingestion`](../../05_blueprint/meso/C2_ingestion_connectors.md), [`C3 scoring`](../../05_blueprint/meso/C3_transform_scoring.md), [`C4 regime`](../../05_blueprint/meso/C4_regime_aggregation.md), [`C8 operations`](../../05_blueprint/meso/C8_automation_operations.md) |
