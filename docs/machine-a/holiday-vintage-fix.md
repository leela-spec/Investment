---
okf_version: "0.2"
type: Runbook
id: MA-HOLIDAY-VINTAGE-FIX
title: Holiday-Friday weekly values taken from a bad vintage - draft fix (not applied)
status: applied
as_of: 2026-12-10
owner: machine-a
---

# Holiday-Friday weekly values taken from a bad vintage - draft fix (not applied)

> Applied 2026-12-11 (owner granted autonomy); stored seed vintages relabelled the same day. See [history-and-run-2026-12-11.md](history-and-run-2026-12-11.md).

## Bottom line (for the owner)

- **What was wrong.** On days when a market is closed on a Friday (Good Friday, 4 July, Juneteenth, ...), the weekly table `fact_weekly` took the value for that week from a wrong source row instead of the last trading day (Thursday). The wrong rows come from a stored data set (vintage) labelled `<SERIES>@2026-10-02`. Its values are not market values: they equal, to the last digit, the fixture ("synthetic") seed values (COPPER 3.65 where the market was 5.5-5.9; SPX 5,388 where it was about 7,400). The same happened for one more vintage, `T10Y3M@2026-11-27`.
- **Which weeks.** The 7 Fridays 2023-04-07, 2024-03-29, 2025-04-18, 2025-07-04, 2026-04-03, 2026-06-19, 2026-07-03 (73 wrong rows, plus 5 from the second vintage). Also 2 weeks with 1-3 rows (2022-11-11, 2025-12-26). The same bad vintage also replaced the real value of EURUSD in 133 ordinary weeks (2022-05 to 2026-07), because the real EURUSD feed has no Friday row in those weeks.
- **What the fix changes.** One rule in `ipos/transforms/sql/canonical_weekly.sql`: for each series, an observation counts only if no newer vintage of the same series already covers that date. On a holiday Friday the weekly value becomes the newest vintage's Thursday value. On the proof copy this changes 213 weekly rows in 139 weeks and nothing else (every other week and series: identical, checked both ways). The base budget in the three artefact weeks of 2026 goes from 36.9 / 43.6 / 43.9 to 54.9 / 58.0 / 57.3.
- **What it does not change.** It does not delete or repair the bad vintages (they stay in `fact_observation`). It does not fix the 9 placeholder series (they are bad in every vintage). It does not change any real Friday, any stored snapshot or the 2026-12-11 run. It trusts the newest vintage of a series to be a full pull (see guard G5).
- **When.** Apply after the 2026-12-11 run and before 2026-12-25. Apply before the 2026-12-18 run if possible, because each weekly run rewrites every week. The latest week (2026-12-04) also moves, from 53.85 to 51.75, because the 3-year percentile windows contain the bad weeks (see "Latest week").
- **Correction to MA-24 F1 / the task text.** The new weeks 2026-12-25 and 2027-01-01 are not at risk from `@2026-10-02` (that vintage ends 2026-07-17). The live run publishes wrong history weeks, not a wrong current week, unless a new bad vintage appears. The fix is still needed because every run republishes the 7 wrong Fridays and 136 other weeks.

## Root cause

