---
okf_version: "0.2"
type: Runbook
id: MA-HISTORY-AND-RUN-2026-12-11
title: "Machine A: seed data purged, HVF applied, live weekly run 2026-12-11, 17-year backfilled history"
status: applied
as_of: 2026-12-11
owner: machine-a
---

# Machine A on 2026-12-11: clean data, live run, backfilled history

## What changed (all applied, committed)
- **HVF applied** (`ipos/transforms/sql/canonical_weekly.sql`, `tests/test_canonical_holiday_vintage.py`): a holiday Friday takes the newest vintage's Thursday value.
- **Seed vintages relabelled.** `scripts/relabel_seed_vintages.py --apply` found 104 stored vintages (21,230 rows) whose every row equals the fixture seed: the 14 bad vintages (13 `<ID>@2026-10-02`, `T10Y3M@2026-11-27`) and the 90 old seed vintages of the 9 FRED series. They are now `synthetic@<old id>` (kept as evidence; the weekly SQL ignores them on a real run). 2,370 `fact_weekly` rows on those vintages were deleted, then rebuilt by the run. Detection query (original, from the integrity note): **0** rows (was 14). Stricter form without the NOT IN list: 0. `fact_weekly` rows on seed or `@2026-10-02` vintages: 0.
- **Placeholders retired:** `DOCUMENTED_PLACEHOLDERS` (`ipos/history/build.py`) and `FRED_ONLY_NINE` (`ipos/run.py`) are empty. Any archive replay is now named in the run status. Tests updated (`tests/test_archive_replay.py`, `tests/test_machine_a_history.py::test_parity_against_stored_weeks` now needs 0 mismatches in all stored weeks).
- **Weekly history step applied** (`scripts/run_pipeline_automated.ps1`): after a successful run it runs `ipos.history.backfill`, `.build`, `.research`, `.rules`, `.dashboard`. Not run through the `.ps1` itself (the harness blocked launching it); the five modules were run one by one with `-I`, all exit 0. Parse of the script not verified.
- **Backfill added:** `ipos/history/backfill.py`, `tests/test_machine_a_backfill.py`.

## Live run, as_of 2026-12-11
Command: `.venv\Scripts\python.exe -X utf8 -m ipos.cli weekly --as-of 2026-12-11` (what `run_pipeline_automated.ps1` calls). Status **OK**: pull `missing=[] stale=[]`, no replay, no seed replay; 22 of 22 series scored, 8 of 8 modules.

| Series | latest obs | Series | latest obs | Series | latest obs |
|---|---|---|---|---|---|
| COPPER, DAX, EURUSD, GOLD, NDX, RUT, SPX, T10Y2Y, T10Y3M, US10Y_STOOQ | 2026-12-11 | DFF, DGS10, HY_OAS, IG_OAS, VIXCLS | 2026-12-10 | WALCL, WRESBAL | 2026-12-09 |
| WTI | 2026-12-08 | ICSA | 2026-12-05 | DTWEXBGS, NFCI | 2026-12-04 |
| UMCSENT | **2026-10-01** (monthly; flagged `stale`, lag of the release, not a replay) | | | | |

Modules 2026-12-11: Commodities 68.7, Credit 7.7, EquityRisk 65.8, FX 17.0, Fundamentals 53.2, GrowthRisk 57.5, Liquidity 50.2, RatesLiquidity 22.0. Regime CHOPPY (conf 55), scaler 0.5. Base budget 42.75, confidence 84.4, **risk budget 21.4**.

| Risk budget (scaled) | Before | After |
|---|---|---|
| 2026-12-04 (stored, baseline) | 26.92 (base 53.85) | 22.23 (base 44.47) |
| 2026-12-11 (new week) | n/a | 21.38 (base 42.75) |
The 4.7-point drop of 2026-12-04 is a data correction (9 seed series now real, HVF windows), not a market move. Week on week: -0.85. The 11 stored weeks 2026-07-17..2026-12-04 were recomputed with `aggregate()`; old values are in `data/warehouse.pre-hvf-2026-12-11.duckdb` (e.g. 2026-07-17 17.4 to 26.4, 2026-10-02 31.8 to 28.5, 2026-11-20 26.8 to 21.8). The published snapshots under `data/exports/snapshots/` keep the old numbers.

