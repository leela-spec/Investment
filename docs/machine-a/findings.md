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
| QA-A1 | How do the 9 frozen series become real? | 51% of the base budget's weight rests on them (E5) | (a) the owner sets a free `FRED_API_KEY` and re-runs; (b) code refuses to replay a synthetic archive; (c) accept as is. Owner's answer 2026-12-08: (c) accept for now; revisit when the key is set |
| QA-A2 | Should `automation_status.json` say DEGRADED? | the owner reads OK while the run says DEGRADED (E3) | smallest change: status DEGRADED when the stale count is above 0 |
| QA-A3 | Should the fail-safe also stop a run whose critical series is only replayed from archive? | HY_OAS is critical and still passed (E4) | treat archive replay older than the staleness limit as missing for critical series |
| QA-A4 | Are 8 equal module weights what the owner wants? | `configs/weights.yaml:2` says "Equal weights in Phase 1; tune in Phase 2" and no tuning is recorded | keep, or the owner sets weights |
| QA-A5 | Is a flat 0.5 halving in CHOPPY what the owner wants? | the scaler halves the whole budget (E7) | keep, or the owner sets the four scaler values in `ipos/aggregate/regime.py:25` |

## Evidence ledger

| ID | Claim | Command or source | Result | Independent check |
|---|---|---|---|---|
| E1 | The 9 series hold frozen placeholder data | read-only DuckDB query of `fact_observation` for ICSA, plus the file `data/archive/fred/ICSA/2026-07-24.parquet` | 12 vintages, each 220 rows ending 2026-07-17, last value 234,813.1962; vintages include `synthetic@ICSA@2026-07-17` and `synthetic@ICSA@2026-09-25`; the archive parquet holds the same last value | FRED `fredgraph.csv?id=ICSA` shows 181,000 for 2026-11-28 |
| E2 | The cause is a missing key plus an archive replay | `os.environ.get("FRED_API_KEY")` is False in this shell; [`fred.py`](../../ipos/etl/fred.py) raises when unset; [`base.py:130-139`](../../ipos/etl/base.py) replays the newest archive; [`pull.py:198`](../../ipos/etl/pull.py) stamps `<series>@<this Friday>` | both are true; whether the scheduler's environment also lacks the key is consistent with the data, not proven | the 9 are exactly the FRED-only series; every series with a keyless leg is fresh |
| E3 | The status file is misleading | [`cli.py:136-146`](../../ipos/cli.py) returns 0 for DEGRADED; [`run_pipeline_automated.ps1:169`](../../scripts/run_pipeline_automated.ps1) maps exit 0 to `OK` | `automation_status.json` says `OK`; the log says `status=DEGRADED` | files read side by side |
| E3b | A stale series keeps full weight | [`modules.py:59`](../../ipos/aggregate/modules.py) averages scores by weight; confidence is not an input | stale only lowers the confidence column (about 52) | stored scores match a hand recompute |
| E4 | The critical fail-safe is bypassed | [`run.py:102`](../../ipos/run.py) counts missing as `rows == 0` ([`pull.py:47`](../../ipos/etl/pull.py)); an archive replay returns rows | HY_OAS is `critical: true` ([`registry.yaml:148`](../../configs/registry.yaml)) and the run was not aborted | code reading |
| E5 | The fake share of the budget | [`weights.yaml`](../../configs/weights.yaml): Credit 2 of 2 fake, Liquidity 2 of 2, Fundamentals 2 of 2, FX 0.5, RatesLiquidity 0.6, each module 12.5% | (3 + 0.5 + 0.6) / 8 = 51% of the base budget's weight | arithmetic |
| E6 | Scoring math reproduces | scratch script reuses the registry and `scoring.py` rules on `fact_weekly` | ICSA 42.31, DFF 43.67, DGS10 10.67 equal the stored scores exactly | DGS10 5.08 equals FRED for 2026-12-03 |
| E6b | The budget arithmetic reproduces | module scores 71.4, 47.4, 71.2, 41.0, 49.4, 57.5, 64.9, 28.0 | mean 53.85, times 0.5 = 26.92, matches `agg_regime` | `report.md` states 26.9 |
| E7 | The regime label reproduces | 16 weekly SPX closes from `fact_weekly` | net move -377.3, gross 1,973.0, efficiency ratio 0.1912, overlap 0.8088, which is at or above 0.7, so CHOPPY ([`regime.py`](../../ipos/aggregate/regime.py)) | Yahoo `^GSPC` close 2026-12-04 is 7,297.07 and 2026-11-27 is 7,297.49, equal to the warehouse |
| E8 | The sensitivity of the headline | scratch script scores the 9 series from real FRED data with the same method | reported 26.92; fake excluded 26.27; fake replaced by real FRED 23.36 | see the table below |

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
| Does the dial predict anything | not checked | a backtest engine exists ([`ipos/backtest/engine.py`](../../ipos/backtest/engine.py)); not run in this check |
| Full test suite today | not run | the 2026-09-28 attestation reports 271 passed, from an AI auditor, at a time when the 9 inputs were already frozen |
| Stooq | blocked by a bot check; not bypassed | [`registry.yaml`](../../configs/registry.yaml) header |

## Ceremony measured

| Measure | Count | Command |
|---|---|---|
| Machine A core code | 1,707 lines (run.py, pull.py, base.py, fred.py, yahoo.py, ustreasury.py, transforms/run.py, scoring.py, modules.py, regime.py) | `cat ... | wc -l` |
| Handover, state and packet files at the repo root and in `orchestration/` | 4,293 lines in 18 `HANDOVER_*.md` files, `PROJECT_STATE.md`, `state.yaml`, 7 work packets | `cat HANDOVER*.md PROJECT_STATE.md orchestration/state.yaml orchestration/work/*.yaml | wc -l` |
| `06_modular_pipeline_alignment/` | 4,217 lines of markdown in 19 files | `find ... -name "*.md" | xargs cat | wc -l` |
| Commit subjects since 2026-09-01 that mention docs, handover, orchestration or plan | 32 of 58 | `git log --since=2026-09-01 --format=%s | grep -ciE "handover|docs|orchestr|plan"` |

Reading: the document counts cover all of IPOS while the code count covers Machine A only, so the ratio of 5 lines of paperwork per line of code overstates Machine A's share. The finding that matters still stands: the frozen data dates from July 2026 and predates the 2026-09-28 `VICTORY CONFIRMED` attestation, while [`PROJECT_STATE.md`](../../PROJECT_STATE.md) (Phase 3 row) still lists "synthetic-leak purged" as done. Machine A needs this spec, the report, and a status file that tells the truth. It does not need another handover layer.