| # | Statement | Label | Evidence |
|---|-----------|-------|----------|
| 1 | `latest_obs` keeps, per (series, obs_date), the best vintage among the vintages that have that date. | fact | `ipos/transforms/sql/canonical_weekly.sql` (CTE `latest_obs`, row_number over series_id, obs_date). |
| 2 | On COPPER 2026-04-03 the real vintages have rows 04-01, 04-02, 04-06 but none on 04-03 (Good Friday). The only non-synthetic vintage with a row on 04-03 is `COPPER@2026-10-02` (3.6516). `fact_weekly` holds that row (vintage `COPPER@2026-10-02`, obs_date 2026-04-03). Neighbours 5.4670 / 5.8705; Thursday 04-02 = 5.5630. | fact | Read-only query on the warehouse copy (`data/exports/machine-a/shadow/ma25_q1.py`). |
| 3 | Same for SPX 2026-06-19: Thursday 06-18 = 7500.58 in all 10 real vintages; no real row on 06-19; `SPX@2026-10-02` has 5388.4169; `fact_weekly` holds it. | fact | same query. |
| 4 | `<ID>@2026-10-02` is a 220-row vintage on a Friday grid (2022-05-06 to 2026-07-17) for each of 22 series (13 non-placeholder series affect this bug), ingested 2026-10-03 08:32. All rows of all of them equal the synthetic vintage values of the same (series, date) (e.g. COPPER 3.6516 = `synthetic@COPPER@2026-09-25`). | fact | `ma25_q2.py`: every row matched (220/220; UMCSENT 55/55). |
| 5 | The vintage has a real-looking id (no `synthetic@` prefix), so the guard that excludes synthetic vintages on a real run does not see it. | fact | `ipos/etl/pull.py:198` builds the prefix only when `synthetic=True`; the SQL filter is `vintage_id NOT LIKE 'synthetic@%'`. |
| 6 | On normal Fridays the newest real vintage has a row for the same date and wins (`vintage_id DESC`: `@2026-12-04` > `@2026-10-02`). On a holiday there is no newer row for that date, so the bad row survives, and the ASOF join prefers a row dated on the Friday over the Thursday row. | fact | 204 of the `fact_weekly` rows are on `@2026-10-02`; 0 of them on dates where the newest vintage has a row (`ma25_compare.py`). |
| 7 | A second vintage `T10Y3M@2026-11-27` (220 rows, ingested 2026-11-28) is also equal to the synthetic values and causes 5 more wrong holiday rows. | fact | `ma25_q6.py` (220/220 equal), `ma25_q3.py`. |
| 8 | How synthetic values got under a real vintage id is not traced. Likely a fixture connector or fallback wrote into the real warehouse on 2026-10-02 / 2026-11-27. | inference | No archive file exists for 2026-10-02; code path not found. |
| 9 | EURUSD: the real feed has no Friday row in 133 ordinary weeks; the bad vintage filled them with 1.13 where the market was 1.05. Three more EURUSD weeks differ because an older real vintage kept an intraday row (2026-09-25, 10-09, 10-23) that the newest vintage no longer has. | fact | `ma25_q3.py`, `ma25_q5.py`. |
| 10 | Vintages are full pulls: `pull_all` calls the connector with `start=None, end=as_of`; one vintage per (series, as_of). The weekly build recomputes every week of every run (`_friday_grid` from the first observation). | fact | `ipos/etl/pull.py:155-199`, `ipos/transforms/run.py:25-40`; vintage spans in `ma25_q1.py` (e.g. 6,596 rows from 2000-08-30 for `COPPER@2026-12-04`). |

## The rule (choice and justification)

Chosen: candidate (a). An observation is a candidate only if no newer vintage of the same series covers its obs_date inside that vintage's span (min..max obs_date). "Newer" uses the existing tie-break order: real before synthetic, then `vintage_id` descending. The rest of the SQL (per-date pick, synthetic exclusion, ASOF join) is unchanged.

1. It removes exactly the failing case: a row that a newer, full-history vintage could have contradicted but did not contain.
2. It keeps older vintages for dates before a newer vintage starts or after it ends (shorter or partial pulls); candidate (b) loses that unless extra fallback code is added.
3. It is one added anti-join over about 100 vintage spans; no change to the grid, parameters or driver (`build_canonical` is untouched).
4. The synthetic rules and the determinism comment stay valid; the same order decides "newer".
5. The result is deterministic (pure function of `fact_observation` and the parameter) and re-runs stay byte-identical.

## Proof on the warehouse copy (2026-12-10)

Setup: `data/exports/machine-a/shadow/warehouse_fix.duckdb` (copy of the warehouse). `ma25_apply.py` loads `ipos` from a patched temp copy, then runs `build_canonical(con, 2026-12-04, synthetic=False)` and `compute(con, registry, 2026-12-04, forced_stale=set())`, the same calls as `ipos/run.py:122-126`. A baseline copy was recomputed with the unpatched code: it equals the stored `fact_weekly` exactly (0 rows differ both ways), so recomputation alone changes nothing.

- Changed `fact_weekly` rows: **213** (series, week) pairs in **139** weeks of 27,354 rows. By series: EURUSD 136, NDX 7, RUT 7, SPX 7, US10Y_STOOQ 7, VIXCLS 7, COPPER 6, DAX 6, DGS10 6, GOLD 6, T10Y2Y 6, T10Y3M 6, WTI 6.
- Every other week of every series: identical (EXCEPT both ways = 0 / 0 outside the 139 changed weeks).
- No fixed row remains on `@2026-10-02` (0; before 204).
- The 7 Fridays, 78 rows changed (73 from `@2026-10-02`, 5 from `T10Y3M@2026-11-27`). Values prev week | before | after (obs date) | next week:

