---
type: findings
title: Machine A — findings and evidence
description: "Answers: what was checked on 2026-12-07, what was found, and what is still the owner's decision?"
tags: [ipos, machine-a, findings, evidence]
timestamp: 2026-12-07
authority_tier: 3
status: draft
owner: machine-a
---

# Machine A — findings and evidence

The target behaviour is in [spec.md](spec.md). This file holds the evidence and the open decisions, so the spec stays current truth only. Nothing in the repo was changed by this check. Scratch scripts ran from the session scratchpad and opened the warehouse with `read_only=True`.

## Open questions

Each row needs the owner's answer. None is decided here.

| ID | Question | Why it matters | Options |
|---|---|---|---|
| QA-A1 | How do the 9 frozen series become real? | 51% of the base budget's weight rests on them (E5) | (a) the owner sets a free `FRED_API_KEY` and re-runs; (b) code refuses to replay a synthetic archive (drafted 2026-12-11 as ARF, [archive-replay-fix.md](archive-replay-fix.md); not applied, owner decision open); (c) accept as is. Owner's answer 2026-12-08: (c) accept for now; revisit when the key is set |
| QA-A2 | Should `automation_status.json` say DEGRADED? | the owner reads OK while the run says DEGRADED (E3) | applied 2026-12-10 as the smallest change (E11); uncommitted, unexecuted |
| QA-A3 | Should the fail-safe also stop a run whose critical series is only replayed from archive? | HY_OAS is critical and still passed (E4) | treat archive replay older than the staleness limit as missing for critical series |
| QA-A4 | Are 8 equal module weights what the owner wants? | `configs/weights.yaml:2` says "Equal weights in Phase 1; tune in Phase 2" and no tuning is recorded | keep, or the owner sets weights |
| QA-A5 | Is a flat 0.5 halving in CHOPPY what the owner wants? | the scaler halves the whole budget (E7), and the backtest shows it behaves like a fixed half position (E10) | keep, or the owner sets the four scaler values in `ipos/aggregate/regime.py:25` |

## Evidence ledger

