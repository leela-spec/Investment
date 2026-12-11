---
okf_version: "0.2"
type: Reference
id: MA-INPUT-AVAILABILITY
title: "Machine A input availability: the 9 placeholder series and the top missing inputs"
description: "Answers: does each of the 9 placeholder series and each FRED-sourced top missing input exist at its public source, how far back, how fresh, and is a key needed?"
status: draft
as_of: 2026-12-10
tags: [ipos, machine-a, inputs, fred, e8, d1, availability]
---

# Machine A input availability

Read-only check run 2026-12-10 (task MA-18). It changes no code, config or data. It calls no FRED API endpoint and uses no key. It reads only FRED's public graph CSV (`fredgraph.csv`). Lag is computed against the reference date 2026-12-04 (the last scored week); a negative lag means the last FRED value is newer than that date.

## Bottom line for the owner

- **All 9 placeholder series exist on FRED and download without a key** through the public CSV. 9 of 9 reachable. Their last values are current: within 2 days of 2026-12-04 or newer for 8 of them (4 of those are newer than 2026-12-04), and UMCSENT at 64 days (see below).
- **Setting FRED_API_KEY fixes the connector, not the data.** `ipos/etl/fred.py` raises `FRED_API_KEY not set` on every call (`ipos/etl/fred.py:24-26`). With the key set, the existing connector can pull these 9 series. The data itself needs no key at its source.
- **What the key will not fix:**
  - HY_OAS and IG_OAS: FRED serves only a rolling 3-year window (first date seen 2023-12-11). The key does not lengthen it.
  - UMCSENT is monthly and its latest FRED value is dated 2026-10-01 (no 2026-11-01 value yet). A key cannot make it fresher than the source publishes. Whether the freshness check treats 64 days as stale depends on its threshold; this report did not read that threshold.
  - ISM series (NAPM, NAPMNOI, NAPMPRI) return HTTP 404 on FRED. The key does not create them. The `manual_csv` fallback in `configs/registry_120.yaml` is the only wired route for them.
  - EU_HY_OAS locator `BAMELB0HY0M2` returns 404: wrong or retired id.
  - TED_SPREAD locator `TEDRATE` exists but stops at 2022-01-21 (lag 1778 days): it can never be current.
- **156-week percentile window (the scoring window, `ipos/config/models.py:46,129`)**: 7 of the 9 have far more than 156 weeks from their FRED start (DFF, DTWEXBGS, ICSA, NFCI, UMCSENT, WALCL, WRESBAL: 1092 to 3857 weeks). HY_OAS and IG_OAS have 156.3 weeks today (1094 days between first and last date), so they just fit. The window is rolling: the first date moves forward as time passes, so FRED alone will drop below 156 weeks within days unless the local archive keeps the older rows.

## Table A: the 9 placeholders

Source: `configs/registry.yaml`, entries of type `fred`. All rows fetched with one curl each, HTTP 200.

| series_id | FRED id | reachable via fredgraph.csv | frequency (from dates) | first date | last date | rows (non-empty) | lag vs 2026-12-04 (days) | weeks span | note |
|---|---|---|---|---|---|---|---|---|---|
| DFF | DFF | yes | daily | 1954-07-01 | 2026-12-08 | 26459 | -4 (newer) | 3780 | none |
| DTWEXBGS | DTWEXBGS | yes | daily (business days) | 2006-01-02 | 2026-12-04 | 5245 | 0 | 1092 | none |
| HY_OAS | BAMLH0A0HYM2 | yes | daily (business days) | 2023-12-11 | 2026-12-09 | 786 | -5 (newer) | 156.3 | ICE BofA series limited to a rolling 3-year window; first date seen 2023-12-11 (registry comment of 2026-07-27 recorded 2023-07-28, so the window has moved 136 days) |
| ICSA | ICSA | yes | weekly (Saturday week-end) | 1967-01-07 | 2026-12-05 | 3127 | -1 (newer) | 3126 | none |
| IG_OAS | BAMLC0A0CM | yes | daily (business days) | 2023-12-11 | 2026-12-09 | 785 | -5 (newer) | 156.3 | same 3-year window as HY_OAS |
| NFCI | NFCI | yes | weekly | 1971-01-08 | 2026-12-04 | 2918 | 0 | 2917 | none |
| UMCSENT | UMCSENT | yes | monthly | 1952-11-01 | 2026-10-01 | 678 | 64 | 3857 | latest value dated 2026-10-01 is 48.0; no 2026-11-01 row; 210 empty rows in the file were dropped |
| WALCL | WALCL | yes | weekly (Wednesday) | 2002-12-18 | 2026-12-02 | 1251 | 2 | 1250 | none |
| WRESBAL | WRESBAL | yes | weekly (Wednesday) | 2002-12-18 | 2026-12-02 | 1251 | 2 | 1250 | none |