| Friday | COPPER | SPX | GOLD | WTI |
|---|---|---|---|---|
| 2023-04-07 | 4.1045 \| 4.9556 \| **4.0260** \| 4.1075 | 4109 \| 5365 \| **4105** \| 4138 | 1969 \| 2079 \| **2026** \| 2016 | 75.7 \| 78.2 \| **80.7** \| 82.5 |
| 2024-03-29 | 3.9960 \| 4.1120 \| **4.0035** \| 4.2395 | 5234 \| 6248 \| **5254** \| 5204 | 2160 \| 2508 \| **2217** \| 2345 | 80.6 \| 73.5 \| **83.2** \| 86.9 |
| 2025-04-18 | 4.5075 \| 4.8723 \| **4.7315** \| 4.8355 | 5363 \| 5363 \| **5283** \| 5525 | 3245 \| 2342 \| **3328** \| 3298 | 61.5 \| 70.9 \| **64.7** \| 63.0 |
| 2025-07-04 | 5.0685 \| 5.0185 \| 5.0185 \| 5.5620 | 6173 \| 4582 \| **6279** \| 6260 | 3288 \| 3347 \| 3347 \| 3364 | 65.5 \| 66.5 \| 66.5 \| 68.5 |
| 2026-04-03 | 5.4670 \| 3.6516 \| **5.5630** \| 5.8705 | 6369 \| 5332 \| **6583** \| 6817 | 4493 \| 2403 \| **4680** \| 4787 | 99.6 \| 65.3 \| **111.5** \| 96.6 |
| 2026-06-19 | 6.4305 \| 3.3910 \| **6.3745** \| 6.1415 | 7431 \| 5388 \| **7501** \| 7354 | 4239 \| 2302 \| **4246** \| 4096 | 84.9 \| 71.8 \| **76.6** \| 69.2 |
| 2026-07-03 | 6.1415 \| 3.2663 \| **6.1145** \| 6.2335 | 7354 \| 5320 \| **7483** \| 7575 | 4096 \| 2259 \| **4126** \| 4114 | 69.2 \| 72.5 \| **68.7** \| 71.4 |

On 2025-07-04 COPPER, GOLD and WTI are unchanged because the real feed has a row on that date (it is a trading day for those contracts). The WTI value 111.5 on 2026-04-03 is the newest vintage's own Thursday value.

- History rebuild: `python -I -m ipos.history.build --db data/exports/machine-a/shadow/warehouse_fix.duckdb --out data/exports/machine-a/history_fixed`. The published history equals the rebuild of the unpatched copy (max abs diff 0.0), so "before" = the published history.

| Week | base budget before | after |
|---|---|---|
| 2026-03-27 | 54.37 | 54.23 |
| **2026-04-03** | **36.94** | **54.92** |
| 2026-04-10 | 50.52 | 55.86 |
| 2026-06-12 | 54.51 | 58.55 |
| **2026-06-19** | **43.62** | **57.99** |
| 2026-06-26 | 54.10 | 57.25 |
| 2026-07-03 | 43.94 | 57.34 |
| **2026-12-04 (latest)** | **53.85** | **51.75** |

Largest week-to-week jump: 17.4 before, 13.3 after; standard deviation of weekly change 3.03 before, 2.13 after.

### Latest week 2026-12-04 moves by -2.10

The latest week has no holiday and was correct in `fact_weekly` (MA-24). Its budget moves because 10 of 22 series have a different score: percentile series use a 156-week window and z-score series a 104-week window, and these windows contain the corrected weeks. Largest change EURUSD score 51.9 to 22.4 (133 wrong 1.13 values in its window); COPPER 72.4 to 71.2, GOLD 63.5 to 61.5, equity indices about -1.3, VIXCLS +1.3. 239 of 240 historical budgets shift by the same mechanism (2022 to 2026, up to 18 points in the artefact weeks, mostly under 3 elsewhere). This is a data correction, not a market move; the owner should not read the 2.1 points as a change in conditions.

Also changed in the proof copy: 1,888 `fact_score` rows and 5,246 `fact_feature` rows (window effects of the corrected weeks).

## Test

