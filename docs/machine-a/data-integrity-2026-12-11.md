---
okf_version: "0.2"
type: Reference
id: MA-DATA-INTEGRITY-2026-12-11
title: "Machine A data integrity: seed data stored as real data (plain-words note for the owner)"
description: "What is wrong with some stored weekly values, since when, how much it moves the numbers, and the three owner actions HVF, ARF and ARQ with their order. Nothing here is decided or applied."
status: draft
as_of: 2026-12-11
owner: machine-a
tags: [ipos, machine-a, data-integrity, owner-decisions, holiday-vintage, archive-replay]
---

# Machine A data integrity: seed data stored as real data

> ARF update 2026-12-11: ARF is decided and applied (see archive-replay-fix.md); HVF and ARQ stay open.
> HVF update 2026-12-11 (later): HVF applied; the 14 bad vintages and 90 old seed vintages of the nine FRED series relabelled `synthetic@` (detection query 0 rows); nine series live; weekly run and labelled backfill done: [history-and-run-2026-12-11.md](history-and-run-2026-12-11.md). Open: ARQ only (second safeguard). The rest of this page is the state before that.

Read this before the decision sheet and before the dashboard. It rests on Goose runs MA-24, MA-25, MA-26, MA-27 and MA-29 (reports in `orchestration/machine-a-runs/runs-out/`). Nothing on this page is decided or applied. The owner has answered none of HVF, ARF or ARQ.

## Bottom line

- **What is wrong.** Test ("seed") values sit in the warehouse labelled as real market data. When every live source of a series fails, the weekly run replays an old archive file. For 22 series the first file it finds is a seed file, not a market file. The run then stores it under a real-looking name. On holiday Fridays (Good Friday, 4 July, Juneteenth, ...) the weekly table picks those rows for 8 to 13 series. Result: some past weeks show impossible values (one metal price at 3.65 where the market was 5.5 to 5.9; one equity index at 5,388 where it was about 7,400).
- **Since when.** The seed files appeared in `data/archive/` on 2026-09-26 (file times; how they got there is not proven). The bad stored data sets were written on 2026-10-03 (all 22 series, run for 2026-10-02) and 2026-11-28 (one series, run for 2026-11-27). Every weekly run rewrites all 240 weeks, so the wrong weeks (2022-11-11 to 2026-07-03, 8 weeks) reappear in each run. The 9 placeholder inputs are the same mechanism in every week since the 2026-09-25 run. The same failure can happen again on any normal Friday when live sources are down.
- **How much it moves the numbers.** The latest week (2026-12-04) is not a holiday week, but the 3-year score windows contain the bad weeks: the latest base budget would move from 53.85 to 51.75 (-2.10) with the holiday fix (HVF), measured on a copy of the warehouse. Three 2026 weeks would move by 13 to 18 points (2026-04-03: 36.94 to 54.92). 239 of the 240 historical budgets shift. The archive fixes (ARF, ARQ) change no stored number by themselves; they stop new bad data. Real data for the 9 placeholders (E8R, key) is a separate and larger change: scaled budget 26.92 to 23.18 on a copy.
- **What to do and in which order.** After the 2026-12-11 run is reviewed: (1) HVF, apply the holiday-vintage fix before 2026-12-25 and ideally before the 2026-12-18 run; (2) ARF, apply the archive-replay fix; (3) ARQ, move the 13 non-FRED-only seed files out of `data/archive/`. Until you answer, nothing is applied and every default stays "do not apply". The dashboard marks the 8 affected weeks meanwhile (hatched) and leaves them out of the P12 statistics.

## Evidence

Fact = read from code or data in a run. Inference = reasoned from facts, not proven.

