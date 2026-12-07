# Handover for the market assessment pipeline and report

This handover covers the existing path from market prices, yields and economic observations to the market assessment in the weekly report. Its purpose is to explain what the operator sees, where the numbers come from, and which parts are calculations versus investment-policy choices.

Repository: `C:/GitDev/Investment`. Branch of record: `main`. Inspection date: 5 November 2026.

The boundary ends at the market-assessment presentation. Broker imports, individual holdings, portfolio optimization, trade proposals, research ingestion, watch reminders and messaging are outside this handover. The shared weekly runner and report also contain those other functions; their presence does not make them dependencies of the numeric market assessment described here.

## Simple process map

```text
Market prices, yields and economic data
                  |
                  v
       Fetch, normalize and validate
                  |
                  v
     Save observations in local DuckDB
                  |
          +-------+--------------------+
          |                            |
          v                            v
 Weekly indicator values       S&P 500 price behavior
          |                            |
          v                            v
 Scores and confidence          Market regime
          |                            |
          v                            v
 Module scores and              Regime multiplier
 base market assessment                |
          +--------------+-------------+
                         v
          Proposed exposure setting
                         |
                         v
          Validated weekly snapshot
                         |
                         v
       Markdown and HTML market assessment
```

The operator receives a dated description of market conditions and the model's proposed level of caution. The scores are descriptive measures and configured policy inputs. They are not expected returns, probabilities of profit, or maximum-loss limits.

## How information enters and is saved

The weekly entry point is `ipos.cli.cmd_weekly`, which calls `ipos.run.run_weekly`. Without an explicit reporting date, the runner selects the most recent Friday. The CLI loads repository `.env` settings before invoking the runner; direct calls to the Python runner do not perform that CLI setup.

[`configs/registry.yaml`](configs/registry.yaml) defines the 22 active series, their ordered provider chains, frequency, scoring method, direction and module. Configured chains use FRED, Stooq, Yahoo, US Treasury and optional local CSVs. Different series have different provider coverage; the presence of a connector does not prove its current availability.

[`ipos/etl/pull.py`](ipos/etl/pull.py) calls the provider chain implemented in [`ipos/etl/base.py`](ipos/etl/base.py). A successful normalized pull is written to `data/archive/<source_type>/<series_id>/<pull_date>.parquet`. The pull orchestrator validates observations before loading them into DuckDB. The archive is written before that validation, so an archive file alone is not proof that the data passed validation.

If every live provider fails, the chain can reuse archived observations and mark the pull stale. If no usable data exists, it reports the series missing. A missing critical series stops snapshot/report export and preserves the previous output. A stale series is not equivalent to a missing critical series: stale inputs can continue through the assessment.

The database is `data/warehouse.duckdb`. Relevant tables are:

| Table | Role |
|---|---|
| `dim_series` | Registered series and their metadata |
| `fact_observation` | Observed values, observation dates and ingestion/vintage metadata |
| `fact_weekly` | Latest eligible observation for each reporting Friday |
| `fact_feature` | Changes, percentiles, Z-scores and trend features |
| `fact_score` | Indicator score, confidence and stale flag |
| `fact_ohlc` | Market open/high/low/close data used for regime features |
| `agg_module` | Module scores, confidence and directional tilts |
| `agg_regime` | Weekly regime, multiplier, overall confidence and scaled budget |
| `log_contradiction` | Recorded disagreement between configured signals |
| `run_log` | Stage status and execution details |

These tables are not immutable. Several stages replace or rebuild rows when a week is rerun. Observation dates and ingestion dates must remain distinct: loading old data today does not make the observation fresh.

## How the assessment is calculated

### Weekly values and indicator scores

[`ipos/transforms/run.py`](ipos/transforms/run.py) builds the weekly table using [`canonical_weekly.sql`](ipos/transforms/sql/canonical_weekly.sql). Each Friday receives the latest available observation on or before that Friday. An old observation can therefore continue supplying subsequent weekly rows, with its original observation date retained. Normal production canonicalization excludes explicitly tagged synthetic observations.

The same driver calculates changes, historical position and scores using the registry plus [`configs/scoring_defaults.yaml`](configs/scoring_defaults.yaml):

| Method | Actual meaning | Example |
|---|---|---|
| Fixed bands | A configured interval assigns a score | A 10y–2y spread of 0.38 percentage points falls in the band scoring 45 |
| Percentile | Position among recent weekly values, direction-adjusted when configured | The saved S&P 500 value is at the 92.3rd percentile of its 156-week window |
| Z-score mapping | Distance from a rolling mean, mapped to 0–100 and direction-adjusted | A relatively high Treasury yield receives a lower supportive score |

The default percentile window is 156 weeks; the Z-score window is 104 weeks. The calculations permit shorter available histories, so the nominal window does not guarantee that every score has that much history.

Indicator confidence combines data quality and recent score stability with configured weights of 60% and 40%. Staleness lowers quality, but stability can remain high when an old observation is repeatedly carried forward. This confidence is a heuristic, not a calibrated success probability.

### Market regime

[`ipos/aggregate/regime.py`](ipos/aggregate/regime.py) classifies the S&P 500 benchmark. It prefers weekly bars derived from available OHLC data and falls back to weekly close values. It evaluates directional efficiency/overlap, swings, retracement and volatility behavior. The nominal feature window is 16 weeks; fewer than eight observations produce UNCERTAIN. A persistence/confidence rule limits label changes.

The runtime implementation supports OHLC despite the older close-only description at the top of the module. The reported `atr_source` identifies the feature path used.