Reachable: 9 of 9. Key needed at the source: no.

## Table B: top missing inputs #1-#18

Ranking source: `docs/machine-a/rule-map.md`, section "Missing inputs ranked by rules unlocked" (rows 1-15 plus the three tied series of row 16-18). Locators from `configs/registry_120.yaml` (line of the `series_id` entry). "Key needed" for FRED ids is for the public CSV; the existing connector needs a key for every call.

| # | series_id | source type and locator (registry_120.yaml) | free public source available | key needed | check result |
|---|---|---|---|---|---|
| 1 | ISM_PMI | fred `NAPM` (line 936); fallback manual_csv `ism/ism_pmi*.csv` | no on FRED; unknown elsewhere | not applicable | HTTP 404 on fredgraph.csv. Not available on FRED. |
| 2 | ISM_NEW_ORDERS | fred `NAPMNOI` (line 947); fallback manual_csv | no on FRED; unknown elsewhere | not applicable | HTTP 404. Not available on FRED. |
| 3 | EEM | yahoo `EEM`; stooq `eem.us` (line 214) | unknown | unknown | not checked: yahoo/stooq, non-FRED site rule |
| 4 | EM_HY_OAS | fred `BAMLEMHBHYCRPIOAS` (line 514) | yes | no (CSV) | reachable; daily; 2023-12-11 to 2026-12-09; 786 rows; lag -5; 156.3 weeks (same ICE 3-year window as HY_OAS). Registry marks the entry `frequency: W`; FRED serves daily. |
| 5 | EU_HY_OAS | fred `BAMELB0HY0M2` (line 524) | no (this id) | not applicable | HTTP 404. The locator id does not exist on FRED. |
| 6 | AUDUSD | stooq `audusd`; yahoo `AUDUSD=X` (line 604) | unknown | unknown | not checked: stooq/yahoo, non-FRED site rule |
| 7 | BRENT | fred `DCOILBRENTEU`; yahoo `BZ=F` (line 663) | yes | no (CSV) | reachable; daily; 1987-05-20 to 2026-12-08; 9147 rows; lag -4; 2064 weeks |
| 8 | COT_AGG_SPEC_Z | manual_csv `cot/cot_agg_spec_z_*.csv`, `cot/deaggregated_*.csv` (line 921); registry header says "free CFTC API" | unknown | unknown | not checked: CFTC, non-FRED site rule |
| 9 | DFII10 | fred `DFII10` (line 425) | yes | no (CSV) | reachable; daily; 2003-01-02 to 2026-12-08; 5987 rows; lag -4; 1249 weeks |
| 10 | DGS2 | fred `DGS2`; ustreasury `BC_2YEAR` (line 291) | yes | no (CSV) | reachable; daily; 1976-06-01 to 2026-12-08; 12626 rows; lag -4; 2636 weeks |
| 11 | GLOBAL_M2_PROXY | manual_csv `global_m2*.csv` (line 1156) | unknown | unknown | not checked: manual drop, no single public locator in the registry |
| 12 | HYG | not in registry_120.yaml (`grep -n "HYG\|LQD" configs/registry_120.yaml` returned nothing) | unknown | unknown | not checked: no locator exists |
| 13 | ISM_PRICES | fred `NAPMPRI` (line 958); fallback manual_csv | no on FRED; unknown elsewhere | not applicable | HTTP 404. Not available on FRED. |
| 14 | NET_LIQ_FED | manual_csv `net_liq*.csv` (line 1078); name "Fed assets - RRP - TGA" | unknown | unknown | not checked: manual drop. (Component WALCL is reachable, Table A; this report did not check RRP or TGA ids.) |
| 15 | PUTCALL_CBOE | manual_csv `putcall_cboe*.csv` (line 131) | unknown | unknown | not checked: Cboe, non-FRED site rule |
| 16 | SPX_200DMA_BREADTH | manual_csv `breadth_spx200*.csv` (line 110) | unknown | unknown | not checked: manual drop, no public locator in the registry |
| 17 | SPX_RISK_PREMIUM_ERP | manual_csv `erp*.csv` (line 121) | unknown | unknown | not checked: manual drop, no public locator in the registry |
| 18 | TED_SPREAD | fred `TEDRATE` (line 535); fallback manual_csv `ted*.csv` | yes, but discontinued | no (CSV) | reachable; daily; 1986-01-02 to 2022-01-21; 8853 rows; lag 1778; series ended |