| # | Finding | Fact or inference | Source (file:line or query) | Run |
|---|---|---|---|---|
| 1 | On holiday Fridays the weekly table takes 8 to 12 rows from the stored data set `<ID>@2026-10-02`. 204 weekly rows carry it; 7 weeks with 8 to 12 rows | fact | `SELECT ... FROM fact_weekly WHERE vintage_id LIKE '%@2026-10-02'` (read-only); `ipos/transforms/sql/canonical_weekly.sql`, CTE `latest_obs` | MA-24 F1 |
| 2 | The dashboard detection rule (3 or more series on a non-newest vintage at that Friday) returns 8 weeks: 2022-11-11, 2023-04-07, 2024-03-29, 2025-04-18, 2025-07-04, 2026-04-03, 2026-06-19, 2026-07-03. Raising the threshold to 4 returns the 7 listed in MA-24 | fact | `relations.detect_artefact_weeks` in `ipos/history/relations.py`, constant `ARTEFACT_MIN_SERIES` | MA-26 |
| 3 | The bad rows are seed values: 4,895 of 4,895 rows of the two bad vintage groups equal the seed generator (tolerance 1e-9); 0 rows only in the database, 0 only in the seed | fact | `generate_series` anchored at `SEED_ANCHOR` 2026-07-17, `ipos/etl/fixtures.py:23,45`; comparison query in the MA-27 report section 1 | MA-25, MA-27 |
| 4 | The bad vintages carry real-looking ids (`<ID>@2026-10-02`, `T10Y3M@2026-11-27`), so the guard that drops `synthetic@` vintages does not see them | fact | `ipos/etl/pull.py:197-199` (prefix only when the `--seed-offline` flag is set); SQL filter `vintage_id NOT LIKE 'synthetic@%'` | MA-25, MA-27 |
| 5 | The writer is the archive replay. When all live sources fail, `run_fallback` loops over the sources in registry order and returns the first archive file it finds, not the newest | fact | `ipos/etl/base.py:130-139`; `ipos/etl/pull.py:75` (only writer of `fact_observation`); `configs/registry.yaml:72-73` (T10Y3M chain: first source holds only the seed file) | MA-27 |
| 6 | The run for 2026-10-02 was fully offline: all 22 series stale, all 22 replayed from seed files. It was a scheduled run | fact | `run_log` pull row, as_of 2026-10-02; `logs/scheduled/run_2026-10-03.log` (`status=DEGRADED`) | MA-27 |
| 7 | The run for 2026-11-27: only `T10Y3M` failed live; it was replayed from the seed file although a newer real archive file existed | fact | `run_log` pull row 2026-11-27; archive listing (no file for that date and series) | MA-27 |
| 8 | 22 seed files exist: `data/archive/<source>/<ID>/2026-07-24.parquet` for 14 FRED-chain ids and 8 quote-feed ids; each equals the seed; file times 2026-09-26 13:48 | fact | MA-27 report section 1; `ls -la --time-style=full-iso data/archive/*/<ID>` | MA-27 |
| 9 | How the 22 seed files got into `data/archive/` is not proven. Best fit: a fixture run without an isolated archive folder. A test could recontaminate the archive | inference | MA-27 report section 2 (mtimes 35 ms apart in registry order; commit `62eb233` window) | MA-27 |
| 10 | It can recur on any normal Friday run; it has happened in 2 of 11 weekly runs. Series at risk: the 13 non-FRED-only series (COPPER, DAX, DGS10, EURUSD, GOLD, NDX, RUT, SPX, T10Y2Y, T10Y3M, US10Y_STOOQ, VIXCLS, WTI) | mechanism fact; next trigger inference | MA-27 report section 3 | MA-27 |
| 11 | The 9 FRED-only series are the same mechanism in every run since 2026-09-25: no key, FRED fails, the seed file is replayed and stored as real. They are seed files, not hand-made fixtures | fact | `ipos/etl/fred.py:24-26`; `HANDOVER_VERIFY_A_MARKET_MACHINE_2026-12-07.md:36`; MA-27 section 2 | MA-27 |
| 12 | The next holiday Fridays 2026-12-25 and 2027-01-01 are not at risk from the two bad vintages (`@2026-10-02` ends 2026-07-17). The live run republishes wrong history weeks, not a wrong current week | fact | MA-25 report finding 1 | MA-25 |
| 13 | HVF on a warehouse copy: 213 weekly rows change in 139 weeks; 0 differences elsewhere; 0 rows left on `@2026-10-02` (204 before). Latest base budget 53.85 to 51.75. 2026-04-03 36.94 to 54.92; 2026-06-19 43.62 to 57.99; 2026-07-03 43.94 to 57.34. EURUSD takes the bad vintage in 133 ordinary weeks as well | fact (on a copy) | `docs/machine-a/holiday-vintage-fix.md`; `tests/test_canonical_holiday_vintage.py` (2 tests, fail on current SQL, pass with the patch) | MA-25 |
| 14 | ARF: 12 new tests fail before and pass after; 56 existing tests unchanged; both patches apply in either order. The patch alone changes no stored history. On a copy with the 9 series relabelled (not proposed here): 22 to 13 scored series, 8 to 5 modules, scaled budget 26.92 to 26.27, confidence 69.1 to 86.7 | fact (on a copy) | `docs/machine-a/archive-replay-fix.md`; `docs/machine-a/archive-replay-fix.patch` | MA-29 |
| 15 | Each of the 13 non-FRED-only series has a real archive in another source folder (9 to 10 files, newest 2026-12-04) besides its seed file | fact | `ls data/archive/*/<ID>` for the 13 ids, 2026-12-11 | MA-28 |
| 16 | Real FRED data for the 9 placeholders (shadow, not used): scaled budget 26.92 to 23.18, base 53.85 to 46.37 on 2026-12-04. Both sides still contain the holiday artefacts | fact (on a copy) | `data/exports/machine-a/history_real/compare.csv` (local); MA-24 R1 | MA-19, MA-24 |
| 17 | Effect on the dashboard statements: Commodities/EquityRisk 26-week correlation +0.92 becomes -0.09 when the 8 artefact weeks (and the week after each) are left out. The "+0.92" statement does not hold | fact | `relations_corr_clean.csv` (local); MA-26 report | MA-24, MA-26 |
| 18 | The detection query below returns 14 rows on 2026-12-11 (13 `@2026-10-02` plus `T10Y3M@2026-11-27`), before the 2026-12-11 run | fact | run read-only on `data/warehouse.duckdb` by MA-28 | MA-27, MA-28 |