| ID | Claim | Command or source | Result | Independent check |
|---|---|---|---|---|
| E1 | The 9 series hold frozen placeholder data | read-only DuckDB query of `fact_observation` for ICSA, plus the file `data/archive/fred/ICSA/2026-07-24.parquet` | 12 vintages, each 220 rows ending 2026-07-17, last value 234,813.1962; vintages include `synthetic@ICSA@2026-07-17` and `synthetic@ICSA@2026-09-25`; the archive parquet holds the same last value | FRED `fredgraph.csv?id=ICSA` shows 181,000 for 2026-11-28 |
| E2 | The cause is a missing key plus an archive replay | `os.environ.get("FRED_API_KEY")` is False in this shell; [`fred.py`](../../ipos/etl/fred.py) raises when unset; [`base.py:130-139`](../../ipos/etl/base.py) replays the first archive file found in registry chain order, not the newest (corrected 2026-12-11, see E15); [`pull.py:198`](../../ipos/etl/pull.py) stamps `<series>@<this Friday>` | both are true; whether the scheduler's environment also lacks the key is consistent with the data, not proven | the 9 are exactly the FRED-only series; every series with a keyless leg is fresh |
| E3 | The status file is misleading | [`cli.py:136-146`](../../ipos/cli.py) returns 0 for DEGRADED; [`run_pipeline_automated.ps1:169`](../../scripts/run_pipeline_automated.ps1) maps exit 0 to `OK` | `automation_status.json` says `OK`; the log says `status=DEGRADED` | files read side by side |
| E3b | A stale series keeps full weight | [`modules.py:59`](../../ipos/aggregate/modules.py) averages scores by weight; confidence is not an input | stale only lowers the confidence column (about 52) | stored scores match a hand recompute |
| E4 | The critical fail-safe is bypassed | [`run.py:102`](../../ipos/run.py) counts missing as `rows == 0` ([`pull.py:47`](../../ipos/etl/pull.py)); an archive replay returns rows | HY_OAS is `critical: true` ([`registry.yaml:148`](../../configs/registry.yaml)) and the run was not aborted | code reading |
| E5 | The fake share of the budget | [`weights.yaml`](../../configs/weights.yaml): Credit 2 of 2 fake, Liquidity 2 of 2, Fundamentals 2 of 2, FX 0.5, RatesLiquidity 0.6, each module 12.5% | (3 + 0.5 + 0.6) / 8 = 51% of the base budget's weight | arithmetic |
| E6 | Scoring math reproduces | scratch script reuses the registry and `scoring.py` rules on `fact_weekly` | ICSA 42.31, DFF 43.67, DGS10 10.67 equal the stored scores exactly | DGS10 5.08 equals FRED for 2026-12-03 |
| E6b | The budget arithmetic reproduces | module scores 71.4, 47.4, 71.2, 41.0, 49.4, 57.5, 64.9, 28.0 | mean 53.85, times 0.5 = 26.92, matches `agg_regime` | `report.md` states 26.9 |
| E7 | The regime label reproduces | 16 weekly SPX closes from `fact_weekly` | net move -377.3, gross 1,973.0, efficiency ratio 0.1912, overlap 0.8088, which is at or above 0.7, so CHOPPY ([`regime.py`](../../ipos/aggregate/regime.py)) | Yahoo `^GSPC` close 2026-12-04 is 7,297.07 and 2026-11-27 is 7,297.49, equal to the warehouse |
| E9 | The test suite today | `.venv\Scripts\python.exe -m pytest -q --ignore=tests/alerts` on 2026-12-10 | 298 run, 294 passed, 4 failed; the 4 are environment gaps: `openbb` not installed (3 tests in `test_m10_openbb.py`), `fastparquet` not installed (`test_m11_t12`); `tests/alerts` does not import because `exchange_calendars` is missing | none of the 4 touch Machine A; the run left the working tree unchanged |
| E10 | Does the regime scaler add value | `run_backtest` from [`engine.py`](../../ipos/backtest/engine.py) on 2,971 weekly SPX closes (1970 to 2026-12-04), read-only | regime accuracy 22.9% (457 of 1,999 evaluated); scaled strategy max drawdown -34.8%, Sharpe 0.446, annual return 4.59% | a constant 52% exposure (the scaler's average) gives max drawdown -33.8%, Sharpe 0.467, annual return 4.63%: the scaler acts like a fixed half position and shows no timing skill; limits: price only, cash earns 0, one benchmark, and it tests the regime scaler, not the 8-module score |
| E11 | The status patch | [`run_pipeline_automated.ps1`](../../scripts/run_pipeline_automated.ps1) now writes `DEGRADED` when the log holds `status=DEGRADED` | applied on 2026-12-10; the marker exists once in the real log of 2026-12-05; the test already accepts `DEGRADED` | not executed: a PowerShell parse check and a scheduled run were not possible in this session |
| E12 | The scheduler's environment | read-only query of the Windows scheduled task | not done: the session's permission check denied it | open: whether the scheduler can see `FRED_API_KEY` |
| E8 | The sensitivity of the headline | scratch script scores the 9 series from real FRED data with the same method | reported 26.92; fake excluded 26.27; fake replaced by real FRED 23.36 | see the table below |
| E13 | Weekly values on holiday Fridays come from an old stored data set (MA-24 F1) | read-only query of `fact_weekly` rows with `vintage_id LIKE '%@2026-10-02'` (204 rows); `ipos/history/relations.py` `detect_artefact_weeks` (>= 3 series on a non-newest vintage at that Friday) | 7 weeks with 8 to 12 such rows (2023-04-07, 2024-03-29, 2025-04-18, 2025-07-04, 2026-04-03, 2026-06-19, 2026-07-03); the detection rule returns 8 weeks with 2022-11-11 (MA-26). Example: one metal 3.65 where neighbours read 5.47 and 5.87; base budget 54.4, 36.9, 50.5 over three weeks of 2026; Commodities/EquityRisk 26-week correlation +0.92 becomes -0.09 without the artefact weeks | MA-24 recomputed 84 of 84 dashboard numbers independently; MA-26 detection list; MA-25 proof on a warehouse copy. The latest week 2026-12-04 is not affected directly. 2026-12-25 and 2027-01-01 are not at risk from the two bad vintages |
| E14 | The cause is seed values stored under real vintage ids (MA-25) | `<ID>@2026-10-02` (22 series, 220 rows each, `UMCSENT` 55) and `T10Y3M@2026-11-27` compared row by row with `ipos.etl.fixtures.generate_series`; [`pull.py:197-199`](../../ipos/etl/pull.py); [`canonical_weekly.sql`](../../ipos/transforms/sql/canonical_weekly.sql) | 4,895 of 4,895 rows equal the seed (tolerance 1e-9); no `synthetic@` prefix, so the exclusion does not see them; on a holiday no newer vintage has a row for that date, so the bad row survives. Draft fix (one anti-join, `holiday-vintage-fix.patch`, not applied): 213 weekly rows change in 139 weeks, latest base budget 53.85 to 51.75, no row left on `@2026-10-02` | proof on a copy: EXCEPT both ways outside the 139 weeks = 0 / 0; the new test fails on the current SQL and passes with the patch; `git apply --check` passes ([holiday-vintage-fix.md](holiday-vintage-fix.md)) |
| E15 | The writer is the archive replay by registry chain order (MA-27) | [`base.py:130-139`](../../ipos/etl/base.py) `run_fallback`; [`pull.py:75`](../../ipos/etl/pull.py) `upsert_observations`; `configs/registry.yaml:72-73`; `run_log` pull rows for 2026-10-02 and 2026-11-27; `data/archive/*/<ID>/` listing | When all live sources fail the run replays the first source's archive file, not the newest. For 22 series that file is `2026-07-24.parquet` and equals the seed (file times 2026-09-26). 2026-10-02: scheduled run fully offline, 22 series replayed; 2026-11-27: one series replayed. Can recur on any normal Friday (2 of 11 weekly runs so far). Origin of the 22 seed files in `data/archive/`: inference only. Detection query and the owner actions HVF, ARF, ARQ: [data-integrity-2026-12-11.md](data-integrity-2026-12-11.md) | the detection query returns 14 rows on 2026-12-11 (13 + 1); MA-29 patch `archive-replay-fix.patch`: 12 new tests fail before and pass after, 56 existing tests unchanged, both patches apply in either order; not applied |

### Sensitivity of the 2026-12-04 numbers (E8)

| Module | Reported score | With real FRED data | Reported tilt | Tilt with real data |
|---|---|---|---|---|
| Credit | 47.4 | 16.0 | -0.05 | -0.68 |
| Liquidity | 64.9 | 43.7 | +0.30 | -0.13 |
| Fundamentals | 49.4 | 54.5 | -0.01 | +0.09 |
| FX | 41.0 | 34.9 | -0.18 | -0.30 |
| RatesLiquidity | 28.0 | 24.4 | -0.44 | -0.51 |
| Commodities, EquityRisk, GrowthRisk | unchanged | unchanged | unchanged | unchanged |
| **Base budget** | 53.85 | 46.71 | | |
| **Risk budget (x 0.5)** | 26.92 | 23.36 | | |

Reading: the headline moves by 3.6 points because errors partly cancel. The stance vector moves much more: Credit and Liquidity change sign or size. The sensitivity is approximate for the replaced series (weekly grid by last value on or before each Friday); the same method reproduces three stored scores exactly (E6).

## Verified, not verified, not checked

| Layer | State | Basis |
|---|---|---|
| Arithmetic (score, module mean, times scaler) | verified | E6, E6b |
| Regime label from SPX | verified | E7 |
| 13 of 22 inputs | verified | DGS10 and SPX against independent sources; the earlier session also matched T10Y2Y and VIXCLS |
| 9 of 22 inputs | not real | E1 |
| The LLM in the number path | none | `narrate` runs after the snapshot is built ([`ipos/ai/bundle.py:134`](../../ipos/ai/bundle.py)) |
| Module weights, scaler values, band thresholds | not checked | defaults from the seminar plan; no owner sign-off found in the repo (QA-A4, QA-A5) |
| Does the regime scaler predict anything | checked, no skill shown | E10: accuracy 22.9%, no better than a constant half position |
| Does the 8-module score predict anything | not checked | no history of real module scores exists; 3 modules were fake throughout |
| Full test suite today | checked | E9: 294 of 298 pass; 4 environment failures outside Machine A; the 2026-09-28 attestation of 271 passed came from an AI auditor while the 9 inputs were already frozen |
| Stooq | blocked by a bot check; not bypassed | [`registry.yaml`](../../configs/registry.yaml) header |

## Ceremony measured

| Measure | Count | Command |
|---|---|---|
| Machine A core code | 1,707 lines (run.py, pull.py, base.py, fred.py, yahoo.py, ustreasury.py, transforms/run.py, scoring.py, modules.py, regime.py) | `cat ... | wc -l` |
| Handover, state and packet files at the repo root and in `orchestration/` | 4,293 lines in 18 `HANDOVER_*.md` files, `PROJECT_STATE.md`, `state.yaml`, 7 work packets | `cat HANDOVER*.md PROJECT_STATE.md orchestration/state.yaml orchestration/work/*.yaml | wc -l` |
| `06_modular_pipeline_alignment/` | 4,217 lines of markdown in 19 files | `find ... -name "*.md" | xargs cat | wc -l` |
| Commit subjects since 2026-09-01 that mention docs, handover, orchestration or plan | 32 of 58 | `git log --since=2026-09-01 --format=%s | grep -ciE "handover|docs|orchestr|plan"` |

Reading: the document counts cover all of IPOS while the code count covers Machine A only, so the ratio of 5 lines of paperwork per line of code overstates Machine A's share. The finding that matters still stands: the frozen data dates from July 2026 and predates the 2026-09-28 `VICTORY CONFIRMED` attestation, while [`PROJECT_STATE.md`](../../PROJECT_STATE.md) (Phase 3 row) still lists "synthetic-leak purged" as done. Machine A needs this spec, the report, and a status file that tells the truth. It does not need another handover layer.