FRED ids checked in Table B: 9 (NAPM, NAPMNOI, NAPMPRI, BAMELB0HY0M2, BAMLEMHBHYCRPIOAS, DCOILBRENTEU, DFII10, DGS2, TEDRATE). Reachable with data: 5 (4 current, TEDRATE ended). HTTP 404: 4. I did not verify why the ISM ids return 404.

## Connector facts

- **Key requirement**: `ipos/etl/fred.py:24-26` reads `FRED_API_KEY` and raises `RuntimeError("FRED_API_KEY not set")` when absent. This runs before any request, so every call needs the key. The request goes to `https://api.stlouisfed.org/fred/series/observations` (`ipos/etl/fred.py:14`) with `api_key` in the params (`ipos/etl/fred.py:28-32`).
- **Public CSV path in the ETL connector**: none. `ipos/etl/fred.py` has no `fredgraph.csv` call.
- **Public CSV path elsewhere in the repo** (found with `grep -rn "fredgraph" --include=*.py --include=*.yaml .`, excluding `.venv`):
  - `ipos/data/openbb_adapter.py:82-83` ("Free fallback: direct FRED CSV download (does not require API key)"). The only importer found by `grep -rln "openbb_adapter" --include=*.py .` is `tests/test_m10_openbb.py`; `ipos/etl/pull.py:16` imports `dbnomics, fred, manual_csv, stooq, ustreasury, yahoo`, not the adapter.
  - `docs/machine-a/analysis/sensitivity_real_fred.py:15` (analysis script).
  - `tests/test_m10_openbb.py:51` (test).
- **3-year cap**: it is a source-side limit on the ICE BofA series, documented in `configs/registry.yaml` (HY_OAS and IG_OAS comments, lines ~119-160). `ipos/etl/fred.py` contains no cap: `pull_all` passes `start=None` (`ipos/etl/pull.py:179`), so the connector asks FRED for the full available history.
- **Fallback in the registry**: HY_OAS and IG_OAS list `manual_csv` (`hy_oas*.csv`, `ig_oas*.csv`) after the FRED source. The other 7 placeholders list FRED only.

## Commands used

Setup: `mkdir -p /tmp/ma18`. Each request below ran once, followed by `sleep 2`. 18 requests in total (limit 30). Parsing used a local `python3` script over the downloaded CSVs (dates, row counts, median gap between dates). Registry and code reads used `sed`, `grep` and `cat`.

```
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFF" -o /tmp/ma18/DFF.csv
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTWEXBGS" -o /tmp/ma18/DTWEXBGS.csv
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2" -o /tmp/ma18/BAMLH0A0HYM2.csv
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=ICSA" -o /tmp/ma18/ICSA.csv
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLC0A0CM" -o /tmp/ma18/BAMLC0A0CM.csv
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=NFCI" -o /tmp/ma18/NFCI.csv
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=UMCSENT" -o /tmp/ma18/UMCSENT.csv
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=WALCL" -o /tmp/ma18/WALCL.csv
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=WRESBAL" -o /tmp/ma18/WRESBAL.csv
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=NAPM" -o /tmp/ma18/NAPM.csv
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=NAPMNOI" -o /tmp/ma18/NAPMNOI.csv
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLEMHBHYCRPIOAS" -o /tmp/ma18/BAMLEMHBHYCRPIOAS.csv
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMELB0HY0M2" -o /tmp/ma18/BAMELB0HY0M2.csv
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILBRENTEU" -o /tmp/ma18/DCOILBRENTEU.csv
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFII10" -o /tmp/ma18/DFII10.csv
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2" -o /tmp/ma18/DGS2.csv
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=NAPMPRI" -o /tmp/ma18/NAPMPRI.csv
curl -s -m 60 "https://fred.stlouisfed.org/graph/fredgraph.csv?id=TEDRATE" -o /tmp/ma18/TEDRATE.csv
```

Cleanup: `rm -rf /tmp/ma18` (run after the report was written).

## Failure guards

- A single snapshot taken 2026-12-10. FRED windows and last dates move daily; re-run before relying on exact first dates.
- "Reachable" means HTTP 200 and a CSV body with a date column. The 404 responses return an HTML page; the parser flagged them by the leading `<`.
- Frequency comes from the median gap between dates, not from FRED metadata.
- Rows count excludes empty values (FRED CSV leaves holidays blank).
- Not checked, by rule: every non-FRED source (Yahoo, Stooq, CFTC, Cboe, ustreasury). Their "unknown" is not a negative finding.
- This report does not say whether a missing input should be added. D1 stays with the owner.
- No API key was read, printed or requested. No `.env` file was read. The FRED API was not called.