| Regime | Configured budget multiplier | Operator-facing policy label |
|---|---:|---|
| CHOPPY | 0.50 | Small positions; penalize breakouts |
| TRENDY | 1.00 | Larger positions; retracements and breakouts |
| MOMENTUM | 0.75 | Medium positions; anticipate continuation |
| UNCERTAIN | 0.40 | Small positions; defensive |

These are coded policy settings. Showing a label in the market report does not establish that every downstream policy is enforced. Regime confidence and indicator confidence use different heuristics.

### Modules and proposed exposure

[`ipos/aggregate/modules.py`](ipos/aggregate/modules.py) combines scores using [`configs/weights.yaml`](configs/weights.yaml). [`configs/modules.yaml`](configs/modules.yaml) names the eight modules: EquityRisk, RatesLiquidity, GrowthRisk, Credit, Liquidity, FX, Commodities and Fundamentals.

Each module receives a weighted score and a weighted confidence. Its directional tilt is `(module_score - 50) / 50`, bounded to the interval from -1 to +1. Indicator confidence does not automatically reduce that indicator's weight in the module score.

The current overall budget weights give each module 12.5%. Their weighted average is the base market assessment. Python multiplies that result by the regime multiplier to produce `overall.risk_budget`. Overall confidence is a weighted blend of module confidence; the regime classifier's separate confidence is also displayed.

Interpreting that scaled score as a proposed exposure setting is an investment-policy choice. Arithmetic correctness does not establish that the chosen weights or multipliers improve returns or losses. The standalone 126-rule advisor is not called by this weekly calculation path; do not describe these outputs as proof that all seminar rules were executed.

## How results reach the report

1. The runner records the aggregate results in DuckDB and evaluates configured contradictions.
2. [`ipos/export/snapshot.py`](ipos/export/snapshot.py) assembles the current week into a snapshot: `overall`, `regime`, `modules`, `indicators`, `breadth`, `top_movers`, `contradictions`, `budget_attribution`, `data_quality` and `flags`.
3. Optional narration can be added after numerical calculation. The runner catches narration failures so the deterministic report can still be generated.
4. The runner validates the snapshot schema and writes `snapshot.json` and `snapshot.min.json` under `data/exports/snapshots/YYYY-MM-DD/`.
5. [`ipos/export/report.py`](ipos/export/report.py) renders the snapshot into `report.md`.
6. [`ipos/report/html.py`](ipos/report/html.py) renders `report.html` using the snapshot plus database histories for charts and comparisons. HTML regeneration therefore requires more than the JSON alone to reproduce its historical views.
7. The HTML writer also writes the current copy to `data/exports/latest.html`.

The report is a static saved artifact. Opening it does not fetch new prices or recalculate the assessment. Its date must be visible to the operator.

The market presentation includes the headline budget, overall confidence, regime and policy labels; module scores and tilts; changes in the budget; breadth; regime and score histories; contradictory signals; indicator details; and stale/missing-data warnings. The intended value is to make the level of caution, its drivers and its limitations inspectable in one place.

## Verified saved example

The latest saved snapshot found during this handover is dated **30 October 2026**. Automation metadata records execution on **31 October 2026**. These dates do not establish fresh conditions on the inspection date.

| Report field | Saved result |
|---|---|
| Base market assessment | 57.7833 |
| Regime | CHOPPY |
| Regime multiplier | 0.50 |
| Headline budget | 28.8916, displayed as 28.9/100 |
| Overall confidence | 69.1375, displayed as 69.1/100 |
| Regime confidence | 75/100 |
| Data condition | 22 indicators; nine stale; zero missing |
| Regime feature path | OHLC |

For a concrete indicator-to-module trace, the saved 10y–2y spread of 0.38 receives score 45. The 10y–3m spread of 0.78 receives score 70. Each has 50% weight in GrowthRisk, producing module score 57.5 and tilt +0.15. That module then has 12.5% weight in the overall base assessment; the CHOPPY multiplier is applied after module aggregation.

Inspect the actual [snapshot](data/exports/snapshots/2026-10-30/snapshot.json), [Markdown report](data/exports/snapshots/2026-10-30/report.md), [HTML report](data/exports/snapshots/2026-10-30/report.html) and [automation metadata](data/exports/automation_status.json).

## Verification and operating boundaries

Read-only inspection should start with the registry, latest saved snapshot and database run records. Existing isolated tests for this path are:

```powershell
uv run --no-sync python -m pytest tests/test_etl.py tests/test_scoring.py tests/test_regime.py tests/test_ohlc_regime.py tests/test_snapshot.py tests/test_report_html.py tests/test_golden.py -o addopts='' -q
```

Verification on 5 November 2026: this command completed with **52 passed in 56.41 seconds**. All 17 relative file links in this handover resolved, and its saved numerical example matched the snapshot. These tests check implemented behavior with controlled inputs. They do not establish current provider availability, faithful implementation of every seminar rule, or improved investment performance.

The existing operational entry point is `uv run python -m ipos.cli weekly`. It invokes the shared full weekly pipeline and writes runtime state and reports; it is not a read-only or market-only audit command. It was not run to produce this handover. `--seed-offline` is a synthetic demonstration path, not a production freshness workaround.

Keep these failure guards explicit:

- Check both the report date and underlying observation dates before interpreting the assessment as current.
- Check provider failures and archive fallback rather than treating a successful export as proof of fresh inputs.
- Preserve the previous report when critical inputs are missing, and surface stale inputs when calculation continues.
- Do not interpret 0–100 scores or confidence values as expected returns or success probabilities.
- Do not silently treat weights, band thresholds or regime multipliers as validated seminar instructions.
- Do not extend this handover into holdings, orders, research intake or infrastructure work without a separate request.