## Detection query (from MA-27, copied exactly)

A real vintage past 2026-07-24 whose newest observation is still at or before the seed anchor, excluding the 9 permanent placeholders. Run it read-only after every Friday run; any new row is a new bad vintage.

```sql
SELECT vintage_id FROM fact_observation
WHERE vintage_id NOT LIKE 'synthetic@%'
  AND split_part(vintage_id,'@',1) NOT IN
      ('DFF','DTWEXBGS','HY_OAS','ICSA','IG_OAS','NFCI','UMCSENT','WALCL','WRESBAL')
GROUP BY vintage_id
HAVING max(obs_date) <= DATE '2026-07-17'
   AND try_cast(right(vintage_id,10) AS DATE) > DATE '2026-07-24';
```

Cheaper signal without the warehouse: the `run_log` pull `detail` line lists a series outside the 9 in `stale=[...]`, and `logs/scheduled/run_<date>.log` shows it as `stale (degraded)`.

## The three owner actions

All three are open decisions on the [decision sheet](operator/04-owner-decisions.md) ([html](operator/owner-decisions.html)). The default for each is: do not apply until the 2026-12-11 run is reviewed. A default is not an answer.

| ID | Action | Order and date | Who |
|---|---|---|---|
| **HVF** | Apply the holiday-vintage fix: `git apply docs/machine-a/holiday-vintage-fix.patch` (one anti-join in `ipos/transforms/sql/canonical_weekly.sql` plus its test). Runbook: [holiday-vintage-fix.md](holiday-vintage-fix.md) | 1st. After the 2026-12-11 run is reviewed; before 2026-12-25, ideally before the 2026-12-18 run (each run rewrites every week) | agent applies on the owner's word |
| **ARF** | Apply the archive-replay fix: `git apply docs/machine-a/archive-replay-fix.patch` (newest archive file wins, seed replay stored as `synthetic@`, run status names replayed series). Runbook: [archive-replay-fix.md](archive-replay-fix.md) | 2nd. Same window as HVF; the two patches touch different files and apply in either order. HVF first because it repairs history already damaged, ARF stops new damage | agent applies on the owner's word |
| **ARQ** | Move the 13 non-FRED-only seed files out of `data/archive/` (move, do not delete; keep them as evidence): `fred/{T10Y2Y,T10Y3M,DGS10,VIXCLS,WTI}/2026-07-24.parquet` and the 8 `2026-07-24.parquet` files of COPPER, DAX, EURUSD, GOLD, NDX, RUT, SPX, US10Y_STOOQ in the quote-feed folder | 3rd, owner data action; `data/archive/` is read-only for agent runs. Do it when no weekly run is in progress | owner |