New file `tests/test_canonical_holiday_vintage.py` (in the patch):
- `test_holiday_friday_uses_newest_vintage_thursday`: vintage A has a wrong Friday row on 2026-04-03; vintage B covers the span, has no row that Friday. Expected weekly value = B's Thursday (121.8, obs 2026-04-02). Fails on the current SQL (`assert (90.0, ...) == (121.8, ...)`), passes with the patch. Also asserts normal Fridays still use B and the week before B starts still uses A.
- `test_older_vintage_still_fills_dates_after_newer_vintage_ends`: a shorter newer vintage does not hide older rows outside its span (passes before and after; guards the rule's limit).
- `tests/test_canonical.py` (2 tests) pass with the patch.
- Wider run on a partial temp copy (tests/ minus alerts, `exchange_calendars` missing in the venv): 34 failures with the patch, 35 without it (the extra one is the new test). The 34 are environment and missing-files failures present before the patch. Run the full suite in the real repo after applying.

## Apply (after the 2026-12-11 run, before 2026-12-25)

```
cd /mnt/c/GitDev/Investment
git apply --check docs/machine-a/holiday-vintage-fix.patch
git apply docs/machine-a/holiday-vintage-fix.patch
./.venv/Scripts/python.exe -I -m pytest -q tests/test_canonical_holiday_vintage.py tests/test_canonical.py
git add ipos/transforms/sql/canonical_weekly.sql tests/test_canonical_holiday_vintage.py
git commit -m "fix: weekly build ignores older-vintage rows that a newer vintage covers (MA-25)"
```

Windows path form: `.venv\Scripts\python.exe -I -m pytest -q tests/test_canonical_holiday_vintage.py tests/test_canonical.py`.

Do not apply before the 2026-12-11 run (RULINGS RM-02, RM-17). The patch touches only `ipos/transforms/sql/canonical_weekly.sql` and adds one test file.

## Revert

Before commit: `git apply -R docs/machine-a/holiday-vintage-fix.patch`. After commit: `git revert <commit>`. Then run the weekly build once: it rewrites all weeks from `fact_observation` (`INSERT OR REPLACE`), so `fact_weekly` returns to the previous state. No data is deleted by the patch or the revert.

## Check after applying

1. Tests: command above; both files pass.
2. Rerun the history build (read-only) after the next weekly run: `python -I -m ipos.history.build --out data/exports/machine-a/history_fixed2` (or the default out).
3. The 7 Fridays: base budget around 2026-04-03 about 55 (not 36.9), 2026-06-19 about 58 (not 43.6), 2026-07-03 about 57 (not 43.9). COPPER 2026-04-03 about 5.56, SPX 2026-06-19 about 7,500.
4. Counts (python `duckdb` read-only on `data/warehouse.duckdb`):
   - `select count(*) from fact_weekly where vintage_id like '%@2026-10-02'` must be 0 (204 before).
   - `select count(*) from fact_weekly where vintage_id = 'T10Y3M@2026-11-27'` must be 0.
   - `select count(*) from fact_weekly` equals the previous count plus the number of new weeks (27,354 on 2026-12-04).

## Failure guards

- G1 `git apply --check` fails: `canonical_weekly.sql` changed since 2026-12-10. Do not force. Re-derive the patch with the same rule and rerun the proof.
- G2 The new test fails after applying, or `tests/test_canonical.py` fails: revert, report. The synthetic same-date and later-date tests are the safety net for D5 amendment 12.
- G3 After the first weekly run, compare `fact_weekly` with a pre-apply snapshot of the warehouse: only holiday Fridays, the EURUSD weeks and the 3 intraday EURUSD weeks may change (213 rows on 2026-12-04 data). More than that: revert and investigate.
- G4 Row count of `fact_weekly` must not drop (the rule only swaps a row for an earlier-dated one, never removes a series-week). A drop means the anti-join emptied a series: revert.
- G5 Assumption: the newest vintage of a series is a dense full pull. If a newest vintage is short or sparse (like the 220-row Friday-grid vintages), the rule trusts it inside its span and ignores denser older vintages there. Check before each weekly build: `select series_id, vintage_id, count(*) from fact_observation where vintage_id not like 'synthetic@%' group by all` and flag a series whose newest vintage has far fewer rows than the previous one.
- G6 The history parity check compares rebuilt history with the 11 stored aggregate weeks. After applying, those weeks mismatch (7 of 11 match before, 0 of 11 after in the proof) because stored aggregates were computed from the old scores. Not an error; do not run `ipos.history.build --strict` as a gate until the stored weeks are refreshed.
- G7 Window effect: after the first run every historical budget shifts (latest week -2.1). Publish the explanation together with the new history; do not compare old and new dashboards as if only holiday weeks changed.

## Outside this fix (reported, not done)

1. The two bad vintages (`<ID>@2026-10-02` for 13 non-placeholder series, 2,860 rows; `T10Y3M@2026-11-27`, 220 rows) stay in `fact_observation`. A separate owner decision: quarantine them. Quarantine would make the fix unnecessary for these weeks but not for the rule's general case.
2. Root cause of how fixture values entered under real vintage ids is open (inference 8).
3. Candidate (b), a full "newest vintage that has any observation at or before the Friday" rule, was not built.

## Reproduce

Helpers in `data/exports/machine-a/shadow/` (git-ignored): `ma25_q1.py`, `ma25_q2.py`, `ma25_q3.py`, `ma25_q5.py`, `ma25_q6.py` (read-only evidence), `ma25_apply.py <repo_root> <db>` (runs patched or unpatched `build_canonical` + `compute` on a copy), `ma25_compare.py` (stored vs baseline vs fixed, EXCEPT both ways), `ma25_hist.py` (history comparison). Output: `data/exports/machine-a/history_fixed/`.