## Backfilled history (`backfill_*` tables, never `agg_*`)
- **Basis:** `backfill_revised_data`: computed on 2026-12-11 from today's (revised) observations, same scoring, aggregation and regime code as the live run. Not as-of vintages. Tables `backfill_series`, `backfill_module`, `backfill_budget`, `backfill_run` in `data/warehouse.duckdb`; CSV twins in `data/exports/machine-a/history_backfill/` (git-ignored). Each row carries `basis`, `computed_at`, `code_version`. `agg_module` / `agg_regime` stay live-run-only (12 weeks).
- **Span:** 885 weeks, 2010-01-01 to 2026-12-11. A series counts once it has 52 weekly values (`--min-weeks`), so every series spans all 885 weeks except **HY_OAS and IG_OAS: 106 weeks from 2024-12-06** (FRED serves only a rolling 3-year window; the DBnomics fallback is gone). The **Credit module therefore spans 2024-12-06..2026-12-11**; the 779 weeks before it aggregate over 7 modules (budget re-normalised, as the live run does). `n_modules`, `n_series`, `n_series_full_window` are stored per week. All 8 modules: 106 weeks. Complete-22-series history (`ipos.history.build`): 157 weeks, parity 12/12 with stored live weeks.
- Risk budget range 13.8 to 78.4 (scaled); regimes: 506 CHOPPY, 275 UNCERTAIN, 104 TRENDY.

## Verification (by code)
- Spot check from raw `fact_observation` (no `fact_weekly`, no `fact_score`; own weekly asof, percentile / z-score / band, module weights, budget weights), weeks 2015-06-12, 2020-03-20, 2025-10-03: 20, 20, 22 series scores, all module scores and base budget equal the backfill rows (max diff 0.0; base 55.43, 37.34, 62.32).
- Live weeks equal the fresh recompute: `test_live_weeks_equal_backfill_rows` (12 stored weeks, tolerance 1e-4) and history parity 12/12 at 1e-6.
- Tests: Machine A suites (history, backfill, archive replay, canonical, holiday vintage, etl, failsafe, rules history) pass. Full suite (`--ignore=tests/alerts`, `exchange_calendars` missing): 5 failures at the first run, 1 mine (`test_machine_a_rules_history::test_warehouse_2026_12_04_counts` pinned the seed-data counts; updated to 13/34/79, then passes) and 4 baseline environment failures not touched by this work: `test_m10_openbb` x3 (openbb not importable) and `test_m11_normalizer::test_m11_t12` (fastparquet missing). Detection query re-run after the full suite: 0.

## Commands
```
.venv\Scripts\python.exe -X utf8 -m ipos.cli weekly --as-of <friday>        # live run
.venv\Scripts\python.exe -I -m ipos.history.backfill [--since 2010-01-01] [--min-weeks 52]   # replaces backfill_* tables; needs no running pipeline
.venv\Scripts\python.exe -I scripts/relabel_seed_vintages.py [--apply]       # dry run by default; backs up first
.venv\Scripts\python.exe -I -m ipos.history.build                            # 157 complete weeks + parity
```
Backups: `data/warehouse.pre-hvf-2026-12-11.duckdb` (before any change today, after the FRED fetch), `data/warehouse.pre-relabel.duckdb` (identical copy), `data/warehouse.pre-fred-2026-12-11.duckdb`.

## Open items
- Run `.ps1` end to end once (next Saturday task) and read the four `history step` log lines.
- Credit history before 2024-12 does not exist in any configured source; a second source would extend it.
- ARQ (move 13 seed files out of `data/archive/`) is now a second safeguard only; owner action.
- The weekly run still overwrites every week of `fact_weekly` / `fact_score`; as-of vintages are not preserved (that is why the backfill is labelled revised).
- Rules or alerts that read HY_OAS / IG_OAS were not checked.