How they relate to each other and to E8R (the FRED key):

- **HVF repairs, ARF and ARQ prevent.** HVF corrects the 14 stored bad vintages for the weekly table (it does not delete them). ARF and ARQ stop new ones. Neither substitutes for HVF.
- **ARQ needs no code and closes the replay path for the 13 series by itself:** with the seed file gone, the first archive file the run finds is a real one. ARF closes the same path in code and also guards the nine. With ARF applied, ARQ is a second layer.
- **The 9 FRED-only seed files stay where they are.** They are the replay source for the 9 placeholders until FRED answers. ARQ does not touch them; ARF stores their replay as `synthetic@`, which the weekly table ignores on real runs, but the nine keep being served from their old real-labelled stored vintages until those are relabelled and their weekly rows deleted. That relabelling is not part of any patch and is not proposed on this sheet.
- **E8R (key, or no-key fallback) is the cure for the 9.** With real FRED data the nine stop replaying. ARF then makes a later FRED outage safe (an outage no longer writes seed data as real). HVF, ARF and ARQ can be answered in any combination with E8R. None of them is decided.

## What each action changes in the weekly numbers

| Action | Stored numbers | Next runs | Evidence |
|---|---|---|---|
| HVF | Yes. 213 weekly rows in 139 weeks; 239 of 240 historical budgets shift. Latest base budget 53.85 to 51.75 (-2.10); at an unchanged CHOPPY scaler the scaled budget would read about 25.9 (arithmetic, not run); 10 of 22 series change score on 2026-12-04 (EURUSD 51.9 to 22.4 largest) | Holiday Fridays use the Thursday value of the newest vintage | MA-25 |
| ARF | None by itself | A replay takes the newest archive file; a replayed seed is stored as `synthetic@` and ignored by the weekly table; the run log names replayed series | MA-29 |
| ARQ | None | A replay for the 13 series can only serve a real archive file | MA-27 section 4, item 3; MA-28 check (finding 15) |
| E8R, key (for comparison) | Yes, large: scaled budget 26.92 to 23.18 in the shadow; Credit 47.4 to 13.5; a module tilt sign differs in 142 of 156 weeks | The nine become real | MA-19, MA-24 |

## Failure guards

- Do not apply any patch before the 2026-12-11 run is reviewed. Do not record a default or a recommendation as an answer.
- After HVF, history parity against the 11 stored aggregate weeks drops from 7 of 11 to 0 of 11 (stored aggregates come from the old scores). That is expected; do not use `--strict` as a gate until the stored aggregates are refreshed (MA-25 finding 5). Rebuild history and the dashboard after applying.
- HVF trusts the newest vintage of a series to be a full pull (runbook guard G5): a sparse newest vintage would be trusted.
- ARF does not catch a seed file with a different date window (runbook guard G1); the detection query is the backstop.
- ARQ: before moving a file, check that the series has a real archive in another folder (finding 15); do not move the 9 FRED-only seed files; move, never delete.
- Do not relabel or delete the nine's stored vintages without a separate owner decision: on a copy it removes 3 modules from the budget and raises the confidence figure by about 18 points as an artefact (finding 14).
- Do not quote the MA-23 statement "Commodities and EquityRisk moved together (+0.92)" anywhere; it is produced by the artefact weeks (finding 17).
- The origin of the 22 seed files is unproven (finding 9). If a test writes them, it can write them again; re-run the detection query after every full test run in the real repository.
- Doubts: 13 full-suite test failures were present before and after ARF on a temp copy and are unexplained (MA-29); the archive-replay shadow computed the budget chain and the snapshot, not a full `run_weekly`; rules and alerts that read HY_OAS or IG_OAS were not checked (MA-29).
